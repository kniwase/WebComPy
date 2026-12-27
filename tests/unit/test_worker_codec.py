"""Tests for Web Worker zero-copy Transferable sidecar binary codec."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, cast

import pytest

from webcompy.ajax._serde import from_json
from webcompy.exception import WebComPyException
from webcompy.hydration._transfer_meta import BUILTIN_META_TAGS, apply_transfer_meta
from webcompy.worker._codec import _FrameBuilder, pack_frame, unpack_frame


@dataclass(frozen=True)
class BinaryPayload:
    tag: str
    raw: bytes
    mutable: bytearray
    nested_mv: tuple[bytes, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.raw, bytes):
            raise TypeError("raw must be bytes")
        if not isinstance(self.mutable, bytearray):
            raise TypeError("mutable must be bytearray")


@dataclass(frozen=True)
class DatedBinary:
    created: datetime
    payload: bytes
    items: list[bytearray]
    unique_blobs: frozenset[bytes]


def test_builtin_meta_tags_remain_unmodified() -> None:
    assert "bytes" in BUILTIN_META_TAGS
    assert "bytes_ref" not in BUILTIN_META_TAGS
    assert "bin" not in BUILTIN_META_TAGS


def test_roundtrip_nested_bytes_bytearray_memoryview_with_post_init_dataclass() -> None:
    src = BinaryPayload(
        tag="frame/a~b",
        raw=b"\x00\x01\xffhello",
        mutable=bytearray(b"mut-data"),
        nested_mv=cast("Any", (memoryview(b"view-1"), b"bytes-2")),
    )
    builder = _FrameBuilder()
    encoded, meta = builder.encode_value({"params": src}, {})
    envelope = {"jsonrpc": "2.0", "method": "proc", "params": encoded["params"], "id": 1}
    if meta:
        envelope["meta"] = {
            (k[len("/params") :] if k.startswith("/params") else k): v for k, v in meta.items() if k != ""
        }
    raw_frame, buffers = builder.finalize(envelope)

    assert len(buffers) == 4
    assert buffers == (b"\x00\x01\xffhello", b"mut-data", b"view-1", b"bytes-2")
    assert '"bin"' in raw_frame
    meta = envelope.get("meta")
    assert "bytes" not in (meta.values() if isinstance(meta, dict) else ())

    unpacked = unpack_frame(raw_frame, buffers)
    assert isinstance(unpacked["params"]["raw"], bytes)
    assert isinstance(unpacked["params"]["mutable"], bytearray)
    rebuilt_params = apply_transfer_meta(unpacked["params"], unpacked.get("meta"), strict=True)
    decoded = from_json(BinaryPayload, rebuilt_params, strict=True)
    assert decoded == BinaryPayload(
        tag="frame/a~b",
        raw=b"\x00\x01\xffhello",
        mutable=bytearray(b"mut-data"),
        nested_mv=(b"view-1", b"bytes-2"),
    )
    assert isinstance(decoded.mutable, bytearray)


def test_roundtrip_combines_transfer_meta_frozenset_and_rfc6901_special_keys() -> None:
    ts = datetime(2026, 12, 6, 12, 30, 0)
    src = {
        "a/b~c": bytes([7, 8, 9]),
        "record": DatedBinary(
            created=ts,
            payload=b"payload",
            items=[bytearray(b"one"), bytearray(b"two")],
            unique_blobs=frozenset({b"x", b"y"}),
        ),
    }
    builder = _FrameBuilder()
    json_val, meta = builder.encode_value(src, {})
    body = {"jsonrpc": "2.0", "result": json_val, "id": 9}
    if meta:
        body["meta"] = meta
    raw_frame, buffers = builder.finalize(body)

    assert len(buffers) == 6
    assert "/result/a~1b~0c" in raw_frame

    restored = unpack_frame(raw_frame, buffers)
    resolved_result = apply_transfer_meta(restored["result"], restored.get("meta"), strict=True)
    assert resolved_result["a/b~c"] == b"\x07\x08\x09"
    assert resolved_result["record"]["created"] == ts
    assert resolved_result["record"]["payload"] == b"payload"
    assert resolved_result["record"]["items"] == [bytearray(b"one"), bytearray(b"two")]
    assert isinstance(resolved_result["record"]["items"][0], bytearray)
    assert resolved_result["record"]["unique_blobs"] == frozenset({b"x", b"y"})


def test_root_binary_and_non_binary_frames() -> None:
    builder = _FrameBuilder()
    json_val, meta = builder.encode_value(b"root-bytes", {})
    assert meta is None
    raw, bufs = builder.finalize({"jsonrpc": "2.0", "result": json_val, "id": 1})
    assert bufs == (b"root-bytes",)
    unpacked = unpack_frame(raw, bufs)
    assert unpacked["result"] == b"root-bytes"

    builder_plain = _FrameBuilder()
    plain_val, plain_meta = builder_plain.encode_value({"count": 42, "items": ["a", "b"]}, {})
    assert plain_meta is None
    raw_plain, bufs_plain = pack_frame({"jsonrpc": "2.0", "result": plain_val, "id": 2}, builder_plain)
    assert bufs_plain == ()
    assert '"bin"' not in raw_plain
    assert unpack_frame(raw_plain, ()) == {"jsonrpc": "2.0", "result": {"count": 42, "items": ["a", "b"]}, "id": 2}


def test_literal_string_with_similar_prefix_is_not_corrupted_and_shared_bytes_work() -> None:
    shared = b"shared-bytes"
    src = {"literal": "\x00__wcp_bin_fake_0__", "pair": [shared, shared], "meta": b"user-meta-bytes"}
    builder = _FrameBuilder()
    encoded, _meta = builder.encode_value(src, {})
    raw, bufs = builder.finalize({"result": encoded})
    assert len(bufs) == 3
    unpacked = unpack_frame(raw, bufs)
    assert unpacked["result"]["literal"] == "\x00__wcp_bin_fake_0__"
    assert unpacked["result"]["pair"] == [b"shared-bytes", b"shared-bytes"]
    assert unpacked["result"]["meta"] == b"user-meta-bytes"


def test_custom_type_handlers_are_preserved_without_interference() -> None:
    class _Custom:
        def __init__(self, v: str) -> None:
            self.v = v

    encoders: dict[type, tuple[str, Any]] = {_Custom: ("custom_x", lambda c: c.v)}
    decoders: dict[str, Any] = {"custom_x": _Custom}
    builder = _FrameBuilder()
    encoded, meta = builder.encode_value({"c": _Custom("hi"), "b": b"ok"}, encoders)
    body = {"result": encoded, "meta": meta}
    raw, bufs = builder.finalize(body)
    unpacked = unpack_frame(raw, bufs)
    decoded = apply_transfer_meta(unpacked["result"], unpacked["meta"], strict=True, decoders=decoders)
    assert isinstance(decoded["c"], _Custom)
    assert decoded["c"].v == "hi"
    assert decoded["b"] == b"ok"


def test_codec_error_cases() -> None:
    cyclic: list[Any] = []
    cyclic.append(cyclic)
    with pytest.raises(WebComPyException, match="Circular reference"):
        _FrameBuilder().extract(cyclic)

    with pytest.raises(ValueError, match="Malformed worker frame"):
        unpack_frame("not-json", ())
    with pytest.raises(ValueError, match="out of range"):
        unpack_frame('{"rpc": {"a": null}, "bin": {"/a": [0, "bytes"]}}', ())
    with pytest.raises(ValueError, match="Unsupported binary buffer kind"):
        unpack_frame('{"rpc": {"a": null}, "bin": {"/a": [0, "other"]}}', (b"1",))


def test_frame_builder_rolls_back_buffers_on_encode_failure() -> None:
    from webcompy.exception import WebComPyException
    from webcompy.worker._codec import _FrameBuilder

    builder = _FrameBuilder()
    with pytest.raises(WebComPyException):
        builder.encode_value({"payload": b"secret", "bad": object()}, {})

    raw, bufs = builder.finalize({"jsonrpc": "2.0", "error": {"code": -32603, "message": "Internal error"}, "id": 1})
    assert bufs == ()
    assert '"bin"' not in raw
