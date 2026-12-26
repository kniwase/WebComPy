"""Unit and ASGI integration tests for WCPB binary HTTP RPC and streaming."""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, cast

import httpx
import pytest

from webcompy.di._keys import RPC_MIDDLEWARE_KEY, RPC_REGISTRY_KEY
from webcompy.di._scope import DIScope, _active_di_scope
from webcompy.ports._keys import FETCH_PORT_KEY
from webcompy.rpc import (
    WCPB_FRAME_MEDIA_TYPE,
    Procedure,
    ProcedureRegistry,
    RpcContext,
    RpcError,
    RpcHttpClient,
    RpcMiddlewareRegistry,
    StreamingProcedure,
    batch,
    decode_wcpb,
    notify,
)
from webcompy.rpc._binary_codec import _FrameBuilder, encode_wcpb_stream_chunk
from webcompy.rpc._middleware import RpcNext
from webcompy_server.ports._fetch import ServerFetchPort
from webcompy_server.rpc._dispatcher import create_dispatcher_app
from webcompy_testing import FakeFetchPort


@dataclass(frozen=True)
class BinaryReq:
    name: str
    payload: bytes


@dataclass(frozen=True)
class BinaryRes:
    name: str
    data: bytes
    mutable: bytearray


@dataclass(frozen=True)
class ScalarReq:
    x: int


@dataclass(frozen=True)
class ScalarRes:
    y: int


@dataclass(frozen=True)
class StreamBinaryChunk:
    seq: int
    raw: bytes


@dataclass(frozen=True)
class StreamTextItem:
    seq: int
    label: str


@dataclass(frozen=True)
class BytesOnlyRes:
    name: str
    data: bytes


echo_bin = Procedure("echo_bin", BinaryReq, BinaryRes)
echo_bytes = Procedure("echo_bytes", BinaryReq, BytesOnlyRes)
add_one = Procedure("add_one", ScalarReq, ScalarRes)
ping_notify = Procedure("ping_notify", BinaryReq, ScalarRes)
stream_bin = StreamingProcedure("stream_bin", ScalarReq, StreamBinaryChunk)
stream_text = StreamingProcedure("stream_text", ScalarReq, StreamTextItem)


def _build_registry_and_app() -> tuple[ProcedureRegistry, Any, list[bytes]]:
    reg = ProcedureRegistry()
    notified: list[bytes] = []

    @reg.bind(echo_bin)
    async def _echo(req: BinaryReq) -> BinaryRes:
        return BinaryRes(name=req.name, data=req.payload + b"!", mutable=bytearray(b"\x00\xff"))

    @reg.bind(echo_bytes)
    async def _echo_bytes(req: BinaryReq) -> BytesOnlyRes:
        return BytesOnlyRes(name=req.name, data=req.payload + b"!")

    @reg.bind(add_one)
    async def _add(req: ScalarReq) -> ScalarRes:
        return ScalarRes(y=req.x + 1)

    @reg.bind(ping_notify)
    async def _notify(req: BinaryReq) -> ScalarRes:
        notified.append(req.payload)
        return ScalarRes(y=len(req.payload))

    @reg.bind(stream_bin)
    async def _stream_bin(req: ScalarReq) -> AsyncIterator[StreamBinaryChunk]:
        for idx in range(req.x):
            yield StreamBinaryChunk(seq=idx, raw=bytes([idx, 0xFF, 0x00]))

    @reg.bind(stream_text)
    async def _stream_text(req: ScalarReq) -> AsyncIterator[StreamTextItem]:
        for idx in range(req.x):
            yield StreamTextItem(seq=idx, label=f"item-{idx}")

    return reg, create_dispatcher_app(reg), notified


@contextlib.contextmanager
def _rpc_scope(reg: ProcedureRegistry, fetch_port: Any, mw_reg: RpcMiddlewareRegistry | None = None):
    scope = DIScope()
    scope.provide(RPC_REGISTRY_KEY, reg)
    scope.provide(FETCH_PORT_KEY, fetch_port)
    if mw_reg is not None:
        scope.provide(RPC_MIDDLEWARE_KEY, mw_reg)
    token = _active_di_scope.set(scope)
    try:
        yield scope
    finally:
        _active_di_scope.reset(token)
        scope.dispose()


@pytest.mark.asyncio
async def test_http_unary_mixed_batch_notify_and_ssr_exclusion() -> None:
    reg, app, notified = _build_registry_and_app()
    fetch_port = ServerFetchPort()
    fetch_port.configure(app)
    client = RpcHttpClient()

    try:
        with _rpc_scope(reg, fetch_port):
            res = await echo_bin(client, BinaryReq(name="a", payload=b"\x00\x01\xfe"))
            assert res == BinaryRes(name="a", data=b"\x00\x01\xfe!", mutable=bytearray(b"\x00\xff"))
            assert isinstance(res.mutable, bytearray)

            scalar = await add_one(client, ScalarReq(x=41))
            assert scalar == ScalarRes(y=42)

            b_res, s_res = await batch(
                echo_bin(client, BinaryReq(name="b", payload=b"\x89PNG")),
                add_one(client, ScalarReq(x=9)),
            )
            assert b_res == BinaryRes(name="b", data=b"\x89PNG!", mutable=bytearray(b"\x00\xff"))
            assert s_res == ScalarRes(y=10)

            await notify(ping_notify(client, BinaryReq(name="n", payload=b"\xff\x00")))
            assert notified == [b"\xff\x00"]

            transfer = fetch_port.get_transfer_data()
            assert any(
                entry.headers.get("content-type", "").startswith("application/json") for entry in transfer.values()
            )
            assert not any(
                WCPB_FRAME_MEDIA_TYPE in entry.headers.get("content-type", "") for entry in transfer.values()
            )
    finally:
        await fetch_port.close()


@pytest.mark.asyncio
async def test_http_content_negotiation_and_json_fallback() -> None:
    reg, app, _ = _build_registry_and_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        # Generic JSON-only client calling binary procedure falls back to JSON + Base64
        json_res = await http_client.post(
            reg.endpoint_url,
            json={
                "jsonrpc": "2.0",
                "method": "echo_bytes",
                "params": {"name": "j", "payload": "AAE="},
                "meta": {"/payload": "bytes"},
                "id": 1,
            },
            headers={"Accept": "application/json"},
        )
        assert json_res.headers["content-type"].startswith("application/json")
        body = json_res.json()
        assert body["result"]["name"] == "j"
        assert "meta" in body

        # Zero-buffer procedure downgrades to application/json even when client advertises WCPB
        scalar_res = await http_client.post(
            reg.endpoint_url,
            json={"jsonrpc": "2.0", "method": "add_one", "params": {"x": 1}, "id": 2},
            headers={"Accept": f"{WCPB_FRAME_MEDIA_TYPE}, application/json"},
        )
        assert scalar_res.headers["content-type"].startswith("application/json")
        assert scalar_res.json()["result"] == {"y": 2}

        # Malformed WCPB frame returns -32700 Parse error
        bad_wcpb = await http_client.post(
            reg.endpoint_url,
            content=b"BAD_WCPB",
            headers={"Content-Type": WCPB_FRAME_MEDIA_TYPE, "Accept": f"{WCPB_FRAME_MEDIA_TYPE}, application/json"},
        )
        assert bad_wcpb.status_code == 200
        assert bad_wcpb.json()["error"]["code"] == -32700


@pytest.mark.asyncio
async def test_http_streaming_wcpb_and_sse_backward_compat() -> None:
    reg, app, _ = _build_registry_and_app()
    fetch_port = ServerFetchPort()
    fetch_port.noop = False  # type: ignore[misc]
    fetch_port.configure(app)
    client = RpcHttpClient()

    try:
        with _rpc_scope(reg, fetch_port):
            bin_items = [item async for item in stream_bin(client, ScalarReq(x=3))]
            assert bin_items == [
                StreamBinaryChunk(seq=0, raw=b"\x00\xff\x00"),
                StreamBinaryChunk(seq=1, raw=b"\x01\xff\x00"),
                StreamBinaryChunk(seq=2, raw=b"\x02\xff\x00"),
            ]

            txt_items = [item async for item in stream_text(client, ScalarReq(x=2))]
            assert txt_items == [
                StreamTextItem(seq=0, label="item-0"),
                StreamTextItem(seq=1, label="item-1"),
            ]
    finally:
        await fetch_port.close()


@pytest.mark.asyncio
async def test_http_rpc_middleware_preserves_wcpb_content_type_and_params_substitution() -> None:
    reg, app, _ = _build_registry_and_app()
    fake = FakeFetchPort()
    mw_reg = RpcMiddlewareRegistry()

    async def mw(ctx: RpcContext, nxt: RpcNext) -> Any:
        ctx.headers["Authorization"] = "Bearer secret"
        ctx.headers["Content-Type"] = "text/plain"
        ctx.params = BinaryReq(name="replaced", payload=b"\xaa\xbb")
        return await nxt(ctx)

    mw_reg.use(mw)

    # Wire to ASGI app via FakeFetchPort wrapper or ServerFetchPort + recording
    server_fetch = ServerFetchPort()
    server_fetch.configure(app)

    class _RecordingFetch(FakeFetchPort):
        async def fetch(
            self,
            url: str,
            *,
            method: str = "GET",
            headers: dict[str, str] | None = None,
            body: str | bytes | None = None,
        ):
            self.requests.append(
                cast(
                    "Any",
                    type("Req", (), {"url": url, "method": method, "headers": dict(headers or {}), "body": body})(),
                )
            )
            return await server_fetch.fetch(url, method=method, headers=headers, body=body)

    rec = _RecordingFetch()
    _ = fake
    client = RpcHttpClient()
    try:
        with _rpc_scope(reg, rec, mw_reg):
            res = await echo_bin(client, BinaryReq(name="orig", payload=b"123"))
            assert res.name == "replaced"
            assert res.data == b"\xaa\xbb!"
            assert rec.requests[-1].headers["Authorization"] == "Bearer secret"
            assert rec.requests[-1].headers["Content-Type"] == WCPB_FRAME_MEDIA_TYPE
            decoded_req = decode_wcpb(cast("Any", rec.requests[-1].body))
            assert decoded_req["params"]["name"] == "replaced"
    finally:
        await server_fetch.close()


@pytest.mark.asyncio
async def test_http_binary_stream_truncation_fails_deterministically() -> None:
    reg, _, _ = _build_registry_and_app()
    b1 = _FrameBuilder()
    v1, m1 = b1.encode_value(StreamBinaryChunk(seq=0, raw=b"\x01\x02"), {})
    chunk1 = encode_wcpb_stream_chunk({"type": "item", "data": v1, "meta": m1}, b1)
    # Truncated second chunk
    truncated = chunk1 + b"\x00\x00\x00\x20WCPB"

    fake = FakeFetchPort(
        byte_streams={("POST", reg.endpoint_url): [truncated[:5], truncated[5:]]},
    )
    client = RpcHttpClient()
    with _rpc_scope(reg, fake):
        stream = stream_bin(client, ScalarReq(x=2))
        first = await stream.__anext__()
        assert first == StreamBinaryChunk(seq=0, raw=b"\x01\x02")
        with pytest.raises(RpcError):
            await stream.__anext__()
        assert stream.state.value.value == "failed"
        assert ("POST", reg.endpoint_url) in fake.aborted_streams


@pytest.mark.asyncio
async def test_http_binary_stream_prestream_json_error_raises_rpc_error() -> None:
    reg, app, _ = _build_registry_and_app()
    fetch_port = ServerFetchPort()
    fetch_port.noop = False  # type: ignore[misc]
    fetch_port.configure(app)
    client = RpcHttpClient()
    unknown_bin = StreamingProcedure("missing_bin", ScalarReq, StreamBinaryChunk)
    try:
        with _rpc_scope(reg, fetch_port):
            stream = unknown_bin(client, ScalarReq(x=1))
            with pytest.raises(RpcError):
                await stream.__anext__()
    finally:
        await fetch_port.close()


@pytest.mark.asyncio
async def test_http_wcpb_request_with_json_accept_returns_json_base64() -> None:
    from webcompy.rpc._binary_codec import _encode_wcpb_with_builder

    reg, app, _ = _build_registry_and_app()
    builder = _FrameBuilder()
    params_val, params_meta = builder.encode_value(BinaryReq(name="w", payload=b"\x01\x02\x03"), {})
    wire_req = _encode_wcpb_with_builder(
        {"jsonrpc": "2.0", "method": "echo_bytes", "params": params_val, "meta": params_meta, "id": 11},
        builder,
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        res = await http_client.post(
            reg.endpoint_url,
            content=wire_req,
            headers={"Content-Type": WCPB_FRAME_MEDIA_TYPE, "Accept": "application/json"},
        )
        assert res.status_code == 200
        assert res.headers["content-type"].startswith("application/json")
        body = res.json()
        assert body["id"] == 11
        assert body["result"]["name"] == "w"
        assert body["meta"]["/data"] == "bytes"


@pytest.mark.asyncio
async def test_http_mixed_batch_with_binary_returning_notification() -> None:
    from webcompy.rpc._binary_codec import _encode_wcpb_with_builder

    reg, app, _ = _build_registry_and_app()
    b1 = _FrameBuilder()
    p1, _ = b1.encode_value(BinaryReq(name="n", payload=b"\x01\x02"), {})
    notify_scalar_wire = _encode_wcpb_with_builder(
        [
            {"jsonrpc": "2.0", "method": "echo_bytes", "params": p1},
            {"jsonrpc": "2.0", "method": "add_one", "params": {"x": 10}, "id": 1},
        ],
        b1,
    )

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        res_scalar = await http_client.post(
            reg.endpoint_url,
            content=notify_scalar_wire,
            headers={"Content-Type": WCPB_FRAME_MEDIA_TYPE, "Accept": f"{WCPB_FRAME_MEDIA_TYPE}, application/json"},
        )
        assert res_scalar.status_code == 200
        assert res_scalar.headers["content-type"].startswith("application/json")
        assert res_scalar.json() == [{"jsonrpc": "2.0", "result": {"y": 11}, "id": 1}]

        b2 = _FrameBuilder()
        p2a, _ = b2.encode_value(BinaryReq(name="n2", payload=b"\x03"), {})
        p2b, _ = b2.encode_value(BinaryReq(name="c2", payload=b"\x04\x05"), {})
        notify_bin_wire = _encode_wcpb_with_builder(
            [
                {"jsonrpc": "2.0", "method": "echo_bytes", "params": p2a},
                {"jsonrpc": "2.0", "method": "echo_bytes", "params": p2b, "id": 2},
            ],
            b2,
        )
        res_bin = await http_client.post(
            reg.endpoint_url,
            content=notify_bin_wire,
            headers={"Content-Type": WCPB_FRAME_MEDIA_TYPE, "Accept": f"{WCPB_FRAME_MEDIA_TYPE}, application/json"},
        )
        assert res_bin.status_code == 200
        assert res_bin.headers["content-type"] == WCPB_FRAME_MEDIA_TYPE
        decoded = decode_wcpb(res_bin.content)
        assert len(decoded) == 1
        assert decoded[0]["id"] == 2
        assert decoded[0]["result"]["name"] == "c2"
        assert decoded[0]["result"]["data"] == b"\x04\x05!"


@pytest.mark.asyncio
async def test_http_byte_fetch_stream_sse_fallback_and_split_utf8() -> None:
    import base64

    from webcompy.ports._fetch import ByteFetchStream
    from webcompy.rpc import RpcError
    from webcompy.rpc._registry import ProcedureRegistry
    from webcompy_server.rpc._dispatcher import create_dispatcher_app

    reg, app, _ = _build_registry_and_app()
    fetch_port = ServerFetchPort()
    fetch_port.noop = False  # type: ignore[misc]
    fetch_port.configure(app)
    mw_reg = RpcMiddlewareRegistry()

    async def force_sse_mw(ctx: RpcContext, nxt: RpcNext) -> Any:
        ctx.headers["Accept"] = "text/event-stream, application/json"
        return await nxt(ctx)

    mw_reg.use(force_sse_mw)
    client = RpcHttpClient()
    try:
        with _rpc_scope(reg, fetch_port, mw_reg):
            items = [item async for item in stream_bin(client, ScalarReq(x=2))]
            assert items == [
                StreamBinaryChunk(seq=0, raw=b"\x00\xff\x00"),
                StreamBinaryChunk(seq=1, raw=b"\x01\xff\x00"),
            ]
    finally:
        await fetch_port.close()

    sse_payload = (
        "event: item\n"
        + f'data: {{"data": {{"seq": 0, "raw": "{base64.b64encode(b"ok").decode("ascii")}", "tag": "あいう"}}, "meta": {{"/raw": "bytes"}}}}\n\n'
        + "event: done\ndata: null\n\n"
    ).encode()
    split_pos = sse_payload.index("あ".encode()) + 2

    class _SplitSseByteStream(ByteFetchStream):
        def __init__(self, chunks: list[bytes]) -> None:
            super().__init__(200, {"content-type": "text/event-stream; charset=utf-8"}, True)
            self._chunks = chunks

        async def __anext__(self) -> bytes:
            if self._closed or not self._chunks:
                raise StopAsyncIteration
            return self._chunks.pop(0)

    class _SplitSseFetchPort(FakeFetchPort):
        async def stream_bytes(
            self,
            url: str,
            *,
            method: str = "GET",
            headers: dict[str, str] | None = None,
            body: str | bytes | None = None,
        ) -> ByteFetchStream:
            self.requests.append(
                cast(
                    "Any",
                    type("Req", (), {"url": url, "method": method, "headers": dict(headers or {}), "body": body})(),
                )
            )
            return _SplitSseByteStream([sse_payload[:split_pos], sse_payload[split_pos:]])

    @dataclass(frozen=True)
    class _Utf8Chunk:
        seq: int
        raw: bytes
        tag: str

    utf8_proc = StreamingProcedure("utf8_bin", ScalarReq, _Utf8Chunk)
    utf8_reg = ProcedureRegistry()
    split_port = _SplitSseFetchPort()
    with _rpc_scope(utf8_reg, split_port):
        got = [item async for item in utf8_proc(client, ScalarReq(x=1))]
        assert got == [_Utf8Chunk(seq=0, raw=b"ok", tag="あいう")]

    err_bin_proc = StreamingProcedure("err_bin", ScalarReq, StreamBinaryChunk)
    err_obj_proc = StreamingProcedure("err_obj", ScalarReq, StreamBinaryChunk)
    err_reg = ProcedureRegistry()

    @err_reg.bind(err_bin_proc)
    async def _err_bin(req: ScalarReq) -> AsyncIterator[StreamBinaryChunk]:
        if req.x < 0:
            yield StreamBinaryChunk(seq=0, raw=b"")
        raise RpcError(-32010, "binary err", {"blob": b"\xde\xad"})

    @err_reg.bind(err_obj_proc)
    async def _err_obj(req: ScalarReq) -> AsyncIterator[StreamBinaryChunk]:
        if req.x < 0:
            yield StreamBinaryChunk(seq=0, raw=b"")
        raise RpcError(-32011, "unserializable", object())

    err_app = create_dispatcher_app(err_reg)
    err_fetch = ServerFetchPort()
    err_fetch.noop = False  # type: ignore[misc]
    err_fetch.configure(err_app)
    try:
        with _rpc_scope(err_reg, err_fetch):
            with pytest.raises(RpcError) as exc_bin:
                await err_bin_proc(client, ScalarReq(x=1)).__anext__()
            assert exc_bin.value.code == -32010
            assert exc_bin.value.message == "binary err"
            assert exc_bin.value.data == {"blob": b"\xde\xad"}

            with pytest.raises(RpcError) as exc_obj:
                await err_obj_proc(client, ScalarReq(x=1)).__anext__()
            assert exc_obj.value.code == -32011
            assert exc_obj.value.message == "unserializable"
            assert exc_obj.value.data is None

        with _rpc_scope(err_reg, err_fetch, mw_reg):
            with pytest.raises(RpcError) as exc_sse_obj:
                await err_obj_proc(client, ScalarReq(x=1)).__anext__()
            assert exc_sse_obj.value.code == -32011
            assert exc_sse_obj.value.data is None
    finally:
        await err_fetch.close()


@dataclass(frozen=True)
class StreamMutableChunk:
    seq: int
    buf: bytearray


@pytest.mark.asyncio
async def test_http_json_and_sse_fallback_preserve_bytearray_and_typed_error_data() -> None:
    from datetime import UTC, datetime
    from decimal import Decimal

    from webcompy.rpc import RpcError, RpcMiddlewareRegistry

    reg, _, _ = _build_registry_and_app()
    stream_mut = StreamingProcedure("stream_mut", ScalarReq, StreamMutableChunk)
    err_typed = StreamingProcedure("err_typed", ScalarReq, StreamBinaryChunk)
    typed_when = datetime(2026, 12, 15, 8, 30, tzinfo=UTC)

    @reg.bind(stream_mut)
    async def _stream_mut(req: ScalarReq) -> AsyncIterator[StreamMutableChunk]:
        for idx in range(req.x):
            yield StreamMutableChunk(seq=idx, buf=bytearray([idx, 0xFE, 0xFF]))

    @reg.bind(err_typed)
    async def _err_typed(req: ScalarReq) -> AsyncIterator[StreamBinaryChunk]:
        if req.x < 0:
            yield StreamBinaryChunk(seq=0, raw=b"")
        raise RpcError(
            -32012,
            "typed stream err",
            {
                "amount": Decimal("12.34"),
                "when": typed_when,
                "blob": b"\xde\xad",
                "mut": bytearray(b"\xfe\xff"),
            },
        )

    app_with_new = create_dispatcher_app(reg)

    transport = httpx.ASGITransport(app=app_with_new)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        json_res = await http_client.post(
            reg.endpoint_url,
            json={
                "jsonrpc": "2.0",
                "method": "echo_bin",
                "params": {"name": "j", "payload": "AQI="},
                "meta": {"/payload": "bytes"},
                "id": 7,
            },
            headers={"Accept": "application/json"},
        )
        assert json_res.status_code == 200
        assert json_res.headers["content-type"].startswith("application/json")
        json_payload = json_res.json()
        assert json_payload["meta"]["/mutable"] == "bytearray"

    fetch_port = ServerFetchPort()
    fetch_port.noop = False  # type: ignore[misc]
    fetch_port.configure(app_with_new)

    mw_json = RpcMiddlewareRegistry()

    async def _force_json_or_sse(ctx: Any, nxt: Any) -> Any:
        ctx.headers["Accept"] = "text/event-stream, application/json"
        return await nxt(ctx)

    mw_json.use(_force_json_or_sse)
    client = RpcHttpClient()
    try:
        with _rpc_scope(reg, fetch_port, mw_json):
            fallback_unary = await echo_bin(client, BinaryReq(name="fb", payload=b"\x01\x02"))
            assert fallback_unary == BinaryRes(name="fb", data=b"\x01\x02!", mutable=bytearray(b"\x00\xff"))
            assert isinstance(fallback_unary.mutable, bytearray)

            sse_mut_items = [item async for item in stream_mut(client, ScalarReq(x=2))]
            assert sse_mut_items == [
                StreamMutableChunk(seq=0, buf=bytearray(b"\x00\xfe\xff")),
                StreamMutableChunk(seq=1, buf=bytearray(b"\x01\xfe\xff")),
            ]
            assert isinstance(sse_mut_items[0].buf, bytearray)

            with pytest.raises(RpcError) as sse_exc:
                await err_typed(client, ScalarReq(x=1)).__anext__()
            assert sse_exc.value.code == -32012
            assert sse_exc.value.data == {
                "amount": Decimal("12.34"),
                "when": typed_when,
                "blob": b"\xde\xad",
                "mut": bytearray(b"\xfe\xff"),
            }
            assert isinstance(sse_exc.value.data["amount"], Decimal)
            assert isinstance(sse_exc.value.data["when"], datetime)
            assert isinstance(sse_exc.value.data["mut"], bytearray)

        with _rpc_scope(reg, fetch_port):
            with pytest.raises(RpcError) as wcpb_exc:
                await err_typed(client, ScalarReq(x=1)).__anext__()
            assert wcpb_exc.value.code == -32012
            assert wcpb_exc.value.data == {
                "amount": Decimal("12.34"),
                "when": typed_when,
                "blob": b"\xde\xad",
                "mut": bytearray(b"\xfe\xff"),
            }
            assert isinstance(wcpb_exc.value.data["amount"], Decimal)
            assert isinstance(wcpb_exc.value.data["when"], datetime)
            assert isinstance(wcpb_exc.value.data["mut"], bytearray)
    finally:
        await fetch_port.close()


@pytest.mark.asyncio
async def test_http_unary_binary_error_data_q0_accept_and_prestream_cancel_close() -> None:
    import asyncio
    from datetime import UTC, datetime
    from decimal import Decimal

    from webcompy.ports._fetch import ByteFetchStream
    from webcompy.rpc import RpcError, RpcMiddlewareRegistry

    typed_when = datetime(2026, 12, 16, 1, 0, tzinfo=UTC)
    fail_unary = Procedure("fail_unary_bin", ScalarReq, BinaryRes)
    fail_unser = Procedure("fail_unary_unser", ScalarReq, BinaryRes)
    reg, _, _ = _build_registry_and_app()

    @reg.bind(fail_unary)
    async def _fail_unary(_req: ScalarReq) -> BinaryRes:
        raise RpcError(
            -32020,
            "unary typed err",
            {
                "amount": Decimal("99.50"),
                "when": typed_when,
                "blob": b"\x01\xfe\xff",
                "mut": bytearray(b"\xaa\xbb"),
            },
        )

    @reg.bind(fail_unser)
    async def _fail_unser(_req: ScalarReq) -> BinaryRes:
        raise RpcError(-32021, "unary unserializable", object())

    app_err = create_dispatcher_app(reg)

    transport = httpx.ASGITransport(app=app_err)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http_client:
        q0_res = await http_client.post(
            reg.endpoint_url,
            json={
                "jsonrpc": "2.0",
                "method": "echo_bin",
                "params": {"name": "q0", "payload": "AQI="},
                "meta": {"/payload": "bytes"},
                "id": 1,
            },
            headers={"Accept": f"{WCPB_FRAME_MEDIA_TYPE};q=0, application/json"},
        )
        assert q0_res.status_code == 200
        assert q0_res.headers["content-type"].startswith("application/json")

    fetch_port = ServerFetchPort()
    fetch_port.noop = False  # type: ignore[misc]
    fetch_port.configure(app_err)
    mw_json = RpcMiddlewareRegistry()

    async def _force_json(ctx: Any, nxt: Any) -> Any:
        ctx.headers["Accept"] = "application/json"
        return await nxt(ctx)

    mw_json.use(_force_json)
    client = RpcHttpClient()
    try:
        with _rpc_scope(reg, fetch_port):
            with pytest.raises(RpcError) as exc_wcpb:
                await fail_unary(client, ScalarReq(x=1))
            assert exc_wcpb.value.code == -32020
            assert exc_wcpb.value.data == {
                "amount": Decimal("99.50"),
                "when": typed_when,
                "blob": b"\x01\xfe\xff",
                "mut": bytearray(b"\xaa\xbb"),
            }
            assert isinstance(exc_wcpb.value.data["mut"], bytearray)

            with pytest.raises(RpcError) as exc_unser:
                await fail_unser(client, ScalarReq(x=1))
            assert exc_unser.value.code == -32021
            assert exc_unser.value.data is None

        with _rpc_scope(reg, fetch_port, mw_json):
            with pytest.raises(RpcError) as exc_json:
                await fail_unary(client, ScalarReq(x=2))
            assert exc_json.value.code == -32020
            assert exc_json.value.data == {
                "amount": Decimal("99.50"),
                "when": typed_when,
                "blob": b"\x01\xfe\xff",
                "mut": bytearray(b"\xaa\xbb"),
            }
            assert isinstance(exc_json.value.data["mut"], bytearray)
    finally:
        await fetch_port.close()

    closed_ev = asyncio.Event()
    started_ev = asyncio.Event()

    class _HangingJsonByteStream(ByteFetchStream):
        def __init__(self) -> None:
            super().__init__(200, {"content-type": "application/json"}, True)

        async def aclose(self) -> None:
            closed_ev.set()
            await super().aclose()

        async def __anext__(self) -> bytes:
            started_ev.set()
            await asyncio.sleep(60)
            raise StopAsyncIteration

    class _HangingPort(FakeFetchPort):
        async def stream_bytes(
            self,
            url: str,
            *,
            method: str = "GET",
            headers: dict[str, str] | None = None,
            body: str | bytes | None = None,
        ) -> ByteFetchStream:
            return _HangingJsonByteStream()

    with _rpc_scope(reg, _HangingPort()):
        rpc_stream = stream_bin(client, ScalarReq(x=1))
        await asyncio.wait_for(started_ev.wait(), timeout=1.0)
        rpc_stream.close()
        await asyncio.wait_for(closed_ev.wait(), timeout=1.0)


@pytest.mark.asyncio
async def test_http_bounded_wcpb_read_and_coalesced_stream_prefix_delivery(monkeypatch: pytest.MonkeyPatch) -> None:
    import json

    import webcompy_server.rpc._dispatcher as disp_mod
    from webcompy.ports._fetch import ByteFetchStream
    from webcompy.rpc import WCPB_STREAM_MEDIA_TYPE, RpcError

    reg, app, _ = _build_registry_and_app()
    monkeypatch.setattr(disp_mod, "DEFAULT_MAX_WCPB_FRAME_BYTES", 32)

    receive_calls = 0

    async def _oversized_receive() -> dict[str, Any]:
        nonlocal receive_calls
        receive_calls += 1
        return {"type": "http.request", "body": b"x" * 20, "more_body": True}

    sent_msgs: list[dict[str, Any]] = []

    async def _capture_send(msg: dict[str, Any]) -> None:
        sent_msgs.append(msg)

    await app(
        {
            "type": "http",
            "method": "POST",
            "path": reg.endpoint_url,
            "headers": [(b"content-type", WCPB_FRAME_MEDIA_TYPE.encode("latin-1"))],
        },
        _oversized_receive,
        _capture_send,
    )
    assert receive_calls == 2
    assert sent_msgs[0]["status"] == 200
    assert json.loads(sent_msgs[1]["body"].decode("utf-8"))["error"]["code"] == -32700

    valid_item = encode_wcpb_stream_chunk({"type": "item", "data": {"seq": 0, "raw": b"\xab\xcd"}, "meta": None})
    bad_body = b"BAD!" + b"\x00" * 12
    bad_item = len(bad_body).to_bytes(4, "big") + bad_body
    coalesced = valid_item + bad_item

    class _CoalescedCorruptStream(ByteFetchStream):
        def __init__(self) -> None:
            super().__init__(200, {"content-type": WCPB_STREAM_MEDIA_TYPE}, True)
            self._done = False

        async def __anext__(self) -> bytes:
            if self._done:
                raise StopAsyncIteration
            self._done = True
            return coalesced

    class _CoalescedPort(FakeFetchPort):
        async def stream_bytes(
            self,
            url: str,
            *,
            method: str = "GET",
            headers: dict[str, str] | None = None,
            body: str | bytes | None = None,
        ) -> ByteFetchStream:
            return _CoalescedCorruptStream()

    client = RpcHttpClient()
    with _rpc_scope(reg, _CoalescedPort()):
        s = stream_bin(client, ScalarReq(x=2))
        first = await s.__anext__()
        assert first == StreamBinaryChunk(seq=0, raw=b"\xab\xcd")
        with pytest.raises(RpcError, match="Malformed WCPB stream frame"):
            await s.__anext__()


@pytest.mark.asyncio
async def test_server_fetch_port_caches_non_json_textual_accept_for_transfer() -> None:
    async def _asgi_app(scope: dict[str, Any], receive: Any, send: Any) -> None:
        path = scope["path"]
        await receive()
        if path == "/data.csv":
            ct = b"text/csv; charset=utf-8"
            body = b"a,b\n1,2\n"
        else:
            ct = WCPB_FRAME_MEDIA_TYPE.encode("latin-1")
            body = b"WCPB\x01\x00\x00\x00\x00\x00\x00\x02{}\x00\x00\x00\x00"
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", ct)]})
        await send({"type": "http.response.body", "body": body})

    port = ServerFetchPort()
    port.configure(cast("Any", _asgi_app))
    csv_res = await port.fetch("/data.csv", headers={"Accept": "text/csv"})
    assert csv_res.ok
    assert csv_res.text == "a,b\n1,2\n"
    wcpb_res = await port.fetch("/rpc", method="POST", headers={"Accept": WCPB_FRAME_MEDIA_TYPE}, body="{}")
    assert wcpb_res.ok

    transfer = port.get_transfer_data()
    assert any("data.csv" in k and entry.body == "a,b\n1,2\n" for k, entry in transfer.items())
    assert not any("/rpc" in k for k in transfer)
