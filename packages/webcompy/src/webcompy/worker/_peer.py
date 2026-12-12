"""Direct peer-to-peer Web Worker transport, pooling, and ``inject_worker_peer``."""

from __future__ import annotations

import asyncio
import contextlib
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from webcompy.di import InjectionError, inject
from webcompy.di._keys import _APP_KEY, _WORKER_CLIENT_POOL_KEY, _WORKER_PEER_POOL_KEY
from webcompy.exception import WebComPyException
from webcompy.ports._keys import WORKER_PORT_KEY
from webcompy.ports._worker import PeerChannelRequest, WorkerConnection, WorkerDescriptor, WorkerPort
from webcompy.rpc._registry import ProcedureRegistry
from webcompy.utils._environment import is_live_client
from webcompy.worker._client import WorkerClient, _WorkerSession
from webcompy.worker._definition import WebWorker


@dataclass(frozen=True)
class _SynthesizedWorkerDescriptor:
    name: str
    script: str | None = None
    entrypoint: str = ""
    config: Mapping[str, Any] | None = None
    inherit_config: bool = True


class _PeerControlBridge(ABC):
    """Transport bridge inside a worker runtime for requesting/releasing peer channels."""

    @abstractmethod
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
        """Request a brokered connection to ``target``.

        Args:
            target: Target worker logical name.
            shared: Whether to reuse a shared target instance.
            script: Optional target script URL.
            entrypoint: Optional dotted entrypoint string.
            config: Optional worker configuration mapping.
            inherit_config: Whether to inherit page/meta configuration.

        Returns:
            Connected peer :class:`WorkerConnection`.

        """
        ...

    def release_peer(self, lease_id: str) -> None:  # noqa: B027
        """Notify the broker that dedicated ``lease_id`` is closed.

        Args:
            lease_id: Dedicated peer lease identifier to release.

        """

    def close_sync(self) -> None:  # noqa: B027
        """Abort pending peer requests and release local resources."""


def _is_js_none(js_mod: Any, value: Any) -> bool:
    if value is None:
        return True
    pyscript = getattr(js_mod, "pyscript", None)
    ffi = getattr(pyscript, "ffi", None) if pyscript is not None else None
    is_none_fn = getattr(ffi, "is_none", None)
    if callable(is_none_fn):
        return bool(is_none_fn(value))
    return False


def _bytes_to_arraybuffer(js_mod: Any, to_js: Any, buf: bytes) -> Any:
    u8 = js_mod.Uint8Array.new(to_js(buf))
    ab = u8.buffer
    byte_offset = int(getattr(u8, "byteOffset", 0))
    byte_length = int(getattr(u8, "byteLength", len(buf)))
    total_length = int(getattr(ab, "byteLength", byte_length))
    if byte_offset != 0 or total_length != byte_length:
        return ab.slice(byte_offset, byte_offset + byte_length)
    return ab


def _arraybuffers_to_bytes(js_mod: Any, raw_buffers: Any) -> tuple[bytes, ...]:
    if raw_buffers is None or not raw_buffers or _is_js_none(js_mod, raw_buffers):
        return ()
    out: list[bytes] = []
    for item in raw_buffers:
        view = js_mod.Uint8Array.new(item)
        if hasattr(view, "to_bytes"):
            out.append(view.to_bytes())
        else:
            out.append(bytes(int(view[i]) for i in range(int(view.length))))
    return tuple(out)


class _PeerWorkerConnection(WorkerConnection):
    """Browser peer-to-peer ``WorkerConnection`` over a transferred ``MessagePort``."""

    def __init__(
        self,
        *,
        js_mod: Any,
        to_js: Any,
        create_proxy: Any,
        port: Any,
        lease_id: str | None = None,
        release_cb: Callable[[str], None] | None = None,
    ) -> None:
        self._js = js_mod
        self._to_js = to_js
        self._port = port
        self._lease_id = lease_id
        self._release_cb = release_cb
        self._ready = False
        self._closed = False
        self._proxies: list[Any] = []
        self._on_message_cb: Callable[[str, tuple[bytes, ...]], None] | None = None
        self._on_error_cb: Callable[[Exception], None] | None = None
        self._pending_messages: list[tuple[str, tuple[bytes, ...]]] = []
        self._pending_errors: list[Exception] = []
        loop = asyncio.get_running_loop()
        self._ready_future: asyncio.Future[None] = loop.create_future()

        def _on_port_message(event: Any) -> None:
            data = event.data
            msg_type = getattr(data, "type", None)
            if msg_type == "__webcompy_ready__":
                if not self._closed:
                    self._ready = True
                if not self._ready_future.done():
                    self._ready_future.set_result(None)
                return
            if msg_type == "wc_error":
                err = WebComPyException(str(getattr(data, "error", "Peer worker runtime error")))
                self._deliver_error(err)
                return
            if msg_type == "wc_rpc":
                payload = str(getattr(data, "payload", ""))
                buffers = _arraybuffers_to_bytes(self._js, getattr(data, "buffers", None))
                self._deliver_message(payload, buffers)

        def _on_message_error(_event: Any) -> None:
            self._deliver_error(WebComPyException("Peer worker message serialization error"))

        msg_proxy = create_proxy(_on_port_message)
        err_proxy = create_proxy(_on_message_error)
        self._proxies.extend([msg_proxy, err_proxy])
        self._port.onmessage = msg_proxy
        self._port.onmessageerror = err_proxy
        self._port.start()

    async def wait_ready(self) -> None:
        """Await the ``__webcompy_ready__`` handshake on the peer port."""
        try:
            await self._ready_future
        except BaseException:
            self._close_sync()
            raise

    @property
    def ready(self) -> bool:
        """Whether the peer ``MessagePort`` is active and ready."""
        return self._ready and not self._closed

    def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None:
        """Send an encoded RPC frame directly over the peer ``MessagePort``.

        Args:
            payload: Encoded JSON frame payload.
            buffers: Binary byte segments transferred zero-copy.

        Raises:
            WebComPyException: If the peer port has already closed.

        """
        if not self.ready:
            raise WebComPyException("Peer worker connection is closed")
        js_buffers = [_bytes_to_arraybuffer(self._js, self._to_js, b) for b in buffers]
        msg_dict: dict[str, Any] = {"type": "wc_rpc", "payload": payload}
        if js_buffers:
            msg_dict["buffers"] = js_buffers
        js_msg = self._to_js(msg_dict, dict_converter=self._js.Object.fromEntries)
        if js_buffers:
            self._port.postMessage(js_msg, self._to_js(js_buffers))
        else:
            self._port.postMessage(js_msg)

    def on_message(self, callback: Callable[[str, tuple[bytes, ...]], None]) -> None:
        """Register the inbound peer message callback and flush buffered frames.

        Args:
            callback: Callable invoked with ``(payload, buffers)``.

        """
        self._on_message_cb = callback
        if self._pending_messages:
            pending = self._pending_messages[:]
            self._pending_messages.clear()
            for payload, buffers in pending:
                callback(payload, buffers)

    def on_error(self, callback: Callable[[Exception], None]) -> None:
        """Register the error callback and flush buffered errors.

        Args:
            callback: Callable invoked when peer transport fails.

        """
        self._on_error_cb = callback
        if self._pending_errors:
            pending = self._pending_errors[:]
            self._pending_errors.clear()
            for error in pending:
                callback(error)

    def _deliver_message(self, payload: str, buffers: tuple[bytes, ...]) -> None:
        if self._closed:
            return
        if self._on_message_cb is not None:
            self._on_message_cb(payload, buffers)
        else:
            self._pending_messages.append((payload, buffers))

    def _deliver_error(self, error: Exception) -> None:
        self._ready = False
        if not self._ready_future.done():
            self._ready_future.set_exception(error)
        if self._closed:
            return
        if self._on_error_cb is not None:
            self._on_error_cb(error)
        else:
            self._pending_errors.append(error)

    def _close_sync(self) -> None:
        if self._closed:
            return
        was_ready = self._ready
        self._closed = True
        self._ready = False
        if not self._ready_future.done():
            self._ready_future.set_exception(WebComPyException("Peer worker connection closed"))
        self._on_message_cb = None
        self._on_error_cb = None
        self._pending_messages.clear()
        self._pending_errors.clear()
        if was_ready:
            with contextlib.suppress(Exception):
                self._port.postMessage(
                    self._to_js({"type": "wc_peer_close"}, dict_converter=self._js.Object.fromEntries)
                )
        with contextlib.suppress(Exception):
            self._port.onmessage = None
            self._port.onmessageerror = None
        with contextlib.suppress(Exception):
            self._port.close()
        for proxy in self._proxies:
            if hasattr(proxy, "destroy"):
                with contextlib.suppress(Exception):
                    proxy.destroy()
        self._proxies.clear()
        if self._lease_id is not None and self._release_cb is not None:
            release_cb, lease_id = self._release_cb, self._lease_id
            self._release_cb = None
            self._lease_id = None
            with contextlib.suppress(Exception):
                release_cb(lease_id)

    async def close(self) -> None:
        """Close the peer ``MessagePort`` and release any dedicated broker lease."""
        self._close_sync()


class _PeerWorkerPort(WorkerPort):
    """Port adapter driving ``_WorkerSession`` spawns over a ``_PeerControlBridge``."""

    def __init__(self, bridge: _PeerControlBridge, *, shared: bool) -> None:
        self._bridge = bridge
        self._shared = shared

    async def spawn(self, worker: WorkerDescriptor) -> WorkerConnection:
        """Spawn a peer connection through the worker control bridge.

        Args:
            worker: Worker descriptor identifying the target worker.

        Returns:
            Connected peer :class:`WorkerConnection`.

        """
        return await self._bridge.request_peer(
            target=worker.name,
            shared=self._shared,
            script=worker.script,
            entrypoint=worker.entrypoint,
            config=worker.config,
            inherit_config=bool(getattr(worker, "inherit_config", True)),
        )

    async def _spawn_dedicated(self, worker: WorkerDescriptor) -> WorkerConnection:
        return await self._bridge.request_peer(
            target=worker.name,
            shared=False,
            script=worker.script,
            entrypoint=worker.entrypoint,
            config=worker.config,
            inherit_config=bool(getattr(worker, "inherit_config", True)),
        )


def _noop_sync() -> None:
    return None


async def _noop_async() -> None:
    return None


def _is_string_descriptor(desc: WorkerDescriptor) -> bool:
    return isinstance(desc, _SynthesizedWorkerDescriptor) and desc.script is None and desc.entrypoint == ""


def _descriptors_conflict(existing: WorkerDescriptor, candidate: WorkerDescriptor) -> bool:
    if _is_string_descriptor(existing) or _is_string_descriptor(candidate):
        return False
    return (existing.script, existing.entrypoint) != (candidate.script, candidate.entrypoint)


class _PeerClientPool:
    """Worker-lifetime pool managing peer ``WorkerClient`` channels and dedicated leases."""

    def __init__(self, self_worker_name: str, bridge: _PeerControlBridge) -> None:
        self.self_worker_name = self_worker_name
        self._bridge = bridge
        self._shared: dict[str, list[Any]] = {}
        self._dedicated: set[_WorkerSession] = set()
        self._closed = False

    def acquire(self, target: str | WebWorker, *, shared: bool = True) -> WorkerClient:
        if isinstance(target, WebWorker):
            target_name = target.name
            descriptor: WorkerDescriptor = target
            registry = target.rpc
        else:
            target_name = target
            descriptor = _SynthesizedWorkerDescriptor(name=target_name)
            registry = ProcedureRegistry()

        if target_name == self.self_worker_name:
            raise WebComPyException(f"Worker {target_name!r} cannot target itself via inject_worker_peer()")

        if self._closed:
            raise WebComPyException("Worker peer pool is closed")

        if shared:
            entry = self._shared.get(target_name)
            if entry is not None:
                existing_desc: WorkerDescriptor = entry[0]
                existing_session: _WorkerSession = entry[1]
                if _descriptors_conflict(existing_desc, descriptor):
                    raise ValueError(f"Conflicting WebWorker declarations registered for peer target {target_name!r}")
                conn = existing_session.connection
                if existing_session.is_closed or (conn is not None and not conn.ready):
                    session = _WorkerSession(port=_PeerWorkerPort(self._bridge, shared=True), worker=descriptor)
                    entry = [descriptor, session]
                    self._shared[target_name] = entry
                else:
                    if isinstance(descriptor, WebWorker) and not isinstance(existing_desc, WebWorker):
                        entry[0] = descriptor
                    session = existing_session
            else:
                session = _WorkerSession(port=_PeerWorkerPort(self._bridge, shared=True), worker=descriptor)
                self._shared[target_name] = [descriptor, session]

            return WorkerClient._from_session(
                session,
                registry,
                release_sync=_noop_sync,
                release_async=_noop_async,
            )

        session = _WorkerSession(
            port=_PeerWorkerPort(self._bridge, shared=False),
            worker=descriptor,
            dedicated=True,
        )
        self._dedicated.add(session)

        def _release_sync() -> None:
            self._dedicated.discard(session)
            session.close_sync()

        async def _release_async() -> None:
            self._dedicated.discard(session)
            await session.close()

        client = WorkerClient._from_session(
            session,
            registry,
            release_sync=_release_sync,
            release_async=_release_async,
        )
        stack = inject(contextlib.AsyncExitStack, default=None)
        if stack is not None:
            stack.push_async_callback(client.close)
        return client

    def close_sync(self) -> None:
        if self._closed:
            return
        self._closed = True
        shared_sessions = [entry[1] for entry in self._shared.values()]
        self._shared.clear()
        dedicated_sessions = list(self._dedicated)
        self._dedicated.clear()
        for session in shared_sessions + dedicated_sessions:
            with contextlib.suppress(Exception):
                session.close_sync()
        with contextlib.suppress(Exception):
            self._bridge.close_sync()


def inject_worker_peer(target: str | WebWorker, *, shared: bool = True) -> WorkerClient:
    """Resolve a :class:`WorkerClient` to a sibling worker from the active DI scope.

    Inside a Web Worker runtime (a :class:`WorkerServer` DI scope), establishes
    a host-brokered direct peer-to-peer ``MessageChannel`` to ``target`` on first
    RPC transmission and pools ``shared=True`` channels for the worker's
    lifetime. Outside worker runtimes inside a ``RenderContext`` or test
    render scope, resolves through ``WORKER_PORT_KEY`` (degrading to a closed
    SSR handle when the port is a non-live no-op port).

    Design peer dependencies as a directed acyclic graph (DAG): direct
    self-targeting fails immediately, and callers should avoid synchronous
    round-trip RPC wait cycles between mutually dependent workers.

    Args:
        target: Target worker name or :class:`WebWorker` declaration.
        shared: When ``True`` (default), share a pooled peer connection per
            target name for the caller worker's lifetime; when ``False``,
            allocate a dedicated target session released on ``close()`` or
            per-call ``AsyncExitStack`` exit.

    Returns:
        A lazy-connecting :class:`WorkerClient` connected to ``target``.

    Raises:
        TypeError: If ``target`` is not a ``str`` or ``WebWorker``, or if
            ``shared`` is not a ``bool``.
        ValueError: If ``target`` is an empty or whitespace-only string, or
            conflicts with an existing pooled declaration for the same name.
        WebComPyException: If worker code attempts to target itself.
        InjectionError: If called outside any active DI scope.

    """
    if isinstance(target, WebWorker):
        validated_target: str | WebWorker = target
    elif isinstance(target, str):
        if not target.strip():
            raise ValueError("inject_worker_peer() target name must be a non-empty string")
        validated_target = target
    else:
        raise TypeError("inject_worker_peer() target must be a non-empty str or WebWorker")
    if not isinstance(shared, bool):
        raise TypeError("inject_worker_peer() shared must be a bool")

    peer_pool = inject(_WORKER_PEER_POOL_KEY, default=None)
    if isinstance(peer_pool, _PeerClientPool):
        try:
            return peer_pool.acquire(validated_target, shared=shared)
        except (ValueError, WebComPyException):
            raise

    try:
        port = inject(WORKER_PORT_KEY)
    except InjectionError:
        raise
    registry = validated_target.rpc if isinstance(validated_target, WebWorker) else ProcedureRegistry()
    if not is_live_client() and getattr(port, "noop", False):
        return WorkerClient._ssr_handle(registry)

    descriptor: WebWorker | WorkerDescriptor
    if isinstance(validated_target, WebWorker):
        descriptor = validated_target
    else:
        app = inject(_APP_KEY, default=None)
        app_workers = getattr(app, "workers", None) if app is not None else None
        resolved = app_workers.get(validated_target) if app_workers is not None else None
        descriptor = resolved if resolved is not None else _SynthesizedWorkerDescriptor(name=validated_target)

    from webcompy.components._hooks import _register_before_destroy_chained
    from webcompy.worker._composable import _WorkerClientPool

    pool = inject(_WORKER_CLIENT_POOL_KEY, default=None)
    if isinstance(pool, _WorkerClientPool):
        try:
            client = pool.acquire_shared(descriptor, port) if shared else pool.acquire_dedicated(descriptor, port)
        except ValueError:
            raise
    else:
        ephemeral = _WorkerClientPool()
        client = ephemeral.acquire_dedicated(descriptor, port)

    _register_before_destroy_chained(client._close_lease)
    if not shared:
        stack = inject(contextlib.AsyncExitStack, default=None)
        if stack is not None:
            stack.push_async_callback(client.close)
    return client


__all__ = [
    "PeerChannelRequest",
    "_PeerClientPool",
    "_PeerControlBridge",
    "_PeerWorkerConnection",
    "_SynthesizedWorkerDescriptor",
    "_descriptors_conflict",
    "_is_string_descriptor",
    "inject_worker_peer",
]
