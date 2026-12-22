"""Worker-thread RPC server loop and direct Pyodide Web Worker entrypoint."""

from __future__ import annotations

import asyncio
import contextlib
import itertools
import sys
from collections.abc import Awaitable, Callable, Coroutine, Mapping, Sequence
from typing import Any

from webcompy.aio._aio import _aio_run_task
from webcompy.di._keys import _WORKER_PEER_POOL_KEY
from webcompy.di._scope import DIScope, _get_app_di_scope, _set_app_di_scope
from webcompy.exception import WebComPyException
from webcompy.ports._worker import WorkerConnection
from webcompy.rpc._dispatch import _classify_stream_call, _StreamCall, dispatch_payload, run_stream_call
from webcompy.rpc._errors import PARSE_ERROR, SERVER_ERROR, RpcError
from webcompy.rpc._stream import STREAM_CANCEL_METHOD, STREAM_DONE_METHOD, STREAM_ERROR_METHOD
from webcompy.utils._environment import IS_WORKER, is_live_client
from webcompy.worker._client import STREAM_ITEM_METHOD
from webcompy.worker._codec import _FrameBuilder, pack_frame, unpack_frame
from webcompy.worker._definition import WebWorker
from webcompy.worker._peer import _is_js_none, _PeerClientPool, _PeerControlBridge, _PeerWorkerConnection

TaskRunner = Callable[[Coroutine[Any, Any, Any]], asyncio.Task[Any] | None]


class WorkerServer:
    """In-worker JSON-RPC dispatcher driving unary, batch, notify, and stream calls.

    Owns a worker-lifetime :class:`~webcompy.di.DIScope`, supports multiple
    multiplexed logical channels via :meth:`attach_channel` and
    :meth:`detach_channel`, and executes each inbound RPC dispatch or stream
    inside an isolated per-call child scope providing
    :class:`contextlib.AsyncExitStack`.

    Args:
        worker: :class:`WebWorker` declaration owning the bound procedures.
        send: Optional callback invoked with ``(serialized_frame, binary_buffers)``
            for channel ``0``. When omitted, attach channels with
            :meth:`attach_channel`.
        task_runner: Optional coroutine scheduler used to run asynchronous
            dispatch and stream tasks. Defaults to the worker task scheduler.
        parent_scope: Optional parent :class:`~webcompy.di.DIScope` inherited by
            this server's worker-lifetime scope.

    Raises:
        TypeError: If ``parent_scope`` is neither ``None`` nor a ``DIScope``.

    """

    def __init__(
        self,
        worker: WebWorker,
        send: Callable[[str, tuple[bytes, ...]], None] | None = None,
        *,
        task_runner: TaskRunner | None = None,
        parent_scope: DIScope | None = None,
    ) -> None:
        if parent_scope is not None and not isinstance(parent_scope, DIScope):
            raise TypeError("parent_scope must be a DIScope or None")
        self._worker = worker
        self._task_runner = task_runner or _aio_run_task
        self._di_scope = parent_scope.create_child() if parent_scope is not None else DIScope()
        self._channels: dict[int, Callable[[str, tuple[bytes, ...]], None]] = {}
        self._channel_counter = itertools.count(1)
        self._zero_used = False
        if send is not None:
            self._channels[0] = send
            self._zero_used = True
        self._stream_tasks: dict[tuple[int, int | str], asyncio.Task[Any]] = {}
        self._dispatch_tasks: set[asyncio.Task[Any]] = set()
        self._close_hooks: list[Callable[[], None]] = []
        self._closed = False

    @property
    def di_scope(self) -> DIScope:
        """Worker-lifetime dependency injection scope for this server."""
        return self._di_scope

    def _add_close_hook(self, hook: Callable[[], None]) -> None:
        if self._closed:
            with contextlib.suppress(Exception):
                hook()
            return
        self._close_hooks.append(hook)

    def attach_channel(self, send: Callable[[str, tuple[bytes, ...]], None]) -> int:
        """Attach an outbound channel sender and return its unique channel ID.

        Channel IDs are strictly monotonic once issued; channel ``0`` is assigned
        only if no initial constructor ``send`` callback was supplied and has not
        yet been issued.

        Args:
            send: Callback invoked with ``(serialized_frame, binary_buffers)``
                to transmit responses back over the attached channel.

        Returns:
            Unique integer identifier assigned to the attached channel.

        Raises:
            WebComPyException: If the server has already closed.

        """
        if self._closed:
            raise WebComPyException("WorkerServer is closed")
        if not self._zero_used and 0 not in self._channels:
            channel_id = 0
            self._zero_used = True
        else:
            channel_id = next(self._channel_counter)
        self._channels[channel_id] = send
        return channel_id

    def detach_channel(self, channel_id: int) -> None:
        """Detach a channel and cancel active streams owned by that channel.

        Args:
            channel_id: Channel identifier previously returned by
                :meth:`attach_channel` or ``0`` for the primary channel.

        """
        self._channels.pop(channel_id, None)
        keys = [key for key in self._stream_tasks if key[0] == channel_id]
        for key in keys:
            task = self._stream_tasks.pop(key, None)
            if task is not None:
                task.cancel()

    def _send_to_channel(self, channel_id: int, raw_frame: str, buffers: tuple[bytes, ...]) -> None:
        if self._closed:
            return
        sender = self._channels.get(channel_id)
        if sender is not None:
            sender(raw_frame, buffers)

    def _schedule(self, coro: Coroutine[Any, Any, Any]) -> asyncio.Task[Any] | None:
        if self._closed:
            coro.close()
            return None
        task = self._task_runner(coro)
        if task is None:
            coro.close()
            return None
        return task

    def handle_message(
        self,
        raw_frame: str,
        buffers: Sequence[bytes] = (),
        *,
        channel_id: int = 0,
    ) -> None:
        """Decode and dispatch an inbound frame arriving on ``channel_id``.

        Args:
            raw_frame: JSON-serialized outer frame carrying ``"rpc"`` and optional
                ``"bin"`` pointers.
            buffers: Ordered sequence of transferred binary buffers.
            channel_id: Logical channel identifier that received the frame.

        """
        if self._closed or channel_id not in self._channels:
            return
        try:
            payload = unpack_frame(raw_frame, buffers)
        except Exception as err:
            raw_err, out_bufs = pack_frame(
                {
                    "jsonrpc": "2.0",
                    "error": {"code": PARSE_ERROR, "message": f"Parse error: {err}"},
                    "id": None,
                }
            )
            self._send_to_channel(channel_id, raw_err, out_bufs)
            return

        if isinstance(payload, dict) and payload.get("method") == STREAM_CANCEL_METHOD and "id" not in payload:
            params = payload.get("params")
            if isinstance(params, dict) and "id" in params:
                cancel_id = params["id"]
                if isinstance(cancel_id, (int, str)) and not isinstance(cancel_id, bool):
                    task = self._stream_tasks.pop((channel_id, cancel_id), None)
                    if task is not None:
                        task.cancel()
            return

        classified = _classify_stream_call(payload, self._worker.rpc)
        if isinstance(classified, _StreamCall):
            stream_key = (channel_id, classified.req_id)
            stream_task = self._schedule(self._run_stream(classified, channel_id))
            if stream_task is not None:
                self._stream_tasks[stream_key] = stream_task
                stream_task.add_done_callback(
                    lambda _t, _tasks=self._stream_tasks, _key=stream_key: (
                        _tasks.pop(_key, None) if _tasks.get(_key) is _t else None
                    )
                )
            return
        if isinstance(classified, dict):
            raw_err, out_bufs = pack_frame(classified)
            self._send_to_channel(channel_id, raw_err, out_bufs)
            return

        dispatch_task = self._schedule(self._run_dispatch(payload, channel_id))
        if dispatch_task is not None:
            self._dispatch_tasks.add(dispatch_task)
            dispatch_task.add_done_callback(self._dispatch_tasks.discard)

    async def _run_dispatch(self, payload: Any, channel_id: int) -> None:
        if self._closed or self._di_scope._disposed:
            return
        call_scope = self._di_scope.create_child()
        try:
            with call_scope:
                async with contextlib.AsyncExitStack() as stack:
                    call_scope.provide(contextlib.AsyncExitStack, stack)
                    builder = _FrameBuilder()
                    response = await dispatch_payload(payload, self._worker.rpc, result_encoder=builder.encode_value)
                    if response is None or self._closed:
                        return
                    raw, bufs = builder.finalize(response)
                    self._send_to_channel(channel_id, raw, bufs)
        finally:
            call_scope.dispose()

    async def _run_stream(self, call: _StreamCall, channel_id: int) -> None:
        if self._closed or self._di_scope._disposed:
            return
        call_scope = self._di_scope.create_child()
        try:
            with call_scope:
                async with contextlib.AsyncExitStack() as stack:
                    call_scope.provide(contextlib.AsyncExitStack, stack)
                    current_builder: list[_FrameBuilder] = []

                    def _item_encoder(value: Any, type_handlers: Any) -> tuple[Any, dict[str, str] | None]:
                        builder = _FrameBuilder()
                        current_builder[:] = [builder]
                        return builder.encode_value(value, type_handlers)

                    def _on_item(json_data: Any, meta: dict[str, str] | None) -> None:
                        if self._closed:
                            return
                        builder = current_builder[0] if current_builder else _FrameBuilder()
                        current_builder.clear()
                        params: dict[str, Any] = {"id": call.req_id, "data": json_data}
                        if meta:
                            params["meta"] = meta
                        raw, bufs = builder.finalize({"jsonrpc": "2.0", "method": STREAM_ITEM_METHOD, "params": params})
                        self._send_to_channel(channel_id, raw, bufs)

                    def _on_done() -> None:
                        if self._closed:
                            return
                        raw, bufs = pack_frame(
                            {"jsonrpc": "2.0", "method": STREAM_DONE_METHOD, "params": {"id": call.req_id}}
                        )
                        self._send_to_channel(channel_id, raw, bufs)

                    def _on_error(code: int, message: str, data: Any, is_rpc_error: bool) -> None:
                        if self._closed:
                            return
                        params: dict[str, Any] = {"id": call.req_id, "code": code, "message": message}
                        if is_rpc_error:
                            params["data"] = data
                        raw, bufs = pack_frame({"jsonrpc": "2.0", "method": STREAM_ERROR_METHOD, "params": params})
                        self._send_to_channel(channel_id, raw, bufs)

                    await run_stream_call(
                        call,
                        self._worker.rpc,
                        on_item=_on_item,
                        on_done=_on_done,
                        on_error=_on_error,
                        item_encoder=_item_encoder,
                    )
        finally:
            call_scope.dispose()

    def close(self) -> None:
        """Close all attached channels, cancel active tasks, and dispose the worker DI scope."""
        if self._closed:
            return
        self._closed = True
        self._channels.clear()
        for task in list(self._stream_tasks.values()):
            task.cancel()
        self._stream_tasks.clear()
        for task in list(self._dispatch_tasks):
            task.cancel()
        self._dispatch_tasks.clear()
        if not self._di_scope._disposed:
            peer_pool = self._di_scope.inject(_WORKER_PEER_POOL_KEY, default=None)
            if peer_pool is not None and hasattr(peer_pool, "close_sync"):
                with contextlib.suppress(Exception):
                    peer_pool.close_sync()
        hooks = self._close_hooks[:]
        self._close_hooks.clear()
        for hook in hooks:
            with contextlib.suppress(Exception):
                hook()
        self._di_scope.dispose()


def _worker_bytes_to_arraybuffer(js_mod: Any, to_js: Any, buf: bytes) -> Any:
    u8 = js_mod.Uint8Array.new(to_js(buf))
    ab = u8.buffer
    byte_offset = int(getattr(u8, "byteOffset", 0))
    byte_length = int(getattr(u8, "byteLength", len(buf)))
    total_length = int(getattr(ab, "byteLength", byte_length))
    if byte_offset != 0 or total_length != byte_length:
        return ab.slice(byte_offset, byte_offset + byte_length)
    return ab


def _worker_arraybuffers_to_bytes(js_mod: Any, raw_buffers: Any) -> tuple[bytes, ...]:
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


def _post_rpc_frame(
    js_mod: Any,
    to_js: Any,
    target_port: Any,
    raw_frame: str,
    buffers: tuple[bytes, ...],
) -> None:
    js_buffers = [_worker_bytes_to_arraybuffer(js_mod, to_js, b) for b in buffers]
    msg_dict: dict[str, Any] = {"type": "wc_rpc", "payload": raw_frame}
    if js_buffers:
        msg_dict["buffers"] = js_buffers
    js_msg = to_js(msg_dict, dict_converter=js_mod.Object.fromEntries)
    if js_buffers:
        target_port.postMessage(js_msg, to_js(js_buffers))
    else:
        target_port.postMessage(js_msg)


def run_worker(worker: WebWorker, *, parent_scope: DIScope | None = None) -> WorkerServer:
    """Bind ``worker`` to the active browser Web Worker ``MessageChannel`` loop.

    Must be invoked inside a browser Web Worker runtime (``IS_WORKER == True``).
    When booted by WebComPy's TypeScript worker host
    (``globalThis.__webcompy_worker_host__``), attaches directly to its
    ``controlPort`` and posts ``{"type": "__webcompy_ready__"}``. Otherwise
    falls back to listening on ``polyscript.xworker.onmessage`` for legacy
    ``"wc_init"`` handshakes.

    Args:
        worker: :class:`WebWorker` instance declaring bound handlers.
        parent_scope: Optional parent :class:`~webcompy.di.DIScope` inherited by
            ``server.di_scope``.

    Returns:
        Active :class:`WorkerServer` serving inbound messages on attached
        channels.

    Raises:
        WebComPyException: If called outside a browser Web Worker environment.
        TypeError: If ``parent_scope`` is neither ``None`` nor a ``DIScope``.

    """
    if not IS_WORKER:
        raise WebComPyException("run_worker() can only be called inside a browser Web Worker")
    if parent_scope is not None and not isinstance(parent_scope, DIScope):
        raise TypeError("parent_scope must be a DIScope or None")

    import js  # type: ignore[import-not-found]
    from pyodide.ffi import create_proxy, to_js  # type: ignore[import-not-found]

    active_port: Any = None
    proxies: list[Any] = []
    attached_peers: dict[int, tuple[Any, int, list[Any]]] = {}

    def _send(raw_frame: str, buffers: tuple[bytes, ...]) -> None:
        if active_port is None:
            return
        _post_rpc_frame(js, to_js, active_port, raw_frame, buffers)

    server = WorkerServer(worker, _send, parent_scope=parent_scope)

    class _BrowserPeerBridge(_PeerControlBridge):
        def __init__(self) -> None:
            self._req_counter = itertools.count(1)
            self._pending: dict[int, asyncio.Future[tuple[Any, str | None]]] = {}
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
            if self._closed or server._closed or active_port is None:
                raise RpcError(SERVER_ERROR, "Worker control channel is not active")
            loop = asyncio.get_running_loop()
            req_id = next(self._req_counter)
            fut: asyncio.Future[tuple[Any, str | None]] = loop.create_future()
            self._pending[req_id] = fut
            try:
                active_port.postMessage(
                    to_js(
                        {
                            "type": "wc_peer_request",
                            "req_id": req_id,
                            "target": target,
                            "shared": shared,
                            "script": script,
                            "entrypoint": entrypoint,
                            "config": dict(config) if config is not None else None,
                            "inherit_config": inherit_config,
                        },
                        dict_converter=js.Object.fromEntries,
                    )
                )
                port1, lease_id = await fut
            finally:
                self._pending.pop(req_id, None)
            conn = _PeerWorkerConnection(
                js_mod=js,
                to_js=to_js,
                create_proxy=create_proxy,
                port=port1,
                lease_id=lease_id,
                release_cb=self.release_peer,
            )
            await conn.wait_ready()
            return conn

        def on_peer_ready(self, req_id: int, port: Any, lease_id: str | None) -> None:
            fut = self._pending.pop(req_id, None)
            if fut is not None and not fut.done():
                fut.set_result((port, lease_id))
            else:
                with contextlib.suppress(Exception):
                    port.postMessage(
                        to_js({"type": "wc_peer_close"}, dict_converter=js.Object.fromEntries),
                    )
                with contextlib.suppress(Exception):
                    port.close()
                if lease_id is not None:
                    self.release_peer(lease_id)

        def on_peer_error(self, req_id: int, error: str) -> None:
            fut = self._pending.pop(req_id, None)
            if fut is not None and not fut.done():
                fut.set_exception(RpcError(SERVER_ERROR, error))

        def release_peer(self, lease_id: str) -> None:
            if self._closed or server._closed or active_port is None:
                return
            with contextlib.suppress(Exception):
                active_port.postMessage(
                    to_js({"type": "wc_peer_release", "lease_id": lease_id}, dict_converter=js.Object.fromEntries)
                )

        def close_sync(self) -> None:
            if self._closed:
                return
            self._closed = True
            pending = list(self._pending.values())
            self._pending.clear()
            err = RpcError(SERVER_ERROR, "Worker peer bridge closed")
            for fut in pending:
                if not fut.done():
                    fut.set_exception(err)

    bridge = _BrowserPeerBridge()
    peer_pool = _PeerClientPool(worker.name, bridge)
    server.di_scope.provide(_WORKER_PEER_POOL_KEY, peer_pool)

    from webcompy.ports._keys import INDEXED_DB_PORT_KEY

    def _make_indexed_db_port() -> Any:
        from webcompy.ports._browser._indexed_db import BrowserIndexedDBPort

        port = BrowserIndexedDBPort()
        server._add_close_hook(port.close)
        return port

    server.di_scope.provide(INDEXED_DB_PORT_KEY, _make_indexed_db_port)

    installed_app_scope = False
    prev_app_scope: DIScope | None = None
    if not is_live_client():
        prev_app_scope = _get_app_di_scope()
        _set_app_di_scope(server.di_scope)
        installed_app_scope = True

    def _cleanup_peer_port(peer_key: int, *, notify_remote: bool = False) -> None:
        entry = attached_peers.pop(peer_key, None)
        if entry is None:
            return
        peer_port, channel_id, peer_proxies = entry
        server.detach_channel(channel_id)
        if notify_remote:
            with contextlib.suppress(Exception):
                peer_port.postMessage(
                    to_js(
                        {"type": "wc_error", "error": "Peer worker closed"},
                        dict_converter=js.Object.fromEntries,
                    )
                )
        with contextlib.suppress(Exception):
            peer_port.onmessage = None
            peer_port.onmessageerror = None
        with contextlib.suppress(Exception):
            peer_port.close()
        for proxy in peer_proxies:
            if hasattr(proxy, "destroy"):
                with contextlib.suppress(Exception):
                    proxy.destroy()
        peer_proxies.clear()

    def _attach_peer_port(event: Any) -> None:
        ports = getattr(event, "ports", None)
        if not ports or int(ports.length) < 1:
            return
        peer_port = ports[0]
        if server._closed:
            with contextlib.suppress(Exception):
                peer_port.close()
            return
        peer_key = id(peer_port)
        peer_proxies: list[Any] = []

        def _send_peer(raw_frame: str, buffers: tuple[bytes, ...]) -> None:
            if peer_key not in attached_peers or server._closed:
                return
            _post_rpc_frame(js, to_js, peer_port, raw_frame, buffers)

        channel_id = server.attach_channel(_send_peer)
        attached_peers[peer_key] = (peer_port, channel_id, peer_proxies)

        def _on_peer_message(ev: Any) -> None:
            ev_data = ev.data
            ev_type = getattr(ev_data, "type", None)
            if ev_type == "wc_rpc":
                payload = str(getattr(ev_data, "payload", ""))
                buffers = _worker_arraybuffers_to_bytes(js, getattr(ev_data, "buffers", None))
                server.handle_message(payload, buffers, channel_id=channel_id)
            elif ev_type == "wc_peer_close":
                _cleanup_peer_port(peer_key)

        def _on_peer_error(_ev: Any) -> None:
            _cleanup_peer_port(peer_key)

        msg_proxy = create_proxy(_on_peer_message)
        err_proxy = create_proxy(_on_peer_error)
        peer_proxies.extend([msg_proxy, err_proxy])
        peer_port.onmessage = msg_proxy
        peer_port.onmessageerror = err_proxy
        peer_port.start()
        peer_port.postMessage(
            to_js({"type": "__webcompy_ready__"}, dict_converter=js.Object.fromEntries),
        )

    def _on_port_message(event: Any) -> None:
        data = event.data
        msg_type = getattr(data, "type", None)
        if msg_type == "wc_rpc":
            payload = str(getattr(data, "payload", ""))
            buffers = _worker_arraybuffers_to_bytes(js, getattr(data, "buffers", None))
            server.handle_message(payload, buffers)
            return
        if msg_type == "wc_peer_attach":
            _attach_peer_port(event)
            return
        if msg_type == "wc_peer_ready":
            raw_req_id = getattr(data, "req_id", None)
            if isinstance(raw_req_id, bool) or not isinstance(raw_req_id, int):
                return
            ports = getattr(event, "ports", None)
            if not ports or int(ports.length) < 1:
                bridge.on_peer_error(raw_req_id, "Missing MessagePort in wc_peer_ready")
                return
            raw_lease = getattr(data, "lease_id", None)
            lease_id = raw_lease if isinstance(raw_lease, str) and raw_lease else None
            bridge.on_peer_ready(raw_req_id, ports[0], lease_id)
            return
        if msg_type == "wc_peer_error":
            raw_req_id = getattr(data, "req_id", None)
            if isinstance(raw_req_id, bool) or not isinstance(raw_req_id, int):
                return
            err_msg = str(getattr(data, "error", "Peer channel error"))
            bridge.on_peer_error(raw_req_id, err_msg)

    def _on_init(event: Any) -> None:
        nonlocal active_port
        data = event.data
        msg_type = getattr(data, "type", None)
        if msg_type == "wc_peer_attach":
            _attach_peer_port(event)
            return
        if msg_type != "wc_init":
            return
        ports = getattr(event, "ports", None)
        if not ports or int(ports.length) < 1:
            return
        active_port = ports[0]
        port_proxy = create_proxy(_on_port_message)
        proxies.append(port_proxy)
        active_port.onmessage = port_proxy
        active_port.start()
        active_port.postMessage(
            to_js({"type": "__webcompy_ready__"}, dict_converter=js.Object.fromEntries),
        )

    worker_host = getattr(js, "__webcompy_worker_host__", None)
    xworker: Any = None

    def _teardown() -> None:
        nonlocal active_port
        for peer_key in list(attached_peers):
            _cleanup_peer_port(peer_key, notify_remote=True)
        port = active_port
        active_port = None
        if port is not None:
            with contextlib.suppress(Exception):
                port.onmessage = None
                port.onmessageerror = None
            with contextlib.suppress(Exception):
                port.close()
        if xworker is not None:
            with contextlib.suppress(Exception):
                xworker.onmessage = None
        for proxy in proxies:
            if hasattr(proxy, "destroy"):
                with contextlib.suppress(Exception):
                    proxy.destroy()
        proxies.clear()
        if installed_app_scope:
            _set_app_di_scope(prev_app_scope)

    server._add_close_hook(_teardown)

    if worker_host is not None:
        control_port = getattr(worker_host, "controlPort", None)
        if control_port is None:
            raise WebComPyException("globalThis.__webcompy_worker_host__ is missing controlPort")
        active_port = control_port
        port_proxy = create_proxy(_on_port_message)
        proxies.append(port_proxy)
        active_port.onmessage = port_proxy
        active_port.start()
        active_port.postMessage(
            to_js({"type": "__webcompy_ready__"}, dict_converter=js.Object.fromEntries),
        )
        return server

    from polyscript import xworker as _legacy_xworker  # type: ignore[import-not-found]

    xworker = _legacy_xworker
    init_proxy = create_proxy(_on_init)
    proxies.append(init_proxy)
    xworker.onmessage = init_proxy
    main_mod = sys.modules.get("__main__")
    if main_mod is not None and getattr(main_mod, "xworker", None) is None:
        main_mod.xworker = xworker  # type: ignore[attr-defined]
    return server
