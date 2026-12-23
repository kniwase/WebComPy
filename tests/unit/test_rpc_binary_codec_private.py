"""Unit tests for WCPB v1 binary RPC codec, stream decoder, and schema detection."""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Annotated

import pytest

from webcompy.rpc import (
    ProcedureRegistry,
    WcpbDecodeError,
)
from webcompy.rpc._binary_codec import (
    WcpbStreamDecoder,
    _FrameBuilder,
    _schema_has_binary,
    encode_wcpb_stream_chunk,
)


@dataclass(frozen=True)
class NestedChunk:
    name: str
    raw: bytes
    mutable: bytearray
    view_field: memoryview | None = None


@dataclass(frozen=True)
class RecursiveNode:
    label: str
    children: list[RecursiveNode]
    blob: bytes | None = None


@dataclass(frozen=True)
class ScalarOnly:
    count: int
    tags: list[str]
    nested: dict[str, int] | None = None


@dataclass(frozen=True)
class CustomBlob:
    raw: bytes


@dataclass(frozen=True)
class WrapperWithCustom:
    custom: CustomBlob
    count: int


def test_wcpb_stream_decoder_arbitrary_chunk_boundaries() -> None:
    b1 = _FrameBuilder()
    v1, _ = b1.encode_value({"chunk": b"\x00\xffone"}, {})
    c1 = encode_wcpb_stream_chunk({"type": "item", "data": v1, "meta": None}, b1)

    b2 = _FrameBuilder()
    v2, _ = b2.encode_value({"chunk": bytearray(b"two")}, {})
    c2 = encode_wcpb_stream_chunk({"type": "item", "data": v2, "meta": None}, b2)

    c3 = encode_wcpb_stream_chunk({"type": "done"})
    wire = c1 + c2 + c3

    decoder = WcpbStreamDecoder()
    decoded: list[dict[str, object]] = []
    for idx in range(len(wire)):
        decoded.extend(decoder.feed(wire[idx : idx + 1]))

    assert not decoder.has_partial
    assert len(decoded) == 3
    assert isinstance(decoded[0]["data"], dict)
    assert decoded[0]["data"]["chunk"] == b"\x00\xffone"
    assert isinstance(decoded[1]["data"], dict)
    assert isinstance(decoded[1]["data"]["chunk"], bytearray)
    assert decoded[1]["data"]["chunk"] == bytearray(b"two")
    assert decoded[2] == {"type": "done"}

    # Coalesced multi-frame feed
    decoder2 = WcpbStreamDecoder()
    assert len(decoder2.feed(wire)) == 3
    assert not decoder2.has_partial


def test_wcpb_stream_decoder_rejects_oversized_or_zero_prefix_and_tracks_partial() -> None:
    decoder = WcpbStreamDecoder(max_frame_bytes=64)
    with pytest.raises(WcpbDecodeError, match="out of bounds"):
        decoder.feed(struct.pack(">I", 0))
    with pytest.raises(WcpbDecodeError, match="out of bounds"):
        decoder.feed(struct.pack(">I", 65))

    partial_decoder = WcpbStreamDecoder()
    partial_decoder.feed(b"\x00\x00")
    assert partial_decoder.has_partial


def test_schema_has_binary_detection() -> None:
    assert _schema_has_binary(bytes)
    assert _schema_has_binary(bytearray)
    assert _schema_has_binary(memoryview)
    assert _schema_has_binary(NestedChunk)
    assert _schema_has_binary(list[NestedChunk])
    assert _schema_has_binary(Annotated[bytes, "meta"])
    assert _schema_has_binary(RecursiveNode)
    assert not _schema_has_binary(ScalarOnly)
    assert not _schema_has_binary(None)

    assert _schema_has_binary(WrapperWithCustom)
    reg = ProcedureRegistry()
    reg.register_type_handler(
        CustomBlob,
        lambda c: c.raw.hex(),
        lambda s: CustomBlob(bytes.fromhex(str(s))),
    )
    assert not _schema_has_binary(WrapperWithCustom, reg)


def test_frame_builder_defers_nonce_for_scalar_values() -> None:
    builder = _FrameBuilder()
    assert builder._nonce is None
    scalar_val, scalar_meta = builder.encode_value({"x": 1, "tags": ["a"]}, {})
    assert scalar_val == {"x": 1, "tags": ["a"]}
    assert scalar_meta is None
    assert builder._nonce is None
    assert builder.buffers == ()

    bin_val, _ = builder.encode_value({"raw": b"\x01"}, {})
    assert builder._nonce is not None
    assert builder.buffers == (b"\x01",)
    assert isinstance(bin_val["raw"], str)


def test_schema_has_binary_string_annotations() -> None:
    assert _schema_has_binary("bytes")
    assert _schema_has_binary("list[bytearray]")
    assert _schema_has_binary("memoryview | None")
    assert not _schema_has_binary("my_bytes_label")
    assert not _schema_has_binary("list[str]")


@dataclass(frozen=True)
class ContainerBinaryChunk:
    pair: tuple[bytes, int]
    unique_bytes: set[bytes]
    frozen_mut: frozenset[bytes]


def test_wcpb_stream_decoder_preserves_prefix_frames_when_later_frame_is_malformed() -> None:
    valid_chunk = encode_wcpb_stream_chunk({"type": "item", "data": {"seq": 0, "raw": b"\x01\x02"}})
    bad_body = b"BAD!" + b"\x00" * 12
    bad_chunk = struct.pack(">I", len(bad_body)) + bad_body

    decoder = WcpbStreamDecoder()
    with pytest.raises(WcpbDecodeError) as exc_info:
        decoder.feed(valid_chunk + bad_chunk)
    assert len(exc_info.value.frames) == 1
    assert exc_info.value.frames[0] == {"type": "item", "data": {"seq": 0, "raw": b"\x01\x02"}}

    decoder2 = WcpbStreamDecoder(max_frame_bytes=128)
    with pytest.raises(WcpbDecodeError, match="out of bounds") as exc_bounds:
        decoder2.feed(valid_chunk + struct.pack(">I", 9999))
    assert len(exc_bounds.value.frames) == 1
    assert exc_bounds.value.frames[0] == {"type": "item", "data": {"seq": 0, "raw": b"\x01\x02"}}


@dataclass(frozen=True)
class MemoryViewContract:
    view: memoryview
    buf: bytearray
    raw: bytes
