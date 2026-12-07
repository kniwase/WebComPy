"""In-process Web Worker port and connection fakes for browserless testing."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence

from webcompy.exception import WebComPyException
from webcompy.ports._worker import WorkerConnection, WorkerDescriptor, WorkerPort
from webcompy.worker._definition import WebWorker
from webcompy.worker._runtime import WorkerServer


class InProcessWorkerConnection(WorkerConnection):
    """In-process worker connection routing frames to a ``WorkerServer``.

    Drives the real ``webcompy.worker`` binary sidecar framing and
    ``webcompy.rpc._dispatch`` execution loop without spawning browser workers.

    Args:
        port: Owning :class:`InProcessWorkerPort` tracking connection state.
        worker: Target :class:`WebWorker` declaration handling inbound calls.

    Attributes:
        noop: Whether this connection runs in SSR no-op mode.
        worker_name: Logical name of the backing worker declaration.
        server: Backing :class:`WorkerServer` dispatcher instance.
        ready: Whether the connection is ready to exchange messages.
        sent_frames: Ordered ``(payload, buffers)`` tuples sent to the worker.
        received_frames: Ordered ``(payload, buffers)`` tuples received from
            the worker.

    """

    def __init__(self, port: InProcessWorkerPort, worker: WebWorker) -> None:
        self._port = port
        self._worker = worker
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
        return self._worker.name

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
    worker declarations via :meth:`register`, and simulates worker crashes via
    :meth:`fail_worker`.

    Args:
        noop: When ``True``, behave like SSR no-op mode without running frames.

    Attributes:
        noop: Whether this port runs in SSR no-op mode.
        spawn_calls: Recorded worker names requested via :meth:`spawn`.
        active_connections: Currently open in-process worker connections.

    """

    def __init__(self, *, noop: bool = False) -> None:
        self.noop: bool = noop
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
        falls back to ``worker`` directly when passed a :class:`WebWorker`.
        If :meth:`fail_worker` queued a startup error for ``worker.name``, that
        error is raised before establishing a connection.

        Args:
            worker: Worker descriptor identifying the target worker.

        Returns:
            An open :class:`InProcessWorkerConnection` bound to the worker.

        Raises:
            WebComPyException: If ``worker.name`` is not registered and
                ``worker`` is not a :class:`WebWorker`.

        """
        self.spawn_calls.append(worker.name)
        self._check_pending_error(worker.name)

        target = self._workers.get(worker.name)
        if target is None:
            if isinstance(worker, WebWorker):
                target = worker
            elif self.noop:
                target = WebWorker(worker.name)
            else:
                raise WebComPyException(f"No WebWorker registered for worker {worker.name!r}")

        conn = InProcessWorkerConnection(self, target)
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
