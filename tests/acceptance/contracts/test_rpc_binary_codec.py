"""Unit tests for WCPB v1 binary RPC codec, stream decoder, and schema detection."""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Annotated

import pytest

from webcompy.rpc import (
    WCPB_FRAME_MEDIA_TYPE,
    WCPB_STREAM_MEDIA_TYPE,
    ProcedureRegistry,
    WcpbDecodeError,
    decode_wcpb,
    encode_wcpb,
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


def test_public_exports_and_media_types() -> None:
    assert WCPB_FRAME_MEDIA_TYPE == "application/vnd.webcompy.rpc-frame+bin"
    assert WCPB_STREAM_MEDIA_TYPE == "application/vnd.webcompy.rpc-stream+bin"


def test_wcpb_roundtrip_nested_bytes_bytearray_memoryview() -> None:
    from webcompy.rpc._binary_codec import _encode_wcpb_with_builder

    builder = _FrameBuilder()
    payload = NestedChunk(
        name="orders",
        raw=b"\x00\x01\xfe\xffraw-bytes",
        mutable=bytearray(b"mut-bytes"),
        view_field=memoryview(b"\x89PNG\r\n\x1a\n"),
    )
    encoded, meta = builder.encode_value(payload, {})
    envelope: dict[str, object] = {"jsonrpc": "2.0", "result": encoded, "id": 7}
    if meta:
        envelope["meta"] = meta

    wire = _encode_wcpb_with_builder(envelope, builder)
    assert wire[:4] == b"WCPB"
    assert wire[4] == 1
    assert wire[5] == 0
    assert b"\x00\x01\xfe\xffraw-bytes" in wire
    assert b"\x89PNG\r\n\x1a\n" in wire

    decoded = decode_wcpb(wire)
    assert decoded["id"] == 7
    assert isinstance(decoded["result"]["raw"], bytes)
    assert decoded["result"]["raw"] == b"\x00\x01\xfe\xffraw-bytes"
    assert isinstance(decoded["result"]["mutable"], bytearray)
    assert decoded["result"]["mutable"] == bytearray(b"mut-bytes")
    assert isinstance(decoded["result"]["view_field"], bytes)
    assert decoded["result"]["view_field"] == b"\x89PNG\r\n\x1a\n"


def test_wcpb_roundtrip_zero_buffers() -> None:
    wire = encode_wcpb({"jsonrpc": "2.0", "result": {"ok": True}, "id": 1})
    assert decode_wcpb(wire) == {"jsonrpc": "2.0", "result": {"ok": True}, "id": 1}


def test_decode_wcpb_fail_closed_validation() -> None:
    from webcompy.rpc._binary_codec import _encode_wcpb_with_builder

    builder = _FrameBuilder()
    encoded, _ = builder.encode_value({"b": b"abc"}, {})
    valid = _encode_wcpb_with_builder({"jsonrpc": "2.0", "result": encoded, "id": 1}, builder)

    with pytest.raises(WcpbDecodeError, match="Truncated"):
        decode_wcpb(b"WCPB")

    with pytest.raises(WcpbDecodeError, match="max_frame_bytes"):
        decode_wcpb(valid, max_frame_bytes=16)

    with pytest.raises(WcpbDecodeError, match="magic"):
        decode_wcpb(b"BAD!" + valid[4:])

    with pytest.raises(WcpbDecodeError, match="version"):
        decode_wcpb(b"WCPB\x02\x00" + valid[6:])

    with pytest.raises(WcpbDecodeError, match="flags"):
        decode_wcpb(b"WCPB\x01\x01" + valid[6:])

    with pytest.raises(WcpbDecodeError, match="max_json_bytes"):
        decode_wcpb(valid, max_json_bytes=4)

    bad_json_len = struct.pack(">4sBBI", b"WCPB", 1, 0, 9999) + valid[10:]
    with pytest.raises(WcpbDecodeError, match="exceeds frame bounds"):
        decode_wcpb(bad_json_len)

    invalid_utf8 = struct.pack(">4sBBI", b"WCPB", 1, 0, 2) + b"\xff\xfe" + struct.pack(">I", 0)
    with pytest.raises(WcpbDecodeError, match="Malformed WCPB JSON"):
        decode_wcpb(invalid_utf8)

    missing_rpc = struct.pack(">4sBBI", b"WCPB", 1, 0, 2) + b"{}" + struct.pack(">I", 0)
    with pytest.raises(WcpbDecodeError, match="'rpc'"):
        decode_wcpb(missing_rpc)

    with pytest.raises(WcpbDecodeError, match="max_buffers"):
        decode_wcpb(valid, max_buffers=0)

    with pytest.raises(WcpbDecodeError, match="Trailing bytes"):
        decode_wcpb(valid + b"\x00")

    with pytest.raises(WcpbDecodeError, match="Truncated"):
        decode_wcpb(valid[:-1])

    out_of_range_json = b'{"rpc":{"b":null},"bin":{"/b":[1,"bytes"]}}'
    out_of_range = (
        struct.pack(">4sBBI", b"WCPB", 1, 0, len(out_of_range_json))
        + out_of_range_json
        + struct.pack(">II", 1, 1)
        + b"x"
    )
    with pytest.raises(WcpbDecodeError, match="out of range"):
        decode_wcpb(out_of_range)

    unreferenced_json = b'{"rpc":{"b":1}}'
    unreferenced = (
        struct.pack(">4sBBI", b"WCPB", 1, 0, len(unreferenced_json))
        + unreferenced_json
        + struct.pack(">II", 1, 1)
        + b"x"
    )
    with pytest.raises(WcpbDecodeError, match="Unreferenced"):
        decode_wcpb(unreferenced)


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


def test_encode_wcpb_public_single_arg_extracts_nested_binary() -> None:
    payload = NestedChunk(
        name="direct",
        raw=b"\x00\xfe\xff",
        mutable=bytearray(b"mut"),
        view_field=memoryview(b"\x89PNG"),
    )
    wire = encode_wcpb({"jsonrpc": "2.0", "result": {"chunk": payload}, "id": 9})
    decoded = decode_wcpb(wire)

    assert decoded["id"] == 9
    assert decoded["result"]["chunk"]["raw"] == b"\x00\xfe\xff"
    assert isinstance(decoded["result"]["chunk"]["mutable"], bytearray)
    assert decoded["result"]["chunk"]["mutable"] == bytearray(b"mut")
    assert isinstance(decoded["result"]["chunk"]["view_field"], bytes)
    assert decoded["result"]["chunk"]["view_field"] == b"\x89PNG"


def test_decode_wcpb_error_wording_is_transport_neutral() -> None:
    json_bytes = b'{"rpc":{"id":1},"bin":["bad"]}'
    bad_frame = struct.pack(">4sBBI", b"WCPB", 1, 0, len(json_bytes)) + json_bytes + struct.pack(">I", 0)
    with pytest.raises(WcpbDecodeError, match="Malformed binary sidecar frame") as exc_info:
        decode_wcpb(bad_frame)
    assert "worker" not in str(exc_info.value).lower()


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


def test_encode_wcpb_direct_handles_tuple_set_and_frozenset_binary_leaves() -> None:
    direct_wire = encode_wcpb(
        {
            "pair": (b"\x00\x01\xfe", bytearray(b"\xcc\xdd"), 42),
            "tags": {b"\xaa\xbb"},
            "frozen": frozenset([b"\xee\xff"]),
        }
    )
    direct_decoded = decode_wcpb(direct_wire)
    assert direct_decoded["pair"] == [b"\x00\x01\xfe", bytearray(b"\xcc\xdd"), 42]
    assert isinstance(direct_decoded["pair"][1], bytearray)
    assert direct_decoded["tags"] == [b"\xaa\xbb"]
    assert direct_decoded["frozen"] == [b"\xee\xff"]

    dc_wire = encode_wcpb(
        ContainerBinaryChunk(
            pair=(b"\x10\x20", 7),
            unique_bytes={b"\x30\x40"},
            frozen_mut=frozenset([b"\x50\x60"]),
        )
    )
    dc_decoded = decode_wcpb(dc_wire)
    assert dc_decoded["pair"] == [b"\x10\x20", 7]
    assert dc_decoded["unique_bytes"] == [b"\x30\x40"]
    assert dc_decoded["frozen_mut"] == [b"\x50\x60"]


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


def test_memoryview_annotated_contract_round_trips_through_wcpb() -> None:
    from webcompy.ajax._serde import from_json
    from webcompy.rpc._binary_codec import _encode_wcpb_with_builder, _FrameBuilder

    builder = _FrameBuilder()
    val, meta = builder.encode_value(
        MemoryViewContract(view=memoryview(b"abc"), buf=bytearray(b"def"), raw=b"ghi"),
        {},
    )
    wire = _encode_wcpb_with_builder({"result": val, "meta": meta}, builder)
    decoded = decode_wcpb(wire)
    restored = from_json(MemoryViewContract, decoded["result"], meta=decoded.get("meta"))
    assert isinstance(restored.view, memoryview)
    assert bytes(restored.view) == b"abc"
    assert isinstance(restored.buf, bytearray)
    assert restored.buf == bytearray(b"def")
    assert restored.raw == b"ghi"
