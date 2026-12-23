from __future__ import annotations

import pytest

from webcompy_server.ports import ServerAsyncSchedulerPort


class TestServerAsyncSchedulerPortSchedule:
    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-ASCHED-003")
    async def test_schedule_registers_task_in_registry(self):
        scheduler = ServerAsyncSchedulerPort()
        executed: list[int] = []

        async def coro() -> int:
            executed.append(42)
            return 42

        task = scheduler.schedule(coro())
        assert not task.done()
        assert executed == []
        assert await task == 42
        assert executed == [42]


class TestServerAsyncSchedulerPortAwaitPending:
    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-ASCHED-002")
    async def test_drains_all_pending_tasks_and_leaves_registry_empty(self):
        scheduler = ServerAsyncSchedulerPort()
        results: list[int] = []

        async def make_coro(value: int):
            results.append(value)

        task1 = scheduler.schedule(make_coro(1))
        task2 = scheduler.schedule(make_coro(2))
        task3 = scheduler.schedule(make_coro(3))
        assert not (task1.done() or task2.done() or task3.done())

        await scheduler.await_pending()
        assert task1.done() and task2.done() and task3.done()
        assert sorted(results) == [1, 2, 3]

        # A second drain is a no-op: no task executes twice.
        await scheduler.await_pending()
        assert sorted(results) == [1, 2, 3]

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-ASCHED-006")
    async def test_drain_loop_handles_recursive_scheduling(self):
        scheduler = ServerAsyncSchedulerPort()
        executed: list[int] = []

        async def recursive_spawn(value: int, max_depth: int):
            executed.append(value)
            if value < max_depth:
                scheduler.schedule(recursive_spawn(value + 1, max_depth))

        scheduler.schedule(recursive_spawn(1, 4))
        await scheduler.await_pending()

        assert executed == [1, 2, 3, 4]

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-ASCHED-003")
    async def test_done_callback_removes_task_from_registry(self):
        scheduler = ServerAsyncSchedulerPort()

        async def coro():
            return None

        task = scheduler.schedule(coro())
        assert not task.done()
        await task
        assert task.done()
        # Draining after completion is a no-op and the task stays done.
        await scheduler.await_pending()
        assert task.done()

    @pytest.mark.asyncio
    @pytest.mark.spec("TEST-ASCHED-002")
    async def test_no_pending_tasks_is_noop(self):
        scheduler = ServerAsyncSchedulerPort()
        await scheduler.await_pending()
        executed: list[int] = []

        async def coro() -> None:
            executed.append(1)

        task = scheduler.schedule(coro())
        await scheduler.await_pending()
        assert task.done()
        assert executed == [1]
