"""Per-RenderContext pooled Web Worker composable lifecycle."""

from __future__ import annotations

import asyncio
import contextlib
import itertools
import warnings
from collections.abc import Callable, Coroutine
from typing import TYPE_CHECKING, Any, Literal

from webcompy.aio._aio import _aio_run_task
from webcompy.components._hooks import _register_before_destroy_chained
from webcompy.di import DIScope, inject
from webcompy.di._keys import _APP_KEY, _WORKER_CLIENT_POOL_KEY
from webcompy.exception import WebComPyException
from webcompy.ports._keys import WORKER_PORT_KEY
from webcompy.ports._worker import PeerChannelRequest, WorkerConnection, WorkerDescriptor, WorkerPort
from webcompy.rpc._errors import SERVER_ERROR, RpcError
from webcompy.rpc._registry import ProcedureRegistry
from webcompy.utils._environment import is_live_client
from webcompy.worker._client import WorkerClient, _WorkerSession
from webcompy.worker._definition import WebWorker
from webcompy.worker._peer import _descriptors_conflict, _SynthesizedWorkerDescriptor

if TYPE_CHECKING:
    from webcompy.worker._executor import WorkerPoolExecutor

_SSR_WORKER_MSG = "webcompy worker: use_worker called during SSR; returning a closed no-op client"
_NO_PORT_WORKER_MSG = "webcompy worker: use_worker called with no WorkerPort; returning a closed client"
_SSR_EXECUTOR_MSG = "webcompy worker: use_worker_executor called during SSR; returning a closed no-op executor"
_NO_PORT_EXECUTOR_MSG = "webcompy worker: use_worker_executor called with no WorkerPort; returning a closed executor"


class _WorkerClientPool:
    """Per-RenderContext pool managing shared, dedicated, and peer worker sessions."""

    def __init__(
        self,
        di_scope: DIScope | None = None,
        *,
        task_runner: Callable[[Coroutine[Any, Any, Any]], asyncio.Task[Any] | None] | None = None,
    ) -> None:
        self._di_scope = di_scope
        self._task_runner = task_runner or _aio_run_task
        self._shared: dict[str, list[Any]] = {}
        self._dedicated: set[_WorkerSession] = set()
        self._lease_counter = itertools.count(1)
        self._peer_leases: dict[str, Callable[[], None]] = {}
        self._caller_shared_releases: dict[int, list[Callable[[], None]]] = {}
        self._caller_lease_ids: dict[int, set[str]] = {}
        self._broker_tasks: set[asyncio.Task[Any]] = set()
        self._disposed: bool = False
        self._shared_executor_pool: Any = None
        self._shared_executor_serializer: str | None = None
        self._shared_executor_refs: int = 0
        self._dedicated_executors: set[Any] | None = None

    def _on_connection_ready(self, conn: WorkerConnection, caller_name: str, port: WorkerPort) -> None:
        conn.on_peer_request(lambda req, _c=conn, _n=caller_name, _p=port: self._handle_peer_request(_c, _n, _p, req))
        conn.on_peer_release(lambda lease_id, _c=conn: self._handle_peer_release(_c, lease_id))

    def _on_connection_closed(self, conn: WorkerConnection) -> None:
        conn_id = id(conn)
        for rel in self._caller_shared_releases.pop(conn_id, ()):
            with contextlib.suppress(Exception):
                rel()
        for lease_id in self._caller_lease_ids.pop(conn_id, ()):
            rel = self._peer_leases.pop(lease_id, None)
            if rel is not None:
                with contextlib.suppress(Exception):
                    rel()

    def _handle_peer_release(self, caller_conn: WorkerConnection, lease_id: str) -> None:
        conn_leases = self._caller_lease_ids.get(id(caller_conn))
        if conn_leases is not None:
            conn_leases.discard(lease_id)
        rel = self._peer_leases.pop(lease_id, None)
        if rel is not None:
            with contextlib.suppress(Exception):
                rel()

    def _resolve_peer_target(self, req: PeerChannelRequest) -> WorkerDescriptor:
        req_desc = _SynthesizedWorkerDescriptor(
            name=req.target,
            script=req.script,
            entrypoint=req.entrypoint,
            config=req.config,
            inherit_config=req.inherit_config,
        )
        entry = self._shared.get(req.target)
        if entry is not None:
            existing_desc: WorkerDescriptor = entry[0]
            if _descriptors_conflict(existing_desc, req_desc):
                raise ValueError(f"Conflicting WebWorker declarations registered for pooled worker name {req.target!r}")
            return existing_desc
        app = (
            self._di_scope.inject(_APP_KEY, default=None)
            if self._di_scope is not None
            else inject(_APP_KEY, default=None)
        )
        app_workers = getattr(app, "workers", None) if app is not None else None
        registered = app_workers.get(req.target) if app_workers is not None else None
        if registered is not None:
            if _descriptors_conflict(registered, req_desc):
                raise ValueError(f"Conflicting WebWorker declarations registered for pooled worker name {req.target!r}")
            return registered
        return req_desc

    def _handle_peer_request(
        self,
        caller_conn: WorkerConnection,
        caller_name: str,
        port: WorkerPort,
        req: PeerChannelRequest,
    ) -> None:
        if not isinstance(req.target, str) or not req.target.strip():
            caller_conn.reject_peer_request(req.req_id, "Peer target name must be a non-empty string")
            return
        if req.target == caller_name:
            caller_conn.reject_peer_request(req.req_id, f"Worker {req.target!r} cannot target itself")
            return

        try:
            target_desc = self._resolve_peer_target(req)
        except Exception as exc:
            caller_conn.reject_peer_request(req.req_id, str(exc))
            return

        async def _bridge() -> None:
            target_client: WorkerClient | None = None
            lease_id: str | None = None
            try:
                if req.shared:
                    target_client = self.acquire_shared(target_desc, port)
                else:
                    target_client = self.acquire_dedicated(target_desc, port)
                    lease_id = f"peer-{next(self._lease_counter)}"
                await target_client._session.ensure_connected()
                target_conn = target_client._session.connection
                if target_conn is None or not target_conn.ready or not caller_conn.ready:
                    raise WebComPyException(f"Target worker {req.target!r} connection is closed")
                port.bridge_peer(caller_conn, target_conn, req_id=req.req_id, lease_id=lease_id)
            except asyncio.CancelledError:
                if target_client is not None:
                    with contextlib.suppress(Exception):
                        target_client._close_lease()
                raise
            except Exception as exc:
                if target_client is not None:
                    with contextlib.suppress(Exception):
                        await target_client.close()
                caller_conn.reject_peer_request(req.req_id, str(exc))
                return

            if not caller_conn.ready:
                with contextlib.suppress(Exception):
                    await target_client.close()
                return

            if lease_id is not None:
                self._peer_leases[lease_id] = target_client._close_lease
                self._caller_lease_ids.setdefault(id(caller_conn), set()).add(lease_id)
            else:
                self._caller_shared_releases.setdefault(id(caller_conn), []).append(target_client._close_lease)

        coro = _bridge()
        task = self._task_runner(coro)
        if task is None:
            coro.close()
            caller_conn.reject_peer_request(req.req_id, "No active event loop available to broker peer channel")
            return
        self._broker_tasks.add(task)
        task.add_done_callback(self._broker_tasks.discard)

    def _new_session(self, worker: WorkerDescriptor, port: WorkerPort, *, dedicated: bool) -> _WorkerSession:
        return _WorkerSession(
            port=port,
            worker=worker,
            dedicated=dedicated,
            on_connected=lambda conn, _n=worker.name, _p=port: self._on_connection_ready(conn, _n, _p),
            on_closed=self._on_connection_closed,
        )

    def acquire_shared(self, worker: WorkerDescriptor, port: WorkerPort) -> WorkerClient:
        key = worker.name
        registry = worker.rpc if isinstance(worker, WebWorker) else ProcedureRegistry()
        entry = self._shared.get(key)
        if entry is not None:
            existing_worker: WorkerDescriptor = entry[0]
            existing_session: _WorkerSession = entry[1]
            if _descriptors_conflict(existing_worker, worker):
                raise ValueError(f"Conflicting WebWorker declarations registered for pooled worker name {key!r}")
            conn = existing_session.connection
            if not existing_session.is_closed and (conn is None or conn.ready):
                if isinstance(worker, WebWorker) and not isinstance(existing_worker, WebWorker):
                    entry[0] = worker
                entry[2] += 1
                session = existing_session
            else:
                session = self._new_session(worker, port, dedicated=False)
                entry = [worker, session, 1]
                self._shared[key] = entry
        else:
            session = self._new_session(worker, port, dedicated=False)
            entry = [worker, session, 1]
            self._shared[key] = entry

        def _release_sync() -> None:
            cur = self._shared.get(key)
            if cur is None or cur[1] is not session:
                return
            cur[2] -= 1
            if cur[2] <= 0:
                self._shared.pop(key, None)
                session.close_sync()

        async def _release_async() -> None:
            cur = self._shared.get(key)
            if cur is None or cur[1] is not session:
                return
            cur[2] -= 1
            if cur[2] <= 0:
                self._shared.pop(key, None)
                await session.close()

        return WorkerClient._from_session(
            session,
            registry,
            release_sync=_release_sync,
            release_async=_release_async,
        )

    def _on_executor_pool_closed(self, pool: Any) -> None:
        if self._dedicated_executors is not None:
            self._dedicated_executors.discard(pool)

    def acquire_dedicated(self, worker: WorkerDescriptor, port: WorkerPort) -> WorkerClient:
        if self._disposed:
            raise RpcError(SERVER_ERROR, "Worker client pool has been disposed")
        registry = worker.rpc if isinstance(worker, WebWorker) else ProcedureRegistry()
        session = self._new_session(worker, port, dedicated=True)
        self._dedicated.add(session)

        def _release_sync() -> None:
            self._dedicated.discard(session)
            session.close_sync()

        async def _release_async() -> None:
            self._dedicated.discard(session)
            await session.close()

        return WorkerClient._from_session(
            session,
            registry,
            release_sync=_release_sync,
            release_async=_release_async,
        )

    def acquire_shared_executor(
        self,
        port: WorkerPort,
        *,
        max_workers: int | None = None,
        min_workers: int = 0,
        idle_timeout: float | None = 60.0,
        serializer: str = "codec",
    ) -> Any:
        from webcompy.worker._executor import WorkerPoolExecutor, _default_max_workers, _validate_serializer
        from webcompy.worker._executor_worker import executor_worker
        from webcompy.worker._pool import _validate_pool_params, _WorkerPool

        validated_serializer = _validate_serializer(serializer)
        resolved_max = _default_max_workers() if max_workers is None else max_workers
        resolved_idle = _validate_pool_params(resolved_max, min_workers, idle_timeout)

        if self._shared_executor_pool is not None and not self._shared_executor_pool.closed:
            if validated_serializer != self._shared_executor_serializer:
                raise ValueError(
                    f"Conflicting serializer {validated_serializer!r} requested for shared "
                    f"WorkerPoolExecutor (active serializer is {self._shared_executor_serializer!r})"
                )
        else:
            self._shared_executor_pool = _WorkerPool(
                executor_worker,
                max_workers=resolved_max,
                min_workers=min_workers,
                idle_timeout=resolved_idle,
                port=port,
                client_pool=self,
                on_closed=self._on_executor_pool_closed,
            )
            self._shared_executor_serializer = validated_serializer
            self._shared_executor_refs = 0

        self._shared_executor_refs += 1
        shared_pool = self._shared_executor_pool

        def _release_sync(cancel_futures: bool = True) -> None:
            if self._shared_executor_pool is not shared_pool:
                return
            if self._shared_executor_refs > 0:
                self._shared_executor_refs -= 1
            if self._shared_executor_refs == 0 and self._shared_executor_pool is shared_pool:
                self._shared_executor_pool = None
                self._shared_executor_serializer = None
                with contextlib.suppress(Exception):
                    shared_pool.shutdown_sync(cancel_futures=cancel_futures)

        async def _release_async(wait: bool = True, cancel_futures: bool = False) -> None:
            if self._shared_executor_pool is not shared_pool:
                return
            if self._shared_executor_refs > 0:
                self._shared_executor_refs -= 1
            if self._shared_executor_refs == 0 and self._shared_executor_pool is shared_pool:
                self._shared_executor_pool = None
                self._shared_executor_serializer = None
                if not shared_pool.fully_closed:
                    if self._dedicated_executors is None:
                        self._dedicated_executors = set()
                    self._dedicated_executors.add(shared_pool)
                try:
                    await shared_pool.shutdown(wait=wait, cancel_futures=cancel_futures)
                finally:
                    if shared_pool.fully_closed and self._dedicated_executors is not None:
                        self._dedicated_executors.discard(shared_pool)

        return WorkerPoolExecutor._from_shared_pool(
            shared_pool,
            serializer=validated_serializer,
            release_sync=_release_sync,
            release_async=_release_async,
        )

    def acquire_dedicated_executor(
        self,
        port: WorkerPort,
        *,
        max_workers: int | None = None,
        min_workers: int = 0,
        idle_timeout: float | None = 60.0,
        serializer: str = "codec",
    ) -> Any:
        from webcompy.worker._executor import WorkerPoolExecutor, _default_max_workers, _validate_serializer
        from webcompy.worker._executor_worker import executor_worker
        from webcompy.worker._pool import _validate_pool_params, _WorkerPool

        validated_serializer = _validate_serializer(serializer)
        resolved_max = _default_max_workers() if max_workers is None else max_workers
        resolved_idle = _validate_pool_params(resolved_max, min_workers, idle_timeout)
        dedicated_pool = _WorkerPool(
            executor_worker,
            max_workers=resolved_max,
            min_workers=min_workers,
            idle_timeout=resolved_idle,
            port=port,
            client_pool=self,
            on_closed=self._on_executor_pool_closed,
        )
        if self._dedicated_executors is None:
            self._dedicated_executors = set()
        self._dedicated_executors.add(dedicated_pool)

        def _release_sync(cancel_futures: bool = True) -> None:
            if self._dedicated_executors is not None:
                self._dedicated_executors.discard(dedicated_pool)
            with contextlib.suppress(Exception):
                dedicated_pool.shutdown_sync(cancel_futures=cancel_futures)

        async def _release_async(wait: bool = True, cancel_futures: bool = False) -> None:
            try:
                await dedicated_pool.shutdown(wait=wait, cancel_futures=cancel_futures)
            finally:
                if dedicated_pool.fully_closed and self._dedicated_executors is not None:
                    self._dedicated_executors.discard(dedicated_pool)

        return WorkerPoolExecutor._from_shared_pool(
            dedicated_pool,
            serializer=validated_serializer,
            release_sync=_release_sync,
            release_async=_release_async,
        )

    def dispose(self) -> None:
        """Close all shared, dedicated, and peer worker sessions owned by this pool."""
        self._disposed = True
        shared_exec_pool = self._shared_executor_pool
        self._shared_executor_pool = None
        self._shared_executor_serializer = None
        self._shared_executor_refs = 0
        if shared_exec_pool is not None:
            with contextlib.suppress(Exception):
                shared_exec_pool.shutdown_sync(cancel_futures=True)
        if self._dedicated_executors is not None:
            dedicated_exec_pools = list(self._dedicated_executors)
            self._dedicated_executors.clear()
            for exec_pool in dedicated_exec_pools:
                with contextlib.suppress(Exception):
                    exec_pool.shutdown_sync(cancel_futures=True)
        for task in list(self._broker_tasks):
            task.cancel()
        self._broker_tasks.clear()
        self._peer_leases.clear()
        self._caller_shared_releases.clear()
        self._caller_lease_ids.clear()
        shared_sessions = [entry[1] for entry in self._shared.values()]
        self._shared.clear()
        dedicated_sessions = list(self._dedicated)
        self._dedicated.clear()
        for session in shared_sessions + dedicated_sessions:
            session.close_sync()


def use_worker(worker: WebWorker, *, shared: bool = True) -> WorkerClient:
    """Acquire a :class:`WorkerClient` scoped to the active component lifecycle.

    Inside a live-client context (or under an in-process test port), resolves
    ``WORKER_PORT_KEY`` from the active ``RenderContext``. When ``shared=True``
    (default), sibling components in the same ``RenderContext`` share a single
    reference-counted worker connection until the last handle closes or the
    render context disposes. When ``shared=False``, a dedicated worker
    connection is opened for the caller and closed on component destruction.
    Outside live-client contexts with a no-op port (such as SSR), returns a
    closed non-spawning client handle.

    Args:
        worker: :class:`WebWorker` declaration to connect to.
        shared: Whether to share a pooled worker connection per
            ``RenderContext`` (default ``True``).

    Returns:
        A :class:`WorkerClient` transport bound to the worker.

    Raises:
        ValueError: If another ``WebWorker`` declaration with conflicting
            ``script`` or ``entrypoint`` is already pooled under the same name
            in this ``RenderContext``.

    """
    port = inject(WORKER_PORT_KEY, default=None)
    if port is None:
        warnings.warn(_NO_PORT_WORKER_MSG, UserWarning, stacklevel=2)
        return WorkerClient._ssr_handle(worker.rpc)
    if not is_live_client() and getattr(port, "noop", False):
        warnings.warn(_SSR_WORKER_MSG, UserWarning, stacklevel=2)
        return WorkerClient._ssr_handle(worker.rpc)

    pool = inject(_WORKER_CLIENT_POOL_KEY, default=None)
    if isinstance(pool, _WorkerClientPool):
        try:
            client = pool.acquire_shared(worker, port) if shared else pool.acquire_dedicated(worker, port)
        except ValueError:
            raise
    else:
        ephemeral = _WorkerClientPool()
        client = ephemeral.acquire_dedicated(worker, port)

    _register_before_destroy_chained(client._close_lease)
    return client


def use_worker_executor(
    *,
    max_workers: int | None = None,
    min_workers: int = 0,
    idle_timeout: float | None = 60.0,
    serializer: Literal["codec", "pickle"] = "codec",
    shared: bool = True,
) -> WorkerPoolExecutor:
    """Acquire a :class:`WorkerPoolExecutor` bound to the active component lifecycle.

    Inside a live-client context (or under an in-process test port), resolves
    ``WORKER_PORT_KEY`` from the active ``RenderContext``. When ``shared=True``
    (default), sibling components in the same ``RenderContext`` share a
    reference-counted pool configured by the first active caller's
    ``max_workers``, ``min_workers``, and ``idle_timeout`` settings, whose
    lease releases on unmount and closes once every caller unmounts or when
    ``RenderContext.dispose()`` runs. When ``shared=False``, a dedicated pool
    is created for the caller and shut down synchronously on component
    destruction. Outside live-client contexts with a no-op port (such as SSR),
    warns and returns a closed non-spawning handle.

    Args:
        max_workers: Maximum concurrent dedicated worker slots. Defaults to
            ``max(1, min(4, hardwareConcurrency - 1))``, falling back to ``2``.
        min_workers: Minimum idle worker slots retained after idle
            reclamation. Defaults to ``0``.
        idle_timeout: Seconds before excess idle slots are closed, or ``None``
            to disable idle reclamation. Defaults to ``60.0``.
        serializer: Payload transport mode, ``"codec"`` (default) or
            ``"pickle"``.
        shared: Whether to share a ref-counted pool across components in the
            same ``RenderContext`` (default ``True``).

    Returns:
        A :class:`WorkerPoolExecutor` handle bound to the component lifecycle.

    Raises:
        RuntimeError: If invoked inside an active :func:`leaf_worker_guard`.
        ValueError: If pool sizing or ``serializer`` parameters are invalid, or
            if another active ``shared=True`` handle in this ``RenderContext``
            uses a different ``serializer``.

    """
    from webcompy.worker._executor import (
        WorkerPoolExecutor,
        _check_leaf_worker_guard,
        _default_max_workers,
        _validate_serializer,
    )
    from webcompy.worker._pool import _validate_pool_params

    try:
        _check_leaf_worker_guard()
        validated_serializer = _validate_serializer(serializer)
        resolved_max = _default_max_workers() if max_workers is None else max_workers
        _validate_pool_params(resolved_max, min_workers, idle_timeout)
        port = inject(WORKER_PORT_KEY, default=None)
        if port is None:
            warnings.warn(_NO_PORT_EXECUTOR_MSG, UserWarning, stacklevel=2)
            return WorkerPoolExecutor._ssr_handle(
                max_workers=resolved_max,
                min_workers=min_workers,
                idle_timeout=idle_timeout,
                serializer=validated_serializer,
            )
        if not is_live_client() and getattr(port, "noop", False):
            warnings.warn(_SSR_EXECUTOR_MSG, UserWarning, stacklevel=2)
            return WorkerPoolExecutor._ssr_handle(
                max_workers=resolved_max,
                min_workers=min_workers,
                idle_timeout=idle_timeout,
                serializer=validated_serializer,
            )

        pool = inject(_WORKER_CLIENT_POOL_KEY, default=None)
        if isinstance(pool, _WorkerClientPool):
            executor = (
                pool.acquire_shared_executor(
                    port,
                    max_workers=resolved_max,
                    min_workers=min_workers,
                    idle_timeout=idle_timeout,
                    serializer=validated_serializer,
                )
                if shared
                else pool.acquire_dedicated_executor(
                    port,
                    max_workers=resolved_max,
                    min_workers=min_workers,
                    idle_timeout=idle_timeout,
                    serializer=validated_serializer,
                )
            )
        else:
            executor = WorkerPoolExecutor(
                max_workers=resolved_max,
                min_workers=min_workers,
                idle_timeout=idle_timeout,
                serializer=validated_serializer,
                port=port,
            )
    except (RuntimeError, ValueError):
        raise

    _register_before_destroy_chained(executor.shutdown_sync)
    return executor
