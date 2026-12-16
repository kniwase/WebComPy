"""Metadata side channel for typed response deserialization."""

from __future__ import annotations

import base64
import dataclasses
import logging
from collections.abc import Callable, Mapping
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import UUID

from webcompy.exception import WebComPyException

_logger = logging.getLogger(__name__)

META_HEADER_NAME = "X-WebComPy-Transfer-Meta"
"""HTTP header carrying the transfer meta map in header mode."""
META_BODY_KEY = "__webcompy_transfer_meta__"
"""Body key carrying the transfer meta map in body mode."""


def _qualified_type_name(cls: type) -> str:
    return f"{cls.__module__}.{cls.__qualname__}"


def encode_with_meta(
    value: Any,
    *,
    type_handlers: Mapping[type, tuple[str, Callable[[Any], Any]]] | None = None,
) -> tuple[Any, dict[str, str]]:
    """Encode a value for JSON alongside a map of type-tag metadata.

    Non-JSON types are converted into JSON-friendly forms, and each
    conversion is recorded as a JSON Pointer path-to-type-tag entry in
    the returned metadata map.

    Args:
        value: Value to encode.
        type_handlers: Optional mapping of types to ``(tag, encoder)``
            pairs for custom types.

    Returns:
        A tuple of the encoded JSON-friendly value and the metadata map
        of JSON Pointer paths to type tags.

    """
    meta: dict[str, str] = {}
    json_data = _encode_value(value, path="", meta=meta, _seen=set(), type_handlers=type_handlers)
    return json_data, meta


def merge_meta_into_body(json_data: Any, meta: Mapping[str, str]) -> dict[str, Any]:
    """Merge the transfer meta map into a JSON response body.

    Body mode requires a top-level JSON object so the meta map can be
    embedded under ``META_BODY_KEY``.

    Args:
        json_data: Response body to attach the meta map to.
        meta: Map of JSON Pointer paths to type tags.

    Returns:
        A dict combining ``json_data`` with the embedded meta map.

    Raises:
        WebComPyException: If ``json_data`` is not a dict.

    """
    if not isinstance(json_data, dict):
        raise WebComPyException(
            "Body transfer mode requires a top-level JSON object payload, got "
            f"{type(json_data).__name__}. Use header mode, or restructure the payload as an object."
        )
    return {**json_data, META_BODY_KEY: dict(meta)}


def apply_transfer_meta(
    data: Any,
    meta: Mapping[str, str] | None,
    *,
    strict: bool = False,
    decoders: Mapping[str, Callable[[Any], Any]] | None = None,
) -> Any:
    """Apply transfer meta type tags to decoded JSON data.

    Walks the meta map in order of path depth and decodes each tagged
    value, rebuilding the structure without mutating ``data``.

    Args:
        data: JSON-decoded response value.
        meta: Map of JSON Pointer paths to type tags, or ``None`` for a
            no-op.
        strict: Whether unknown tags raise instead of warning.
        decoders: Optional mapping of type tags to decoder callables,
            merged over the built-in decoders.

    Returns:
        The decoded value with tagged entries converted.

    Raises:
        ValueError: If ``meta`` is not a mapping or a meta path does not
            exist in ``data``.

    """
    if meta is None:
        return data
    if not isinstance(meta, Mapping):
        raise ValueError(f"Transfer meta must be a mapping of path to type tag, got {type(meta).__name__}")
    if not meta:
        return data
    effective_decoders = {**_DECODERS, **decoders} if decoders else _DECODERS
    result = data
    for path, tag in sorted(meta.items(), key=lambda item: item[0].count("/"), reverse=True):
        segments = _resolve_segments(path)
        if not segments:
            result = _decode_tagged(tag, result, strict=strict, path=path, decoders=effective_decoders)
            continue
        result = _replace_at_path(result, segments, tag, strict=strict, path=path, decoders=effective_decoders)
    return result


def _replace_at_path(
    node: Any,
    segments: list[str],
    tag: str,
    *,
    strict: bool,
    path: str,
    decoders: Mapping[str, Callable[[Any], Any]],
) -> Any:
    head, *rest = segments
    if isinstance(node, dict):
        if head not in node:
            raise ValueError(f"Transfer meta path {path!r} does not exist in response data")
        new_node = dict(node)
        if rest:
            new_node[head] = _replace_at_path(node[head], rest, tag, strict=strict, path=path, decoders=decoders)
        else:
            new_node[head] = _decode_tagged(tag, node[head], strict=strict, path=path, decoders=decoders)
        return new_node
    if isinstance(node, list):
        if not head.isdigit():
            raise ValueError(f"Transfer meta path {path!r} does not exist in response data")
        index = int(head)
        try:
            child = node[index]
        except IndexError:
            raise ValueError(f"Transfer meta path {path!r} does not exist in response data") from None
        new_node = list(node)
        if rest:
            new_node[index] = _replace_at_path(child, rest, tag, strict=strict, path=path, decoders=decoders)
        else:
            new_node[index] = _decode_tagged(tag, child, strict=strict, path=path, decoders=decoders)
        return new_node
    raise ValueError(f"Transfer meta path {path!r} does not exist in response data")


def _encode_value(
    value: Any,
    *,
    path: str,
    meta: dict[str, str],
    _seen: set[int],
    type_handlers: Mapping[type, tuple[str, Callable[[Any], Any]]] | None,
) -> Any:
    if value is None or (isinstance(value, (bool, int, float, str)) and not isinstance(value, Enum)):
        return value

    obj_id = id(value)
    if obj_id in _seen:
        raise WebComPyException(f"Circular reference detected while encoding value at path {path!r}")
    _seen.add(obj_id)
    try:
        if isinstance(value, dict):
            return {
                k: _encode_value(
                    v, path=f"{path}/{_escape_token(str(k))}", meta=meta, _seen=_seen, type_handlers=type_handlers
                )
                for k, v in value.items()
            }

        if isinstance(value, list):
            return [
                _encode_value(v, path=f"{path}/{i}", meta=meta, _seen=_seen, type_handlers=type_handlers)
                for i, v in enumerate(value)
            ]

        if isinstance(value, datetime):
            meta[path] = "datetime"
            return value.isoformat()
        if isinstance(value, date):
            meta[path] = "date"
            return value.isoformat()
        if isinstance(value, time):
            meta[path] = "time"
            return value.isoformat()
        if isinstance(value, frozenset):
            meta[path] = "frozenset"
            return [
                _encode_value(v, path=f"{path}/{i}", meta=meta, _seen=_seen, type_handlers=type_handlers)
                for i, v in enumerate(value)
            ]
        if isinstance(value, set):
            meta[path] = "set"
            return [
                _encode_value(v, path=f"{path}/{i}", meta=meta, _seen=_seen, type_handlers=type_handlers)
                for i, v in enumerate(value)
            ]
        if isinstance(value, bytes):
            meta[path] = "bytes"
            return base64.b64encode(value).decode("ascii")
        if isinstance(value, bytearray):
            meta[path] = "bytearray"
            return base64.b64encode(bytes(value)).decode("ascii")
        if isinstance(value, memoryview):
            meta[path] = "bytes"
            return base64.b64encode(value.tobytes()).decode("ascii")
        if isinstance(value, Decimal):
            meta[path] = "decimal"
            return str(value)
        if isinstance(value, tuple):
            meta[path] = "tuple"
            return [
                _encode_value(v, path=f"{path}/{i}", meta=meta, _seen=_seen, type_handlers=type_handlers)
                for i, v in enumerate(value)
            ]
        if isinstance(value, Path):
            meta[path] = "path"
            return str(value)
        if isinstance(value, UUID):
            meta[path] = "uuid"
            return str(value)
        if isinstance(value, Enum):
            return _encode_value(value.value, path=path, meta=meta, _seen=_seen, type_handlers=type_handlers)

        if type_handlers:
            handler = type_handlers.get(type(value))
            if handler is not None:
                tag, encoder = handler
                meta[path] = tag
                return encoder(value)

        model_dump = getattr(value, "model_dump", None)
        if callable(model_dump):
            return _encode_value(model_dump(), path=path, meta=meta, _seen=_seen, type_handlers=type_handlers)

        if dataclasses.is_dataclass(value) and not isinstance(value, type):
            return {
                f.name: _encode_value(
                    getattr(value, f.name),
                    path=f"{path}/{_escape_token(f.name)}",
                    meta=meta,
                    _seen=_seen,
                    type_handlers=type_handlers,
                )
                for f in dataclasses.fields(value)
            }

        raise WebComPyException(f"Cannot encode value of type {type(value).__name__} at path {path!r}")
    finally:
        _seen.discard(obj_id)


def _escape_token(token: str) -> str:
    return token.replace("~", "~0").replace("/", "~1")


def _resolve_segments(path: str) -> list[str]:
    if path == "":
        return []
    if not path.startswith("/"):
        raise ValueError(f"Invalid transfer meta path {path!r}: expected a JSON Pointer")
    return [_unescape_token(segment) for segment in path[1:].split("/")]


def _unescape_token(token: str) -> str:
    return token.replace("~1", "/").replace("~0", "~")


def _decode_tagged(
    tag: str,
    value: Any,
    *,
    strict: bool,
    path: str,
    decoders: Mapping[str, Callable[[Any], Any]],
) -> Any:
    decoder = decoders.get(tag)
    if decoder is None:
        if strict:
            raise ValueError(f"Unknown transfer meta tag {tag!r} at path {path!r}")
        _logger.warning("Unknown transfer meta tag %r at path %r; leaving value as-is", tag, path)
        return value
    try:
        return decoder(value)
    except (TypeError, ValueError, ArithmeticError) as err:
        raise ValueError(f"Failed to decode value for transfer meta tag {tag!r} at path {path!r}") from err


def _decode_bytes(value: Any) -> Any:
    if not isinstance(value, str):
        raise TypeError("expected base64 string")
    return base64.b64decode(value)


def _decode_bytearray(value: Any) -> Any:
    if not isinstance(value, str):
        raise TypeError("expected base64 string")
    return bytearray(base64.b64decode(value))


def _decode_set(value: Any) -> Any:
    if not isinstance(value, list):
        raise TypeError("expected array")
    return set(value)


def _decode_frozenset(value: Any) -> Any:
    if not isinstance(value, list):
        raise TypeError("expected array")
    return frozenset(value)


def _decode_tuple(value: Any) -> Any:
    if not isinstance(value, list):
        raise TypeError("expected array")
    return tuple(value)


def _decode_decimal(value: Any) -> Any:
    if not isinstance(value, (str, int, float)):
        raise TypeError("expected string or number")
    return Decimal(str(value))


def _decode_isoformat(cls: Callable[[str], Any]) -> Callable[[Any], Any]:
    def decode(value: Any) -> Any:
        if not isinstance(value, str):
            raise TypeError("expected ISO string")
        return cls(value)

    return decode


def _decode_uuid(value: Any) -> Any:
    if not isinstance(value, str):
        raise TypeError("expected UUID string")
    return UUID(value)


def _decode_path(value: Any) -> Any:
    if not isinstance(value, str):
        raise TypeError("expected path string")
    return Path(value)


_DECODERS: dict[str, Callable[[Any], Any]] = {
    "datetime": _decode_isoformat(datetime.fromisoformat),
    "date": _decode_isoformat(date.fromisoformat),
    "time": _decode_isoformat(time.fromisoformat),
    "set": _decode_set,
    "frozenset": _decode_frozenset,
    "bytes": _decode_bytes,
    "bytearray": _decode_bytearray,
    "decimal": _decode_decimal,
    "tuple": _decode_tuple,
    "path": _decode_path,
    "uuid": _decode_uuid,
}

BUILTIN_META_TAGS: frozenset[str] = frozenset(_DECODERS.keys())
