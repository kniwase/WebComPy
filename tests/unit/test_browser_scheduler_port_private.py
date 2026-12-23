from __future__ import annotations

import asyncio

import pytest


class TestBrowserAsyncSchedulerPort:
    @staticmethod
    def _make():
        # Construct without the browser environment gate (the ENVIRONMENT
        # check is a process-import-time binding, so monkeypatching the module
        # attribute does not affect it once imported elsewhere).
        from webcompy.ports._browser._async_scheduler import BrowserAsyncSchedulerPort

        port = object.__new__(BrowserAsyncSchedulerPort)
        port._registry = []
        return port

    @pytest.mark.asyncio
    async def test_await_pending_drains_scheduled_tasks(self):
        scheduler = self._make()
        executed: list[int] = []

        async def _task(value: int):
            await asyncio.sleep(0)
            executed.append(value)

        scheduler.schedule(_task(1))
        scheduler.schedule(_task(2))
        await scheduler.await_pending()
        assert sorted(executed) == [1, 2]

    @pytest.mark.asyncio
    async def test_await_pending_drains_recursive_scheduling(self):
        scheduler = self._make()
        done: list[int] = []

        async def _nested(value: int):
            done.append(value)
            if value < 3:
                scheduler.schedule(_nested(value + 1))

        scheduler.schedule(_nested(1))
        await scheduler.await_pending()
        assert sorted(done) == [1, 2, 3]

    @pytest.mark.asyncio
    async def test_scheduled_exception_does_not_propagate(self):
        scheduler = self._make()

        async def _boom():
            raise RuntimeError("boom")

        scheduler.schedule(_boom())
        await scheduler.await_pending()
        assert not scheduler._registry

    @pytest.mark.asyncio
    async def test_await_pending_render_only_ignores_other_tasks(self):
        scheduler = self._make()
        gate = asyncio.Event()
        render_done: list[str] = []
        plain_done: list[str] = []

        async def _render_task():
            render_done.append("render")

        async def _blocking():
            await gate.wait()
            plain_done.append("plain")

        scheduler.schedule(_blocking())
        scheduler.schedule(_render_task(), render=True)
        await scheduler.await_pending(only_render=True)
        assert render_done == ["render"]
        assert plain_done == []  # non-render task did not block the drain
        gate.set()
        await asyncio.sleep(0)
        assert plain_done == ["plain"]

    @pytest.mark.asyncio
    async def test_await_pending_render_only_drains_recursive_render_tasks(self):
        scheduler = self._make()
        done: list[int] = []

        async def _nested(value: int):
            done.append(value)
            if value < 3:
                scheduler.schedule(_nested(value + 1), render=True)

        scheduler.schedule(_nested(1), render=True)
        await scheduler.await_pending(only_render=True)
        assert sorted(done) == [1, 2, 3]

    @pytest.mark.asyncio
    async def test_await_pending_render_only_keeps_plain_tasks_registered(self):
        scheduler = self._make()
        gate = asyncio.Event()
        executed: list[str] = []

        async def _render_task():
            executed.append("render")

        async def _blocking():
            await gate.wait()
            executed.append("plain")

        scheduler.schedule(_blocking())
        scheduler.schedule(_render_task(), render=True)
        await scheduler.await_pending(only_render=True)
        assert executed == ["render"]
        assert not gate.is_set()
        registered_plain = any(not render for _, render in scheduler._registry)
        assert registered_plain, "render-only drain must not unregister non-render tasks"
        gate.set()
        await scheduler.await_pending()
        assert "plain" in executed
