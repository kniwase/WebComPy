"""Internal multi-worker dedicated slot pool scheduler."""

from __future__ import annotations

import asyncio
import contextlib
import math
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from webcompy.ports._worker import WorkerPort
from webcompy.rpc._errors import SERVER_ERROR, RpcError
from webcompy.worker._client import WorkerClient
from webcompy.worker._definition import WebWorker


class _SlotState(Enum):
    IDLE = "idle"
    SPAWNING = "spawning"
    BUSY = "busy"
    CLOSING = "closing"
    DEAD = "dead"


@dataclass
class _PoolSlot:
    client: WorkerClient
    state: _SlotState = _SlotState.SPAWNING
    current_task: _PoolTask | None = None
    runner_task: asyncio.Task[Any] | None = None
    idle_timer: asyncio.TimerHandle | None = None

    def cancel_idle_timer(self) -> None:
        if self.idle_timer is not None:
            self.idle_timer.cancel()
            self.idle_timer = None


@dataclass
class _PoolTask:
    work: Callable[[WorkerClient], Awaitable[Any]]
    on_result: Callable[[Any], None]
    on_error: Callable[[BaseException], None]
    on_cancelled: Callable[[], None]
    on_started: Callable[[], None] | None = None
    state: str = "pending"
    slot: _PoolSlot | None = field(default=None, repr=False)


def _validate_pool_params(
    max_workers: int,
    min_workers: int,
    idle_timeout: float | None,
) -> float | None:
    if isinstance(max_workers, bool) or not isinstance(max_workers, int) or max_workers < 1:
        raise ValueError(f"max_workers must be a positive integer, got {max_workers!r}")
    if isinstance(min_workers, bool) or not isinstance(min_workers, int) or min_workers < 0:
        raise ValueError(f"min_workers must be >= 0, got {min_workers!r}")
    if min_workers > max_workers:
        raise ValueError(f"min_workers ({min_workers}) cannot exceed max_workers ({max_workers})")
    if idle_timeout is not None and (
        isinstance(idle_timeout, bool)
        or not isinstance(idle_timeout, (int, float))
        or not math.isfinite(idle_timeout)
        or idle_timeout < 0
    ):
        raise ValueError(f"idle_timeout must be a finite number >= 0 or None, got {idle_timeout!r}")
    return float(idle_timeout) if idle_timeout is not None else None


class _WorkerPool:
    """Exclusive per-slot dedicated worker pool with lazy scale-up and idle reclamation."""

    def __init__(
        self,
        worker: WebWorker,
        *,
        max_workers: int,
        min_workers: int = 0,
        idle_timeout: float | None = 60.0,
        port: WorkerPort | None = None,
        client_pool: Any = None,
        peer_pool: Any = None,
        on_closed: Callable[[_WorkerPool], None] | None = None,
    ) -> None:
        resolved_idle_timeout = _validate_pool_params(max_workers, min_workers, idle_timeout)

        self._worker = worker
        self._max_workers = max_workers
        self._min_workers = min_workers
        self._idle_timeout = resolved_idle_timeout
        self._port = port
        self._client_pool = client_pool
        self._peer_pool = peer_pool
        self._on_closed = on_closed
        self._owned_client_pool: Any = None

        self._slots: list[_PoolSlot] = []
        self._queue: deque[_PoolTask] = deque()
        self._runner_tasks: set[asyncio.Task[Any]] = set()
        self._shutting_down = False
        self._closed = False
        self._drained_waiters: list[asyncio.Future[None]] = []

    @property
    def max_workers(self) -> int:
        return self._max_workers

    @property
    def min_workers(self) -> int:
        return self._min_workers

    @property
    def idle_timeout(self) -> float | None:
        return self._idle_timeout

    @property
    def active_slot_count(self) -> int:
        return len(self._slots)

    @property
    def idle_slot_count(self) -> int:
        return sum(1 for slot in self._slots if slot.state is _SlotState.IDLE)

    @property
    def queued_count(self) -> int:
        return len(self._queue)

    @property
    def closed(self) -> bool:
        return self._closed or self._shutting_down

    @property
    def fully_closed(self) -> bool:
        return self._closed

    def _fire_on_closed(self) -> None:
        cb, self._on_closed = self._on_closed, None
        if cb is not None:
            with contextlib.suppress(Exception):
                cb(self)

    def _mark_fully_closed(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._dispose_owned_pool()
        self._fire_on_closed()

    def _acquire_dedicated_client(self) -> WorkerClient:
        if self._peer_pool is not None:
            return self._peer_pool.acquire(self._worker, shared=False, bind_exit_stack=False)
        if self._port is None:
            raise RpcError(SERVER_ERROR, "No WorkerPort or peer pool available to spawn dedicated worker slot")
        if self._client_pool is not None:
            return self._client_pool.acquire_dedicated(self._worker, self._port)
        if self._owned_client_pool is None:
            from webcompy.worker._composable import _WorkerClientPool

            self._owned_client_pool = _WorkerClientPool()
        return self._owned_client_pool.acquire_dedicated(self._worker, self._port)

    def _dispose_owned_pool(self) -> None:
        if self._owned_client_pool is not None:
            owned, self._owned_client_pool = self._owned_client_pool, None
            with contextlib.suppress(Exception):
                owned.dispose()

    def _notify_drained_if_ready(self) -> None:
        if self._queue:
            return
        if any(slot.state in (_SlotState.SPAWNING, _SlotState.BUSY) for slot in self._slots):
            return
        if self._shutting_down and not self._closed:
            self._close_idle_slots_sync()
            self._mark_fully_closed()
        waiters = self._drained_waiters[:]
        self._drained_waiters.clear()
        for fut in waiters:
            if not fut.done():
                fut.set_result(None)

    def _close_idle_slots_sync(self) -> None:
        for slot in list(self._slots):
            if slot.state is _SlotState.IDLE:
                slot.cancel_idle_timer()
                slot.state = _SlotState.CLOSING
                self._slots.remove(slot)
                with contextlib.suppress(Exception):
                    slot.client._close_lease()

    def _discard_slot_sync(self, slot: _PoolSlot, *, state: _SlotState = _SlotState.DEAD) -> None:
        slot.cancel_idle_timer()
        slot.state = state
        slot.current_task = None
        if slot in self._slots:
            self._slots.remove(slot)
        with contextlib.suppress(Exception):
            slot.client._close_lease()

    def _schedule_idle_if_needed(self, slot: _PoolSlot) -> None:
        if self._closed or self._shutting_down:
            return
        if slot.state is not _SlotState.IDLE or slot not in self._slots:
            return
        if self._idle_timeout is None or len(self._slots) <= self._min_workers:
            return
        slot.cancel_idle_timer()
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        slot.idle_timer = loop.call_later(self._idle_timeout, self._on_idle_timeout, slot)

    def _on_idle_timeout(self, slot: _PoolSlot) -> None:
        slot.idle_timer = None
        if self._closed or self._shutting_down:
            return
        if slot.state is not _SlotState.IDLE or slot not in self._slots:
            return
        if len(self._slots) <= self._min_workers:
            return
        self._discard_slot_sync(slot, state=_SlotState.CLOSING)
        self._notify_drained_if_ready()

    def _take_idle_slot(self) -> _PoolSlot | None:
        for slot in list(self._slots):
            if slot.state is not _SlotState.IDLE:
                continue
            slot.cancel_idle_timer()
            if slot.client.closed:
                self._discard_slot_sync(slot, state=_SlotState.DEAD)
                continue
            return slot
        return None

    def _spawn_task_slot(self, task: _PoolTask) -> _PoolSlot:
        client = self._acquire_dedicated_client()
        slot = _PoolSlot(client=client, state=_SlotState.SPAWNING, current_task=task)
        self._slots.append(slot)
        self._start_slot_task(slot, task)
        return slot

    def _start_slot_task(self, slot: _PoolSlot, task: _PoolTask) -> None:
        slot.cancel_idle_timer()
        slot.current_task = task
        task.slot = slot
        task.state = "running"
        if task.on_started is not None:
            with contextlib.suppress(Exception):
                task.on_started()
        coro = self._run_slot_task(slot, task)
        runner = asyncio.get_running_loop().create_task(coro)
        slot.runner_task = runner
        self._runner_tasks.add(runner)
        runner.add_done_callback(self._runner_tasks.discard)

    async def _run_slot_task(self, slot: _PoolSlot, task: _PoolTask) -> None:
        try:
            if slot.state is _SlotState.CLOSING or self._closed:
                return
            await slot.client.connect()
            if slot.state is _SlotState.CLOSING or self._closed or task.state == "cancelled":
                return
            slot.state = _SlotState.BUSY
            result = await task.work(slot.client)
            if slot.state is _SlotState.CLOSING or self._closed or task.state == "cancelled":
                return
            task.state = "done"
            task.slot = None
            slot.current_task = None
            slot.runner_task = None
            task.on_result(result)
        except asyncio.CancelledError:
            slot.current_task = None
            slot.runner_task = None
            if task.state != "cancelled" and slot.state is not _SlotState.CLOSING:
                task.state = "done"
                task.slot = None
                self._discard_slot_sync(slot, state=_SlotState.DEAD)
                task.on_error(RpcError(SERVER_ERROR, "Worker task was cancelled"))
            elif slot in self._slots:
                discard_state = _SlotState.CLOSING if slot.state is _SlotState.CLOSING else _SlotState.DEAD
                self._discard_slot_sync(slot, state=discard_state)
            if not self._closed:
                self._pump()
            self._notify_drained_if_ready()
            return
        except Exception as exc:
            if slot.state is _SlotState.CLOSING or task.state == "cancelled":
                return
            task.state = "done"
            task.slot = None
            slot.current_task = None
            slot.runner_task = None
            self._discard_slot_sync(slot, state=_SlotState.DEAD)
            task.on_error(exc)
            self._pump()
            self._notify_drained_if_ready()
            return

        if slot.state is _SlotState.CLOSING or self._closed:
            if slot in self._slots:
                self._discard_slot_sync(slot, state=_SlotState.CLOSING)
            self._notify_drained_if_ready()
            return

        if slot.client.closed:
            self._discard_slot_sync(slot, state=_SlotState.DEAD)
            self._pump()
            self._notify_drained_if_ready()
            return

        slot.state = _SlotState.IDLE
        self._pump()
        if slot.state is _SlotState.IDLE:
            if self._shutting_down and not self._queue:
                self._discard_slot_sync(slot, state=_SlotState.CLOSING)
            else:
                self._schedule_idle_if_needed(slot)
        self._notify_drained_if_ready()

    def _pump(self) -> None:
        while self._queue:
            slot = self._take_idle_slot()
            if slot is not None:
                task = self._queue.popleft()
                slot.state = _SlotState.BUSY
                self._start_slot_task(slot, task)
                continue
            if len(self._slots) < self._max_workers and not self._closed:
                task = self._queue.popleft()
                try:
                    self._spawn_task_slot(task)
                except Exception as exc:
                    task.state = "done"
                    task.slot = None
                    task.on_error(exc)
                continue
            break

    def enqueue(self, task: _PoolTask) -> None:
        """Schedule ``task`` on an idle/new worker slot or enqueue it FIFO."""
        if self._closed or self._shutting_down:
            raise RpcError(SERVER_ERROR, "WorkerPoolExecutor has been shut down")
        self._queue.append(task)
        self._pump()

    def cancel_task(self, task: _PoolTask, *, force: bool = False) -> bool:
        """Cancel a queued task, or force-terminate an in-flight task's slot."""
        if task.state in ("done", "cancelled"):
            return False
        if task.state == "pending":
            try:
                self._queue.remove(task)
            except ValueError:
                return False
            task.state = "cancelled"
            task.on_cancelled()
            self._notify_drained_if_ready()
            return True

        if not force:
            return False

        slot = task.slot
        task.state = "cancelled"
        task.slot = None
        if slot is not None:
            runner = slot.runner_task
            slot.runner_task = None
            slot.current_task = None
            self._discard_slot_sync(slot, state=_SlotState.CLOSING)
            if runner is not None and not runner.done():
                runner.cancel()
        task.on_cancelled()
        self._pump()
        self._notify_drained_if_ready()
        return True

    async def warm_up(self, count: int | None = None) -> int:
        """Pre-spawn up to ``count`` (default ``max_workers``) dedicated worker slots."""
        if self._closed or self._shutting_down:
            raise RpcError(SERVER_ERROR, "WorkerPoolExecutor has been shut down")
        target = self._max_workers if count is None else count
        if isinstance(target, bool) or not isinstance(target, int) or target < 0:
            raise ValueError(f"warm_up count must be a non-negative integer, got {count!r}")
        capped = min(target, self._max_workers)
        spawn_count = max(0, capped - len(self._slots))
        if spawn_count == 0:
            return len(self._slots)

        loop = asyncio.get_running_loop()
        warm_tasks: list[asyncio.Task[None]] = []

        async def _warm_one(slot: _PoolSlot) -> None:
            current = asyncio.current_task()
            try:
                await slot.client.connect()
                if self._closed or slot.state is _SlotState.CLOSING:
                    self._discard_slot_sync(slot, state=_SlotState.CLOSING)
                    return
                if slot.runner_task is current:
                    slot.runner_task = None
                slot.state = _SlotState.IDLE
                self._pump()
                if slot.state is _SlotState.IDLE:
                    self._schedule_idle_if_needed(slot)
            except asyncio.CancelledError:
                self._discard_slot_sync(slot, state=_SlotState.CLOSING)
                raise
            except Exception:
                self._discard_slot_sync(slot, state=_SlotState.DEAD)
                raise
            finally:
                if slot.runner_task is current:
                    slot.runner_task = None
                self._notify_drained_if_ready()

        for _ in range(spawn_count):
            client = self._acquire_dedicated_client()
            slot = _PoolSlot(client=client, state=_SlotState.SPAWNING)
            self._slots.append(slot)
            t = loop.create_task(_warm_one(slot))
            slot.runner_task = t
            self._runner_tasks.add(t)
            t.add_done_callback(self._runner_tasks.discard)
            warm_tasks.append(t)

        results = await asyncio.gather(*warm_tasks, return_exceptions=True)
        for res in results:
            if isinstance(res, Exception):
                raise res
        return len(self._slots)

    async def shutdown(self, *, wait: bool = True, cancel_futures: bool = False) -> None:
        """Shut down the pool, optionally waiting for or cancelling pending tasks."""
        if self._closed:
            return
        self._shutting_down = True

        if cancel_futures:
            self.shutdown_sync(cancel_futures=True)
            if self._runner_tasks:
                await asyncio.gather(*list(self._runner_tasks), return_exceptions=True)
            return

        if not wait:
            self._close_idle_slots_sync()
            self._notify_drained_if_ready()
            return

        if self._queue or any(slot.state in (_SlotState.SPAWNING, _SlotState.BUSY) for slot in self._slots):
            loop = asyncio.get_running_loop()
            drained: asyncio.Future[None] = loop.create_future()
            self._drained_waiters.append(drained)
            await drained

        self._close_idle_slots_sync()
        self._mark_fully_closed()
        if self._runner_tasks:
            await asyncio.gather(*list(self._runner_tasks), return_exceptions=True)

    def shutdown_sync(self, *, cancel_futures: bool = True) -> None:
        """Synchronously cancel timers and close all dedicated worker leases."""
        if self._closed and not self._slots and not self._queue:
            self._dispose_owned_pool()
            self._fire_on_closed()
            return
        self._shutting_down = True
        self._closed = True

        while self._queue:
            task = self._queue.popleft()
            if task.state == "pending":
                task.state = "cancelled"
                if cancel_futures:
                    task.on_cancelled()
                else:
                    task.on_error(RpcError(SERVER_ERROR, "WorkerPoolExecutor has been shut down"))

        for slot in list(self._slots):
            active_task = slot.current_task
            runner = slot.runner_task
            slot.runner_task = None
            slot.current_task = None
            self._discard_slot_sync(slot, state=_SlotState.CLOSING)
            if active_task is not None and active_task.state == "running":
                active_task.state = "cancelled"
                active_task.slot = None
                if cancel_futures:
                    active_task.on_cancelled()
                else:
                    active_task.on_error(RpcError(SERVER_ERROR, "WorkerPoolExecutor has been shut down"))
            if runner is not None and not runner.done():
                runner.cancel()

        self._dispose_owned_pool()
        self._fire_on_closed()
        waiters = self._drained_waiters[:]
        self._drained_waiters.clear()
        for fut in waiters:
            if not fut.done():
                fut.set_result(None)
