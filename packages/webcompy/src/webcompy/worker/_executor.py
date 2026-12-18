"""Async thread-pool-style Web Worker executor API."""

from __future__ import annotations

import asyncio
import importlib
import math
import sys
from collections import deque
from collections.abc import AsyncIterator, Callable, Generator, Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any, Generic, Literal, TypeVar

from webcompy.di import inject
from webcompy.di._keys import _WORKER_CLIENT_POOL_KEY, _WORKER_PEER_POOL_KEY
from webcompy.ports._keys import WORKER_PORT_KEY
from webcompy.ports._worker import WorkerPort
from webcompy.rpc._errors import SERVER_ERROR, RpcError
from webcompy.utils._environment import IS_EMSCRIPTEN, is_live_client
from webcompy.worker._client import WorkerClient
from webcompy.worker._executor_worker import (
    EXEC_CALLABLE_METHOD,
    _decode_exec_response,
    _encode_exec_request,
    _ExecResponse,
    _validate_and_unwrap_callable,
    executor_worker,
)
from webcompy.worker._peer import _PeerClientPool
from webcompy.worker._pool import _PoolTask, _validate_pool_params, _WorkerPool

if TYPE_CHECKING:
    from collections.abc import Awaitable

T = TypeVar("T")
U = TypeVar("U")
SerializerMode = Literal["codec", "pickle"]

_leaf_worker_guard_cv: ContextVar[str | None] = ContextVar("_leaf_worker_guard_cv", default=None)


@contextmanager
def leaf_worker_guard(reason: str = "leaf worker") -> Iterator[None]:
    """Mark the active execution context as a terminal leaf worker.

    While this context manager is active, instantiating or submitting work to
    :class:`WorkerPoolExecutor` (including via :func:`use_worker_executor`)
    raises :class:`RuntimeError` immediately to prevent cyclic worker-pool
    deadlocks.

    Args:
        reason: Human-readable label identifying the active leaf worker in
            diagnostic error messages. Defaults to ``"leaf worker"``.

    """
    token = _leaf_worker_guard_cv.set(reason)
    try:
        yield
    finally:
        _leaf_worker_guard_cv.reset(token)


def _check_leaf_worker_guard() -> None:
    reason = _leaf_worker_guard_cv.get()
    if reason is not None:
        raise RuntimeError(f"WorkerPoolExecutor cannot be used inside leaf worker ({reason})")


def _read_hardware_concurrency() -> int | None:
    js_mod = sys.modules.get("js")
    if js_mod is None and IS_EMSCRIPTEN:
        try:
            js_mod = importlib.import_module("js")
        except Exception:
            return None
    if js_mod is None:
        return None
    for host_name in ("window", "self"):
        host = getattr(js_mod, host_name, None)
        if host is None:
            continue
        nav = getattr(host, "navigator", None)
        if nav is None:
            continue
        hw = getattr(nav, "hardwareConcurrency", None)
        if isinstance(hw, (int, float)) and not isinstance(hw, bool) and hw >= 1:
            return int(hw)
    nav = getattr(js_mod, "navigator", None)
    if nav is not None:
        hw = getattr(nav, "hardwareConcurrency", None)
        if isinstance(hw, (int, float)) and not isinstance(hw, bool) and hw >= 1:
            return int(hw)
    return None


def _default_max_workers() -> int:
    hw = _read_hardware_concurrency()
    if hw is None:
        return 2
    return max(1, min(4, hw - 1))


def _validate_serializer(serializer: str) -> Literal["codec", "pickle"]:
    if serializer == "codec":
        return "codec"
    if serializer == "pickle":
        return "pickle"
    raise ValueError(f"Unsupported serializer {serializer!r}; expected 'codec' or 'pickle'")


class WorkerExecutionError(RpcError):
    """Error raised when a callable executing inside the executor worker fails.

    Args:
        remote_type: Qualified class name of the exception raised in the worker.
        remote_message: String representation of the remote exception.
        remote_traceback: Formatted traceback captured inside the worker.

    Attributes:
        remote_type: Qualified class name of the remote exception.
        remote_message: String representation of the remote exception.
        remote_traceback: Formatted traceback captured inside the worker.

    """

    def __init__(self, remote_type: str, remote_message: str, remote_traceback: str = "") -> None:
        summary = f"{remote_type}: {remote_message}" if remote_message else remote_type
        super().__init__(
            SERVER_ERROR,
            summary,
            data={
                "remote_type": remote_type,
                "remote_message": remote_message,
                "remote_traceback": remote_traceback,
            },
        )
        self.remote_type = remote_type
        self.remote_message = remote_message
        self.remote_traceback = remote_traceback


class WorkerFuture(Generic[T]):
    """Awaitable handle representing an asynchronous computation submitted to :class:`WorkerPoolExecutor`.

    Supports ``await future``, ``await future.result(timeout=...)``,
    ``await future.exception(timeout=...)``, queue cancellation via
    ``cancel(force=False)``, hard worker termination via ``cancel(force=True)``,
    and completion callbacks via :meth:`add_done_callback`.
    """

    def __init__(self, *, _loop: asyncio.AbstractEventLoop | None = None) -> None:
        target_loop = _loop if _loop is not None else asyncio.get_running_loop()
        self._future: asyncio.Future[T] = target_loop.create_future()
        self._pool: _WorkerPool | None = None
        self._task: _PoolTask | None = None
        self._started = False

    def _bind(self, pool: _WorkerPool, task: _PoolTask) -> None:
        self._pool = pool
        self._task = task

    def _mark_started(self) -> None:
        self._started = True

    def _set_result(self, result: T) -> None:
        if not self._future.done():
            self._future.set_result(result)

    def _set_exception(self, exc: BaseException) -> None:
        if not self._future.done():
            self._future.set_exception(exc)

    def _set_cancelled(self) -> None:
        if not self._future.done():
            self._future.cancel()

    def __await__(self) -> Generator[Any, None, T]:
        """Await completion of the future and return its result."""
        return asyncio.shield(self._future).__await__()

    def done(self) -> bool:
        """Return ``True`` if the future finished with a result, error, or cancellation."""
        return self._future.done()

    def cancelled(self) -> bool:
        """Return ``True`` if the future was cancelled."""
        return self._future.cancelled()

    def running(self) -> bool:
        """Return ``True`` while the task is actively running on a worker slot."""
        return self._started and not self._future.done()

    def cancel(self, force: bool = False) -> bool:
        """Attempt to cancel execution of the submitted callable.

        When ``force=False`` (default), only tasks still waiting in the FIFO
        queue can be cancelled; in-flight tasks return ``False``. When
        ``force=True``, an in-flight task's backing dedicated worker slot is
        immediately closed/terminated and any queued tasks are pumped onto a
        fresh replacement worker.

        Args:
            force: Whether to forcibly terminate an actively running worker
                slot instead of only cancelling queued tasks.

        Returns:
            ``True`` if the future transitioned to cancelled, ``False``
            otherwise.

        """
        if self._future.done():
            return False
        if self._pool is None or self._task is None:
            return self._future.cancel()
        return self._pool.cancel_task(self._task, force=force)

    async def result(self, timeout: float | None = None) -> T:
        """Await and return the computation result, optionally bounded by ``timeout``.

        Timed-out waits raise :class:`TimeoutError` without cancelling the
        underlying worker task.

        Args:
            timeout: Optional maximum wait duration in seconds.

        Returns:
            The decoded return value of the submitted callable.

        Raises:
            TimeoutError: If ``timeout`` expires before completion.
            asyncio.CancelledError: If the future or waiter was cancelled.
            WorkerExecutionError: If the callable raises an exception in the worker.
            RpcError: If worker startup, transport, or shutdown fails before completion.

        """
        try:
            if timeout is None:
                return await asyncio.shield(self._future)
            return await asyncio.wait_for(asyncio.shield(self._future), timeout=timeout)
        except (TimeoutError, asyncio.CancelledError, WorkerExecutionError, RpcError):
            raise

    async def exception(self, timeout: float | None = None) -> BaseException | None:
        """Await completion and return the raised exception, or ``None`` on success.

        Args:
            timeout: Optional maximum wait duration in seconds.

        Returns:
            The exception raised by the computation, or ``None`` if it succeeded.

        Raises:
            TimeoutError: If ``timeout`` expires before the future completes.
            asyncio.CancelledError: If the future or waiter was cancelled.

        """
        if self._future.done():
            return self._future.exception()
        try:
            if timeout is None:
                await asyncio.shield(self._future)
            else:
                await asyncio.wait_for(asyncio.shield(self._future), timeout=timeout)
        except (asyncio.CancelledError, TimeoutError):
            raise
        except BaseException as exc:
            return exc
        return None

    def add_done_callback(self, fn: Callable[[WorkerFuture[T]], Any]) -> None:
        """Register a callback invoked with this future when execution completes.

        Args:
            fn: Callback accepting this :class:`WorkerFuture` instance.

        """
        self._future.add_done_callback(lambda _inner: fn(self))


def _iter_as_completed(
    futures: list[WorkerFuture[T]],
    *,
    timeout: float | None,
) -> AsyncIterator[WorkerFuture[T]]:
    async def _gen() -> AsyncIterator[WorkerFuture[T]]:
        if not futures:
            return
        done_queue: asyncio.Queue[WorkerFuture[T]] = asyncio.Queue()
        for fut in futures:
            if fut.done():
                done_queue.put_nowait(fut)
            else:
                fut.add_done_callback(done_queue.put_nowait)

        deadline = asyncio.get_running_loop().time() + timeout if timeout is not None else None
        for remaining_count in range(len(futures), 0, -1):
            if deadline is None:
                yield await done_queue.get()
                continue
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0 and done_queue.empty():
                raise TimeoutError(f"{remaining_count} futures unfinished within {timeout}s timeout")
            try:
                completed = await asyncio.wait_for(done_queue.get(), timeout=max(0.0, remaining))
            except TimeoutError:
                raise TimeoutError(f"{remaining_count} futures unfinished within {timeout}s timeout") from None
            yield completed

    return _gen()


def as_completed(
    fs: Iterable[WorkerFuture[T]],
    *,
    timeout: float | None = None,
) -> AsyncIterator[WorkerFuture[T]]:
    """Yield :class:`WorkerFuture` instances as each completes.

    Args:
        fs: Iterable of futures to observe. Duplicate futures are yielded once.
        timeout: Optional total wall-clock timeout in seconds across the full
            iteration. Raises :class:`TimeoutError` when exceeded.

    Returns:
        An asynchronous iterator yielding each :class:`WorkerFuture` upon completion.

    Raises:
        ValueError: If ``timeout`` is negative, non-finite, or a boolean.

    """
    if timeout is not None and (
        isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout < 0
    ):
        raise ValueError(f"timeout must be a finite non-negative number or None, got {timeout!r}")
    unique_futures = list(dict.fromkeys(fs))
    return _iter_as_completed(unique_futures, timeout=timeout)


class WorkerPoolExecutor:
    """Async multi-worker pool executor running module-importable Python callables.

    Executes top-level functions, staticmethods, classmethods, and
    ``functools.partial`` callables across dedicated workers running the same
    application code and dependencies as the calling runtime. Supports zero-copy
    Transferable binary transport in ``"codec"`` (default) and ``"pickle"``
    serialization modes, lazy scale-up, idle worker reclamation, crash
    recovery, and ``cancel(force=True)`` worker termination.

    Args:
        max_workers: Maximum concurrent worker slots. Defaults to
            ``max(1, min(4, hardwareConcurrency - 1))``, falling back to ``2``
            when ``navigator.hardwareConcurrency`` is unavailable.
        min_workers: Minimum number of idle worker slots retained after idle
            reclamation. Defaults to ``0``.
        idle_timeout: Seconds before idle slots above ``min_workers`` are
            terminated, or ``None`` to disable idle reclamation. Defaults to
            ``60.0``.
        serializer: Payload transport mode, ``"codec"`` (default) or
            ``"pickle"``.
        port: Optional explicit :class:`~webcompy.ports.WorkerPort` overriding
            ambient DI injection.

    Attributes:
        max_workers: Maximum concurrent dedicated worker slots configured for
            this pool.
        min_workers: Minimum idle worker slots retained after idle reclamation.
        idle_timeout: Idle timeout in seconds before excess slots are closed,
            or ``None``.
        serializer: Payload serialization mode (``"codec"`` or ``"pickle"``).
        closed: Whether this executor handle or backing pool has been shut down.

    Raises:
        RuntimeError: If invoked inside an active :func:`leaf_worker_guard`.
        ValueError: If ``max_workers``, ``min_workers``, ``idle_timeout``, or
            ``serializer`` are invalid.

    """

    def _init_handle_state(
        self,
        *,
        max_workers: int,
        min_workers: int,
        idle_timeout: float | None,
        serializer: Literal["codec", "pickle"],
        pool: _WorkerPool | None,
        closed: bool,
        release_sync: Callable[[bool], None] | None = None,
        release_async: Callable[[bool, bool], Awaitable[None]] | None = None,
    ) -> None:
        self._max_workers = max_workers
        self._min_workers = min_workers
        self._idle_timeout = float(idle_timeout) if idle_timeout is not None else None
        self._serializer: Literal["codec", "pickle"] = serializer
        self._pool = pool
        self._closed = closed
        self._release_sync = release_sync
        self._release_async = release_async
        self._released = False

    def __init__(
        self,
        max_workers: int | None = None,
        *,
        min_workers: int = 0,
        idle_timeout: float | None = 60.0,
        serializer: SerializerMode = "codec",
        port: WorkerPort | None = None,
    ) -> None:
        try:
            _check_leaf_worker_guard()
            validated_serializer = _validate_serializer(serializer)
            resolved_max = _default_max_workers() if max_workers is None else max_workers
            resolved_idle = _validate_pool_params(resolved_max, min_workers, idle_timeout)
        except (RuntimeError, ValueError):
            raise

        from webcompy.worker._composable import _WorkerClientPool

        if port is not None:
            if not is_live_client() and getattr(port, "noop", False):
                self._init_handle_state(
                    max_workers=resolved_max,
                    min_workers=min_workers,
                    idle_timeout=resolved_idle,
                    serializer=validated_serializer,
                    pool=None,
                    closed=True,
                )
                return
            client_pool = inject(_WORKER_CLIENT_POOL_KEY, default=None)
            self._init_handle_state(
                max_workers=resolved_max,
                min_workers=min_workers,
                idle_timeout=resolved_idle,
                serializer=validated_serializer,
                pool=_WorkerPool(
                    executor_worker,
                    max_workers=resolved_max,
                    min_workers=min_workers,
                    idle_timeout=resolved_idle,
                    port=port,
                    client_pool=client_pool if isinstance(client_pool, _WorkerClientPool) else None,
                ),
                closed=False,
            )
            return

        peer_pool = inject(_WORKER_PEER_POOL_KEY, default=None)
        if isinstance(peer_pool, _PeerClientPool):
            self._init_handle_state(
                max_workers=resolved_max,
                min_workers=min_workers,
                idle_timeout=resolved_idle,
                serializer=validated_serializer,
                pool=_WorkerPool(
                    executor_worker,
                    max_workers=resolved_max,
                    min_workers=min_workers,
                    idle_timeout=resolved_idle,
                    peer_pool=peer_pool,
                ),
                closed=False,
            )
            return

        injected_port = inject(WORKER_PORT_KEY, default=None)
        if injected_port is None or (not is_live_client() and getattr(injected_port, "noop", False)):
            self._init_handle_state(
                max_workers=resolved_max,
                min_workers=min_workers,
                idle_timeout=resolved_idle,
                serializer=validated_serializer,
                pool=None,
                closed=True,
            )
            return

        client_pool = inject(_WORKER_CLIENT_POOL_KEY, default=None)
        self._init_handle_state(
            max_workers=resolved_max,
            min_workers=min_workers,
            idle_timeout=resolved_idle,
            serializer=validated_serializer,
            pool=_WorkerPool(
                executor_worker,
                max_workers=resolved_max,
                min_workers=min_workers,
                idle_timeout=resolved_idle,
                port=injected_port,
                client_pool=client_pool if isinstance(client_pool, _WorkerClientPool) else None,
            ),
            closed=False,
        )

    @classmethod
    def _ssr_handle(
        cls,
        *,
        max_workers: int | None = None,
        min_workers: int = 0,
        idle_timeout: float | None = 60.0,
        serializer: SerializerMode = "codec",
    ) -> WorkerPoolExecutor:
        validated_serializer = _validate_serializer(serializer)
        resolved_max = _default_max_workers() if max_workers is None else max_workers
        resolved_idle = _validate_pool_params(resolved_max, min_workers, idle_timeout)
        handle = object.__new__(cls)
        handle._init_handle_state(
            max_workers=resolved_max,
            min_workers=min_workers,
            idle_timeout=resolved_idle,
            serializer=validated_serializer,
            pool=None,
            closed=True,
        )
        return handle

    @classmethod
    def _from_shared_pool(
        cls,
        pool: _WorkerPool,
        *,
        serializer: SerializerMode,
        release_sync: Callable[[bool], None],
        release_async: Callable[[bool, bool], Awaitable[None]],
    ) -> WorkerPoolExecutor:
        validated_serializer = _validate_serializer(serializer)
        handle = object.__new__(cls)
        handle._init_handle_state(
            max_workers=pool.max_workers,
            min_workers=pool.min_workers,
            idle_timeout=pool.idle_timeout,
            serializer=validated_serializer,
            pool=pool,
            closed=False,
            release_sync=release_sync,
            release_async=release_async,
        )
        return handle

    @property
    def max_workers(self) -> int:
        """Maximum concurrent worker slots configured for this executor."""
        return self._max_workers

    @property
    def min_workers(self) -> int:
        """Minimum idle worker slots retained by this executor."""
        return self._min_workers

    @property
    def idle_timeout(self) -> float | None:
        """Idle reclamation timeout in seconds, or ``None`` if disabled."""
        return self._idle_timeout

    @property
    def serializer(self) -> SerializerMode:
        """Serialization mode used for arguments and return values."""
        return self._serializer

    @property
    def closed(self) -> bool:
        """Return ``True`` if this executor handle or backing pool has been shut down."""
        return self._closed or self._pool is None or self._pool.closed

    def submit(
        self,
        fn: Callable[..., T],
        /,
        *args: Any,
        **kwargs: Any,
    ) -> WorkerFuture[T]:
        """Schedule a callable to run on an exclusive dedicated worker slot.

        The callable is validated synchronously at submission time; non-importable
        targets (lambdas, closures, ``__main__`` callables, bound instance
        methods) raise :class:`TypeError` before enqueueing or spawning workers.

        Args:
            fn: Top-level module function, staticmethod, classmethod, or nested
                ``functools.partial`` wrapping one.
            *args: Positional arguments forwarded to ``fn``.
            **kwargs: Keyword arguments forwarded to ``fn``.

        Returns:
            A :class:`WorkerFuture` resolving to the callable's return value.

        Raises:
            RpcError: If the executor has been shut down or has no live port.
            RuntimeError: If invoked inside an active :func:`leaf_worker_guard`.
            TypeError: If ``fn`` is not a module-importable callable or an
                argument cannot be encoded under ``serializer="codec"``.

        """
        try:
            _check_leaf_worker_guard()
        except RuntimeError:
            raise
        if self._closed or self._pool is None or self._pool.closed:
            raise RpcError(SERVER_ERROR, "WorkerPoolExecutor has been shut down")

        try:
            module, qualname, bound_args, bound_kwargs = _validate_and_unwrap_callable(fn)
            merged_args = bound_args + args
            merged_kwargs = {**bound_kwargs, **kwargs}
            req = _encode_exec_request(
                module,
                qualname,
                merged_args,
                merged_kwargs,
                serializer=self._serializer,
            )
        except TypeError:
            raise

        fut: WorkerFuture[T] = WorkerFuture()

        async def _work(client: WorkerClient) -> _ExecResponse:
            return await client.call(EXEC_CALLABLE_METHOD, req, result_type=_ExecResponse)

        def _on_result(resp: _ExecResponse) -> None:
            if not resp.ok:
                fut._set_exception(
                    WorkerExecutionError(
                        remote_type=resp.exc_type or "Exception",
                        remote_message=resp.exc_message or "",
                        remote_traceback=resp.exc_traceback or "",
                    )
                )
                return
            try:
                decoded = _decode_exec_response(resp)
            except BaseException as exc:
                fut._set_exception(exc)
                return
            fut._set_result(decoded)

        task = _PoolTask(
            work=_work,
            on_result=_on_result,
            on_error=fut._set_exception,
            on_cancelled=fut._set_cancelled,
            on_started=fut._mark_started,
        )
        fut._bind(self._pool, task)
        self._pool.enqueue(task)
        return fut

    def map(
        self,
        fn: Callable[..., T],
        *iterables: Iterable[Any],
        timeout: float | None = None,
        ordered: bool = True,
        max_in_flight: int | None = None,
    ) -> AsyncIterator[T]:
        """Map a callable over one or more iterables asynchronously across the pool.

        Applies bounded backpressure via ``max_in_flight`` (defaulting to
        ``max(max_workers * 2, 1)``), supports both ordered and completion-order
        streaming, and cancels unfinished queued futures if iteration exits early.

        Args:
            fn: Top-level module callable valid for :meth:`submit`.
            *iterables: One or more iterables zipped as positional arguments to
                ``fn``.
            timeout: Optional overall deadline in seconds across the map
                iteration.
            ordered: If ``True`` (default), yield results in input order; if
                ``False``, yield results as tasks finish.
            max_in_flight: Maximum number of concurrent submitted tasks buffered
                ahead of consumption. Defaults to ``max(max_workers * 2, 1)``.

        Returns:
            An asynchronous iterator yielding decoded results from ``fn``.

        Raises:
            RuntimeError: If invoked inside an active :func:`leaf_worker_guard`.
            RpcError: If the executor has been shut down.
            TypeError: If ``fn`` is not a module-importable callable valid for
                :meth:`submit`.
            ValueError: If ``iterables`` is empty or ``max_in_flight`` /
                ``timeout`` are invalid.

        """
        try:
            _check_leaf_worker_guard()
        except RuntimeError:
            raise
        if self._closed or self._pool is None or self._pool.closed:
            raise RpcError(SERVER_ERROR, "WorkerPoolExecutor has been shut down")
        if not iterables:
            raise ValueError("map() requires at least one iterable")
        if max_in_flight is not None and (
            isinstance(max_in_flight, bool) or not isinstance(max_in_flight, int) or max_in_flight < 1
        ):
            raise ValueError(f"max_in_flight must be a positive integer or None, got {max_in_flight!r}")
        if timeout is not None and (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout < 0
        ):
            raise ValueError(f"timeout must be a finite non-negative number or None, got {timeout!r}")

        try:
            _validate_and_unwrap_callable(fn)
        except TypeError:
            raise
        limit = max(self._max_workers * 2, 1) if max_in_flight is None else max_in_flight
        zipped = zip(*iterables, strict=False)

        async def _ordered_gen() -> AsyncIterator[T]:
            window: deque[WorkerFuture[T]] = deque()
            exhausted = False

            def _fill() -> None:
                nonlocal exhausted
                while not exhausted and len(window) < limit:
                    try:
                        item_args = next(zipped)
                    except StopIteration:
                        exhausted = True
                        break
                    window.append(self.submit(fn, *item_args))

            deadline = asyncio.get_running_loop().time() + timeout if timeout is not None else None
            try:
                _fill()
                while window:
                    fut = window[0]
                    remaining: float | None = None
                    if deadline is not None:
                        remaining = deadline - asyncio.get_running_loop().time()
                        if remaining <= 0 and not fut.done():
                            raise TimeoutError(f"Executor map() did not complete within {timeout}s timeout")
                        remaining = max(0.0, remaining)
                    try:
                        value = await fut.result(timeout=remaining)
                    except TimeoutError:
                        raise TimeoutError(f"Executor map() did not complete within {timeout}s timeout") from None
                    window.popleft()
                    _fill()
                    yield value
            finally:
                for leftover in window:
                    leftover.cancel(force=False)

        async def _unordered_gen() -> AsyncIterator[T]:
            in_flight: set[WorkerFuture[T]] = set()
            done_queue: asyncio.Queue[WorkerFuture[T]] = asyncio.Queue()
            exhausted = False

            def _enqueue_one(item_args: tuple[Any, ...]) -> None:
                fut = self.submit(fn, *item_args)
                in_flight.add(fut)
                if fut.done():
                    done_queue.put_nowait(fut)
                else:
                    fut.add_done_callback(done_queue.put_nowait)

            def _fill() -> None:
                nonlocal exhausted
                while not exhausted and len(in_flight) < limit:
                    try:
                        item_args = next(zipped)
                    except StopIteration:
                        exhausted = True
                        break
                    _enqueue_one(item_args)

            deadline = asyncio.get_running_loop().time() + timeout if timeout is not None else None
            try:
                _fill()
                while in_flight:
                    if deadline is None:
                        completed = await done_queue.get()
                    else:
                        remaining = deadline - asyncio.get_running_loop().time()
                        if remaining <= 0 and done_queue.empty():
                            raise TimeoutError(f"Executor map() did not complete within {timeout}s timeout")
                        try:
                            completed = await asyncio.wait_for(done_queue.get(), timeout=max(0.0, remaining))
                        except TimeoutError:
                            raise TimeoutError(f"Executor map() did not complete within {timeout}s timeout") from None
                    in_flight.discard(completed)
                    value = await completed.result()
                    _fill()
                    yield value
            finally:
                for leftover in list(in_flight):
                    leftover.cancel(force=False)

        return _ordered_gen() if ordered else _unordered_gen()

    def as_completed(
        self,
        fs: Iterable[WorkerFuture[U]],
        *,
        timeout: float | None = None,
    ) -> AsyncIterator[WorkerFuture[U]]:
        """Yield futures from ``fs`` as each finishes.

        Args:
            fs: Iterable of futures to await in completion order.
            timeout: Optional total timeout in seconds across iteration.

        Returns:
            An asynchronous iterator yielding each :class:`WorkerFuture` upon completion.

        Raises:
            ValueError: If ``timeout`` is negative, non-finite, or a boolean.

        """
        try:
            return as_completed(fs, timeout=timeout)
        except ValueError:
            raise

    async def warm_up(self, count: int | None = None) -> int:
        """Pre-spawn dedicated worker slots before tasks arrive.

        Args:
            count: Number of worker slots to warm up, capped at
                ``max_workers``. Defaults to ``max_workers``.

        Returns:
            Total number of active slots in the pool after warming up.

        Raises:
            RuntimeError: If invoked inside an active :func:`leaf_worker_guard`.
            RpcError: If the executor has been shut down.
            ValueError: If ``count`` is negative or not an integer.

        """
        try:
            _check_leaf_worker_guard()
        except RuntimeError:
            raise
        if self._closed or self._pool is None or self._pool.closed:
            raise RpcError(SERVER_ERROR, "WorkerPoolExecutor has been shut down")
        try:
            return await self._pool.warm_up(count)
        except ValueError:
            raise

    async def shutdown(self, *, wait: bool = True, cancel_futures: bool = False) -> None:
        """Shut down the executor or release this shared handle.

        For dedicated executors, terminates or drains all worker slots and
        stops idle reclamation timers. For ref-counted handles acquired via
        :func:`use_worker_executor` with ``shared=True``, releases this caller's
        lease and shuts down the underlying pool when the last lease exits.

        Args:
            wait: Wait for running and queued tasks to finish when
                ``cancel_futures`` is ``False``.
            cancel_futures: Cancel pending and in-flight tasks immediately and
                terminate active slots.

        """
        if self._released:
            self._closed = True
            return
        self._released = True
        self._closed = True
        if self._release_async is not None:
            await self._release_async(wait, cancel_futures)
            return
        if self._pool is not None:
            await self._pool.shutdown(wait=wait, cancel_futures=cancel_futures)

    def shutdown_sync(self, *, cancel_futures: bool = True) -> None:
        """Synchronously close worker leases or release this shared lease.

        Intended for lifecycle cleanup hooks and ``RenderContext.dispose()``.

        Args:
            cancel_futures: Cancel unfinished tasks instead of failing them.

        """
        if self._released:
            self._closed = True
            return
        self._released = True
        self._closed = True
        if self._release_sync is not None:
            self._release_sync(cancel_futures)
            return
        if self._pool is not None:
            self._pool.shutdown_sync(cancel_futures=cancel_futures)

    async def __aenter__(self) -> WorkerPoolExecutor:
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        del exc_type, exc, tb
        await self.shutdown(wait=True, cancel_futures=False)
