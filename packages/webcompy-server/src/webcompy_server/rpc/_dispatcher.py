"""JSON-RPC dispatcher for HTTP and WebSocket transports."""

from __future__ import annotations

import asyncio
import contextlib
import json
from typing import Any

from webcompy.ajax._sse import _format_sse_event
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
from webcompy.rpc._registry import ProcedureRegistry


def _json_response_body(data: Any) -> tuple[int, bytes]:
    return (200, json.dumps(data).encode("utf-8"))


async def dispatch_payload(
    payload: Any,
    registry: ProcedureRegistry,
) -> dict[str, Any] | list[dict[str, Any]] | None:
    """Dispatch a parsed JSON-RPC payload (transport-neutral).

    ``payload`` is either a single request object or a batch array. Returns
    the response object(s) as plain JSON-serializable dictionaries, or ``None``
    when there is nothing to respond (e.g. notifications only). HTTP and
    WebSocket transports serialize the result to their own wire format.

    Args:
        payload: Parsed JSON-RPC request object, or a batch array of them.
        registry: Procedure registry resolving method names to handlers.

    Returns:
        The JSON-RPC response object, list of responses, or None if no response.

    """
    return await _core_dispatch_payload(payload, registry)


async def _read_body(receive: Any) -> bytes:
    chunks: list[bytes] = []
    more_body = True
    while more_body:
        message = await receive()
        if message["type"] != "http.request":
            break
        chunks.append(message.get("body", b""))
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


async def _run_sse_stream(
    call: _StreamCall,
    registry: ProcedureRegistry,
    receive: Any,
    send: Any,
) -> None:
    """Stream a streaming procedure call as Server-Sent Events."""
    await send(
        {
            "type": "http.response.start",
            "status": 200,
            "headers": [
                (b"content-type", b"text/event-stream"),
                (b"cache-control", b"no-store"),
            ],
        }
    )

    async def _on_item(json_data: Any, meta: dict[str, str] | None) -> None:
        frame = _format_sse_event("item", json.dumps({"data": json_data, "meta": meta}))
        await send({"type": "http.response.body", "body": frame.encode("utf-8"), "more_body": True})

    async def _on_done() -> None:
        frame = _format_sse_event("done", "null")
        await send({"type": "http.response.body", "body": frame.encode("utf-8"), "more_body": True})

    async def _on_error(code: int, message: str, data: Any, _is_rpc_error: bool) -> None:
        frame = _format_sse_event(
            "error",
            json.dumps({"code": code, "message": message, "data": data}),
        )
        await send({"type": "http.response.body", "body": frame.encode("utf-8"), "more_body": True})

    async def _watch_disconnect() -> None:
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return

    pump_task = asyncio.create_task(
        run_stream_call(call, registry, on_item=_on_item, on_done=_on_done, on_error=_on_error)
    )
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
    def __init__(self, registry: ProcedureRegistry) -> None:
        self._registry = registry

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
        body = await _read_body(receive)
        try:
            payload = json.loads(body)
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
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
            await _run_sse_stream(classified, self._registry, receive, send)
            return
        response = await dispatch_payload(payload, self._registry)
        if response is None:
            await _send_response(send, 204, b"", media_type="application/json")
            return
        await _send_response(send, 200, json.dumps(response).encode("utf-8"), media_type="application/json")


def create_dispatcher_app(registry: ProcedureRegistry):
    """Return the JSON-RPC dispatcher as a class-based ASGI application.

    The returned app is usable directly as an ASGI application or as the
    endpoint of a Starlette ``Route`` (which dispatches to class-based ASGI
    apps verbatim). It serves ordinary JSON-RPC responses as ``application/json``
    and single ``"stream": true`` calls to streaming procedures as
    ``text/event-stream``.

    Args:
        registry: Procedure registry serving the dispatched calls.

    Returns:
        The dispatcher ASGI app.

    """
    return _DispatcherASGIApp(registry)


__all__ = ["create_dispatcher_app", "dispatch_payload"]
