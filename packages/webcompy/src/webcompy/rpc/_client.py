"""Browser-side JSON-RPC 2.0 messaging over HTTP fetch, SSE, and WCPB binary frames."""

from __future__ import annotations

import asyncio
import codecs
import warnings
from collections.abc import Mapping
from json import JSONDecodeError
from json import dumps as json_dumps
from json import loads as json_loads
from typing import Any, TypeVar, cast

from webcompy.aio._aio import _aio_run_task
from webcompy.ajax._sse import _SSEParser
from webcompy.di import inject
from webcompy.di._keys import RPC_MIDDLEWARE_KEY, RPC_REGISTRY_KEY
from webcompy.ports._fetch import ByteFetchStream, FetchStream
from webcompy.ports._keys import FETCH_PORT_KEY
from webcompy.rpc._binary_codec import (
    WCPB_FRAME_MEDIA_TYPE,
    WCPB_STREAM_MEDIA_TYPE,
    WcpbDecodeError,
    WcpbStreamDecoder,
    _encode_wcpb_with_builder,
    _FrameBuilder,
    _schema_has_binary,
    decode_wcpb,
)
from webcompy.rpc._envelope import _decode_error_data, _encode_params, _resolve_single
from webcompy.rpc._errors import SERVER_ERROR, RpcError
from webcompy.rpc._middleware import (
    RpcContext,
    merge_extra_headers,
    run_rpc_middlewares,
)
from webcompy.rpc._registry import ProcedureRegistry
from webcompy.rpc._stream import RpcStream, _decode_stream_item
from webcompy.utils._environment import is_live_client

T = TypeVar("T")

_WCPB_FRAME_ACCEPT = f"{WCPB_FRAME_MEDIA_TYPE}, application/json"
_WCPB_STREAM_ACCEPT = f"{WCPB_STREAM_MEDIA_TYPE}, application/json"


def _registry_or_error() -> ProcedureRegistry:
    registry = inject(RPC_REGISTRY_KEY, default=None)
    if not isinstance(registry, ProcedureRegistry):
        raise RpcError(SERVER_ERROR, "RPC registry is not available in the current DI scope")
    return registry


def _rpc_middlewares() -> tuple[Any, ...]:
    registry = inject(RPC_MIDDLEWARE_KEY, default=None)
    if registry is None:
        return ()
    return tuple(getattr(registry, "middlewares", ()))


def _response_media_type(headers: Mapping[str, str]) -> str:
    content_type = next((value for key, value in headers.items() if key.lower() == "content-type"), "")
    return content_type.split(";", 1)[0].strip().lower()


async def _post_envelope(
    registry: ProcedureRegistry,
    payload: Any,
    extra_headers: dict[str, str] | None = None,
    *,
    builder: _FrameBuilder | None = None,
) -> Any:
    fetch_port = inject(FETCH_PORT_KEY, default=None)
    if fetch_port is None:
        raise RpcError(SERVER_ERROR, "FetchPort is not available in the current DI scope")
    has_buffers = builder is not None and bool(builder.buffers)
    if has_buffers:
        body: str | bytes = _encode_wcpb_with_builder(payload, builder)
        content_type = WCPB_FRAME_MEDIA_TYPE
    else:
        body = json_dumps(payload, ensure_ascii=True)
        content_type = "application/json"
    response = await fetch_port.fetch(
        registry.endpoint_url,
        method="POST",
        headers=merge_extra_headers(extra_headers, content_type=content_type, default_accept=_WCPB_FRAME_ACCEPT),
        body=body,
    )
    if response.status_code == 204:
        return None
    if _response_media_type(response.headers) == WCPB_FRAME_MEDIA_TYPE:
        if not response.content:
            return None
        try:
            return decode_wcpb(response.content)
        except WcpbDecodeError as err:
            raise RpcError(SERVER_ERROR, f"Invalid WCPB RPC response (HTTP {response.status_code}): {err}") from err
    if not response.text:
        return None
    try:
        return json_loads(response.text)
    except JSONDecodeError as err:
        raise RpcError(SERVER_ERROR, f"Invalid JSON-RPC response (HTTP {response.status_code})") from err


async def _call_impl(
    method: str,
    params: Any | None = None,
    *,
    result_type: type[T] | None = None,
) -> Any:
    registry = _registry_or_error()
    ctx = RpcContext(method=method, params=params, result_type=result_type)

    async def terminal(context: RpcContext) -> Any:
        builder = _FrameBuilder()
        envelope: dict[str, Any] = {"jsonrpc": "2.0", "method": context.method, "id": registry.next_id()}
        if context.params is not None:
            _encode_params(registry, envelope, context.params, builder=builder)
        data = await _post_envelope(registry, envelope, extra_headers=context.headers, builder=builder)
        if data is None:
            raise RpcError(SERVER_ERROR, "Empty response for RPC call")
        return _resolve_single(data, context.result_type, registry)

    async def synthesize(fragment: Any, context: RpcContext) -> Any:
        normalized = {"jsonrpc": "2.0", **fragment} if isinstance(fragment, Mapping) else fragment
        return _resolve_single(normalized, context.result_type, registry)

    return await run_rpc_middlewares(_rpc_middlewares(), ctx, terminal, synthesize)


async def _notify_impl(
    method: str,
    params: Any | None = None,
) -> None:
    registry = _registry_or_error()
    ctx = RpcContext(method=method, params=params)

    async def terminal(context: RpcContext) -> None:
        builder = _FrameBuilder()
        envelope: dict[str, Any] = {"jsonrpc": "2.0", "method": context.method}
        if context.params is not None:
            _encode_params(registry, envelope, context.params, builder=builder)
        await _post_envelope(registry, envelope, extra_headers=context.headers, builder=builder)

    async def synthesize(_fragment: Any, _context: RpcContext) -> None:
        return None

    await run_rpc_middlewares(_rpc_middlewares(), ctx, terminal, synthesize)


_SSR_STREAM_MSG = "webcompy rpc: rpc.stream called outside the browser; returning an empty closed stream"


def _is_event_stream(headers: Mapping[str, str]) -> bool:
    return _response_media_type(headers) == "text/event-stream"


def _is_wcpb_stream(headers: Mapping[str, str]) -> bool:
    return _response_media_type(headers) == WCPB_STREAM_MEDIA_TYPE


def _dispatch_sse_event(event: Any, rpc_stream: RpcStream[Any], registry: ProcedureRegistry) -> bool:
    if event.event_type == "item":
        try:
            payload = json_loads(event.data)
        except ValueError:
            rpc_stream._fail(RpcError(SERVER_ERROR, "Malformed RPC stream item frame"))
            return True
        if not isinstance(payload, dict) or "data" not in payload:
            rpc_stream._fail(RpcError(SERVER_ERROR, "Malformed RPC stream item frame"))
            return True
        rpc_stream._deliver_raw(payload.get("data"), payload.get("meta"))
        return False
    if event.event_type == "done":
        rpc_stream._finish()
        return True
    if event.event_type == "error":
        try:
            payload = json_loads(event.data)
        except ValueError:
            rpc_stream._fail(RpcError(SERVER_ERROR, "Malformed RPC stream error frame"))
            return True
        if not isinstance(payload, dict):
            rpc_stream._fail(RpcError(SERVER_ERROR, "Malformed RPC stream error frame"))
            return True
        code = payload.get("code")
        message = payload.get("message")
        if not isinstance(code, int) or not isinstance(message, str):
            rpc_stream._fail(RpcError(SERVER_ERROR, "Malformed RPC stream error frame"))
            return True
        err_data = _decode_error_data(payload.get("data"), payload.get("meta"), registry)
        rpc_stream._fail(RpcError(code, message, err_data))
        return True
    return False


async def _pump_sse(
    fetch_stream: FetchStream | ByteFetchStream,
    rpc_stream: RpcStream[Any],
    registry: ProcedureRegistry,
) -> None:
    parser = _SSEParser()
    utf8_decoder = (
        codecs.getincrementaldecoder("utf-8")(errors="replace") if isinstance(fetch_stream, ByteFetchStream) else None
    )
    try:
        async for raw_chunk in fetch_stream:
            text_chunk = (
                utf8_decoder.decode(cast("bytes", raw_chunk), final=False)
                if utf8_decoder is not None
                else cast("str", raw_chunk)
            )
            if not text_chunk:
                continue
            for event in parser.feed(text_chunk):
                if _dispatch_sse_event(event, rpc_stream, registry):
                    return
        if utf8_decoder is not None:
            tail = utf8_decoder.decode(b"", final=True)
            if tail:
                for event in parser.feed(tail):
                    if _dispatch_sse_event(event, rpc_stream, registry):
                        return
        rpc_stream._fail(RpcError(SERVER_ERROR, "RPC stream ended unexpectedly"))
    except asyncio.CancelledError:
        raise
    except Exception as err:
        rpc_stream._fail(RpcError(SERVER_ERROR, f"RPC stream failed: {err}"))
    finally:
        await fetch_stream.aclose()


def _dispatch_wcpb_stream_event(
    event: Any,
    decoder: WcpbStreamDecoder,
    rpc_stream: RpcStream[Any],
    registry: ProcedureRegistry,
) -> bool:
    if not isinstance(event, dict):
        rpc_stream._fail(RpcError(SERVER_ERROR, "Malformed WCPB stream frame"))
        return True
    event_type = event.get("type")
    if event_type == "item":
        if "data" not in event:
            rpc_stream._fail(RpcError(SERVER_ERROR, "Malformed WCPB stream item frame"))
            return True
        rpc_stream._deliver_raw(event.get("data"), event.get("meta"))
        return False
    if event_type == "done":
        if decoder.has_partial:
            rpc_stream._fail(RpcError(SERVER_ERROR, "Trailing partial bytes after WCPB stream done"))
            return True
        rpc_stream._finish()
        return True
    if event_type == "error":
        code = event.get("code")
        message = event.get("message")
        if not isinstance(code, int) or not isinstance(message, str):
            rpc_stream._fail(RpcError(SERVER_ERROR, "Malformed WCPB stream error frame"))
            return True
        err_data = _decode_error_data(event.get("data"), event.get("meta"), registry)
        rpc_stream._fail(RpcError(code, message, err_data))
        return True
    rpc_stream._fail(RpcError(SERVER_ERROR, f"Unknown WCPB stream event type: {event_type!r}"))
    return True


async def _pump_wcpb_stream(
    byte_stream: ByteFetchStream,
    rpc_stream: RpcStream[Any],
    registry: ProcedureRegistry,
) -> None:
    decoder = WcpbStreamDecoder()
    try:
        async for chunk in byte_stream:
            try:
                events = decoder.feed(chunk)
            except WcpbDecodeError as err:
                for event in getattr(err, "frames", ()):
                    if _dispatch_wcpb_stream_event(event, decoder, rpc_stream, registry):
                        return
                rpc_stream._fail(RpcError(SERVER_ERROR, f"Malformed WCPB stream frame: {err}"))
                return
            for event in events:
                if _dispatch_wcpb_stream_event(event, decoder, rpc_stream, registry):
                    return
        rpc_stream._fail(RpcError(SERVER_ERROR, "RPC binary stream ended unexpectedly"))
    except asyncio.CancelledError:
        raise
    except Exception as err:
        rpc_stream._fail(RpcError(SERVER_ERROR, f"RPC stream failed: {err}"))
    finally:
        await byte_stream.aclose()


def _stream_impl(
    method: str,
    params: Any | None = None,
    *,
    result_type: type[T] | None = None,
) -> RpcStream[Any]:
    registry = _registry_or_error()
    fetch_port = inject(FETCH_PORT_KEY, default=None)
    if fetch_port is None or (not is_live_client() and getattr(fetch_port, "noop", False)):
        warnings.warn(_SSR_STREAM_MSG, UserWarning, stacklevel=2)
        return RpcStream(closed=True)
    holder: dict[str, Any] = {}

    def _cancel() -> None:
        holder["cancelled"] = True
        task = holder.get("task")
        if task is not None:
            task.cancel()
        fetch_stream = holder.get("fetch_stream")
        if fetch_stream is not None:
            fetch_stream.close()

    rpc_stream: RpcStream[Any] = RpcStream(
        cancel=_cancel,
        decode=lambda data, meta: _decode_stream_item(data, meta, result_type, registry),
    )

    async def _setup_and_pump() -> None:
        try:
            ctx = RpcContext(method=method, params=params, result_type=result_type)

            async def terminal(context: RpcContext) -> FetchStream | ByteFetchStream:
                builder = _FrameBuilder()
                envelope: dict[str, Any] = {
                    "jsonrpc": "2.0",
                    "method": context.method,
                    "id": registry.next_id(),
                    "stream": True,
                }
                if context.params is not None:
                    _encode_params(registry, envelope, context.params, builder=builder)
                use_binary = _schema_has_binary(context.result_type, registry) or bool(builder.buffers)
                if not use_binary:
                    return await fetch_port.stream(  # type: ignore[union-attr]
                        registry.endpoint_url,
                        method="POST",
                        headers=merge_extra_headers(context.headers),
                        body=json_dumps(envelope, ensure_ascii=True),
                    )
                req_body: str | bytes = (
                    _encode_wcpb_with_builder(envelope, builder)
                    if builder.buffers
                    else json_dumps(envelope, ensure_ascii=True)
                )
                req_ct = WCPB_FRAME_MEDIA_TYPE if builder.buffers else "application/json"
                return await fetch_port.stream_bytes(  # type: ignore[union-attr]
                    registry.endpoint_url,
                    method="POST",
                    headers=merge_extra_headers(
                        context.headers,
                        content_type=req_ct,
                        default_accept=_WCPB_STREAM_ACCEPT,
                    ),
                    body=req_body,
                )

            async def synthesize(stream_obj: Any, _context: RpcContext) -> FetchStream | ByteFetchStream:
                return cast("FetchStream | ByteFetchStream", stream_obj)

            fetch_stream = await run_rpc_middlewares(_rpc_middlewares(), ctx, terminal, synthesize)
            holder["fetch_stream"] = fetch_stream
            if holder.get("cancelled") or rpc_stream._finished:
                await fetch_stream.aclose()
                return
            if not fetch_stream.ok:
                await fetch_stream.aclose()
                rpc_stream._fail(RpcError(SERVER_ERROR, f"RPC stream request failed (HTTP {fetch_stream.status_code})"))
                return
            if isinstance(fetch_stream, ByteFetchStream):
                if _is_wcpb_stream(fetch_stream.headers):
                    await _pump_wcpb_stream(fetch_stream, rpc_stream, registry)
                    return
                if _is_event_stream(fetch_stream.headers):
                    await _pump_sse(fetch_stream, rpc_stream, registry)
                    return
                try:
                    byte_chunks = [chunk async for chunk in fetch_stream]
                finally:
                    await fetch_stream.aclose()
                raw_text = b"".join(byte_chunks).decode("utf-8", errors="replace")
            else:
                if _is_event_stream(fetch_stream.headers):
                    await _pump_sse(fetch_stream, rpc_stream, registry)
                    return
                try:
                    text_chunks = [chunk async for chunk in fetch_stream]
                finally:
                    await fetch_stream.aclose()
                raw_text = "".join(text_chunks)
            try:
                data = json_loads(raw_text)
            except JSONDecodeError:
                rpc_stream._fail(RpcError(SERVER_ERROR, "Invalid JSON-RPC response for stream request"))
                return
            try:
                _resolve_single(data, result_type, registry)
            except RpcError as err:
                rpc_stream._fail(err)
                return
            rpc_stream._fail(RpcError(SERVER_ERROR, "RPC server did not accept the stream request"))
        except asyncio.CancelledError:
            raise
        except Exception as err:
            rpc_stream._fail(RpcError(SERVER_ERROR, f"RPC stream failed: {err}"))

    task = _aio_run_task(_setup_and_pump())
    if task is None:
        raise RuntimeError("webcompy rpc: cannot schedule the stream pump without a running event loop")
    holder["task"] = task
    return rpc_stream


__all__ = ["_call_impl", "_notify_impl", "_post_envelope", "_registry_or_error", "_resolve_single", "_stream_impl"]
