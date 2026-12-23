"""Unit tests for WCPB v1 binary RPC codec, stream decoder, and schema detection."""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Any, cast

import pytest

from webcompy.ajax import from_json
from webcompy.rpc import (
    WCPB_FRAME_MEDIA_TYPE,
    WCPB_STREAM_MEDIA_TYPE,
    WcpbDecodeError,
    decode_wcpb,
    encode_wcpb,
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


@pytest.mark.spec("TEST-JRPC-017")
def test_public_exports_and_media_types() -> None:
    assert WCPB_FRAME_MEDIA_TYPE == "application/vnd.webcompy.rpc-frame+bin"
    assert WCPB_STREAM_MEDIA_TYPE == "application/vnd.webcompy.rpc-stream+bin"


@pytest.mark.spec("TEST-JRPC-016")
def test_wcpb_roundtrip_nested_bytes_bytearray_memoryview() -> None:
    payload = NestedChunk(
        name="orders",
        raw=b"\x00\x01\xfe\xffraw-bytes",
        mutable=bytearray(b"mut-bytes"),
        view_field=memoryview(b"\x89PNG\r\n\x1a\n"),
    )
    wire = encode_wcpb({"jsonrpc": "2.0", "result": payload, "id": 7})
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


@pytest.mark.spec("TEST-JRPC-012")
def test_wcpb_roundtrip_zero_buffers() -> None:
    wire = encode_wcpb({"jsonrpc": "2.0", "result": {"ok": True}, "id": 1})
    assert decode_wcpb(wire) == {"jsonrpc": "2.0", "result": {"ok": True}, "id": 1}


@pytest.mark.spec("TEST-JRPC-016")
def test_decode_wcpb_fail_closed_validation() -> None:
    valid = encode_wcpb({"jsonrpc": "2.0", "result": {"b": b"abc"}, "id": 1})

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


@pytest.mark.spec("TEST-JRPC-016")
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


@pytest.mark.spec("TEST-JRPC-013")
def test_decode_wcpb_error_wording_is_transport_neutral() -> None:
    json_bytes = b'{"rpc":{"id":1},"bin":["bad"]}'
    bad_frame = struct.pack(">4sBBI", b"WCPB", 1, 0, len(json_bytes)) + json_bytes + struct.pack(">I", 0)
    with pytest.raises(WcpbDecodeError, match="Malformed binary sidecar frame") as exc_info:
        decode_wcpb(bad_frame)
    assert "worker" not in str(exc_info.value).lower()


@dataclass(frozen=True)
class ContainerBinaryChunk:
    pair: tuple[bytes, int]
    unique_bytes: set[bytes]
    frozen_mut: frozenset[bytes]


@pytest.mark.spec("TEST-CODEC-003")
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


@dataclass(frozen=True)
class MemoryViewContract:
    view: memoryview
    buf: bytearray
    raw: bytes


@pytest.mark.spec("TEST-CODEC-001")
def test_memoryview_annotated_contract_round_trips_through_wcpb() -> None:
    wire = encode_wcpb({"result": MemoryViewContract(view=memoryview(b"abc"), buf=bytearray(b"def"), raw=b"ghi")})
    decoded = decode_wcpb(wire)
    restored = from_json(MemoryViewContract, decoded["result"], meta=decoded.get("meta"))
    assert isinstance(restored.view, memoryview)
    assert bytes(restored.view) == b"abc"
    assert isinstance(restored.buf, bytearray)
    assert restored.buf == bytearray(b"def")
    assert restored.raw == b"ghi"


def _craft_frame(json_bytes: bytes, buffers: list[bytes], *, version: int = 1, flags: int = 0) -> bytes:
    header = struct.pack(">4sBBI", b"WCPB", version, flags, len(json_bytes))
    body = header + json_bytes + struct.pack(">I", len(buffers))
    for buf in buffers:
        body += struct.pack(">I", len(buf)) + buf
    return body


@pytest.mark.spec("TEST-CODEC-001")
def test_wcpb_round_trip_preserves_exact_leaf_types() -> None:
    payload = {
        "result": {
            "none": None,
            "yes": True,
            "no": False,
            "int": 7,
            "float": 1.5,
            "text": "héllo",
            "tuple": (1, "a", b"x"),
            "list": [1, [2, 3]],
            "bytearray": bytearray(b"mut"),
            "view": memoryview(b"view-bytes"),
            "empty": b"",
            "again": b"dup",
            "again2": b"dup",
        }
    }
    decoded = decode_wcpb(encode_wcpb(payload))
    result = decoded["result"]
    assert result["none"] is None
    assert result["yes"] is True
    assert result["no"] is False
    assert type(result["int"]) is int
    assert type(result["float"]) is float
    assert result["text"] == "héllo"
    assert result["tuple"] == [1, "a", b"x"]
    assert result["list"] == [1, [2, 3]]
    assert type(result["bytearray"]) is bytearray
    assert bytes(result["bytearray"]) == b"mut"
    assert type(result["view"]) is bytes
    assert result["view"] == b"view-bytes"
    assert result["empty"] == b""
    assert result["again"] == b"dup"
    assert result["again2"] == b"dup"


@pytest.mark.spec("TEST-CODEC-001")
def test_wcpb_shared_substructure_and_dataclass_round_trip() -> None:
    shared = [b"shared"]
    payload = {
        "result": {
            "first": shared,
            "second": shared,
            "node": RecursiveNode("root", [RecursiveNode("leaf", [], b"blob")]),
        }
    }
    decoded = decode_wcpb(encode_wcpb(payload))
    assert decoded["result"]["first"] == [b"shared"]
    assert decoded["result"]["second"] == [b"shared"]
    node = decoded["result"]["node"]
    assert node["label"] == "root"
    assert node["children"][0]["label"] == "leaf"
    assert node["children"][0]["blob"] == b"blob"


@pytest.mark.spec("TEST-CODEC-001")
def test_wcpb_circular_reference_is_rejected() -> None:
    loop: dict[str, object] = {}
    loop["self"] = loop
    with pytest.raises(Exception, match="Circular reference"):
        encode_wcpb({"result": loop})


@pytest.mark.spec("TEST-CODEC-001")
def test_wcpb_decode_exact_limit_boundaries() -> None:
    wire = encode_wcpb({"result": {"v": b"abc"}})
    assert decode_wcpb(wire, max_frame_bytes=len(wire))["result"]["v"] == b"abc"
    with pytest.raises(WcpbDecodeError, match="exceeds max_frame_bytes"):
        decode_wcpb(wire, max_frame_bytes=len(wire) - 1)
    assert decode_wcpb(wire, max_buffers=1)["result"]["v"] == b"abc"
    with pytest.raises(WcpbDecodeError, match="buffer count 1 exceeds max_buffers"):
        decode_wcpb(wire, max_buffers=0)
    json_len = struct.unpack_from(">I", wire, 6)[0]
    assert decode_wcpb(wire, max_json_bytes=json_len)["result"]["v"] == b"abc"
    with pytest.raises(WcpbDecodeError, match="exceeds max_json_bytes"):
        decode_wcpb(wire, max_json_bytes=json_len - 1)


@pytest.mark.spec("TEST-CODEC-001")
def test_wcpb_decode_rejects_malformed_headers_and_envelopes() -> None:
    with pytest.raises(WcpbDecodeError, match="at least 14 bytes, got 13"):
        decode_wcpb(b"WCPB" + b"\x00" * 9)
    with pytest.raises(WcpbDecodeError, match="Malformed WCPB JSON envelope"):
        decode_wcpb(_craft_frame(b"", []))
    with pytest.raises(WcpbDecodeError, match="Invalid WCPB magic"):
        decode_wcpb(struct.pack(">4sBBI", b"XXXX", 1, 0, 0) + struct.pack(">I", 0))
    with pytest.raises(WcpbDecodeError, match="Unsupported WCPB version: 9"):
        decode_wcpb(_craft_frame(b"{}", [], version=9))
    with pytest.raises(WcpbDecodeError, match="Unsupported WCPB flags: 7"):
        decode_wcpb(_craft_frame(b"{}", [], flags=7))
    with pytest.raises(WcpbDecodeError, match="expected object with 'rpc' key"):
        decode_wcpb(_craft_frame(b'{"x": 1}', []))
    oversized_header = struct.pack(">4sBBI", b"WCPB", 1, 0, 100) + struct.pack(">I", 0)
    with pytest.raises(WcpbDecodeError, match="JSON envelope exceeds frame bounds"):
        decode_wcpb(oversized_header)
    wire = encode_wcpb({"result": 1})
    with pytest.raises(WcpbDecodeError, match="Trailing bytes"):
        decode_wcpb(wire + b"x")
    with pytest.raises(WcpbDecodeError, match="Expected bytes-like"):
        cast("Any", decode_wcpb)(123)


@pytest.mark.spec("TEST-CODEC-001")
def test_wcpb_decode_rejects_unreferenced_buffers() -> None:
    frame = _craft_frame(b'{"rpc": {"result": 1}}', [b"orphan"])
    with pytest.raises(WcpbDecodeError, match="buffer"):
        decode_wcpb(frame)
