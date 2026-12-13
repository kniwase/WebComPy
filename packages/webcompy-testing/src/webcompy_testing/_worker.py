"""In-process Web Worker port and connection fakes for browserless testing."""

from __future__ import annotations

import asyncio
import contextlib
import importlib
import itertools
import keyword
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any

from webcompy.di._keys import _WORKER_PEER_POOL_KEY
from webcompy.di._scope import DIScope, _active_di_scope
from webcompy.exception import WebComPyException
from webcompy.ports._worker import PeerChannelRequest, WorkerConnection, WorkerDescriptor, WorkerPort
from webcompy.rpc._errors import SERVER_ERROR, RpcError
from webcompy.worker._definition import WebWorker
from webcompy.worker._peer import _PeerClientPool, _PeerControlBridge, _SynthesizedWorkerDescriptor
from webcompy.worker._runtime import WorkerServer


def _parse_and_load_entrypoint(entrypoint: str) -> WebWorker:
    if not isinstance(entrypoint, str):
        raise WebComPyException(f"Invalid worker entrypoint {entrypoint!r}: expected '<module>:<attr>' notation.")
    raw = entrypoint.strip()
    if not raw or raw.count(":") != 1:
        raise WebComPyException(f"Invalid worker entrypoint {entrypoint!r}: expected '<module>:<attr>' notation.")
    module_name, attr_path = raw.split(":", 1)
    if not module_name or not attr_path:
        raise WebComPyException(
            f"Invalid worker entrypoint {entrypoint!r}: module and attribute names must be non-empty."
        )
    mod_parts = module_name.split(".")
    attr_parts = attr_path.split(".")
    if not all(part.isidentifier() and not keyword.iskeyword(part) for part in (*mod_parts, *attr_parts)):
        raise WebComPyException(
            f"Invalid worker entrypoint {entrypoint!r}: every module and attribute segment must be a valid Python identifier."
        )
    try:
        mod = importlib.import_module(module_name)
    except Exception as exc:
        raise WebComPyException(f"Failed to import worker entrypoint module {module_name!r}: {exc}") from exc
    target: object = mod
    for part in attr_parts:
        try:
            target = getattr(target, part)
        except AttributeError as exc:
            raise WebComPyException(
                f"Worker entrypoint {entrypoint!r} missing attribute {part!r} on {type(target).__name__}."
            ) from exc
    if not isinstance(target, WebWorker):
        raise WebComPyException(
            f"Worker entrypoint {entrypoint!r} resolved to {type(target).__name__}, expected WebWorker."
        )
    return target


class _InProcessPeerChannelConnection(WorkerConnection):
    """In-process P2P connection bound as a multiplexed channel on a target ``WorkerServer``."""

    def __init__(
        self,
        target_entry: _InProcessServerEntry,
        channel_id: int,
        *,
        lease_id: str | None = None,
        release_cb: Callable[[str], None] | None = None,
    ) -> None:
        self._entry = target_entry
        self._channel_id = channel_id
        self._lease_id = lease_id
        self._release_cb = release_cb
        self._ready = True
        self._closed = False
        self._on_message: Callable[[str, tuple[bytes, ...]], None] | None = None
        self._on_error: Callable[[Exception], None] | None = None

    @property
    def ready(self) -> bool:
        return self._ready and not self._closed

    def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None:
        if not self.ready:
            raise WebComPyException("In-process peer connection is closed")
        copied = tuple(bytes(buf) for buf in buffers)
        loop = asyncio.get_running_loop()
        loop.call_soon(self._dispatch_to_target, payload, copied)

    def _dispatch_to_target(self, payload: str, buffers: tuple[bytes, ...]) -> None:
        if self._closed or self._entry.closed:
            return
        self._entry.server.handle_message(payload, buffers, channel_id=self._channel_id)

    def _deliver_from_worker(self, raw_frame: str, buffers: tuple[bytes, ...]) -> None:
        if self._closed:
            return
        copied = tuple(bytes(buf) for buf in buffers)
        cb = self._on_message
        if cb is not None:
            cb(raw_frame, copied)

    def _trigger_error(self, error: Exception) -> None:
        if self._closed:
            return
        self._ready = False
        self._closed = True
        cb = self._on_error
        self._on_message = None
        self._on_error = None
        if cb is not None:
            cb(error)

    def on_message(self, callback: Callable[[str, tuple[bytes, ...]], None]) -> None:
        self._on_message = callback

    def on_error(self, callback: Callable[[Exception], None]) -> None:
        self._on_error = callback

    def _close_sync(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._ready = False
        self._on_message = None
        self._on_error = None
        self._entry.detach_channel(self._channel_id)
        if self._lease_id is not None and self._release_cb is not None:
            release_cb, lease_id = self._release_cb, self._lease_id
            self._release_cb = None
            self._lease_id = None
            with contextlib.suppress(Exception):
                release_cb(lease_id)

    async def close(self) -> None:
        self._close_sync()


class _InProcessPeerBridge(_PeerControlBridge):
    """Bridge translating worker peer requests through either ``_WorkerClientPool`` or standalone fallback."""

    def __init__(self, entry: _InProcessServerEntry) -> None:
        self._entry = entry
        self._req_counter = itertools.count(1)
        self._pending: dict[int, asyncio.Future[WorkerConnection]] = {}
        self._standalone_tasks: set[asyncio.Task[Any]] = set()
        self._closed = False

    def request_peer(
        self,
        *,
        target: str,
        shared: bool,
        script: str | None = None,
        entrypoint: str = "",
        config: Mapping[str, Any] | None = None,
        inherit_config: bool = True,
    ) -> Awaitable[WorkerConnection]:
        return self._do_request(
            target=target,
            shared=shared,
            script=script,
            entrypoint=entrypoint,
            config=config,
            inherit_config=inherit_config,
        )

    async def _do_request(
        self,
        *,
        target: str,
        shared: bool,
        script: str | None,
        entrypoint: str,
        config: Mapping[str, Any] | None,
        inherit_config: bool,
    ) -> WorkerConnection:
        if self._closed or self._entry.closed:
            raise RpcError(SERVER_ERROR, "Worker peer bridge is closed")
        loop = asyncio.get_running_loop()
        req_id = next(self._req_counter)
        req = PeerChannelRequest(
            req_id=req_id,
            target=target,
            shared=shared,
            script=script,
            entrypoint=entrypoint,
            config=config,
            inherit_config=inherit_config,
        )
        fut: asyncio.Future[WorkerConnection] = loop.create_future()
        self._pending[req_id] = fut
        try:
            broker_conn = self._entry.find_broker_connection()
            if broker_conn is not None:
                broker_conn._deliver_peer_request(req)
            else:
                task = loop.create_task(self._entry.port._handle_standalone_peer_request(self._entry, req))
                self._standalone_tasks.add(task)
                task.add_done_callback(self._standalone_tasks.discard)
            return await fut
        finally:
            self._pending.pop(req_id, None)

    def on_peer_ready(self, req_id: int, peer_conn: WorkerConnection) -> None:
        fut = self._pending.pop(req_id, None)
        if fut is not None and not fut.done():
            fut.set_result(peer_conn)
        else:
            peer_conn._close_sync()

    def on_peer_error(self, req_id: int, error: str) -> None:
        fut = self._pending.pop(req_id, None)
        if fut is not None and not fut.done():
            fut.set_exception(RpcError(SERVER_ERROR, error))

    def release_peer(self, lease_id: str) -> None:
        broker_conn = self._entry.find_broker_connection()
        if broker_conn is not None:
            broker_conn._deliver_peer_release(lease_id)

    def close_sync(self) -> None:
        if self._closed:
            return
        self._closed = True
        for task in list(self._standalone_tasks):
            task.cancel()
        self._standalone_tasks.clear()
        pending = list(self._pending.values())
        self._pending.clear()
        err = RpcError(SERVER_ERROR, "Worker peer bridge closed")
        for fut in pending:
            if not fut.done():
                fut.set_exception(err)


class _InProcessServerEntry:
    """Shared or dedicated ``WorkerServer`` host tracking attached channels and DI scope."""

    def __init__(
        self,
        port: InProcessWorkerPort,
        target: WebWorker,
        *,
        worker_name: str,
        parent_scope: DIScope | None,
        shared_key: str | None = None,
    ) -> None:
        self.port = port
        self.target = target
        self.worker_name = worker_name
        self.shared_key = shared_key
        self.closed = False
        self.channels: dict[int, InProcessWorkerConnection | _InProcessPeerChannelConnection] = {}
        self.server = WorkerServer(
            target,
            task_runner=lambda coro: asyncio.get_running_loop().create_task(coro),
            parent_scope=parent_scope,
        )
        self.peer_bridge = _InProcessPeerBridge(self)
        self.peer_pool = _PeerClientPool(worker_name, self.peer_bridge)
        self.server.di_scope.provide(_WORKER_PEER_POOL_KEY, self.peer_pool)
        if not port.noop:
            port._all_entries.append(self)

    def find_broker_connection(self) -> InProcessWorkerConnection | None:
        for conn in self.channels.values():
            if isinstance(conn, InProcessWorkerConnection) and conn._has_peer_broker():
                return conn
        return None

    def attach_primary(self, *, worker_name: str) -> InProcessWorkerConnection:
        def _build(channel_id: int) -> InProcessWorkerConnection:
            return InProcessWorkerConnection._from_entry(
                self.port,
                self.target,
                worker_name=worker_name,
                entry=self,
                channel_id=channel_id,
            )

        return self._attach_connection(_build)

    def attach_peer(
        self,
        *,
        lease_id: str | None = None,
        release_cb: Callable[[str], None] | None = None,
    ) -> _InProcessPeerChannelConnection:
        def _build(channel_id: int) -> _InProcessPeerChannelConnection:
            return _InProcessPeerChannelConnection(
                self,
                channel_id,
                lease_id=lease_id,
                release_cb=release_cb,
            )

        return self._attach_connection(_build)

    def _attach_connection(self, builder: Callable[[int], Any]) -> Any:
        box: list[Any] = []

        def _send(raw_frame: str, buffers: tuple[bytes, ...]) -> None:
            if box:
                box[0]._deliver_from_worker(raw_frame, buffers)

        channel_id = self.server.attach_channel(_send)
        conn = builder(channel_id)
        box.append(conn)
        self.channels[channel_id] = conn
        return conn

    def detach_channel(self, channel_id: int) -> None:
        self.channels.pop(channel_id, None)
        self.server.detach_channel(channel_id)
        if not self.channels:
            self.close()

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        if self in self.port._all_entries:
            self.port._all_entries.remove(self)
        if self.shared_key is not None and self.port._shared_entries.get(self.shared_key) is self:
            self.port._shared_entries.pop(self.shared_key, None)
        self.peer_bridge.close_sync()
        self.server.close()

    def fail_all(self, error: Exception) -> None:
        if self.closed:
            return
        self.closed = True
        if self in self.port._all_entries:
            self.port._all_entries.remove(self)
        if self.shared_key is not None and self.port._shared_entries.get(self.shared_key) is self:
            self.port._shared_entries.pop(self.shared_key, None)
        conns = list(self.channels.values())
        self.channels.clear()
        self.peer_bridge.close_sync()
        self.server.close()
        for conn in conns:
            conn._trigger_error(error)


class InProcessWorkerConnection(WorkerConnection):
    """In-process worker connection routing frames to a ``WorkerServer``.

    Drives the real ``webcompy.worker`` binary sidecar framing and
    ``webcompy.rpc._dispatch`` execution loop without spawning browser workers.

    Args:
        port: Owning :class:`InProcessWorkerPort` tracking connection state.
        worker: Target :class:`WebWorker` declaration handling inbound calls.
        worker_name: Optional registered or descriptor name exposed by
            ``worker_name`` when spawning aliased workers. Defaults to
            ``worker.name``.

    Attributes:
        noop: Whether this connection runs in SSR no-op mode.
        worker_name: Logical name of the backing worker declaration.
        server: Backing :class:`WorkerServer` dispatcher instance.
        ready: Whether the connection is ready to exchange messages.
        sent_frames: Ordered ``(payload, buffers)`` tuples sent to the worker.
        received_frames: Ordered ``(payload, buffers)`` tuples received from
            the worker.

    """

    def __init__(
        self,
        port: InProcessWorkerPort,
        worker: WebWorker,
        *,
        worker_name: str | None = None,
    ) -> None:
        effective_parent = port._resolve_parent_scope()
        entry = _InProcessServerEntry(
            port,
            worker,
            worker_name=worker.name if worker_name is None else worker_name,
            parent_scope=effective_parent,
        )
        self._init_with_entry(
            port,
            worker,
            worker_name=worker.name if worker_name is None else worker_name,
            entry=entry,
            channel_id=None,
        )

    @classmethod
    def _from_entry(
        cls,
        port: InProcessWorkerPort,
        worker: WebWorker,
        *,
        worker_name: str,
        entry: _InProcessServerEntry,
        channel_id: int,
    ) -> InProcessWorkerConnection:
        obj = cls.__new__(cls)
        obj._init_with_entry(
            port,
            worker,
            worker_name=worker_name,
            entry=entry,
            channel_id=channel_id,
        )
        return obj

    def _init_with_entry(
        self,
        port: InProcessWorkerPort,
        worker: WebWorker,
        *,
        worker_name: str,
        entry: _InProcessServerEntry,
        channel_id: int | None,
    ) -> None:
        self._port = port
        self._worker = worker
        self._worker_name = worker_name
        self._noop = port.noop
        self._ready = not self._noop
        self._closed = False
        self._on_message: Callable[[str, tuple[bytes, ...]], None] | None = None
        self._on_error: Callable[[Exception], None] | None = None
        self._on_peer_request_cb: Callable[[PeerChannelRequest], None] | None = None
        self._on_peer_release_cb: Callable[[str], None] | None = None
        self.sent_frames: list[tuple[str, tuple[bytes, ...]]] = []
        self.received_frames: list[tuple[str, tuple[bytes, ...]]] = []
        if channel_id is None:
            channel_id = entry.server.attach_channel(self._deliver_from_worker)
            entry.channels[channel_id] = self
        self._entry = entry
        self._channel_id = channel_id
        self._server = entry.server

    @property
    def noop(self) -> bool:
        """Whether this connection is an SSR no-op placeholder."""
        return self._noop

    @property
    def worker_name(self) -> str:
        """Return the logical name of the backing worker."""
        return self._worker_name

    @property
    def server(self) -> WorkerServer:
        """Return the in-process :class:`WorkerServer` instance."""
        return self._server

    @property
    def ready(self) -> bool:
        """Whether the worker connection is ready to exchange messages."""
        return self._ready and not self._closed and not self._noop

    def _has_peer_broker(self) -> bool:
        return self._on_peer_request_cb is not None

    def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None:
        """Deliver an encoded main-to-worker frame to the in-process server.

        Args:
            payload: Serialized JSON frame payload string.
            buffers: Ordered binary buffers referenced by the payload.

        Raises:
            WebComPyException: If the connection has already closed.

        """
        if self._noop:
            return
        if not self.ready:
            raise WebComPyException("InProcessWorkerConnection is closed")
        copied = tuple(bytes(buf) for buf in buffers)
        self.sent_frames.append((payload, copied))
        loop = asyncio.get_running_loop()
        loop.call_soon(self._dispatch_to_worker, payload, copied)

    def _dispatch_to_worker(self, payload: str, buffers: tuple[bytes, ...]) -> None:
        if self._closed or self._noop or self._entry.closed:
            return
        self._server.handle_message(payload, buffers, channel_id=self._channel_id)

    def _deliver_from_worker(self, raw_frame: str, buffers: tuple[bytes, ...]) -> None:
        if self._closed or self._noop:
            return
        copied = tuple(bytes(buf) for buf in buffers)
        self.received_frames.append((raw_frame, copied))
        cb = self._on_message
        if cb is not None:
            cb(raw_frame, copied)

    def _deliver_peer_request(self, request: PeerChannelRequest) -> None:
        if self._closed or self._noop:
            return
        cb = self._on_peer_request_cb
        if cb is not None:
            cb(request)

    def _deliver_peer_release(self, lease_id: str) -> None:
        if self._closed or self._noop:
            return
        cb = self._on_peer_release_cb
        if cb is not None:
            cb(lease_id)

    def _deliver_peer_ready(self, req_id: int, peer_conn: WorkerConnection) -> None:
        self._entry.peer_bridge.on_peer_ready(req_id, peer_conn)

    def on_peer_request(self, handler: Callable[[PeerChannelRequest], None]) -> None:
        """Register the handler invoked for inbound peer channel requests.

        Args:
            handler: Callback receiving each :class:`PeerChannelRequest`.

        """
        self._on_peer_request_cb = handler

    def on_peer_release(self, handler: Callable[[str], None]) -> None:
        """Register the handler invoked when a caller releases a peer lease.

        Args:
            handler: Callback receiving the released ``lease_id``.

        """
        self._on_peer_release_cb = handler

    def reject_peer_request(self, req_id: int, error: str) -> None:
        """Propagate a peer channel resolution or startup error to the caller.

        Args:
            req_id: Request correlation identifier from the worker request.
            error: Failure message surfaced to the caller.

        """
        self._entry.peer_bridge.on_peer_error(req_id, error)

    def _trigger_error(self, error: Exception) -> None:
        if self._closed:
            return
        self._ready = False
        self._closed = True
        cb = self._on_error
        self._on_message = None
        self._on_error = None
        self._on_peer_request_cb = None
        self._on_peer_release_cb = None
        self._port._remove_active(self)
        if cb is not None:
            cb(error)

    def on_message(self, callback: Callable[[str, tuple[bytes, ...]], None]) -> None:
        """Register the callback invoked for each inbound worker frame.

        Args:
            callback: Callable receiving ``(payload, buffers)`` tuples.

        """
        self._on_message = callback

    def on_error(self, callback: Callable[[Exception], None]) -> None:
        """Register the callback invoked when a worker error is simulated.

        Args:
            callback: Callable receiving the error instance.

        """
        self._on_error = callback

    def _close_sync(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._ready = False
        self._on_message = None
        self._on_error = None
        self._on_peer_request_cb = None
        self._on_peer_release_cb = None
        self._port._remove_active(self)
        self._entry.detach_channel(self._channel_id)

    async def close(self) -> None:
        """Terminate the in-process connection and release listeners."""
        self._close_sync()


class InProcessWorkerPort(WorkerPort):
    """In-process ``WorkerPort`` executing ``WebWorker`` handlers directly.

    Tracks spawned worker names, maintains open connections, inherits a DI
    ``parent_scope`` for spawned worker servers, shares a single
    :class:`WorkerServer` across shared connections and peer-to-peer channels
    targeting the same registered declaration, allows overriding or resolving
    worker declarations via :meth:`register` and :meth:`register_entrypoint`,
    and simulates worker crashes via :meth:`fail_worker`.

    Args:
        noop: When ``True``, behave like SSR no-op mode without running frames.
        resolve_entrypoints: When ``True``, lazily import and register unbound
            or descriptor-only ``entrypoint`` specifications during :meth:`spawn`
            when no override is already registered.
        parent_scope: Optional parent :class:`~webcompy.di.DIScope` inherited
            by every spawned worker server's ``di_scope``. Defaults to the
            currently active ``DIScope`` at spawn time when ``None``.

    Attributes:
        noop: Whether this port runs in SSR no-op mode.
        resolve_entrypoints: Whether unbound entrypoints are resolved lazily
            on first :meth:`spawn`.
        spawn_calls: Recorded worker names requested via :meth:`spawn`.
        active_connections: Currently open in-process worker connections.

    Raises:
        TypeError: If ``resolve_entrypoints`` is not a ``bool`` or
            ``parent_scope`` is neither ``None`` nor a ``DIScope``.

    """

    def __init__(
        self,
        *,
        noop: bool = False,
        resolve_entrypoints: bool = False,
        parent_scope: DIScope | None = None,
    ) -> None:
        if not isinstance(resolve_entrypoints, bool):
            raise TypeError("InProcessWorkerPort resolve_entrypoints must be a bool")
        if parent_scope is not None and not isinstance(parent_scope, DIScope):
            raise TypeError("InProcessWorkerPort parent_scope must be a DIScope or None")
        self.noop: bool = noop
        self.resolve_entrypoints: bool = resolve_entrypoints
        self._parent_scope: DIScope | None = parent_scope
        self._workers: dict[str, WebWorker] = {}
        self._active_connections: list[InProcessWorkerConnection] = []
        self._shared_entries: dict[str, _InProcessServerEntry] = {}
        self._all_entries: list[_InProcessServerEntry] = []
        self._pending_errors: dict[str, Exception] = {}
        self.spawn_calls: list[str] = []

    def _resolve_parent_scope(self) -> DIScope | None:
        if self._parent_scope is not None:
            return None if self._parent_scope._disposed else self._parent_scope
        active = _active_di_scope.get(None)
        if active is not None and active._disposed:
            return None
        return active

    def register(self, worker: WebWorker) -> None:
        """Register a :class:`WebWorker` declaration for in-process spawning.

        Args:
            worker: Worker instance providing bound procedures and name.

        """
        self._workers[worker.name] = worker

    def register_entrypoint(
        self,
        target: str | WorkerDescriptor,
        *,
        name: str | None = None,
    ) -> WebWorker:
        """Import and register a :class:`WebWorker` resolved from an entrypoint.

        Args:
            target: Either a ``"<module>:<attr>"`` entrypoint string or a
                :class:`WorkerDescriptor` carrying ``entrypoint``.
            name: Optional registration name overriding the descriptor or
                resolved worker's name.

        Returns:
            The imported and registered :class:`WebWorker` instance.

        Raises:
            ValueError: If ``name`` or the resolved registration name is empty.
            WebComPyException: If the entrypoint specification is invalid,
                cannot be imported, or does not resolve to a :class:`WebWorker`.

        """
        if name is not None and (not isinstance(name, str) or not name.strip()):
            raise ValueError("Worker name must be a non-empty string")
        entrypoint = target if isinstance(target, str) else getattr(target, "entrypoint", "")
        if not isinstance(entrypoint, str) or not entrypoint.strip():
            raise WebComPyException(f"Invalid worker entrypoint {entrypoint!r}: expected '<module>:<attr>' notation.")
        resolved = _parse_and_load_entrypoint(entrypoint)
        reg_name = name if name is not None else (resolved.name if isinstance(target, str) else target.name)
        if not isinstance(reg_name, str) or not reg_name.strip():
            raise ValueError("Worker name must be a non-empty string")
        self._workers[reg_name] = resolved
        return resolved

    @property
    def active_connections(self) -> list[InProcessWorkerConnection]:
        """Return currently open in-process worker connections."""
        return list(self._active_connections)

    def _remove_active(self, conn: InProcessWorkerConnection) -> None:
        if conn in self._active_connections:
            self._active_connections.remove(conn)

    def _check_pending_error(self, name: str) -> None:
        pending_err = self._pending_errors.pop(name, None)
        if pending_err is not None:
            raise pending_err

    def _resolve_target(self, worker: WorkerDescriptor) -> WebWorker:
        from webcompy.worker._definition import EXECUTOR_WORKER_NAME

        target = self._workers.get(worker.name)
        if target is not None:
            return target
        if self.noop:
            return worker if isinstance(worker, WebWorker) else WebWorker(worker.name)
        if worker.name == EXECUTOR_WORKER_NAME:
            from webcompy.worker._executor_worker import executor_worker

            return executor_worker
        if isinstance(worker, WebWorker) and bool(worker.rpc._procedures or worker.rpc._subscriptions):
            return worker
        existing = self._shared_entries.get(worker.name)
        if existing is not None and not existing.closed and not existing.server._closed:
            return existing.target
        if self.resolve_entrypoints and getattr(worker, "entrypoint", "") != "":
            return self.register_entrypoint(worker)
        if isinstance(worker, WebWorker):
            return worker
        raise WebComPyException(f"No WebWorker registered for worker {worker.name!r}")

    async def spawn(self, worker: WorkerDescriptor) -> InProcessWorkerConnection:
        """Spawn or share an in-process connection to ``worker``.

        Resolves the handler target from registered workers by name first (via
        :meth:`register` or :meth:`register_entrypoint`), automatically resolves
        the reserved ``"__webcompy_executor__"`` built-in executor worker
        regardless of ``resolve_entrypoints`` when no override is registered,
        otherwise returns a bound :class:`WebWorker`, reuses an already running
        shared server entry matching ``worker.name``, or lazily resolves
        ``worker.entrypoint`` when ``resolve_entrypoints`` is ``True``. Shares
        the active ``WorkerServer`` instance across connections resolving the
        same `(worker.name, target)` declaration. If :meth:`fail_worker` queued
        a startup error for ``worker.name``, that error is raised before
        establishing a connection.

        Args:
            worker: Worker descriptor identifying the target worker.

        Returns:
            An open :class:`InProcessWorkerConnection` bound to the worker.

        Raises:
            WebComPyException: If ``worker.name`` cannot be resolved to a
                :class:`WebWorker` or entrypoint resolution fails.

        """
        self.spawn_calls.append(worker.name)
        self._check_pending_error(worker.name)
        try:
            target = self._resolve_target(worker)
        except WebComPyException:
            raise
        if self.noop:
            entry = _InProcessServerEntry(
                self,
                target,
                worker_name=worker.name,
                parent_scope=self._resolve_parent_scope(),
            )
            return entry.attach_primary(worker_name=worker.name)

        entry = self._shared_entries.get(worker.name)
        if entry is None or entry.closed or entry.server._closed or entry.target is not target:
            entry = _InProcessServerEntry(
                self,
                target,
                worker_name=worker.name,
                parent_scope=self._resolve_parent_scope(),
                shared_key=worker.name,
            )
            self._shared_entries[worker.name] = entry

        conn = entry.attach_primary(worker_name=worker.name)
        self._active_connections.append(conn)
        return conn

    async def _spawn_dedicated(self, worker: WorkerDescriptor) -> InProcessWorkerConnection:
        self.spawn_calls.append(worker.name)
        self._check_pending_error(worker.name)
        target = self._resolve_target(worker)
        if self.noop:
            entry = _InProcessServerEntry(
                self,
                target,
                worker_name=worker.name,
                parent_scope=self._resolve_parent_scope(),
            )
            return entry.attach_primary(worker_name=worker.name)

        entry = _InProcessServerEntry(
            self,
            target,
            worker_name=worker.name,
            parent_scope=self._resolve_parent_scope(),
        )
        conn = entry.attach_primary(worker_name=worker.name)
        self._active_connections.append(conn)
        return conn

    def bridge_peer(
        self,
        caller: WorkerConnection,
        target: WorkerConnection,
        *,
        req_id: int,
        lease_id: str | None = None,
    ) -> None:
        """Attach a direct in-process peer channel between ``caller`` and ``target``.

        Args:
            caller: Requesting :class:`InProcessWorkerConnection`.
            target: Destination :class:`InProcessWorkerConnection`.
            req_id: Correlation identifier originating on ``caller``.
            lease_id: Optional broker lease identifier for dedicated channels.

        Raises:
            WebComPyException: If either connection is not a ready
                :class:`InProcessWorkerConnection`.

        """
        if not isinstance(caller, InProcessWorkerConnection) or not isinstance(target, InProcessWorkerConnection):
            raise WebComPyException("InProcessWorkerPort.bridge_peer requires InProcessWorkerConnection instances")
        if not caller.ready or not target.ready or target._entry.closed:
            raise WebComPyException("In-process peer bridge requires ready caller and target connections")
        release_cb = caller._deliver_peer_release if lease_id is not None else None
        peer_conn = target._entry.attach_peer(lease_id=lease_id, release_cb=release_cb)
        caller._deliver_peer_ready(req_id, peer_conn)

    async def _handle_standalone_peer_request(
        self,
        caller_entry: _InProcessServerEntry,
        req: PeerChannelRequest,
    ) -> None:
        if req.target == caller_entry.worker_name:
            caller_entry.peer_bridge.on_peer_error(req.req_id, f"Worker {req.target!r} cannot target itself")
            return
        desc = _SynthesizedWorkerDescriptor(
            name=req.target,
            script=req.script,
            entrypoint=req.entrypoint,
            config=req.config,
            inherit_config=req.inherit_config,
        )
        try:
            if req.shared and req.target not in self._pending_errors:
                existing = self._shared_entries.get(req.target)
                if (
                    existing is not None
                    and not existing.closed
                    and not existing.server._closed
                    and existing.target is self._resolve_target(desc)
                ):
                    if caller_entry.closed:
                        raise WebComPyException(f"Target worker {req.target!r} connection is closed")
                    peer_conn = existing.attach_peer()
                    caller_entry.peer_bridge.on_peer_ready(req.req_id, peer_conn)
                    return

            target_conn = await (self.spawn(desc) if req.shared else self._spawn_dedicated(desc))
            target_entry = target_conn._entry
            if target_entry.closed or caller_entry.closed:
                await target_conn.close()
                raise WebComPyException(f"Target worker {req.target!r} connection is closed")
            peer_conn = target_entry.attach_peer()
            await target_conn.close()
        except Exception as exc:
            caller_entry.peer_bridge.on_peer_error(req.req_id, str(exc))
            return
        caller_entry.peer_bridge.on_peer_ready(req.req_id, peer_conn)

    def fail_worker(self, name: str, error: Exception | None = None) -> None:
        """Simulate a crash or startup failure for ``name``.

        Fails all active open connections and peer channels backed by server
        entries matching ``name``; if no active entries exist, fails the next
        :meth:`spawn` call for ``name``.

        Args:
            name: Logical name of the target worker.
            error: Exception instance to deliver. Defaults to a
                :class:`WebComPyException`.

        """
        err = error if error is not None else WebComPyException(f"Simulated worker failure for {name!r}")
        matching_entries = [entry for entry in list(self._all_entries) if entry.worker_name == name]
        if matching_entries:
            for entry in matching_entries:
                entry.fail_all(err)
        else:
            self._pending_errors[name] = err
