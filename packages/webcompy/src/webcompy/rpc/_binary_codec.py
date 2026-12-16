"""WCPB v1 binary sidecar framing codec for RPC and Web Worker payloads."""

from __future__ import annotations

import dataclasses
import json
import re
import secrets
import struct
import types
import typing
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

from webcompy.exception import WebComPyException
from webcompy.hydration._transfer_meta import _escape_token, _resolve_segments, encode_with_meta

if TYPE_CHECKING:
    from webcompy.rpc._registry import ProcedureRegistry

WCPB_MAGIC = b"WCPB"
"""4-byte magic prefix identifying a WCPB binary frame."""

WCPB_VERSION = 1
"""Wire format version implemented by the WCPB v1 codec."""

WCPB_FLAGS_NONE = 0
"""Default flags byte for uncompressed WCPB v1 frames."""

WCPB_FRAME_MEDIA_TYPE = "application/vnd.webcompy.rpc-frame+bin"
"""MIME media type for single/batch WCPB v1 RPC frames."""

WCPB_STREAM_MEDIA_TYPE = "application/vnd.webcompy.rpc-stream+bin"
"""MIME media type for length-prefixed WCPB v1 streaming responses."""

DEFAULT_MAX_WCPB_FRAME_BYTES = 268_435_456
"""Default maximum byte size accepted for a single WCPB frame (256 MiB)."""

DEFAULT_MAX_WCPB_JSON_BYTES = 16_777_216
"""Default maximum byte size accepted for the JSON envelope inside a WCPB frame (16 MiB)."""

DEFAULT_MAX_WCPB_BUFFERS = 4096
"""Default maximum number of binary sidecar buffers accepted in a WCPB frame."""

_HEADER_STRUCT = struct.Struct(">4sBBI")
_UINT32_STRUCT = struct.Struct(">I")
_BINARY_TYPES = (bytes, bytearray, memoryview)


class WcpbDecodeError(WebComPyException):
    """Raised when a WCPB binary frame or stream chunk fails structural or bounds validation.

    Args:
        message: Error description.
        frames: Decoded stream frames preceding the failure within the same chunk.

    Attributes:
        frames: Decoded stream frames preceding the failure within the same chunk.

    """

    def __init__(self, message: str = "", *, frames: tuple[Any, ...] = ()) -> None:
        super().__init__(message)
        self.frames = frames


class _FrameBuilder:
    """Accumulator extracting binary leaves and finalizing outer JSON-RPC frames."""

    def __init__(self) -> None:
        self._nonce: str | None = None
        self._marker_prefix = ""
        self._buffers: list[bytes] = []
        self._markers: dict[str, tuple[int, str]] = {}

    @property
    def buffers(self) -> tuple[bytes, ...]:
        """Ordered tuple of extracted binary sidecar buffers."""
        return tuple(self._buffers)

    def _next_marker(self, data: bytes, kind: str) -> str:
        if self._nonce is None:
            self._nonce = secrets.token_hex(16)
            self._marker_prefix = f"\x00__wcp_bin_{self._nonce}_"
        idx = len(self._buffers)
        self._buffers.append(data)
        marker = f"{self._marker_prefix}{idx}__"
        self._markers[marker] = (idx, kind)
        return marker

    def extract(
        self,
        value: Any,
        *,
        type_handlers: Mapping[type, tuple[str, Callable[[Any], Any]]] | None = None,
        _seen: set[int] | None = None,
    ) -> Any:
        """Replace ``bytes``, ``bytearray``, and ``memoryview`` leaves with markers.

        Expands dataclasses not handled by ``type_handlers`` into dicts before
        ``encode_with_meta`` so immutable or validating dataclasses do not fail
        when binary fields hold temporary placeholder tokens.

        Args:
            value: Arbitrary Python value to prepare for encoding.
            type_handlers: Optional mapping of custom types passed through untouched.
            _seen: Internal cycle-detection set of object ids.

        Returns:
            Cloned structure ready for ``encode_with_meta``.

        Raises:
            WebComPyException: If a circular reference is encountered.

        """
        if value is None or (isinstance(value, (bool, int, float, str)) and not isinstance(value, Enum)):
            return value
        if isinstance(value, bytearray):
            return self._next_marker(bytes(value), "bytearray")
        if isinstance(value, bytes):
            return self._next_marker(value, "bytes")
        if isinstance(value, memoryview):
            return self._next_marker(value.tobytes(), "bytes")
        if isinstance(value, (datetime, date, time, Decimal, Path, UUID, Enum)):
            return value
        if type_handlers and type(value) in type_handlers:
            return value

        seen = _seen if _seen is not None else set()
        obj_id = id(value)
        if obj_id in seen:
            raise WebComPyException("Circular reference detected while extracting binary buffers")
        seen.add(obj_id)
        try:
            if isinstance(value, dict):
                return {k: self.extract(v, type_handlers=type_handlers, _seen=seen) for k, v in value.items()}
            if isinstance(value, list):
                return [self.extract(v, type_handlers=type_handlers, _seen=seen) for v in value]
            if isinstance(value, tuple):
                return tuple(self.extract(v, type_handlers=type_handlers, _seen=seen) for v in value)
            if isinstance(value, set):
                return {self.extract(v, type_handlers=type_handlers, _seen=seen) for v in value}
            if isinstance(value, frozenset):
                return frozenset(self.extract(v, type_handlers=type_handlers, _seen=seen) for v in value)
            model_dump = getattr(value, "model_dump", None)
            if callable(model_dump):
                return self.extract(model_dump(), type_handlers=type_handlers, _seen=seen)
            if dataclasses.is_dataclass(value) and not isinstance(value, type):
                return {
                    f.name: self.extract(getattr(value, f.name), type_handlers=type_handlers, _seen=seen)
                    for f in dataclasses.fields(value)
                }
            return value
        finally:
            seen.discard(obj_id)

    def encode_value(
        self,
        value: Any,
        type_handlers: Mapping[type, tuple[str, Callable[[Any], Any]]],
    ) -> tuple[Any, dict[str, str] | None]:
        """Extract binary buffers first, then encode with transfer metadata tags.

        Matches the ``ResultEncoder`` signature so it plugs directly into
        core JSON-RPC dispatch and stream encoding without modifying
        ``encode_with_meta`` or ``BUILTIN_META_TAGS``.

        Args:
            value: Python value to encode.
            type_handlers: Mapping of custom Python types to encoders.

        Returns:
            Tuple of ``(json_value, meta_dict_or_none)``.

        """
        prev_buf_count = len(self._buffers)
        prev_markers = set(self._markers)
        succeeded = False
        try:
            prepared = self.extract(value, type_handlers=type_handlers)
            json_val, meta = encode_with_meta(prepared, type_handlers=type_handlers)
            succeeded = True
        finally:
            if not succeeded:
                del self._buffers[prev_buf_count:]
                for marker in list(self._markers):
                    if marker not in prev_markers:
                        del self._markers[marker]
        return json_val, meta or None

    def _strip_markers(self, node: Any, path: str, bin_map: dict[str, list[Any]]) -> Any:
        if isinstance(node, str) and node.startswith(self._marker_prefix) and node in self._markers:
            idx, kind = self._markers[node]
            bin_map[path] = [idx, kind]
            return None
        if isinstance(node, dict):
            return {k: self._strip_markers(v, f"{path}/{_escape_token(str(k))}", bin_map) for k, v in node.items()}
        if isinstance(node, (list, tuple, set, frozenset)):
            return [self._strip_markers(item, f"{path}/{i}", bin_map) for i, item in enumerate(node)]
        return node

    def finalize(self, rpc_payload: Any) -> tuple[str, tuple[bytes, ...]]:
        """Build the serialized outer frame string and ordered transferable buffer tuple.

        Args:
            rpc_payload: JSON-RPC request, batch array, or response object.

        Returns:
            Tuple of ``(serialized_frame_json, ordered_binary_buffers)``.

        """
        bin_map: dict[str, list[Any]] = {}
        clean_payload = self._strip_markers(rpc_payload, "", bin_map) if self._markers else rpc_payload
        frame: dict[str, Any] = {"rpc": clean_payload}
        if bin_map:
            frame["bin"] = bin_map
        return json.dumps(frame), tuple(self._buffers)


def pack_frame(rpc_payload: Any, builder: _FrameBuilder | None = None) -> tuple[str, tuple[bytes, ...]]:
    """Serialize ``rpc_payload`` into a sidecar frame paired with extracted buffers.

    Args:
        rpc_payload: JSON-RPC envelope or batch array already encoded or using
            placeholders from ``builder``.
        builder: Optional pre-populated :class:`_FrameBuilder`. When ``None``,
            serializes ``rpc_payload`` directly without binary extraction.

    Returns:
        Tuple of ``(serialized_frame_json, ordered_binary_buffers)``.

    """
    active = builder if builder is not None else _FrameBuilder()
    return active.finalize(rpc_payload)


def _set_at_pointer(root: Any, segments: list[str], value: Any, *, path: str) -> Any:
    if not segments:
        return value
    node = root
    for seg in segments[:-1]:
        if isinstance(node, dict):
            if seg not in node:
                raise ValueError(f"Binary sidecar pointer {path!r} does not exist in frame payload")
            node = node[seg]
        elif isinstance(node, list):
            if not seg.isdigit():
                raise ValueError(f"Binary sidecar pointer {path!r} expected list index, got {seg!r}")
            idx = int(seg)
            if idx >= len(node):
                raise ValueError(f"Binary sidecar pointer {path!r} index out of range")
            node = node[idx]
        else:
            raise ValueError(f"Binary sidecar pointer {path!r} cannot traverse {type(node).__name__}")
    leaf = segments[-1]
    if isinstance(node, dict):
        if leaf not in node:
            raise ValueError(f"Binary sidecar pointer {path!r} leaf does not exist in frame payload")
        node[leaf] = value
        return root
    if isinstance(node, list):
        if not leaf.isdigit():
            raise ValueError(f"Binary sidecar pointer {path!r} expected list index, got {leaf!r}")
        idx = int(leaf)
        if idx >= len(node):
            raise ValueError(f"Binary sidecar pointer {path!r} index out of range")
        node[idx] = value
        return root
    raise ValueError(f"Binary sidecar pointer {path!r} cannot write to {type(node).__name__}")


def _rehydrate_bin_map(
    rpc_payload: Any,
    bin_map: Any,
    buffers: Sequence[bytes | bytearray | memoryview],
    *,
    require_all_referenced: bool = False,
) -> Any:
    if not bin_map:
        if require_all_referenced and buffers:
            raise ValueError("Unreferenced binary buffer(s) in frame")
        return rpc_payload
    if not isinstance(bin_map, Mapping):
        raise ValueError("Malformed binary sidecar frame: 'bin' must be a mapping")
    referenced: set[int] = set()
    for path, spec in sorted(bin_map.items(), key=lambda item: item[0].count("/"), reverse=True):
        if not isinstance(path, str):
            raise ValueError("Malformed binary sidecar frame: binary pointer keys must be strings")
        if not isinstance(spec, list) or len(spec) != 2:
            raise ValueError(f"Malformed binary descriptor at {path!r}")
        buf_idx, kind = spec
        if isinstance(buf_idx, bool) or not isinstance(buf_idx, int) or buf_idx < 0 or buf_idx >= len(buffers):
            raise ValueError(f"Binary buffer index {buf_idx!r} out of range at {path!r}")
        referenced.add(buf_idx)
        raw_buf = buffers[buf_idx]
        if kind == "bytes":
            restored: bytes | bytearray = bytes(raw_buf)
        elif kind == "bytearray":
            restored = bytearray(raw_buf)
        else:
            raise ValueError(f"Unsupported binary buffer kind {kind!r} at {path!r}")
        segments = _resolve_segments(path)
        rpc_payload = _set_at_pointer(rpc_payload, segments, restored, path=path)
    if require_all_referenced and len(referenced) != len(buffers):
        raise ValueError("Unreferenced binary buffer(s) in frame")
    return rpc_payload


def unpack_frame(raw_frame: str, buffers: Sequence[bytes] = ()) -> Any:
    """Parse an inbound sidecar frame and rehydrate binary buffers into the RPC payload.

    Args:
        raw_frame: JSON-serialized outer frame containing ``"rpc"`` and optional
            ``"bin"`` JSON Pointer map.
        buffers: Ordered sequence of received binary buffers.

    Returns:
        Rehydrated JSON-RPC payload ready for transfer-meta and typed decoding.

    Raises:
        ValueError: If the frame JSON, ``"bin"`` sidecar schema, or buffer
            references are malformed.

    """
    try:
        frame = json.loads(raw_frame)
    except Exception as err:
        raise ValueError(f"Malformed worker frame JSON: {err}") from err
    if not isinstance(frame, dict) or "rpc" not in frame:
        raise ValueError("Malformed worker frame: expected object with 'rpc' key")
    return _rehydrate_bin_map(frame["rpc"], frame.get("bin"), buffers)


def _encode_wcpb_with_builder(rpc_payload: Any, builder: _FrameBuilder | None = None) -> bytes:
    frame_json, buffers = pack_frame(rpc_payload, builder)
    json_bytes = frame_json.encode("utf-8")
    parts: list[bytes] = [
        _HEADER_STRUCT.pack(WCPB_MAGIC, WCPB_VERSION, WCPB_FLAGS_NONE, len(json_bytes)),
        json_bytes,
        _UINT32_STRUCT.pack(len(buffers)),
    ]
    for buf in buffers:
        parts.append(_UINT32_STRUCT.pack(len(buf)))
        parts.append(buf)
    return b"".join(parts)


def encode_wcpb(rpc_payload: Any) -> bytes:
    """Encode ``rpc_payload`` into a ``WCPB`` v1 binary frame.

    Automatically extracts nested ``bytes``, ``bytearray``, and ``memoryview``
    leaves into sidecar buffers without Base64 expansion. Non-binary leaves
    must already be JSON-compatible (``encode_with_meta`` handles typed RPC
    values beforehand).

    Args:
        rpc_payload: JSON-RPC request, batch array, response, or stream event object.

    Returns:
        Self-delimiting ``WCPB`` v1 binary frame bytes.

    """
    builder = _FrameBuilder()
    prepared = builder.extract(rpc_payload)
    return _encode_wcpb_with_builder(prepared, builder)


def decode_wcpb(
    data: bytes | bytearray | memoryview,
    *,
    max_frame_bytes: int = DEFAULT_MAX_WCPB_FRAME_BYTES,
    max_json_bytes: int = DEFAULT_MAX_WCPB_JSON_BYTES,
    max_buffers: int = DEFAULT_MAX_WCPB_BUFFERS,
) -> Any:
    """Decode a ``WCPB`` v1 binary frame with fail-closed bounds validation.

    Args:
        data: Raw ``WCPB`` v1 frame bytes or buffer view.
        max_frame_bytes: Maximum allowed total frame byte length.
        max_json_bytes: Maximum allowed UTF-8 JSON envelope byte length.
        max_buffers: Maximum allowed number of trailing binary buffers.

    Returns:
        Rehydrated JSON-RPC payload with ``bytes`` and ``bytearray`` leaves restored.

    Raises:
        WcpbDecodeError: If the frame fails header, bounds, JSON, pointer, or
            buffer validation.

    """
    try:
        view = memoryview(data)
    except TypeError as err:
        raise WcpbDecodeError(f"Expected bytes-like WCPB payload: {err}") from err
    total_len = len(view)
    if total_len < 14:
        raise WcpbDecodeError(f"Truncated WCPB frame: expected at least 14 bytes, got {total_len}")
    if total_len > max_frame_bytes:
        raise WcpbDecodeError(f"WCPB frame size {total_len} exceeds max_frame_bytes ({max_frame_bytes})")

    magic, version, flags, json_len = _HEADER_STRUCT.unpack_from(view, 0)
    if magic != WCPB_MAGIC:
        raise WcpbDecodeError(f"Invalid WCPB magic bytes: {bytes(magic)!r}")
    if version != WCPB_VERSION:
        raise WcpbDecodeError(f"Unsupported WCPB version: {version}")
    if flags != WCPB_FLAGS_NONE:
        raise WcpbDecodeError(f"Unsupported WCPB flags: {flags}")
    if json_len > max_json_bytes:
        raise WcpbDecodeError(f"WCPB JSON length {json_len} exceeds max_json_bytes ({max_json_bytes})")
    if 10 + json_len + 4 > total_len:
        raise WcpbDecodeError("Truncated WCPB frame: JSON envelope exceeds frame bounds")

    try:
        json_text = bytes(view[10 : 10 + json_len]).decode("utf-8")
        frame = json.loads(json_text)
    except (UnicodeDecodeError, ValueError) as err:
        raise WcpbDecodeError(f"Malformed WCPB JSON envelope: {err}") from err
    if not isinstance(frame, dict) or "rpc" not in frame:
        raise WcpbDecodeError("Malformed WCPB frame: expected object with 'rpc' key")

    offset = 10 + json_len
    buf_count = _UINT32_STRUCT.unpack_from(view, offset)[0]
    offset += 4
    if buf_count > max_buffers:
        raise WcpbDecodeError(f"WCPB buffer count {buf_count} exceeds max_buffers ({max_buffers})")

    buf_views: list[memoryview] = []
    for _ in range(buf_count):
        if offset + 4 > total_len:
            raise WcpbDecodeError("Truncated WCPB frame: missing buffer length prefix")
        buf_len = _UINT32_STRUCT.unpack_from(view, offset)[0]
        offset += 4
        if offset + buf_len > total_len:
            raise WcpbDecodeError("Truncated WCPB frame: buffer payload exceeds frame bounds")
        buf_views.append(view[offset : offset + buf_len])
        offset += buf_len

    if offset != total_len:
        raise WcpbDecodeError(f"Trailing bytes in WCPB frame: {total_len - offset} unconsumed byte(s)")

    try:
        return _rehydrate_bin_map(frame["rpc"], frame.get("bin"), buf_views, require_all_referenced=True)
    except ValueError as err:
        raise WcpbDecodeError(str(err)) from err


def encode_wcpb_stream_chunk(event_payload: dict[str, Any], builder: _FrameBuilder | None = None) -> bytes:
    """Encode one streaming event envelope as ``[4B frame_len][WCPB v1 frame]``.

    Args:
        event_payload: Stream event mapping (``item``, ``done``, or ``error``).
        builder: Optional pre-populated :class:`_FrameBuilder`.

    Returns:
        Length-prefixed WCPB v1 stream chunk bytes.

    """
    frame = _encode_wcpb_with_builder(event_payload, builder) if builder is not None else encode_wcpb(event_payload)
    return _UINT32_STRUCT.pack(len(frame)) + frame


class WcpbStreamDecoder:
    """Incremental decoder for length-prefixed ``WCPB`` v1 HTTP stream chunks.

    Args:
        max_frame_bytes: Maximum allowed byte size per stream frame.
        max_json_bytes: Maximum allowed JSON envelope size per stream frame.
        max_buffers: Maximum allowed sidecar buffer count per stream frame.

    """

    def __init__(
        self,
        *,
        max_frame_bytes: int = DEFAULT_MAX_WCPB_FRAME_BYTES,
        max_json_bytes: int = DEFAULT_MAX_WCPB_JSON_BYTES,
        max_buffers: int = DEFAULT_MAX_WCPB_BUFFERS,
    ) -> None:
        self._max_frame_bytes = max_frame_bytes
        self._max_json_bytes = max_json_bytes
        self._max_buffers = max_buffers
        self._buffer = bytearray()
        self._expected_len: int | None = None

    @property
    def has_partial(self) -> bool:
        """Whether unconsumed header or frame bytes remain buffered."""
        return len(self._buffer) > 0 or self._expected_len is not None

    def feed(self, chunk: bytes | bytearray | memoryview) -> list[Any]:
        """Feed a network byte chunk and decode any completed WCPB frames.

        Args:
            chunk: Incoming raw bytes from ``ByteFetchStream``.

        Returns:
            List of decoded event dicts in arrival order.

        Raises:
            WcpbDecodeError: If a length prefix is zero/oversized or a frame is
                malformed.

        """
        if chunk:
            self._buffer.extend(chunk)
        frames: list[Any] = []
        while True:
            expected_len = self._expected_len
            if expected_len is None:
                if len(self._buffer) < 4:
                    break
                frame_len = _UINT32_STRUCT.unpack_from(self._buffer, 0)[0]
                if frame_len == 0 or frame_len > self._max_frame_bytes:
                    raise WcpbDecodeError(
                        f"WCPB stream frame length {frame_len} out of bounds (1..{self._max_frame_bytes})",
                        frames=tuple(frames),
                    )
                del self._buffer[:4]
                self._expected_len = frame_len
                expected_len = frame_len
            if len(self._buffer) < expected_len:
                break
            frame_len = expected_len
            frame_view = memoryview(self._buffer)[:frame_len]
            try:
                decoded = decode_wcpb(
                    frame_view,
                    max_frame_bytes=self._max_frame_bytes,
                    max_json_bytes=self._max_json_bytes,
                    max_buffers=self._max_buffers,
                )
            except WcpbDecodeError as err:
                raise WcpbDecodeError(str(err), frames=tuple(frames)) from err
            finally:
                frame_view.release()
            del self._buffer[:frame_len]
            self._expected_len = None
            frames.append(decoded)
        return frames


_BINARY_ANNOTATION_RE = re.compile(r"\b(?:bytes|bytearray|memoryview)\b")


def _schema_has_binary(
    tp: Any,
    registry: ProcedureRegistry | None = None,
    *,
    _seen: set[type] | None = None,
) -> bool:
    """Return whether ``tp`` or its nested fields/type args can carry binary buffers."""
    if tp is None:
        return False
    if isinstance(tp, str):
        return bool(_BINARY_ANNOTATION_RE.search(tp))
    if tp in _BINARY_TYPES:
        return True
    if isinstance(tp, type):
        if registry is not None and tp in registry.meta_encoders:
            return False
        if dataclasses.is_dataclass(tp):
            seen = _seen if _seen is not None else set()
            if tp in seen:
                return False
            seen.add(tp)
            try:
                try:
                    hints = typing.get_type_hints(tp)
                except Exception:
                    hints = {}
                for field_info in dataclasses.fields(tp):
                    field_type = hints.get(field_info.name, field_info.type)
                    if _schema_has_binary(field_type, registry, _seen=seen):
                        return True
                return False
            finally:
                seen.discard(tp)
        return False

    origin = typing.get_origin(tp)
    if origin is None:
        return False
    if origin is typing.Annotated:
        args = typing.get_args(tp)
        return bool(args) and _schema_has_binary(args[0], registry, _seen=_seen)
    if origin is typing.Union or origin is types.UnionType:
        return any(_schema_has_binary(arg, registry, _seen=_seen) for arg in typing.get_args(tp))
    if origin in _BINARY_TYPES:
        return True
    return any(arg is not Ellipsis and _schema_has_binary(arg, registry, _seen=_seen) for arg in typing.get_args(tp))


__all__ = [
    "DEFAULT_MAX_WCPB_BUFFERS",
    "DEFAULT_MAX_WCPB_FRAME_BYTES",
    "DEFAULT_MAX_WCPB_JSON_BYTES",
    "WCPB_FLAGS_NONE",
    "WCPB_FRAME_MEDIA_TYPE",
    "WCPB_MAGIC",
    "WCPB_STREAM_MEDIA_TYPE",
    "WCPB_VERSION",
    "WcpbDecodeError",
    "WcpbStreamDecoder",
    "_FrameBuilder",
    "_encode_wcpb_with_builder",
    "_schema_has_binary",
    "decode_wcpb",
    "encode_wcpb",
    "encode_wcpb_stream_chunk",
    "pack_frame",
    "unpack_frame",
]
