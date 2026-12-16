"""JSON-RPC dispatcher for HTTP and WebSocket transports."""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any
from urllib.parse import parse_qs

from starlette.requests import cookie_parser

from webcompy.ajax._sse import _format_sse_event
from webcompy.di._scope import DIScope
from webcompy.hydration._transfer_meta import encode_with_meta
from webcompy.rpc._binary_codec import (
    DEFAULT_MAX_WCPB_FRAME_BYTES,
    WCPB_FRAME_MEDIA_TYPE,
    WCPB_STREAM_MEDIA_TYPE,
    WcpbDecodeError,
    _encode_wcpb_with_builder,
    _FrameBuilder,
    _schema_has_binary,
    decode_wcpb,
    encode_wcpb_stream_chunk,
)
from webcompy.rpc._context import RpcRequestContext, RpcResponseMeta, RpcTransportKind
from webcompy.rpc._dispatch import (
    EntryExecutor as EntryExecutor,
)
from webcompy.rpc._dispatch import (
    ResultEncoder as ResultEncoder,
)
from webcompy.rpc._dispatch import (
    StreamExecutor as StreamExecutor,
)
from webcompy.rpc._dispatch import (
    _classify_stream_call as _classify_stream_call,
)
from webcompy.rpc._dispatch import (
    _DecodableProcedure as _DecodableProcedure,
)
from webcompy.rpc._dispatch import (
    _decode_params as _decode_params,
)
from webcompy.rpc._dispatch import (
    _ensure_async_iter as _ensure_async_iter,
)
from webcompy.rpc._dispatch import (
    _error_body as _error_body,
)
from webcompy.rpc._dispatch import (
    _ParamError as _ParamError,
)
from webcompy.rpc._dispatch import (
    _process_entry as _process_entry,
)
from webcompy.rpc._dispatch import (
    _StreamCall as _StreamCall,
)
from webcompy.rpc._dispatch import (
    _valid_id as _valid_id,
)
from webcompy.rpc._dispatch import (
    dispatch_payload as _core_dispatch_payload,
)
from webcompy.rpc._dispatch import (
    run_stream_call as run_stream_call,
)
from webcompy.rpc._errors import PARSE_ERROR
from webcompy.rpc._registry import ProcedureInfo, ProcedureRegistry
from webcompy_server._plugin import (
    ServerPluginRunner,
    ServerRpcCall,
    ServerRpcMiddleware,
    run_server_rpc_middlewares,
)


def _parse_cookie_header(cookie_header: str) -> dict[str, str]:
    if not cookie_header:
        return {}
    return {k: v for k, v in cookie_parser(cookie_header).items() if k}


def build_rpc_request_context_from_scope(
    scope: Mapping[str, Any],
    *,
    transport: RpcTransportKind,
) -> RpcRequestContext:
    """Build an immutable :class:`RpcRequestContext` from a raw ASGI scope.

    Args:
        scope: ASGI HTTP or WebSocket connection scope mapping.
        transport: Transport kind literal for the active RPC operation.

    Returns:
        Normalized :class:`RpcRequestContext` populated from ``scope``.

    """
    headers: dict[str, str] = {}
    for raw_name, raw_value in scope.get("headers") or ():
        name = raw_name.decode("latin-1").lower() if isinstance(raw_name, (bytes, bytearray)) else str(raw_name).lower()
        val = raw_value.decode("latin-1") if isinstance(raw_value, (bytes, bytearray)) else str(raw_value)
        if name in headers:
            sep = "; " if name == "cookie" else ", "
            headers[name] = f"{headers[name]}{sep}{val}"
        else:
            headers[name] = val

    cookies = _parse_cookie_header(headers.get("cookie", ""))

    raw_qs = scope.get("query_string", b"")
    qs_str = raw_qs.decode("latin-1") if isinstance(raw_qs, (bytes, bytearray)) else str(raw_qs)
    parsed_qs = parse_qs(qs_str, keep_blank_values=True) if qs_str else {}
    query_params: dict[str, tuple[str, ...]] = {k: tuple(v) for k, v in parsed_qs.items()}

    raw_client = scope.get("client")
    client: tuple[str, int] | None = None
    if raw_client is not None and len(raw_client) >= 2:
        client = (str(raw_client[0]), int(raw_client[1]))

    raw_state = scope.get("state")
    asgi_state: Mapping[str, Any] = raw_state if isinstance(raw_state, Mapping) else {}

    return RpcRequestContext(
        transport=transport,
        path=str(scope.get("path", "/_webcompy-rpc")),
        headers=headers,
        cookies=cookies,
        query_params=query_params,
        client=client,
        asgi_state=asgi_state,
    )


def _json_response_body(data: Any) -> tuple[int, bytes]:
    return (200, json.dumps(data).encode("utf-8"))


async def dispatch_payload(
    payload: Any,
    registry: ProcedureRegistry,
    *,
    result_encoder: ResultEncoder | None = None,
    entry_executor: EntryExecutor | None = None,
) -> dict[str, Any] | list[dict[str, Any]] | None:
    """Dispatch a parsed JSON-RPC payload (transport-neutral).

    ``payload`` is either a single request object or a batch array. Returns
    the response object(s) as plain JSON-serializable dictionaries, or ``None``
    when there is nothing to respond (e.g. notifications only). HTTP and
    WebSocket transports serialize the result to their own wire format.

    Args:
        payload: Parsed JSON-RPC request object, or a batch array of them.
        registry: Procedure registry resolving method names to handlers.
        result_encoder: Optional encoder replacing ``encode_with_meta`` for
            outgoing procedure results.
        entry_executor: Optional per-entry execution wrapper for DI scope and
            server RPC middleware integration.

    Returns:
        The JSON-RPC response object, list of responses, or None if no response.

    """
    return await _core_dispatch_payload(
        payload,
        registry,
        result_encoder=result_encoder,
        entry_executor=entry_executor,
    )


def _make_entry_executor(
    request_scope: DIScope,
    request_context: RpcRequestContext,
    response_meta: RpcResponseMeta,
    middlewares: Sequence[ServerRpcMiddleware],
) -> EntryExecutor:
    async def _execute(
        info: ProcedureInfo,
        kwargs: dict[str, Any],
        is_notify: bool,
        invoke: Callable[[dict[str, Any]], Awaitable[Any]],
    ) -> Any:
        entry_scope = request_scope.create_child()
        stack = contextlib.AsyncExitStack()
        entry_scope.provide(contextlib.AsyncExitStack, stack)
        param_name = info.param_order[0] if info.param_order else None
        param_val = kwargs[param_name] if param_name is not None and param_name in kwargs else None
        rpc_call = ServerRpcCall(
            method=info.name,
            params=param_val,
            kind="notify" if is_notify else "unary",
            request_context=request_context,
            response_meta=response_meta,
        )

        async def _terminal(current_call: ServerRpcCall) -> Any:
            call_kwargs = {param_name: current_call.params} if param_name is not None else {}
            return await invoke(call_kwargs)

        try:
            with entry_scope:
                return await run_server_rpc_middlewares(middlewares, rpc_call, _terminal)
        finally:
            try:
                with entry_scope:
                    await stack.aclose()
            finally:
                entry_scope.dispose()

    return _execute


async def _read_body(receive: Any, *, max_bytes: int | None = None) -> bytes:
    chunks: list[bytes] = []
    total = 0
    more_body = True
    while more_body:
        message = await receive()
        if message["type"] != "http.request":
            break
        chunk = message.get("body", b"")
        if max_bytes is not None and total + len(chunk) > max_bytes:
            raise WcpbDecodeError(f"WCPB frame size exceeds max_frame_bytes ({max_bytes})")
        total += len(chunk)
        chunks.append(chunk)
        more_body = message.get("more_body", False)
    return b"".join(chunks)


async def _send_response(
    send: Any,
    status: int,
    body: bytes,
    *,
    media_type: str,
    extra_headers: list[tuple[bytes, bytes]] | None = None,
) -> None:
    headers: list[tuple[bytes, bytes]] = [
        (b"content-type", media_type.encode("latin-1")),
        (b"content-length", str(len(body)).encode("latin-1")),
    ]
    if extra_headers:
        headers.extend(extra_headers)
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": body})


def _request_content_type(scope: Mapping[str, Any]) -> str:
    for raw_name, raw_value in scope.get("headers") or ():
        name = raw_name.decode("latin-1").lower() if isinstance(raw_name, (bytes, bytearray)) else str(raw_name).lower()
        if name == "content-type":
            val = raw_value.decode("latin-1") if isinstance(raw_value, (bytes, bytearray)) else str(raw_value)
            return val.split(";", 1)[0].strip().lower()
    return ""


def _accept_media_types(scope: Mapping[str, Any]) -> set[str]:
    accepted: set[str] = set()
    for raw_name, raw_value in scope.get("headers") or ():
        name = raw_name.decode("latin-1").lower() if isinstance(raw_name, (bytes, bytearray)) else str(raw_name).lower()
        if name == "accept":
            val = raw_value.decode("latin-1") if isinstance(raw_value, (bytes, bytearray)) else str(raw_value)
            for part in val.split(","):
                segments = [seg.strip() for seg in part.split(";")]
                media = segments[0].lower() if segments else ""
                if not media:
                    continue
                rejected = False
                for param in segments[1:]:
                    if "=" not in param:
                        continue
                    pk, pv = param.split("=", 1)
                    if pk.strip().lower() == "q":
                        try:
                            if float(pv.strip()) <= 0.0:
                                rejected = True
                        except ValueError:
                            pass
                if not rejected:
                    accepted.add(media)
    return accepted


async def _run_http_stream(
    call: _StreamCall,
    registry: ProcedureRegistry,
    scope: Mapping[str, Any],
    receive: Any,
    send: Any,
    *,
    parent_scope: DIScope | None = None,
    middlewares: Sequence[ServerRpcMiddleware] = (),
    binary_wcpb: bool = False,
) -> None:
    """Stream a streaming procedure call as SSE or length-prefixed WCPB chunks."""
    media_type = WCPB_STREAM_MEDIA_TYPE if binary_wcpb else "text/event-stream"
    await send(
        {
            "type": "http.response.start",
            "status": 200,
            "headers": [
                (b"content-type", media_type.encode("latin-1")),
                (b"cache-control", b"no-store"),
            ],
        }
    )

    pending_builders: list[_FrameBuilder] = []

    def _item_encoder(value: Any, type_handlers: Any) -> tuple[Any, dict[str, str] | None]:
        builder = _FrameBuilder()
        pending_builders[:] = [builder]
        return builder.encode_value(value, type_handlers)

    async def _on_item(json_data: Any, meta: dict[str, str] | None) -> None:
        if binary_wcpb:
            builder = pending_builders.pop() if pending_builders else None
            payload: dict[str, Any] = {"type": "item", "data": json_data, "meta": meta}
            await send(
                {"type": "http.response.body", "body": encode_wcpb_stream_chunk(payload, builder), "more_body": True}
            )
            return
        frame = _format_sse_event("item", json.dumps({"data": json_data, "meta": meta}))
        await send({"type": "http.response.body", "body": frame.encode("utf-8"), "more_body": True})

    async def _on_done() -> None:
        if binary_wcpb:
            await send(
                {
                    "type": "http.response.body",
                    "body": encode_wcpb_stream_chunk({"type": "done"}),
                    "more_body": True,
                }
            )
            return
        frame = _format_sse_event("done", "null")
        await send({"type": "http.response.body", "body": frame.encode("utf-8"), "more_body": True})

    async def _on_error(code: int, message: str, data: Any, _is_rpc_error: bool) -> None:
        if binary_wcpb:
            err_builder: _FrameBuilder | None = None
            enc_data: Any = None
            err_meta: dict[str, str] | None = None
            if data is not None:
                try:
                    err_builder = _FrameBuilder()
                    enc_data, err_meta = err_builder.encode_value(data, registry.meta_encoders)
                except Exception:
                    err_builder = None
                    enc_data = None
                    err_meta = None
            err_payload: dict[str, Any] = {"type": "error", "code": code, "message": message, "data": enc_data}
            if err_meta:
                err_payload["meta"] = err_meta
            try:
                chunk = encode_wcpb_stream_chunk(err_payload, err_builder)
            except Exception:
                chunk = encode_wcpb_stream_chunk({"type": "error", "code": code, "message": message, "data": None})
            await send({"type": "http.response.body", "body": chunk, "more_body": True})
            return
        if data is not None:
            try:
                sse_data, sse_meta = encode_with_meta(data, type_handlers=registry.meta_encoders)
                err_obj: dict[str, Any] = {"code": code, "message": message, "data": sse_data}
                if sse_meta:
                    err_obj["meta"] = sse_meta
                encoded_body = json.dumps(err_obj)
            except Exception:
                encoded_body = json.dumps({"code": code, "message": message, "data": None})
        else:
            encoded_body = json.dumps({"code": code, "message": message, "data": None})
        frame = _format_sse_event("error", encoded_body)
        await send({"type": "http.response.body", "body": frame.encode("utf-8"), "more_body": True})

    async def _watch_disconnect() -> None:
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return

    req_ctx = build_rpc_request_context_from_scope(scope, transport="sse")
    res_meta = RpcResponseMeta("sse")

    async def _stream_executor(
        stream_call: _StreamCall,
        iterate: Callable[[dict[str, Any]], Awaitable[None]],
    ) -> None:
        param_name = stream_call.info.param_order[0] if stream_call.info.param_order else None
        param_val = (
            stream_call.kwargs[param_name] if param_name is not None and param_name in stream_call.kwargs else None
        )
        rpc_call = ServerRpcCall(
            method=stream_call.info.name,
            params=param_val,
            kind="stream",
            request_context=req_ctx,
            response_meta=res_meta,
        )

        async def _terminal(current_call: ServerRpcCall) -> None:
            call_kwargs = {param_name: current_call.params} if param_name is not None else {}
            await iterate(call_kwargs)

        await run_server_rpc_middlewares(middlewares, rpc_call, _terminal)

    async def _run_pump() -> None:
        stream_scope = parent_scope.create_child() if parent_scope is not None else DIScope()
        stack = contextlib.AsyncExitStack()
        stream_scope.provide(RpcRequestContext, req_ctx)
        stream_scope.provide(RpcResponseMeta, res_meta)
        stream_scope.provide(contextlib.AsyncExitStack, stack)
        try:
            with stream_scope:
                await run_stream_call(
                    call,
                    registry,
                    on_item=_on_item,
                    on_done=_on_done,
                    on_error=_on_error,
                    item_encoder=_item_encoder if binary_wcpb else None,
                    stream_executor=_stream_executor,
                )
        finally:
            try:
                with stream_scope:
                    await stack.aclose()
            finally:
                stream_scope.dispose()

    pump_task = asyncio.create_task(_run_pump())
    watch_task = asyncio.create_task(_watch_disconnect())
    try:
        await asyncio.wait({pump_task, watch_task}, return_when=asyncio.FIRST_COMPLETED)
    finally:
        pump_task.cancel()
        watch_task.cancel()
        await asyncio.gather(pump_task, watch_task, return_exceptions=True)
    with contextlib.suppress(Exception):
        await send({"type": "http.response.body", "body": b"", "more_body": False})


class _DispatcherASGIApp:
    def __init__(
        self,
        registry: ProcedureRegistry,
        *,
        parent_scope: DIScope | None = None,
        middlewares: Sequence[ServerRpcMiddleware] = (),
        plugin_runner: ServerPluginRunner | None = None,
    ) -> None:
        self._registry = registry
        self._parent_scope = parent_scope
        self._middlewares = tuple(middlewares)
        self._plugin_runner = plugin_runner

    def _resolve_scope_and_middlewares(self) -> tuple[DIScope | None, tuple[ServerRpcMiddleware, ...]]:
        parent_scope = self._parent_scope
        plugin_mws: tuple[ServerRpcMiddleware, ...] = ()
        if self._plugin_runner is not None:
            if parent_scope is None:
                parent_scope = self._plugin_runner.server_scope
            plugin_mws = self._plugin_runner.collect_middlewares()
        return parent_scope, (*plugin_mws, *self._middlewares)

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await _send_response(send, 404, b"", media_type="text/plain")
            return
        if scope["method"] != "POST":
            await _send_response(
                send,
                405,
                b"",
                media_type="text/plain",
                extra_headers=[(b"allow", b"POST")],
            )
            return
        if self._plugin_runner is not None:
            await self._plugin_runner.ensure_started()
        parent_scope, middlewares = self._resolve_scope_and_middlewares()
        req_media_type = _request_content_type(scope)
        accept_types = _accept_media_types(scope)

        try:
            body = await _read_body(
                receive,
                max_bytes=DEFAULT_MAX_WCPB_FRAME_BYTES if req_media_type == WCPB_FRAME_MEDIA_TYPE else None,
            )
            payload = decode_wcpb(body) if req_media_type == WCPB_FRAME_MEDIA_TYPE else json.loads(body)
        except (WcpbDecodeError, json.JSONDecodeError, UnicodeDecodeError, ValueError):
            await _send_response(
                send,
                200,
                _json_response_body(_error_body(None, PARSE_ERROR, "Parse error"))[1],
                media_type="application/json",
            )
            return

        classified = _classify_stream_call(payload, self._registry)
        if isinstance(classified, dict):
            await _send_response(send, 200, json.dumps(classified).encode("utf-8"), media_type="application/json")
            return
        if classified is not None:
            wants_wcpb_stream = WCPB_STREAM_MEDIA_TYPE in accept_types and (
                _schema_has_binary(classified.info.result_schema, self._registry)
                or req_media_type == WCPB_FRAME_MEDIA_TYPE
            )
            await _run_http_stream(
                classified,
                self._registry,
                scope,
                receive,
                send,
                parent_scope=parent_scope,
                middlewares=middlewares,
                binary_wcpb=wants_wcpb_stream,
            )
            return

        req_ctx = build_rpc_request_context_from_scope(scope, transport="http")
        res_meta = RpcResponseMeta("http")
        request_scope = parent_scope.create_child() if parent_scope is not None else DIScope()
        request_scope.provide(RpcRequestContext, req_ctx)
        request_scope.provide(RpcResponseMeta, res_meta)
        executor = _make_entry_executor(request_scope, req_ctx, res_meta, middlewares)
        wants_wcpb_frame = WCPB_FRAME_MEDIA_TYPE in accept_types
        res_builder = _FrameBuilder() if wants_wcpb_frame else None
        try:
            response = await dispatch_payload(
                payload,
                self._registry,
                result_encoder=res_builder.encode_value if res_builder is not None else None,
                entry_executor=executor,
            )
        finally:
            request_scope.dispose()
        extra_headers = res_meta.to_asgi_headers() or None
        if response is None:
            await _send_response(send, 204, b"", media_type="application/json", extra_headers=extra_headers)
            return
        if res_builder is not None and res_builder.buffers:
            await _send_response(
                send,
                200,
                _encode_wcpb_with_builder(response, res_builder),
                media_type=WCPB_FRAME_MEDIA_TYPE,
                extra_headers=extra_headers,
            )
            return
        await _send_response(
            send,
            200,
            json.dumps(response).encode("utf-8"),
            media_type="application/json",
            extra_headers=extra_headers,
        )


def create_dispatcher_app(
    registry: ProcedureRegistry,
    *,
    parent_scope: DIScope | None = None,
    middlewares: Sequence[ServerRpcMiddleware] = (),
    plugin_runner: ServerPluginRunner | None = None,
):
    """Return the JSON-RPC dispatcher as a class-based ASGI application.

    The returned app is usable directly as an ASGI application or as the
    endpoint of a Starlette ``Route`` (which dispatches to class-based ASGI
    apps verbatim). It serves ordinary JSON-RPC responses as ``application/json``
    or content-negotiated ``application/vnd.webcompy.rpc-frame+bin`` when
    binary buffers are present, and single ``"stream": true`` calls to
    streaming procedures as ``text/event-stream`` or
    ``application/vnd.webcompy.rpc-stream+bin``.

    Args:
        registry: Procedure registry serving the dispatched calls.
        parent_scope: Optional server-lifetime ``DIScope`` parent for per-request
            child scopes.
        middlewares: Optional ordered sequence of :class:`ServerRpcMiddleware`
            callables wrapping dispatched RPC calls.
        plugin_runner: Optional :class:`ServerPluginRunner` supplying
            ``server_scope``, plugin middlewares, and lazy startup.

    Returns:
        The dispatcher ASGI app.

    """
    return _DispatcherASGIApp(
        registry,
        parent_scope=parent_scope,
        middlewares=middlewares,
        plugin_runner=plugin_runner,
    )


__all__ = [
    "build_rpc_request_context_from_scope",
    "create_dispatcher_app",
    "dispatch_payload",
]
