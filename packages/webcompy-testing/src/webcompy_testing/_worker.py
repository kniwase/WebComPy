"""In-process Web Worker port and connection fakes for browserless testing."""

from __future__ import annotations

import asyncio
import importlib
import keyword
from collections.abc import Callable, Sequence

from webcompy.exception import WebComPyException
from webcompy.ports._worker import WorkerConnection, WorkerDescriptor, WorkerPort
from webcompy.worker._definition import WebWorker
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
        self._port = port
        self._worker = worker
        self._worker_name = worker.name if worker_name is None else worker_name
        self._noop = port.noop
        self._ready = not self._noop
        self._closed = False
        self._on_message: Callable[[str, tuple[bytes, ...]], None] | None = None
        self._on_error: Callable[[Exception], None] | None = None
        self.sent_frames: list[tuple[str, tuple[bytes, ...]]] = []
        self.received_frames: list[tuple[str, tuple[bytes, ...]]] = []
        self._server = WorkerServer(
            worker,
            self._deliver_from_worker,
            task_runner=lambda coro: asyncio.get_running_loop().create_task(coro),
        )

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
        if self._closed or self._noop:
            return
        self._server.handle_message(payload, buffers)

    def _deliver_from_worker(self, raw_frame: str, buffers: tuple[bytes, ...]) -> None:
        if self._closed or self._noop:
            return
        copied = tuple(bytes(buf) for buf in buffers)
        self.received_frames.append((raw_frame, copied))
        cb = self._on_message
        if cb is not None:
            cb(raw_frame, copied)

    def _trigger_error(self, error: Exception) -> None:
        if self._closed:
            return
        self._ready = False
        self._closed = True
        self._server.close()
        cb = self._on_error
        self._on_message = None
        self._on_error = None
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
        self._server.close()
        self._on_message = None
        self._on_error = None
        self._port._remove_active(self)

    async def close(self) -> None:
        """Terminate the in-process connection and release listeners."""
        self._close_sync()


class InProcessWorkerPort(WorkerPort):
    """In-process ``WorkerPort`` executing ``WebWorker`` handlers directly.

    Tracks spawned worker names, maintains open connections, allows overriding
    or resolving worker declarations via :meth:`register` and
    :meth:`register_entrypoint`, and simulates worker crashes via
    :meth:`fail_worker`.

    Args:
        noop: When ``True``, behave like SSR no-op mode without running frames.
        resolve_entrypoints: When ``True``, lazily import and register unbound
            or descriptor-only ``entrypoint`` specifications during :meth:`spawn`
            when no override is already registered.

    Attributes:
        noop: Whether this port runs in SSR no-op mode.
        resolve_entrypoints: Whether unbound entrypoints are resolved lazily
            on first :meth:`spawn`.
        spawn_calls: Recorded worker names requested via :meth:`spawn`.
        active_connections: Currently open in-process worker connections.

    Raises:
        TypeError: If ``resolve_entrypoints`` is not a ``bool``.

    """

    def __init__(self, *, noop: bool = False, resolve_entrypoints: bool = False) -> None:
        if not isinstance(resolve_entrypoints, bool):
            raise TypeError("InProcessWorkerPort resolve_entrypoints must be a bool")
        self.noop: bool = noop
        self.resolve_entrypoints: bool = resolve_entrypoints
        self._workers: dict[str, WebWorker] = {}
        self._active_connections: list[InProcessWorkerConnection] = []
        self._pending_errors: dict[str, Exception] = {}
        self.spawn_calls: list[str] = []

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

    async def spawn(self, worker: WorkerDescriptor) -> InProcessWorkerConnection:
        """Spawn an in-process connection to ``worker``.

        Resolves the handler target from registered workers by name first, then
        returns directly when passed a bound :class:`WebWorker`, or lazily
        resolves ``worker.entrypoint`` when ``resolve_entrypoints`` is ``True``.
        If :meth:`fail_worker` queued a startup error for ``worker.name``, that
        error is raised before establishing a connection.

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

        target = self._workers.get(worker.name)
        if target is None:
            if self.noop:
                target = worker if isinstance(worker, WebWorker) else WebWorker(worker.name)
            elif isinstance(worker, WebWorker) and bool(worker.rpc._procedures or worker.rpc._subscriptions):
                target = worker
            elif self.resolve_entrypoints and getattr(worker, "entrypoint", "") != "":
                target = self.register_entrypoint(worker)
            elif isinstance(worker, WebWorker):
                target = worker
            else:
                raise WebComPyException(f"No WebWorker registered for worker {worker.name!r}")

        conn = InProcessWorkerConnection(self, target, worker_name=worker.name)
        if not self.noop:
            self._active_connections.append(conn)
        return conn

    def fail_worker(self, name: str, error: Exception | None = None) -> None:
        """Simulate a crash or startup failure for ``name``.

        Fails all active open connections matching ``name``; if no active
        connections exist, fails the next :meth:`spawn` call for ``name``.

        Args:
            name: Logical name of the target worker.
            error: Exception instance to deliver. Defaults to a
                :class:`WebComPyException`.

        """
        err = error if error is not None else WebComPyException(f"Simulated worker failure for {name!r}")
        matching = [conn for conn in list(self._active_connections) if conn.worker_name == name]
        if matching:
            for conn in matching:
                conn._trigger_error(err)
        else:
            self._pending_errors[name] = err
