from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any
from unittest.mock import MagicMock

import pytest

from webcompy.di import inject
from webcompy.di._keys import _WORKER_PEER_POOL_KEY
from webcompy.rpc import Procedure, RpcError
from webcompy.worker._composable import _WorkerClientPool
from webcompy.worker._definition import WebWorker
from webcompy.worker._pool import _PoolTask, _SlotState, _WorkerPool
from webcompy_testing import InProcessWorkerPort


@dataclass
class _ComputeParams:
    value: int
    delay: float = 0.0


@dataclass
class _ComputeResult:
    value: int
    slot_id: int


@dataclass
class _TagParams:
    tag: str
    block: bool = False


@dataclass
class _TagResult:
    tag: str


@dataclass
class _EmptyParams:
    pass


def _make_tracked_worker(name: str = "tracked-worker") -> tuple[WebWorker, dict[str, Any]]:
    worker = WebWorker(name)
    proc = Procedure("compute", _ComputeParams, _ComputeResult)
    slot_map: dict[int, int] = {}
    stats: dict[str, Any] = {
        "slot_count": 0,
        "call_slots": [],
        "active_by_slot": {},
        "max_overlap_on_any_slot": 0,
        "started": [],
    }

    @worker.bind(proc)
    async def _compute(params: _ComputeParams) -> _ComputeResult:
        peer_pool = inject(_WORKER_PEER_POOL_KEY)
        key = id(peer_pool)
        if key not in slot_map:
            stats["slot_count"] += 1
            sid = stats["slot_count"]
            slot_map[key] = sid
            stats["active_by_slot"][sid] = 0
        else:
            sid = slot_map[key]

        stats["started"].append(params.value)
        stats["active_by_slot"][sid] += 1
        stats["max_overlap_on_any_slot"] = max(
            stats["max_overlap_on_any_slot"],
            stats["active_by_slot"][sid],
        )
        stats["call_slots"].append((params.value, sid))
        try:
            if params.delay > 0:
                await asyncio.sleep(params.delay)
            return _ComputeResult(value=params.value, slot_id=sid)
        finally:
            stats["active_by_slot"][sid] -= 1

    return worker, stats


def _submit_to_pool(
    pool: _WorkerPool,
    work: Any,
    *,
    loop: asyncio.AbstractEventLoop | None = None,
) -> tuple[asyncio.Future[Any], _PoolTask]:
    target_loop = loop or asyncio.get_running_loop()
    fut: asyncio.Future[Any] = target_loop.create_future()

    def _on_result(val: Any) -> None:
        if not fut.done():
            fut.set_result(val)

    def _on_error(exc: BaseException) -> None:
        if not fut.done():
            fut.set_exception(exc)

    def _on_cancelled() -> None:
        if not fut.done():
            fut.cancel()

    task = _PoolTask(
        work=work,
        on_result=_on_result,
        on_error=_on_error,
        on_cancelled=_on_cancelled,
    )
    pool.enqueue(task)
    return fut, task


class TestWorkerPoolValidation:
    def test_invalid_constructor_args(self) -> None:
        worker = WebWorker("w")
        with pytest.raises(ValueError, match="max_workers"):
            _WorkerPool(worker, max_workers=0)
        with pytest.raises(ValueError, match="max_workers"):
            _WorkerPool(worker, max_workers=-1)
        with pytest.raises(ValueError, match="max_workers"):
            _WorkerPool(worker, max_workers=True)
        with pytest.raises(ValueError, match="min_workers"):
            _WorkerPool(worker, max_workers=2, min_workers=-1)
        with pytest.raises(ValueError, match="min_workers"):
            _WorkerPool(worker, max_workers=2, min_workers=True)
        with pytest.raises(ValueError, match="cannot exceed max_workers"):
            _WorkerPool(worker, max_workers=2, min_workers=3)
        with pytest.raises(ValueError, match="idle_timeout"):
            _WorkerPool(worker, max_workers=2, idle_timeout=-0.5)
        with pytest.raises(ValueError, match="idle_timeout"):
            _WorkerPool(worker, max_workers=2, idle_timeout=True)


class TestWorkerPoolScheduling:
    @pytest.mark.asyncio
    async def test_lazy_scale_up_cap_and_fifo_queue(self) -> None:
        worker, stats = _make_tracked_worker("fifo-pool")
        port = InProcessWorkerPort()
        client_pool = _WorkerClientPool()
        pool = _WorkerPool(worker, max_workers=2, min_workers=0, port=port, client_pool=client_pool)

        assert pool.active_slot_count == 0
        assert stats["slot_count"] == 0

        futs = [
            _submit_to_pool(
                pool,
                lambda client, v=i: client.call(
                    "compute",
                    _ComputeParams(value=v, delay=0.03),
                    result_type=_ComputeResult,
                ),
            )[0]
            for i in range(5)
        ]

        assert pool.active_slot_count == 2
        assert pool.queued_count == 3

        results = await asyncio.gather(*futs)
        assert [r.value for r in results] == [0, 1, 2, 3, 4]
        assert stats["started"] == [0, 1, 2, 3, 4]
        assert stats["max_overlap_on_any_slot"] == 1
        assert stats["slot_count"] == 2
        assert pool.active_slot_count == 2
        assert pool.idle_slot_count == 2
        assert pool.queued_count == 0

        await pool.shutdown(wait=True)
        client_pool.dispose()
        assert len(port.active_connections) == 0

    @pytest.mark.asyncio
    async def test_warm_up_and_slot_reuse(self) -> None:
        worker, stats = _make_tracked_worker("warm-pool")
        port = InProcessWorkerPort()
        pool = _WorkerPool(worker, max_workers=3, min_workers=1, idle_timeout=None, port=port)

        warmed = await pool.warm_up(2)
        assert warmed == 2
        assert len(port.active_connections) == 2
        assert pool.idle_slot_count == 2

        res = await _submit_to_pool(
            pool,
            lambda client: client.call("compute", _ComputeParams(value=99), result_type=_ComputeResult),
        )[0]
        assert res.value == 99
        assert len(port.active_connections) == 2

        warmed_all = await pool.warm_up()
        assert warmed_all == 3
        assert len(port.active_connections) == 3

        with pytest.raises(ValueError, match="warm_up count"):
            await pool.warm_up(-1)
        with pytest.raises(ValueError, match="warm_up count"):
            await pool.warm_up(True)

        assert stats["slot_count"] >= 1
        await pool.shutdown(wait=True)
        assert len(port.active_connections) == 0

    @pytest.mark.asyncio
    async def test_idle_timeout_reclamation_respects_min_workers(self) -> None:
        worker, _stats = _make_tracked_worker("idle-pool")
        port = InProcessWorkerPort()
        pool = _WorkerPool(worker, max_workers=3, min_workers=1, idle_timeout=0.05, port=port)

        futs = [
            _submit_to_pool(
                pool,
                lambda client, v=i: client.call(
                    "compute",
                    _ComputeParams(value=v, delay=0.01),
                    result_type=_ComputeResult,
                ),
            )[0]
            for i in range(3)
        ]
        await asyncio.gather(*futs)
        assert pool.active_slot_count == 3
        assert len(port.active_connections) == 3

        await asyncio.sleep(0.12)
        assert pool.active_slot_count == 1
        assert pool.idle_slot_count == 1
        assert len(port.active_connections) == 1

        await asyncio.sleep(0.08)
        assert pool.active_slot_count == 1
        assert len(port.active_connections) == 1

        await pool.shutdown(wait=True)
        assert len(port.active_connections) == 0


class TestWorkerPoolCancelAndRecovery:
    @pytest.mark.asyncio
    async def test_cancel_pending_vs_running_force_false_and_true(self) -> None:
        worker = WebWorker("cancel-pool")
        proc = Procedure("work", _TagParams, _TagResult)
        started_first = asyncio.Event()
        release_first = asyncio.Event()

        @worker.bind(proc)
        async def _work(params: _TagParams) -> _TagResult:
            if params.block:
                started_first.set()
                await release_first.wait()
            return _TagResult(tag=params.tag)

        port = InProcessWorkerPort()
        pool = _WorkerPool(worker, max_workers=1, min_workers=0, port=port)

        fut_running, task_running = _submit_to_pool(
            pool,
            lambda client: client.call("work", _TagParams(tag="first", block=True), result_type=_TagResult),
        )
        fut_queued_cancel, task_queued_cancel = _submit_to_pool(
            pool,
            lambda client: client.call("work", _TagParams(tag="queued-cancel"), result_type=_TagResult),
        )
        fut_queued_keep, _task_queued_keep = _submit_to_pool(
            pool,
            lambda client: client.call("work", _TagParams(tag="queued-keep"), result_type=_TagResult),
        )

        await started_first.wait()
        assert pool.queued_count == 2

        assert pool.cancel_task(task_running, force=False) is False
        assert task_running.state == "running"

        assert pool.cancel_task(task_queued_cancel, force=False) is True
        assert fut_queued_cancel.cancelled()
        assert pool.cancel_task(task_queued_cancel, force=True) is False
        assert pool.queued_count == 1

        assert pool.cancel_task(task_running, force=True) is True
        assert fut_running.cancelled()

        kept_result = await fut_queued_keep
        assert kept_result.tag == "queued-keep"
        assert pool.active_slot_count == 1
        assert len(port.active_connections) == 1

        await pool.shutdown(wait=True)
        assert len(port.active_connections) == 0

    @pytest.mark.asyncio
    async def test_worker_crash_recovery_replaces_dead_slot(self) -> None:
        worker = WebWorker("crash-pool")
        proc = Procedure("work", _TagParams, _TagResult)
        entered = asyncio.Event()
        gate = asyncio.Event()
        calls = 0

        @worker.bind(proc)
        async def _work(params: _TagParams) -> _TagResult:
            nonlocal calls
            calls += 1
            if params.block:
                entered.set()
                await gate.wait()
            return _TagResult(tag=f"{params.tag}:{calls}")

        port = InProcessWorkerPort()
        pool = _WorkerPool(worker, max_workers=1, min_workers=0, port=port)

        fut_fail, _ = _submit_to_pool(
            pool,
            lambda client: client.call("work", _TagParams(tag="a", block=True), result_type=_TagResult),
        )
        fut_next, _ = _submit_to_pool(
            pool,
            lambda client: client.call("work", _TagParams(tag="b", block=False), result_type=_TagResult),
        )

        await entered.wait()
        port.fail_worker("crash-pool", RuntimeError("boom"))

        with pytest.raises(RpcError, match="boom"):
            await fut_fail

        next_result = await fut_next
        assert next_result.tag.startswith("b:")
        assert pool.active_slot_count == 1
        assert pool.idle_slot_count == 1

        await pool.shutdown(wait=True)
        assert len(port.active_connections) == 0

    @pytest.mark.asyncio
    async def test_connect_failure_marks_slot_dead_and_fails_task(self) -> None:
        worker, _ = _make_tracked_worker("connect-fail")
        port = InProcessWorkerPort()
        pool = _WorkerPool(worker, max_workers=1, min_workers=0, port=port)

        port.fail_worker("connect-fail", RuntimeError("spawn failed"))
        fut_bad, _ = _submit_to_pool(
            pool,
            lambda client: client.call("compute", _ComputeParams(value=1), result_type=_ComputeResult),
        )
        with pytest.raises(RpcError, match="spawn failed"):
            await fut_bad

        assert pool.active_slot_count == 0
        fut_ok, _ = _submit_to_pool(
            pool,
            lambda client: client.call("compute", _ComputeParams(value=2), result_type=_ComputeResult),
        )
        res = await fut_ok
        assert res.value == 2

        await pool.shutdown(wait=True)


class TestWorkerPoolShutdownAndRouting:
    @pytest.mark.asyncio
    async def test_shutdown_wait_true_drains_queued_tasks(self) -> None:
        worker, _ = _make_tracked_worker("drain-pool")
        port = InProcessWorkerPort()
        pool = _WorkerPool(worker, max_workers=1, min_workers=0, port=port)

        f1, _ = _submit_to_pool(
            pool,
            lambda client: client.call("compute", _ComputeParams(value=1, delay=0.02), result_type=_ComputeResult),
        )
        f2, _ = _submit_to_pool(
            pool,
            lambda client: client.call("compute", _ComputeParams(value=2, delay=0.02), result_type=_ComputeResult),
        )

        await pool.shutdown(wait=True, cancel_futures=False)
        assert f1.done() and f2.done()
        assert (await f1).value == 1
        assert (await f2).value == 2
        assert pool.closed is True
        assert pool.active_slot_count == 0
        assert len(port.active_connections) == 0

        with pytest.raises(RpcError, match="shut down"):
            _submit_to_pool(
                pool,
                lambda client: client.call("compute", _ComputeParams(value=3), result_type=_ComputeResult),
            )
        with pytest.raises(RpcError, match="shut down"):
            await pool.warm_up(1)

    @pytest.mark.asyncio
    async def test_shutdown_sync_cancels_pending_and_closes_leases(self) -> None:
        worker = WebWorker("sync-shutdown")
        proc = Procedure("hang", _EmptyParams, _TagResult)
        entered = asyncio.Event()
        gate = asyncio.Event()

        @worker.bind(proc)
        async def _hang(params: _EmptyParams) -> _TagResult:
            del params
            entered.set()
            await gate.wait()
            return _TagResult(tag="never")

        port = InProcessWorkerPort()
        pool = _WorkerPool(worker, max_workers=1, min_workers=0, port=port)

        fut_run, _ = _submit_to_pool(
            pool,
            lambda client: client.call("hang", _EmptyParams(), result_type=_TagResult),
        )
        fut_wait, _ = _submit_to_pool(
            pool,
            lambda client: client.call("hang", _EmptyParams(), result_type=_TagResult),
        )
        await entered.wait()

        pool.shutdown_sync(cancel_futures=True)
        assert fut_run.cancelled()
        assert fut_wait.cancelled()
        assert pool.closed is True
        assert pool.active_slot_count == 0
        assert len(port.active_connections) == 0

    @pytest.mark.asyncio
    async def test_peer_pool_acquire_called_with_shared_false_and_bind_exit_stack_false(self) -> None:
        worker, _ = _make_tracked_worker("peer-routed")
        port = InProcessWorkerPort()
        helper_pool = _WorkerClientPool()
        real_client = helper_pool.acquire_dedicated(worker, port)

        peer_pool = MagicMock()
        peer_pool.acquire.return_value = real_client

        pool = _WorkerPool(worker, max_workers=1, min_workers=0, peer_pool=peer_pool)
        res = await _submit_to_pool(
            pool,
            lambda client: client.call("compute", _ComputeParams(value=7), result_type=_ComputeResult),
        )[0]
        assert res.value == 7

        peer_pool.acquire.assert_called_once_with(worker, shared=False, bind_exit_stack=False)
        assert pool._slots[0].state is _SlotState.IDLE

        await pool.shutdown(wait=True)
        helper_pool.dispose()
        assert len(port.active_connections) == 0

    @pytest.mark.asyncio
    async def test_external_runner_cancel_discards_slot_without_marking_idle(self) -> None:
        worker, _ = _make_tracked_worker("external-cancel")
        entered = asyncio.Event()
        gate = asyncio.Event()

        class _NonClosingStubClient:
            def __init__(self) -> None:
                self.closed = False
                self.lease_closed = False

            async def connect(self) -> None:
                return None

            def _close_lease(self) -> None:
                self.lease_closed = True

        stub1 = _NonClosingStubClient()
        stub2 = _NonClosingStubClient()
        peer_pool = MagicMock()
        peer_pool.acquire.side_effect = [stub1, stub2]

        pool = _WorkerPool(worker, max_workers=1, min_workers=0, peer_pool=peer_pool)

        async def _blocking_work(_client: Any) -> int:
            entered.set()
            await gate.wait()
            return 1

        fut1, _ = _submit_to_pool(pool, _blocking_work)
        fut2, _ = _submit_to_pool(pool, lambda _client: asyncio.sleep(0, result=42))

        await entered.wait()
        slot1 = pool._slots[0]
        runner1 = slot1.runner_task
        assert runner1 is not None

        runner1.cancel()
        with pytest.raises(RpcError, match="cancelled"):
            await fut1

        assert slot1.state is _SlotState.DEAD
        assert stub1.lease_closed is True
        assert slot1 not in pool._slots
        assert await fut2 == 42

        await pool.shutdown(wait=True)

    @pytest.mark.asyncio
    async def test_warm_up_preserves_runner_task_of_dispatched_queued_task(self) -> None:
        worker, _ = _make_tracked_worker("warm-up-race")
        connect_started = asyncio.Event()
        release_connect = asyncio.Event()
        work_entered = asyncio.Event()
        work_gate = asyncio.Event()

        class _DelayedConnectClient:
            def __init__(self) -> None:
                self.closed = False
                self.lease_closed = False

            async def connect(self) -> None:
                connect_started.set()
                await release_connect.wait()

            def _close_lease(self) -> None:
                self.closed = True
                self.lease_closed = True

        stub = _DelayedConnectClient()
        peer_pool = MagicMock()
        peer_pool.acquire.return_value = stub

        pool = _WorkerPool(worker, max_workers=1, min_workers=0, peer_pool=peer_pool)
        warm_task = asyncio.create_task(pool.warm_up(1))
        await connect_started.wait()

        work_cancelled = False

        async def _blocking_work(_client: Any) -> int:
            nonlocal work_cancelled
            work_entered.set()
            try:
                await work_gate.wait()
            except asyncio.CancelledError:
                work_cancelled = True
                raise
            return 99

        fut, task = _submit_to_pool(pool, _blocking_work)
        assert pool.queued_count == 1

        release_connect.set()
        assert await warm_task == 1
        await work_entered.wait()

        slot = pool._slots[0]
        runner = slot.runner_task
        assert runner is not None
        assert not runner.done()

        assert pool.cancel_task(task, force=True) is True
        assert fut.cancelled()
        assert stub.lease_closed is True
        await asyncio.sleep(0)
        assert runner.done()
        assert work_cancelled is True

        await pool.shutdown(wait=True)
