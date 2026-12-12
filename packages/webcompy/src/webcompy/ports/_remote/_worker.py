"""Worker-to-worker and App-Worker brokered ``WorkerPort`` over ``wc_peer_*``."""

from __future__ import annotations

import asyncio
import contextlib
import itertools
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any

from webcompy.exception import WebComPyException
from webcompy.ports._worker import PeerChannelRequest, WorkerConnection, WorkerDescriptor, WorkerPort

if TYPE_CHECKING:
    from webcompy.ports._remote._transport import RemoteTransport


def _is_js_none(js_mod: Any, value: Any) -> bool:
    if value is None:
        return True
    pyscript = getattr(js_mod, "pyscript", None)
    ffi = getattr(pyscript, "ffi", None) if pyscript is not None else None
    is_none_fn = getattr(ffi, "is_none", None)
    if callable(is_none_fn):
        return bool(is_none_fn(value))
    undef = getattr(js_mod, "undefined", None)
    return undef is not None and value is undef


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


class BrokeredWorkerConnection(WorkerConnection):
    """Brokered ``WorkerConnection`` over a transferred peer ``MessagePort``.

    Args:
        port: Transferred browser ``MessagePort`` returned by ``wc_peer_ready``.
        lease_id: Optional dedicated lease identifier released on close.
        release_cb: Callback notifying the broker when ``lease_id`` closes.
        js_mod: Optional JS global namespace override.
        to_js: Optional ``to_js`` conversion helper override.
        create_proxy: Optional ``create_proxy`` callable override.

    """

    def __init__(
        self,
        port: Any,
        *,
        lease_id: str | None = None,
        release_cb: Callable[[str], None] | None = None,
        js_mod: Any = None,
        to_js: Any = None,
        create_proxy: Any = None,
    ) -> None:
        if js_mod is None:
            import js as _js  # type: ignore[import-not-found]

            js_mod = _js
        if to_js is None or create_proxy is None:
            from pyodide.ffi import create_proxy as _create_proxy  # type: ignore[import-not-found]
            from pyodide.ffi import to_js as _to_js  # type: ignore[import-not-found]

            if to_js is None:
                to_js = _to_js
            if create_proxy is None:
                create_proxy = _create_proxy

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
            data = getattr(event, "data", None)
            msg_type = getattr(data, "type", None)
            if msg_type is None and isinstance(data, dict):
                msg_type = data.get("type")
            if msg_type == "__webcompy_ready__":
                if not self._closed:
                    self._ready = True
                if not self._ready_future.done():
                    self._ready_future.set_result(None)
                return
            if msg_type == "wc_error":
                raw_err = (
                    data.get("error", "Brokered worker runtime error")
                    if isinstance(data, dict)
                    else getattr(data, "error", "Brokered worker runtime error")
                )
                self._deliver_error(WebComPyException(str(raw_err)))
                return
            if msg_type == "wc_rpc":
                if isinstance(data, dict):
                    payload = str(data.get("payload", ""))
                    raw_bufs = data.get("buffers")
                else:
                    payload = str(getattr(data, "payload", ""))
                    raw_bufs = getattr(data, "buffers", None)
                buffers = _arraybuffers_to_bytes(self._js, raw_bufs)
                self._deliver_message(payload, buffers)

        def _on_message_error(_event: Any) -> None:
            self._deliver_error(WebComPyException("Brokered worker message serialization error"))

        msg_proxy = create_proxy(_on_port_message)
        err_proxy = create_proxy(_on_message_error)
        self._proxies.extend([msg_proxy, err_proxy])
        self._port.onmessage = msg_proxy
        self._port.onmessageerror = err_proxy
        start = getattr(self._port, "start", None)
        if callable(start):
            start()

    async def wait_ready(self) -> None:
        """Await the initial ``__webcompy_ready__`` handshake on the peer port.

        Raises:
            BaseException: Propagates transport errors or task cancellation after
                cleaning up local port handles and dedicated leases.

        """
        try:
            await self._ready_future
        except BaseException:
            self._close_sync()
            raise

    @property
    def ready(self) -> bool:
        """Whether the brokered peer channel is open and ready."""
        return self._ready and not self._closed

    def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None:
        """Send an RPC frame and transferable binary buffers directly over the peer port.

        Args:
            payload: Encoded JSON frame payload.
            buffers: Binary byte segments transferred zero-copy.

        Raises:
            WebComPyException: If the peer connection is closed or not ready.

        """
        if not self.ready:
            raise WebComPyException("Brokered worker connection is closed")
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
        """Register the inbound frame callback and flush buffered messages.

        Args:
            callback: Callable receiving ``(payload, buffers)`` tuples.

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
            callback: Callable receiving connection errors.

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
        self._closed = True
        self._ready = False
        if not self._ready_future.done():
            self._ready_future.set_exception(WebComPyException("Brokered worker connection closed"))
        self._on_message_cb = None
        self._on_error_cb = None
        self._pending_messages.clear()
        self._pending_errors.clear()
        with contextlib.suppress(Exception):
            self._port.postMessage(
                self._to_js({"type": "wc_peer_close"}, dict_converter=self._js.Object.fromEntries),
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


class _LeaseWrappedWorkerConnection(WorkerConnection):
    """Wrap a host-supplied ``WorkerConnection`` with broker ``wc_peer_release`` hooks."""

    def __init__(
        self,
        inner: WorkerConnection,
        *,
        lease_id: str | None = None,
        release_cb: Callable[[str], None] | None = None,
    ) -> None:
        self._inner = inner
        self._lease_id = lease_id
        self._release_cb = release_cb
        self._closed = False

    @property
    def noop(self) -> bool:
        return self._inner.noop

    @property
    def ready(self) -> bool:
        return not self._closed and self._inner.ready

    def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None:
        self._inner.send(payload, buffers)

    def on_message(self, callback: Callable[[str, tuple[bytes, ...]], None]) -> None:
        self._inner.on_message(callback)

    def on_error(self, callback: Callable[[Exception], None]) -> None:
        self._inner.on_error(callback)

    def on_peer_request(self, handler: Callable[[PeerChannelRequest], None]) -> None:
        self._inner.on_peer_request(handler)

    def on_peer_release(self, handler: Callable[[str], None]) -> None:
        self._inner.on_peer_release(handler)

    def reject_peer_request(self, req_id: int, error: str) -> None:
        self._inner.reject_peer_request(req_id, error)

    def _release_lease(self) -> None:
        if self._lease_id is not None and self._release_cb is not None:
            release_cb, lease_id = self._release_cb, self._lease_id
            self._release_cb = None
            self._lease_id = None
            with contextlib.suppress(Exception):
                release_cb(lease_id)

    def _close_sync(self) -> None:
        if self._closed:
            return
        self._closed = True
        with contextlib.suppress(Exception):
            self._inner._close_sync()
        self._release_lease()

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        with contextlib.suppress(Exception):
            await self._inner.close()
        self._release_lease()


class BrokeredWorkerPort(WorkerPort):
    """``WorkerPort`` brokering worker channels via ``wc_peer_*`` envelopes.

    Intended for ``WorkerAppRenderContext`` inside an App Worker or CPython
    in-memory test harness, allowing components using ``use_worker()`` to
    share workers directly over transferred ``MessagePort`` links without
    proxying RPC payloads through the main thread.

    Args:
        transport: :class:`RemoteTransport` carrying ``wc_peer_*`` control frames.
        js_mod: Optional JS module override passed to :class:`BrokeredWorkerConnection`.
        to_js: Optional ``to_js`` helper override.
        create_proxy: Optional ``create_proxy`` callable override.

    """

    noop: bool = False

    def __init__(
        self,
        transport: RemoteTransport,
        *,
        js_mod: Any = None,
        to_js: Any = None,
        create_proxy: Any = None,
    ) -> None:
        self._transport = transport
        self._js_mod = js_mod
        self._to_js = to_js
        self._create_proxy = create_proxy
        self._req_counter = itertools.count(1)
        self._pending: dict[int, asyncio.Future[tuple[Any, str | None]]] = {}
        self._closed = False
        self._unsub = transport.on_control(self._on_control)

    def _resolve_ffi_mods(self) -> tuple[Any, Any, Any]:
        js_mod = self._js_mod or getattr(self._transport, "_js", None)
        to_js = self._to_js or getattr(self._transport, "_to_js", None)
        create_proxy = self._create_proxy
        return js_mod, to_js, create_proxy

    def _release_lease(self, lease_id: str) -> None:
        if self._closed:
            return
        with contextlib.suppress(Exception):
            self._transport.send_control({"type": "wc_peer_release", "lease_id": lease_id})

    def _on_control(self, msg: dict[str, Any], transferred: Any) -> None:
        msg_type = msg.get("type")
        if msg_type == "wc_peer_ready":
            raw_req_id = msg.get("req_id")
            if isinstance(raw_req_id, bool) or not isinstance(raw_req_id, int):
                return
            raw_lease = msg.get("lease_id")
            lease_id = raw_lease if isinstance(raw_lease, str) and raw_lease else None
            fut = self._pending.pop(raw_req_id, None)
            if fut is not None and not fut.done():
                if transferred is None:
                    fut.set_exception(WebComPyException("Missing endpoint in wc_peer_ready"))
                    if lease_id is not None:
                        self._release_lease(lease_id)
                else:
                    fut.set_result((transferred, lease_id))
            else:
                if isinstance(transferred, WorkerConnection):
                    with contextlib.suppress(Exception):
                        transferred._close_sync()
                elif transferred is not None:
                    js_mod, to_js, _ = self._resolve_ffi_mods()
                    with contextlib.suppress(Exception):
                        if js_mod is not None and to_js is not None:
                            transferred.postMessage(
                                to_js({"type": "wc_peer_close"}, dict_converter=js_mod.Object.fromEntries)
                            )
                        else:
                            transferred.postMessage({"type": "wc_peer_close"})
                    with contextlib.suppress(Exception):
                        transferred.close()
                if lease_id is not None:
                    self._release_lease(lease_id)
            return

        if msg_type == "wc_peer_error":
            raw_req_id = msg.get("req_id")
            if isinstance(raw_req_id, bool) or not isinstance(raw_req_id, int):
                return
            fut = self._pending.pop(raw_req_id, None)
            if fut is not None and not fut.done():
                fut.set_exception(WebComPyException(str(msg.get("error", "Worker peer broker error"))))

    async def spawn(self, worker: WorkerDescriptor) -> WorkerConnection:
        """Request a pooled peer channel to ``worker`` via the host broker.

        Args:
            worker: Worker descriptor identifying target identity and config.

        Returns:
            Connected :class:`WorkerConnection` directly linked to ``worker``.

        """
        return await self._spawn_impl(worker, shared=True)

    async def _spawn_dedicated(self, worker: WorkerDescriptor) -> WorkerConnection:
        return await self._spawn_impl(worker, shared=False)

    async def _spawn_impl(self, worker: WorkerDescriptor, *, shared: bool) -> WorkerConnection:
        if self._closed:
            raise WebComPyException("BrokeredWorkerPort is closed")
        loop = asyncio.get_running_loop()
        req_id = next(self._req_counter)
        fut: asyncio.Future[tuple[Any, str | None]] = loop.create_future()
        self._pending[req_id] = fut
        try:
            self._transport.send_control(
                {
                    "type": "wc_peer_request",
                    "req_id": req_id,
                    "target": worker.name,
                    "shared": shared,
                    "script": worker.script,
                    "entrypoint": worker.entrypoint,
                    "config": dict(worker.config) if worker.config is not None else None,
                    "inherit_config": bool(getattr(worker, "inherit_config", True)),
                }
            )
            endpoint, lease_id = await fut
        finally:
            self._pending.pop(req_id, None)

        if isinstance(endpoint, WorkerConnection):
            return _LeaseWrappedWorkerConnection(
                endpoint,
                lease_id=lease_id,
                release_cb=self._release_lease,
            )

        js_mod, to_js, create_proxy = self._resolve_ffi_mods()
        conn = BrokeredWorkerConnection(
            endpoint,
            lease_id=lease_id,
            release_cb=self._release_lease,
            js_mod=js_mod,
            to_js=to_js,
            create_proxy=create_proxy,
        )
        await conn.wait_ready()
        return conn

    def close_sync(self) -> None:
        """Detach transport listeners and cancel any pending peer requests."""
        if self._closed:
            return
        self._closed = True
        with contextlib.suppress(Exception):
            self._unsub()
        pending = list(self._pending.values())
        self._pending.clear()
        err = WebComPyException("BrokeredWorkerPort closed")
        for fut in pending:
            if not fut.done():
                fut.set_exception(err)
