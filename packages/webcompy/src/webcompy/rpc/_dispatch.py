"""Transport-neutral JSON-RPC 2.0 request dispatch and streaming runner."""

from __future__ import annotations

import asyncio
import inspect
import logging
from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol, TypeAlias

from webcompy.ajax._serde import from_json
from webcompy.hydration._transfer_meta import apply_transfer_meta, encode_with_meta
from webcompy.rpc._errors import (
    INTERNAL_ERROR,
    INVALID_PARAMS,
    INVALID_REQUEST,
    METHOD_NOT_FOUND,
    RpcError,
)
from webcompy.rpc._registry import ProcedureInfo, ProcedureRegistry

_logger = logging.getLogger(__name__)

ResultEncoder: TypeAlias = Callable[
    [Any, Mapping[type, tuple[str, Callable[[Any], Any]]]],
    tuple[Any, dict[str, str] | None],
]


def _default_result_encoder(
    value: Any,
    type_handlers: Mapping[type, tuple[str, Callable[[Any], Any]]],
) -> tuple[Any, dict[str, str] | None]:
    return encode_with_meta(value, type_handlers=type_handlers)


class _DecodableProcedure(Protocol):
    @property
    def param_order(self) -> list[str]: ...

    @property
    def required(self) -> frozenset[str]: ...

    @property
    def param_schemas(self) -> dict[str, Any]: ...


class _ParamError(Exception):
    pass


def _error_body(
    req_id: Any,
    code: int,
    message: str,
    data: Any = None,
    *,
    meta: dict[str, str] | None = None,
) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    body: dict[str, Any] = {"jsonrpc": "2.0", "error": error, "id": req_id}
    if meta:
        body["meta"] = meta
    return body


def _valid_id(value: Any) -> bool:
    return value is None or (isinstance(value, (str, int, float)) and not isinstance(value, bool))


@dataclass(frozen=True)
class _StreamCall:
    """A validated single flagged streaming request handed to a transport."""

    info: ProcedureInfo
    kwargs: dict[str, Any]
    req_id: Any


def _decode_params(
    info: _DecodableProcedure,
    params: Any,
    meta: Any,
    registry: ProcedureRegistry,
) -> dict[str, Any]:
    if meta is not None:
        for tag in meta.values():
            if not isinstance(tag, str) or not registry.is_known_meta_tag(tag):
                raise _ParamError(f"unknown type tag {tag!r}")
        try:
            params = apply_transfer_meta(params, meta, strict=True, decoders=registry.meta_decoders)
        except ValueError as err:
            raise _ParamError(str(err)) from err
    if isinstance(params, list):
        raise _ParamError("array params not supported for contract procedures")
    if params is None:
        if info.required:
            raise _ParamError(f"missing required parameter(s): {', '.join(sorted(info.required))}")
        if not info.param_order:
            return {}
        param_name = info.param_order[0]
        raise _ParamError(f"missing required parameter {param_name!r}")
    if not isinstance(params, dict):
        raise _ParamError("params must be an object")
    if len(info.param_order) != 1:
        raise _ParamError("contract procedure must have exactly one parameter")
    param_name = info.param_order[0]
    schema = info.param_schemas[param_name]
    try:
        decoded_value = from_json(schema, params, strict=True)
    except (TypeError, ValueError) as err:
        raise _ParamError(str(err)) from err
    return {param_name: decoded_value}


def _classify_stream_call(
    payload: Any,
    registry: ProcedureRegistry,
) -> _StreamCall | dict[str, Any] | None:
    """Classify a single entry as a streaming call for a transport.

    Returns a ``_StreamCall`` for a valid single request with ``"stream": true``
    targeting a streaming procedure, a JSON-RPC error body when the request is a
    streaming call whose parameters are invalid, and ``None`` for everything else
    (batch arrays, notifications, mismatch cases, and ordinary requests), which
    the ordinary dispatch path handles.
    """
    if not isinstance(payload, dict) or payload.get("stream") is not True:
        return None
    if payload.get("jsonrpc") != "2.0" or not isinstance(payload.get("method"), str):
        return None
    req_id = payload.get("id")
    if "id" not in payload or not _valid_id(req_id):
        return None
    info = registry.get(payload["method"])
    if info is None or not info.is_streaming:
        return None
    params = payload.get("params")
    if params is not None and not isinstance(params, (list, dict)):
        return _error_body(req_id, INVALID_PARAMS, "Invalid params")
    meta = payload.get("meta")
    if meta is not None and not isinstance(meta, dict):
        return _error_body(req_id, INVALID_PARAMS, "Invalid params")
    try:
        kwargs = _decode_params(info, params, meta, registry)
    except _ParamError as err:
        return _error_body(req_id, INVALID_PARAMS, "Invalid params", str(err))
    return _StreamCall(info=info, kwargs=kwargs, req_id=req_id)


def _ensure_async_iter(generator: Any) -> AsyncGenerator[Any, None]:
    """Return an async generator over a streaming procedure's generator.

    Async generators are returned as-is; sync generators are wrapped so
    cancellation lands as ``GeneratorExit`` at their next yield.
    """
    if hasattr(generator, "__aiter__"):
        return generator

    async def _wrap() -> AsyncGenerator[Any, None]:
        try:
            for item in generator:
                yield item
                await asyncio.sleep(0)
        finally:
            generator.close()

    return _wrap()


EntryExecutor: TypeAlias = Callable[
    [ProcedureInfo, dict[str, Any], bool, Callable[[dict[str, Any]], Awaitable[Any]]],
    Awaitable[Any],
]
StreamExecutor: TypeAlias = Callable[
    [_StreamCall, Callable[[dict[str, Any]], Awaitable[None]]],
    Awaitable[None],
]


async def _process_entry(
    entry: Any,
    registry: ProcedureRegistry,
    *,
    in_batch: bool = False,
    result_encoder: ResultEncoder | None = None,
    entry_executor: EntryExecutor | None = None,
) -> dict[str, Any] | None:
    if not isinstance(entry, dict):
        return _error_body(None, INVALID_REQUEST, "Invalid Request")
    has_id = "id" in entry
    req_id = entry.get("id")
    if has_id and not _valid_id(req_id):
        return _error_body(None, INVALID_REQUEST, "Invalid Request")
    if entry.get("jsonrpc") != "2.0" or not isinstance(entry.get("method"), str):
        return None if not has_id else _error_body(req_id, INVALID_REQUEST, "Invalid Request")
    method = entry["method"]
    params = entry.get("params")
    if params is not None and not isinstance(params, (list, dict)):
        return None if not has_id else _error_body(req_id, INVALID_PARAMS, "Invalid params")
    meta = entry.get("meta")
    if meta is not None and not isinstance(meta, dict):
        return None if not has_id else _error_body(req_id, INVALID_PARAMS, "Invalid params")
    info = registry.get(method)
    if info is None:
        if not has_id:
            return None
        return _error_body(req_id, METHOD_NOT_FOUND, "Method not found")
    if info.is_streaming:
        if not has_id:
            return None
        if in_batch:
            return _error_body(
                req_id,
                INVALID_REQUEST,
                f"RPC method {method!r} is a streaming procedure; streaming is not supported in batch requests",
            )
        if entry.get("stream") is not True:
            return _error_body(
                req_id,
                INVALID_REQUEST,
                f'RPC method {method!r} is a streaming procedure; send the request with "stream": true',
            )
        return _error_body(
            req_id,
            INVALID_REQUEST,
            f"RPC method {method!r} is a streaming procedure; the transport did not handle the stream",
        )
    if entry.get("stream") is True and has_id:
        return _error_body(req_id, INVALID_REQUEST, f"RPC method {method!r} is not a streaming procedure")
    try:
        kwargs = _decode_params(info, params, meta, registry)
    except _ParamError as err:
        if not has_id:
            return None
        return _error_body(req_id, INVALID_PARAMS, "Invalid params", str(err))
    encode_fn = result_encoder or _default_result_encoder

    async def _invoke(call_kwargs: dict[str, Any]) -> Any:
        res = info.func(**call_kwargs)
        if info.is_async:
            res = await res
        return res

    try:
        if entry_executor is not None:
            result = await entry_executor(info, kwargs, not has_id, _invoke)
        else:
            result = await _invoke(kwargs)
        if not has_id:
            return None
        json_result, result_meta = encode_fn(result, registry.meta_encoders)
    except RpcError as err:
        if not has_id:
            return None
        err_data: Any = None
        err_meta: dict[str, str] | None = None
        if err.data is not None:
            try:
                err_data, err_meta = encode_fn(err.data, registry.meta_encoders)
            except Exception:
                err_data = None
                err_meta = None
        return _error_body(req_id, err.code, err.message, err_data, meta=err_meta)
    except Exception:
        _logger.exception("RPC procedure %r failed", method)
        if not has_id:
            return None
        return _error_body(req_id, INTERNAL_ERROR, "Internal error")
    body: dict[str, Any] = {"jsonrpc": "2.0", "result": json_result, "id": req_id}
    if result_meta:
        body["meta"] = result_meta
    return body


async def dispatch_payload(
    payload: Any,
    registry: ProcedureRegistry,
    *,
    result_encoder: ResultEncoder | None = None,
    entry_executor: EntryExecutor | None = None,
) -> dict[str, Any] | list[dict[str, Any]] | None:
    """Dispatch a parsed JSON-RPC payload without transport coupling.

    Args:
        payload: Parsed JSON-RPC request object, or a batch array of them.
        registry: Procedure registry resolving method names to handlers.
        result_encoder: Optional encoder replacing ``encode_with_meta`` for
            outgoing procedure results.
        entry_executor: Optional wrapper invoked around each validated
            procedure call for DI scope or middleware integration.

    Returns:
        The JSON-RPC response object, list of responses, or ``None`` if no
        response is required.

    """
    if isinstance(payload, list):
        if not payload:
            return _error_body(None, INVALID_REQUEST, "Invalid Request")
        responses = [
            response
            for response in [
                await _process_entry(
                    entry,
                    registry,
                    in_batch=True,
                    result_encoder=result_encoder,
                    entry_executor=entry_executor,
                )
                for entry in payload
            ]
            if response is not None
        ]
        return responses or None
    return await _process_entry(
        payload,
        registry,
        result_encoder=result_encoder,
        entry_executor=entry_executor,
    )


async def _maybe_await(value: Any) -> Any:
    if inspect.isawaitable(value):
        return await value
    return value


async def run_stream_call(
    call: _StreamCall,
    registry: ProcedureRegistry,
    *,
    on_item: Callable[[Any, dict[str, str] | None], Awaitable[None] | None],
    on_done: Callable[[], Awaitable[None] | None],
    on_error: Callable[[int, str, Any, bool], Awaitable[None] | None],
    item_encoder: ResultEncoder | None = None,
    stream_executor: StreamExecutor | None = None,
) -> None:
    """Execute a validated streaming call and drive transport lifecycle callbacks.

    Args:
        call: Classified streaming call carrying the bound procedure and kwargs.
        registry: Procedure registry providing custom type encoders.
        on_item: Callback invoked for each encoded element and optional meta.
        on_done: Callback invoked when the generator exhausts cleanly.
        on_error: Callback invoked with ``(code, message, data, is_rpc_error)``
            when the generator raises ``RpcError`` or an unexpected exception.
        item_encoder: Optional encoder replacing ``encode_with_meta`` for
            outgoing stream items.
        stream_executor: Optional wrapper invoked around the stream iteration
            lifecycle for DI scope or middleware integration.

    Raises:
        asyncio.CancelledError: Re-raised when the active stream task is
            cancelled.

    """
    encode_fn = item_encoder or _default_result_encoder

    async def _iterate(call_kwargs: dict[str, Any]) -> None:
        agen: AsyncGenerator[Any, None] | None = None
        try:
            agen = _ensure_async_iter(call.info.func(**call_kwargs))
            async for item in agen:
                json_data, meta = encode_fn(item, registry.meta_encoders)
                await _maybe_await(on_item(json_data, meta or None))
        finally:
            if agen is not None:
                await agen.aclose()

    try:
        if stream_executor is not None:
            await stream_executor(call, _iterate)
        else:
            await _iterate(call.kwargs)
    except asyncio.CancelledError:
        raise
    except RpcError as err:
        _logger.warning("RPC streaming procedure %r failed", call.info.name, exc_info=err)
        try:
            await _maybe_await(on_error(err.code, err.message, err.data, True))
        except Exception:
            _logger.exception("RPC streaming procedure %r: failed to send error event", call.info.name)
    except Exception:
        _logger.exception("RPC streaming procedure %r failed", call.info.name)
        try:
            await _maybe_await(on_error(INTERNAL_ERROR, "Internal error", None, False))
        except Exception:
            _logger.exception("RPC streaming procedure %r: failed to send error event", call.info.name)
    else:
        try:
            await _maybe_await(on_done())
        except asyncio.CancelledError:
            raise
        except Exception:
            _logger.exception("RPC streaming procedure %r: failed to send done event", call.info.name)
