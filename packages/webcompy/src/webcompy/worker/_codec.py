"""Zero-copy binary sidecar framing codec for Web Worker RPC payloads."""

from __future__ import annotations

import dataclasses
import json
import secrets
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import UUID

from webcompy.exception import WebComPyException
from webcompy.hydration._transfer_meta import _escape_token, _resolve_segments, encode_with_meta


class _FrameBuilder:
    """Accumulator extracting binary leaves and finalizing outer JSON-RPC frames."""

    def __init__(self) -> None:
        self._nonce = secrets.token_hex(16)
        self._marker_prefix = f"\x00__wcp_bin_{self._nonce}_"
        self._buffers: list[bytes] = []
        self._markers: dict[str, tuple[int, str]] = {}

    def _next_marker(self, data: bytes, kind: str) -> str:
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
            raise WebComPyException("Circular reference detected while extracting binary worker buffers")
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
        if isinstance(node, list):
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
    """Serialize ``rpc_payload`` into a worker frame paired with extracted buffers.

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


def unpack_frame(raw_frame: str, buffers: Sequence[bytes] = ()) -> Any:
    """Parse an inbound worker frame and rehydrate binary buffers into the RPC payload.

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
    rpc_payload = frame["rpc"]
    bin_map = frame.get("bin")
    if not bin_map:
        return rpc_payload
    if not isinstance(bin_map, Mapping):
        raise ValueError("Malformed worker frame: 'bin' must be a mapping")
    for path, spec in sorted(bin_map.items(), key=lambda item: item[0].count("/"), reverse=True):
        if not isinstance(path, str):
            raise ValueError("Malformed worker frame: binary pointer keys must be strings")
        if not isinstance(spec, list) or len(spec) != 2:
            raise ValueError(f"Malformed binary descriptor at {path!r}")
        buf_idx, kind = spec
        if isinstance(buf_idx, bool) or not isinstance(buf_idx, int) or buf_idx < 0 or buf_idx >= len(buffers):
            raise ValueError(f"Binary buffer index {buf_idx!r} out of range at {path!r}")
        raw_buf = buffers[buf_idx]
        if kind == "bytes":
            restored: bytes | bytearray = bytes(raw_buf)
        elif kind == "bytearray":
            restored = bytearray(raw_buf)
        else:
            raise ValueError(f"Unsupported binary buffer kind {kind!r} at {path!r}")
        segments = _resolve_segments(path)
        rpc_payload = _set_at_pointer(rpc_payload, segments, restored, path=path)
    return rpc_payload
