"""Dual-mode (pyodide + micropython-worker) browser tests for real WCPB network ports."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from webcompy.di import inject
from webcompy.di._keys import RPC_REGISTRY_KEY
from webcompy.ports._keys import FETCH_PORT_KEY, WEBSOCKET_PORT_KEY
from webcompy.realtime import ConnectionState
from webcompy.rpc import (
    WCPB_FRAME_MEDIA_TYPE,
    Procedure,
    ProcedureRegistry,
    RpcHttpClient,
    RpcWsClient,
    StreamingProcedure,
    Subscription,
    batch,
    decode_wcpb,
    encode_wcpb,
)
from webcompy.rpc._binary_codec import _FrameBuilder
from webcompy.rpc._middleware import RpcContext, RpcNext, add_rpc_middleware
from webcompy.worker import WorkerPoolExecutor


@dataclass(frozen=True)
class _BinReq:
    label: str
    payload: bytes


@dataclass(frozen=True)
class _BinRes:
    label: str
    data: bytes
    mutable: bytearray


@dataclass(frozen=True)
class _ScalarReq:
    count: int


@dataclass(frozen=True)
class _ScalarRes:
    count: int


@dataclass(frozen=True)
class _BinChunk:
    seq: int
    raw: bytes


@dataclass(frozen=True)
class _CancelCountReq:
    reset: bool = False


@dataclass(frozen=True)
class _CancelCountRes:
    count: int


@dataclass(frozen=True)
class _SubBinParams:
    label: str
    token: bytes


_echo_bin = Procedure("harness_echo_bin", _BinReq, _BinRes)
_scalar_add = Procedure("harness_scalar_add", _ScalarReq, _ScalarRes)
_stream_bin = StreamingProcedure("harness_stream_bin", _ScalarReq, _BinChunk)
_stream_cancel_count = Procedure("harness_stream_cancel_count", _CancelCountReq, _CancelCountRes)
_sub_bin = Subscription("harness_sub_bin", _SubBinParams, _BinChunk)


def _process_binary_in_worker(data: bytes) -> bytes:
    return bytes(reversed(data))


async def test_wcpb_http_real_browser_ports_and_worker_relay(app: Any) -> None:
    from webcompy.ports._browser._fetch import BrowserFetchPort

    reg = inject(RPC_REGISTRY_KEY)
    assert isinstance(reg, ProcedureRegistry)
    fetch_port = inject(FETCH_PORT_KEY)
    assert fetch_port.noop is False

    inner_port: Any = fetch_port
    while hasattr(inner_port, "_inner"):
        inner_port = inner_port._inner
    assert isinstance(inner_port, BrowserFetchPort)
    assert getattr(inner_port._browser, "Uint8Array", None) is not None

    fb = _FrameBuilder()
    fp, fm = fb.encode_value(_BinReq(label="fast", payload=b"\x00\x01\xff"), {})
    wire_req = encode_wcpb(
        {"jsonrpc": "2.0", "method": "harness_echo_bin", "params": fp, "meta": fm, "id": 1},
        fb,
    )
    raw_res = await fetch_port.fetch(
        reg.endpoint_url,
        method="POST",
        headers={"Content-Type": WCPB_FRAME_MEDIA_TYPE, "Accept": f"{WCPB_FRAME_MEDIA_TYPE}, application/json"},
        body=wire_req,
    )
    assert raw_res.ok
    assert any(k.lower() == "content-type" and WCPB_FRAME_MEDIA_TYPE in v.lower() for k, v in raw_res.headers.items())
    assert raw_res.text == ""
    decoded_fast = decode_wcpb(raw_res.content)
    assert decoded_fast["result"]["data"] == b"\x00\x01\xff!"
    assert isinstance(decoded_fast["result"]["mutable"], bytearray)

    client = RpcHttpClient()

    res = await _echo_bin(client, _BinReq(label="u", payload=b"\x00\x01\xff"))
    assert res == _BinRes(label="u", data=b"\x00\x01\xff!", mutable=bytearray(b"\xfe\xff"))
    assert isinstance(res.mutable, bytearray)

    b0, b1 = await batch(
        _echo_bin(client, _BinReq(label="b", payload=b"\x89PNG")),
        _scalar_add(client, _ScalarReq(count=41)),
    )
    assert b0 == _BinRes(label="b", data=b"\x89PNG!", mutable=bytearray(b"\xfe\xff"))
    assert b1 == _ScalarRes(count=42)

    stream = _stream_bin(client, _ScalarReq(count=3))
    items = [item async for item in stream]
    assert items == [
        _BinChunk(seq=0, raw=bytes([0, 0xFE, 0xFF]) * 64),
        _BinChunk(seq=1, raw=bytes([1, 0xFE, 0xFF]) * 64),
        _BinChunk(seq=2, raw=bytes([2, 0xFE, 0xFF]) * 64),
    ]

    await _stream_cancel_count(client, _CancelCountReq(reset=True))
    cancel_stream = _stream_bin(client, _ScalarReq(count=50))
    first = await cancel_stream.__anext__()
    assert first.seq == 0
    cancel_stream.close()
    cancelled = 0
    for _ in range(60):
        status = await _stream_cancel_count(client, _CancelCountReq(reset=False))
        cancelled = status.count
        if cancelled >= 1:
            break
        await asyncio.sleep(0.05)
    assert cancelled >= 1

    force_sse = False

    async def _force_sse_mw(ctx: RpcContext, nxt: RpcNext) -> Any:
        if force_sse:
            ctx.headers["Accept"] = "text/event-stream, application/json"
        return await nxt(ctx)

    add_rpc_middleware(_force_sse_mw)
    force_sse = True
    try:
        sse_items = [item async for item in _stream_bin(client, _ScalarReq(count=2))]
    finally:
        force_sse = False
    assert sse_items == [
        _BinChunk(seq=0, raw=bytes([0, 0xFE, 0xFF]) * 64),
        _BinChunk(seq=1, raw=bytes([1, 0xFE, 0xFF]) * 64),
    ]

    async with WorkerPoolExecutor(max_workers=1) as pool:
        relayed = await pool.submit(_process_binary_in_worker, res.data)
        assert relayed == bytes(reversed(b"\x00\x01\xff!"))


async def test_wcpb_websocket_real_browser_port(app: Any) -> None:
    from webcompy.ports._browser._websocket import BrowserWebSocketPort

    ws_port = inject(WEBSOCKET_PORT_KEY)
    assert isinstance(ws_port, BrowserWebSocketPort)
    assert getattr(ws_port, "noop", False) is False

    ws_client = RpcWsClient(heartbeat_interval=None)
    try:
        for _ in range(250):
            if ws_client.state.value == ConnectionState.OPEN:
                break
            await asyncio.sleep(0.02)
        assert ws_client.state.value == ConnectionState.OPEN

        scalar_res = await _scalar_add(ws_client, _ScalarReq(count=10))
        assert scalar_res == _ScalarRes(count=11)

        bin_res = await _echo_bin(ws_client, _BinReq(label="ws", payload=b"\x00\xff"))
        assert bin_res == _BinRes(label="ws", data=b"\x00\xff!", mutable=bytearray(b"\xfe\xff"))
        assert isinstance(bin_res.mutable, bytearray)

        b0, b1 = await batch(
            _echo_bin(ws_client, _BinReq(label="mix", payload=b"\x01\x02")),
            _scalar_add(ws_client, _ScalarReq(count=20)),
        )
        assert b0 == _BinRes(label="mix", data=b"\x01\x02!", mutable=bytearray(b"\xfe\xff"))
        assert b1 == _ScalarRes(count=21)

        items = [item async for item in _stream_bin(ws_client, _ScalarReq(count=3))]
        assert items == [
            _BinChunk(seq=0, raw=bytes([0, 0xFE, 0xFF]) * 64),
            _BinChunk(seq=1, raw=bytes([1, 0xFE, 0xFF]) * 64),
            _BinChunk(seq=2, raw=bytes([2, 0xFE, 0xFF]) * 64),
        ]

        await _stream_cancel_count(ws_client, _CancelCountReq(reset=True))
        cancel_ws = _stream_bin(ws_client, _ScalarReq(count=50))
        first = await cancel_ws.__anext__()
        assert first.seq == 0
        cancel_ws.close()
        cancelled = 0
        for _ in range(60):
            status = await _stream_cancel_count(ws_client, _CancelCountReq(reset=False))
            cancelled = status.count
            if cancelled >= 1:
                break
            await asyncio.sleep(0.05)
        assert cancelled >= 1

        sub = _sub_bin(ws_client, _SubBinParams(label="sub", token=b"\x01\x02"))
        try:
            ev0 = await sub.__anext__()
            ev1 = await sub.__anext__()
        finally:
            sub.close()
        assert ev0 == _BinChunk(seq=0, raw=b"\x01\x02\xaa")
        assert ev1 == _BinChunk(seq=1, raw=b"\x01\x02\xbb")
    finally:
        ws_client.close()
