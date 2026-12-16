"""WebSocket endpoint for JSON-RPC with subscriptions and streaming."""

from __future__ import annotations

import json
from collections.abc import Sequence

from webcompy.di._scope import DIScope
from webcompy.rpc._binary_codec import WcpbDecodeError, _FrameBuilder, decode_wcpb
from webcompy.rpc._context import RpcRequestContext, RpcResponseMeta
from webcompy.rpc._dispatch import _classify_stream_call, _error_body
from webcompy.rpc._errors import PARSE_ERROR
from webcompy.rpc._registry import ProcedureRegistry
from webcompy.rpc._stream import STREAM_CANCEL_METHOD
from webcompy_server._plugin import ServerPluginRunner, ServerRpcMiddleware
from webcompy_server.rpc._dispatcher import (
    _make_entry_executor,
    build_rpc_request_context_from_scope,
    dispatch_payload,
)
from webcompy_server.rpc._streams import StreamCallHub
from webcompy_server.rpc._subscriptions import SubscriptionHub

CLOSE_METHOD = "_webcompy.close"
SUBSCRIBE_METHOD = "_webcompy.subscribe"
UNSUBSCRIBE_METHOD = "_webcompy.unsubscribe"
PING_METHOD = "_webcompy.ping"
PONG_METHOD = "_webcompy.pong"


def create_rpc_ws_endpoint(
    registry: ProcedureRegistry,
    *,
    parent_scope: DIScope | None = None,
    middlewares: Sequence[ServerRpcMiddleware] = (),
    plugin_runner: ServerPluginRunner | None = None,
):
    """Return the JSON-RPC WebSocket endpoint handler for ``registry``.

    The endpoint accepts a WebSocket, feeds each incoming text or ``WCPB``
    binary frame through the shared transport-neutral dispatch core
    (``dispatch_payload``) and writes each response back as a text or WCPB
    binary frame via a per-connection send queue (single FIFO path guarantees
    response → replay → live ordering for subscriptions). Reserved
    ``_webcompy.*`` methods are handled here: ping is answered with pong,
    close closes the socket with code 1011 so the client reconnect loop
    engages, subscribe/unsubscribe drive the subscription hub, and
    stream-cancel stops a per-call stream. Single ``"stream": true`` calls to
    streaming procedures are answered with a ``stream_id`` and streamed by
    the ``StreamCallHub``. Starlette is imported lazily so this module stays
    importable outside a Starlette context.

    Args:
        registry: Procedure registry serving the dispatched calls and
            backing the subscription/stream hubs.
        parent_scope: Optional server-lifetime ``DIScope`` parent for
            connection and per-operation child scopes.
        middlewares: Optional ordered sequence of :class:`ServerRpcMiddleware`
            callables wrapping dispatched RPC calls.
        plugin_runner: Optional :class:`ServerPluginRunner` supplying
            ``server_scope``, plugin middlewares, and lazy startup.

    Returns:
        The async Starlette WebSocket endpoint handler for ``registry``.

    """
    from starlette.websockets import WebSocket, WebSocketDisconnect

    explicit_middlewares = tuple(middlewares)
    hub = SubscriptionHub(registry, parent_scope=parent_scope, middlewares=explicit_middlewares)
    stream_hub = StreamCallHub(registry, middlewares=explicit_middlewares)

    async def endpoint(websocket: WebSocket) -> None:
        if plugin_runner is not None:
            await plugin_runner.ensure_started()
        effective_parent = parent_scope or (plugin_runner.server_scope if plugin_runner is not None else None)
        plugin_mws = plugin_runner.collect_middlewares() if plugin_runner is not None else ()
        effective_middlewares = (*plugin_mws, *explicit_middlewares)

        if effective_parent is not None and (hub._parent_scope is None or hub._parent_scope._disposed):
            hub._parent_scope = effective_parent
        hub._middlewares = effective_middlewares

        await websocket.accept()
        req_ctx = build_rpc_request_context_from_scope(websocket.scope, transport="ws")
        res_meta = RpcResponseMeta("ws")
        conn_scope = effective_parent.create_child() if effective_parent is not None else DIScope()
        conn_scope.provide(RpcRequestContext, req_ctx)
        conn_scope.provide(RpcResponseMeta, res_meta)
        conn = hub.attach(
            websocket,
            conn_scope=conn_scope,
            request_context=req_ctx,
            response_meta=res_meta,
        )
        entry_executor = _make_entry_executor(conn_scope, req_ctx, res_meta, effective_middlewares)
        try:
            while True:
                message = await websocket.receive()
                if message["type"] != "websocket.receive":
                    break
                raw_bytes = message.get("bytes")
                text = message.get("text")
                try:
                    if raw_bytes is not None:
                        payload = decode_wcpb(raw_bytes)
                    elif text is not None:
                        payload = json.loads(text)
                    else:
                        continue
                except (WcpbDecodeError, json.JSONDecodeError, UnicodeDecodeError, ValueError):
                    conn.send(_error_body(None, PARSE_ERROR, "Parse error"))
                    continue
                if isinstance(payload, dict):
                    method = payload.get("method")
                    if method == CLOSE_METHOD:
                        await websocket.close(code=1011)
                        return
                    if method == PING_METHOD:
                        conn.send({"jsonrpc": "2.0", "method": PONG_METHOD, "params": {}})
                        continue
                    if method == PONG_METHOD:
                        continue
                    if method == SUBSCRIBE_METHOD:
                        await hub.handle_subscribe(conn, payload)
                        continue
                    if method == UNSUBSCRIBE_METHOD:
                        hub.handle_unsubscribe(conn, payload)
                        continue
                    if method == STREAM_CANCEL_METHOD:
                        stream_hub.handle_cancel(conn, payload)
                        continue
                    classified = _classify_stream_call(payload, registry)
                    if isinstance(classified, dict):
                        conn.send(classified)
                        continue
                    if classified is not None:
                        stream_hub.start_call(conn, classified, middlewares=effective_middlewares)
                        continue
                res_builder = _FrameBuilder()
                response = await dispatch_payload(
                    payload,
                    registry,
                    result_encoder=res_builder.encode_value,
                    entry_executor=entry_executor,
                )
                if response is not None:
                    conn.send(response, builder=res_builder)
        except WebSocketDisconnect:
            pass
        finally:
            try:
                await conn.close()
            finally:
                conn_scope.dispose()

    return endpoint


__all__ = ["create_rpc_ws_endpoint"]
