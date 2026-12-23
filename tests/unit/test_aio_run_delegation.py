from __future__ import annotations

import asyncio
import logging

import pytest

from webcompy.aio._aio import _aio_run_server, _aio_run_task, aio_run
from webcompy.di._scope import DIScope, _active_di_scope
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy_server.ports._async_scheduler import ServerAsyncSchedulerPort


class TestAioRunDelegationWithDIScope:
    @pytest.mark.asyncio
    async def test_aio_run_within_di_scope_uses_scheduler(self):
        scheduler = ServerAsyncSchedulerPort()
        scope = DIScope()
        scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)
        token = _active_di_scope.set(scope)
        try:
            executed: list[int] = []

            async def _coro() -> None:
                executed.append(99)

            _aio_run_server(_coro())
            assert scheduler._registry
            await scheduler.await_pending()
            assert executed == [99]
        finally:
            _active_di_scope.reset(token)


class TestAioRunDelegationFallback:
    @pytest.mark.asyncio
    async def test_aio_run_outside_di_scope_logs_warning_and_falls_back(self, caplog):
        scope = DIScope()
        scope.dispose()
        token = _active_di_scope.set(scope)
        try:
            executed: list[int] = []

            async def _coro() -> None:
                executed.append(7)

            with caplog.at_level(logging.WARNING, logger="uvicorn"):
                _aio_run_server(_coro())
            assert any("outside render context" in record.message for record in caplog.records)

            await asyncio.sleep(0)
            assert executed == [7]
        finally:
            _active_di_scope.reset(token)

    def test_aio_run_alias_points_to_server_function_in_non_browser_main_env(self):
        from webcompy.utils._environment import ENVIRONMENT

        if ENVIRONMENT != "browser-main":
            assert aio_run is _aio_run_server


class TestAioRunNoOrphanTasks:
    @pytest.mark.asyncio
    async def test_no_orphan_tasks_left_in_registry_after_drain(self):
        scheduler = ServerAsyncSchedulerPort()
        scope = DIScope()
        scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)
        token = _active_di_scope.set(scope)
        try:

            async def _noop():
                return None

            for _ in range(5):
                _aio_run_server(_noop())

            assert len(scheduler._registry) == 5
            await scheduler.await_pending()
            assert scheduler._registry == []
        finally:
            _active_di_scope.reset(token)


class TestAioRunTaskDelegation:
    @pytest.mark.asyncio
    async def test_within_di_scope_returns_the_scheduler_task(self):
        scheduler = ServerAsyncSchedulerPort()
        scope = DIScope()
        scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)
        token = _active_di_scope.set(scope)
        try:

            async def _noop():
                return None

            task = _aio_run_task(_noop())
            assert task is not None
            assert task in scheduler._registry
            await scheduler.await_pending()
            assert task.done()
        finally:
            _active_di_scope.reset(token)

    @pytest.mark.asyncio
    async def test_fallback_returns_a_task_on_the_running_loop(self, caplog):
        scope = DIScope()
        scope.dispose()
        token = _active_di_scope.set(scope)
        try:

            async def _noop():
                return None

            with caplog.at_level(logging.WARNING, logger="uvicorn"):
                task = _aio_run_task(_noop())
            assert task is not None
            await asyncio.gather(task)
            assert task.done()
        finally:
            _active_di_scope.reset(token)

    @pytest.mark.asyncio
    async def test_fallback_task_is_cancellable(self, caplog):
        scope = DIScope()
        scope.dispose()
        token = _active_di_scope.set(scope)
        try:

            async def _hang():
                await asyncio.sleep(3600)

            with caplog.at_level(logging.WARNING, logger="uvicorn"):
                task = _aio_run_task(_hang())
            assert task is not None
            assert not task.done()
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        finally:
            _active_di_scope.reset(token)

    def test_fallback_without_running_loop_returns_none(self):
        scope = DIScope()
        scope.dispose()
        token = _active_di_scope.set(scope)
        try:

            async def _noop():
                return None

            coro = _noop()
            try:
                task = _aio_run_task(coro)
            finally:
                if task is None:
                    coro.close()
            assert task is None
        finally:
            _active_di_scope.reset(token)


class TestAioRunWorker:
    @pytest.mark.asyncio
    async def test_worker_aio_run_schedules_on_running_loop_without_warnings_or_asyncio_run(
        self,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ):
        import webcompy.aio._aio as aio_mod

        def fail_asyncio_run(*_args, **_kwargs):
            raise AssertionError("asyncio.run must not be called in worker runtime")

        monkeypatch.setattr(asyncio, "run", fail_asyncio_run)

        scope = DIScope()
        scope.dispose()
        token = _active_di_scope.set(scope)
        try:
            gate = asyncio.Event()
            executed: list[str] = []

            async def _coro() -> None:
                await gate.wait()
                executed.append("worker-ok")

            with caplog.at_level(logging.WARNING, logger="uvicorn"):
                aio_mod._aio_run_worker(_coro())

            assert len(aio_mod._aio_run_worker_tasks) == 1
            assert not any("outside render context" in record.message for record in caplog.records)

            gate.set()
            await asyncio.gather(*list(aio_mod._aio_run_worker_tasks))
            await asyncio.sleep(0)

            assert executed == ["worker-ok"]
            assert aio_mod._aio_run_worker_tasks == []
        finally:
            _active_di_scope.reset(token)

    def test_aio_run_alias_selects_worker_function_when_is_worker_true(self, monkeypatch: pytest.MonkeyPatch):
        import importlib

        import webcompy.aio._aio as aio_mod
        import webcompy.utils._environment as env_mod

        monkeypatch.setattr(env_mod, "ENVIRONMENT", "other")
        monkeypatch.setattr(env_mod, "IS_WORKER", True)
        try:
            reloaded = importlib.reload(aio_mod)
            assert reloaded.aio_run is reloaded._aio_run_worker
        finally:
            monkeypatch.undo()
            importlib.reload(env_mod)
            importlib.reload(aio_mod)

    @pytest.mark.asyncio
    async def test_aio_run_task_schedules_tracked_task_when_is_worker_true(
        self,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ):
        import webcompy.aio._aio as aio_mod

        monkeypatch.setattr(aio_mod, "IS_WORKER", True)
        scope = DIScope()
        scope.dispose()
        token = _active_di_scope.set(scope)
        try:
            gate = asyncio.Event()
            done_flag = False

            async def _worker_job() -> str:
                nonlocal done_flag
                await gate.wait()
                done_flag = True
                return "done"

            with caplog.at_level(logging.WARNING, logger="uvicorn"):
                task = aio_mod._aio_run_task(_worker_job())

            assert task is not None
            assert task in aio_mod._aio_run_worker_tasks
            assert not any("outside render context" in record.message for record in caplog.records)

            gate.set()
            result = await task
            await asyncio.sleep(0)
            assert result == "done"
            assert done_flag is True
            assert task not in aio_mod._aio_run_worker_tasks
        finally:
            _active_di_scope.reset(token)

    def test_aio_run_task_in_worker_without_running_loop_returns_none(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ):
        import webcompy.aio._aio as aio_mod

        monkeypatch.setattr(aio_mod, "IS_WORKER", True)

        async def _noop() -> None:
            return None

        coro = _noop()
        try:
            task = aio_mod._aio_run_task(coro)
        finally:
            if task is None:
                coro.close()
        assert task is None

    @pytest.mark.asyncio
    async def test_live_client_worker_delegates_to_scheduler_port(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ):
        import webcompy.aio._aio as aio_mod
        from webcompy.utils._environment import _live_client_cv

        scheduler = ServerAsyncSchedulerPort()
        scope = DIScope()
        scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)
        di_token = _active_di_scope.set(scope)
        lc_token = _live_client_cv.set(True)
        monkeypatch.setattr(aio_mod, "IS_WORKER", True)
        try:
            ran: list[str] = []

            async def _job1() -> None:
                ran.append("job1")

            async def _job2() -> str:
                ran.append("job2")
                return "ok"

            aio_mod._aio_run_worker(_job1())
            task2 = aio_mod._aio_run_task(_job2())
            assert task2 is not None
            assert task2 in scheduler._registry
            assert len(scheduler._registry) == 2

            await scheduler.await_pending()
            assert ran == ["job1", "job2"]
            assert task2.result() == "ok"
            assert scheduler._registry == []
        finally:
            _live_client_cv.reset(lc_token)
            _active_di_scope.reset(di_token)

    @pytest.mark.asyncio
    async def test_non_live_client_worker_ignores_scheduler_and_logs_no_warning(
        self,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ):
        import webcompy.aio._aio as aio_mod
        from webcompy.utils._environment import _live_client_cv

        scheduler = ServerAsyncSchedulerPort()
        scope = DIScope()
        scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)
        di_token = _active_di_scope.set(scope)
        lc_token = _live_client_cv.set(False)
        monkeypatch.setattr(aio_mod, "IS_WORKER", True)
        try:
            ran: list[str] = []

            async def _compute_job() -> None:
                ran.append("compute")

            with caplog.at_level(logging.WARNING, logger="uvicorn"):
                aio_mod._aio_run_worker(_compute_job())
                task = aio_mod._aio_run_task(_compute_job())

            assert scheduler._registry == []
            assert task is not None
            assert task in aio_mod._aio_run_worker_tasks
            assert not any("outside render context" in record.message for record in caplog.records)
            await asyncio.gather(*list(aio_mod._aio_run_worker_tasks))
            await asyncio.sleep(0)
            assert ran == ["compute", "compute"]
        finally:
            _live_client_cv.reset(lc_token)
            _active_di_scope.reset(di_token)
