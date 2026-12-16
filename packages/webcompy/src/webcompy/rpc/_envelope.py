"""Transport-neutral JSON-RPC 2.0 client envelope encoding and response decoding."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from webcompy.ajax._serde import from_json
from webcompy.hydration._transfer_meta import apply_transfer_meta, encode_with_meta
from webcompy.rpc._binary_codec import _FrameBuilder
from webcompy.rpc._errors import INTERNAL_ERROR, SERVER_ERROR, RpcError
from webcompy.rpc._registry import ProcedureRegistry

T = TypeVar("T")


def _encode_params(
    registry: ProcedureRegistry,
    envelope: dict[str, Any],
    params: Any,
    *,
    builder: _FrameBuilder | None = None,
) -> None:
    if builder is not None:
        json_params, meta = builder.encode_value(params, registry.meta_encoders)
    else:
        json_params, meta = encode_with_meta(params, type_handlers=registry.meta_encoders)
    envelope["params"] = json_params
    if meta:
        envelope["meta"] = meta


def _resolve_single(data: Any, result_type: type[T] | None, registry: ProcedureRegistry) -> Any:
    if not isinstance(data, dict) or data.get("jsonrpc") != "2.0":
        raise RpcError(SERVER_ERROR, "Malformed JSON-RPC response")
    if "error" in data:
        error = data["error"]
        if not isinstance(error, dict):
            raise RpcError(SERVER_ERROR, "Malformed JSON-RPC error response")
        code = error.get("code", INTERNAL_ERROR)
        message = error.get("message", "Unknown error")
        if not isinstance(code, int) or not isinstance(message, str):
            raise RpcError(SERVER_ERROR, "Malformed JSON-RPC error response")
        err_meta = data.get("meta") if "meta" in data else error.get("meta")
        err_data = _decode_error_data(error.get("data"), err_meta, registry)
        raise RpcError(code, message, err_data)
    result = data.get("result")
    meta = data.get("meta")
    if meta is not None:
        if not isinstance(meta, Mapping):
            raise RpcError(SERVER_ERROR, "Malformed meta in RPC response")
        try:
            result = apply_transfer_meta(result, meta, strict=False, decoders=registry.meta_decoders)
        except ValueError as err:
            raise RpcError(INTERNAL_ERROR, f"Failed to apply response meta: {err}") from err
    if result_type is None:
        return result
    try:
        return from_json(result_type, result)
    except (TypeError, ValueError) as err:
        raise RpcError(INTERNAL_ERROR, f"RPC result does not match schema: {err}") from err


def _decode_error_data(data: Any, meta: Any, registry: ProcedureRegistry) -> Any:
    if meta is None or not isinstance(meta, Mapping):
        return data
    try:
        return apply_transfer_meta(data, meta, strict=False, decoders=registry.meta_decoders)
    except ValueError:
        return data
