"""Unit and ASGI integration tests for WebSocket WCPB framing and stream backpressure."""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from webcompy.di._keys import RPC_REGISTRY_KEY
from webcompy.di._scope import DIScope, _active_di_scope
from webcompy.ports._keys import WEBSOCKET_PORT_KEY
from webcompy.rpc import (
    Procedure,
    ProcedureRegistry,
    RpcWsClient,
    StreamingProcedure,
    Subscription,
    batch,
    decode_wcpb,
    encode_wcpb,
    notify,
)
from webcompy.rpc._binary_codec import _FrameBuilder
from webcompy_server.rpc._ws_endpoint import create_rpc_ws_endpoint
from webcompy_testing import FakeWebSocketPort


@dataclass(frozen=True)
class WsBinReq:
    tag: str
    payload: bytes


@dataclass(frozen=True)
class WsBinRes:
    tag: str
    data: bytes
    mutable: bytearray


@dataclass(frozen=True)
class WsScalarReq:
    n: int


@dataclass(frozen=True)
class WsScalarRes:
    n: int


@dataclass(frozen=True)
class WsBinEvent:
    seq: int
    chunk: bytes


ws_echo_bin = Procedure("ws_echo_bin", WsBinReq, WsBinRes)
ws_add_one = Procedure("ws_add_one", WsScalarReq, WsScalarRes)
ws_notify_bin = Procedure("ws_notify_bin", WsBinReq, WsScalarRes)
ws_stream_bin = StreamingProcedure("ws_stream_bin", WsScalarReq, WsBinEvent)
ws_sub_bin = Subscription("ws_sub_bin", WsScalarReq, WsBinEvent)


def _build_ws_app(closed_flag: list[bool] | None = None) -> tuple[ProcedureRegistry, Any, list[bytes]]:
    from starlette.applications import Starlette
    from starlette.routing import WebSocketRoute

    reg = ProcedureRegistry()
    notified: list[bytes] = []

    @reg.bind(ws_echo_bin)
    async def _echo(req: WsBinReq) -> WsBinRes:
        return WsBinRes(tag=req.tag, data=req.payload + b"!", mutable=bytearray(b"\xfe\xff"))

    @reg.bind(ws_add_one)
    async def _add(req: WsScalarReq) -> WsScalarRes:
        return WsScalarRes(n=req.n + 1)

    @reg.bind(ws_notify_bin)
    async def _notify(req: WsBinReq) -> WsScalarRes:
        notified.append(req.payload)
        return WsScalarRes(n=len(req.payload))

    @reg.bind(ws_stream_bin)
    async def _stream(req: WsScalarReq) -> AsyncIterator[WsBinEvent]:
        try:
            for idx in range(req.n):
                yield WsBinEvent(seq=idx, chunk=bytes([idx % 256, 0xFF]))
                await asyncio.sleep(0)
        finally:
            if closed_flag is not None:
                closed_flag.append(True)

    @reg.bind(ws_sub_bin)
    async def _sub(req: WsScalarReq) -> AsyncIterator[WsBinEvent]:
        for idx in range(req.n):
            yield WsBinEvent(seq=idx, chunk=bytes([0xAA, idx % 256]))
            await asyncio.sleep(0)

    endpoint = create_rpc_ws_endpoint(reg)
    app = Starlette(routes=[WebSocketRoute(reg.endpoint_url, endpoint)])
    return reg, app, notified


def test_ws_endpoint_adaptive_text_and_wcpb_binary_framing() -> None:
    reg, app, notified = _build_ws_app()
    client = TestClient(app)
    with client.websocket_connect(reg.endpoint_url) as ws:
        # Scalar call uses text JSON frame
        ws.send_text(json.dumps({"jsonrpc": "2.0", "method": "ws_add_one", "params": {"n": 4}, "id": 1}))
        txt = ws.receive_text()
        assert json.loads(txt) == {"jsonrpc": "2.0", "result": {"n": 5}, "id": 1}

        # Binary call uses WCPB binary frame
        builder = _FrameBuilder()
        enc_params, _ = builder.encode_value(WsBinReq(tag="b", payload=b"\x00\x01\xff"), {})
        ws.send_bytes(encode_wcpb({"jsonrpc": "2.0", "method": "ws_echo_bin", "params": enc_params, "id": 2}, builder))
        raw = ws.receive_bytes()
        decoded = decode_wcpb(raw)
        assert decoded["id"] == 2
        assert decoded["result"]["data"] == b"\x00\x01\xff!"
        assert isinstance(decoded["result"]["mutable"], bytearray)

        # Binary notification
        nb = _FrameBuilder()
        n_params, _ = nb.encode_value(WsBinReq(tag="n", payload=b"\x10\x20"), {})
        ws.send_bytes(encode_wcpb({"jsonrpc": "2.0", "method": "ws_notify_bin", "params": n_params}, nb))

        # Binary streaming procedure
        ws.send_text(json.dumps({"jsonrpc": "2.0", "method": "ws_stream_bin", "params": {"n": 2}, "id": 3, "stream": True}))
        ack = json.loads(ws.receive_text())
        assert "stream_id" in ack["result"]
        ev0 = decode_wcpb(ws.receive_bytes())
        assert ev0["params"]["data"] == {"seq": 0, "chunk": b"\x00\xff"}
        ev1 = decode_wcpb(ws.receive_bytes())
        assert ev1["params"]["data"] == {"seq": 1, "chunk": b"\x01\xff"}
        done = json.loads(ws.receive_text())
        assert done["method"] == "_webcompy.stream_done"

        # Binary subscription
        ws.send_text(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "method": "_webcompy.subscribe",
                    "params": {"method": "ws_sub_bin", "params": {"n": 1}},
                    "id": 4,
                }
            )
        )
        sub_ack = json.loads(ws.receive_text())
        assert sub_ack["result"]["subscription_id"].startswith("s")
        sub_ev = decode_wcpb(ws.receive_bytes())
        assert sub_ev["params"]["data"] == {"seq": 0, "chunk": b"\xaa\x00"}

        # Malformed WCPB frame returns -32700 Parse error
        ws.send_bytes(b"NOT_WCPB")
        err = json.loads(ws.receive_text())
        assert err["error"]["code"] == -32700

    assert notified == [b"\x10\x20"]


def test_ws_stream_backpressure_does_not_starve_ping_or_cancel() -> None:
    closed_flag: list[bool] = []
    reg, app, _ = _build_ws_app(closed_flag)
    client = TestClient(app)
    with client.websocket_connect(reg.endpoint_url) as ws:
        ws.send_text(
            json.dumps({"jsonrpc": "2.0", "method": "ws_stream_bin", "params": {"n": 1000}, "id": 10, "stream": True})
        )
        ack = json.loads(ws.receive_text())
        stream_id = ack["result"]["stream_id"]
        # Read one item, then send ping and stream_cancel
        _ = decode_wcpb(ws.receive_bytes())
        ws.send_text(json.dumps({"jsonrpc": "2.0", "method": "_webcompy.ping", "params": {}}))
        ws.send_text(
            json.dumps({"jsonrpc": "2.0", "method": "_webcompy.stream_cancel", "params": {"stream_id": stream_id}})
        )
        saw_pong = False
        for _ in range(30):
            msg = ws.receive()
            if "text" in msg and msg["text"]:
                parsed = json.loads(msg["text"])
                if parsed.get("method") == "_webcompy.pong":
                    saw_pong = True
                    break
        assert saw_pong
    assert closed_flag == [True]


@pytest.mark.asyncio
async def test_rpc_ws_client_adaptive_send_and_receive_with_fake_port() -> None:
    reg = ProcedureRegistry()
    ws_port = FakeWebSocketPort()
    scope = DIScope()
    scope.provide(RPC_REGISTRY_KEY, reg)
    scope.provide(WEBSOCKET_PORT_KEY, ws_port)
    token = _active_di_scope.set(scope)

    client = RpcWsClient(heartbeat_interval=None)
    try:
        ws_port.emit_open(reg.endpoint_url)

        async def _run_awaitable(awaitable: Any) -> Any:
            return await awaitable

        # Scalar call sends str frame
        scalar_task = asyncio.create_task(_run_awaitable(ws_add_one(client, WsScalarReq(n=10))))
        await asyncio.sleep(0)
        sent_scalar = ws_port.sent_frames(reg.endpoint_url)[-1]
        assert isinstance(sent_scalar, str)
        req_id = json.loads(sent_scalar)["id"]
        ws_port.emit_message(reg.endpoint_url, json.dumps({"jsonrpc": "2.0", "result": {"n": 11}, "id": req_id}))
        assert await scalar_task == WsScalarRes(n=11)

        # Binary call sends bytes WCPB frame and decodes bytes WCPB response
        bin_task = asyncio.create_task(_run_awaitable(ws_echo_bin(client, WsBinReq(tag="x", payload=b"\x00\xff"))))
        await asyncio.sleep(0)
        sent_bin = ws_port.sent_frames(reg.endpoint_url)[-1]
        assert isinstance(sent_bin, bytes)
        decoded_req = decode_wcpb(sent_bin)
        assert decoded_req["params"]["payload"] == b"\x00\xff"

        res_builder = _FrameBuilder()
        res_enc, res_meta = res_builder.encode_value(WsBinRes(tag="x", data=b"\x00\xff!", mutable=bytearray(b"ok")), {})
        res_wire = encode_wcpb({"jsonrpc": "2.0", "result": res_enc, "meta": res_meta, "id": decoded_req["id"]}, res_builder)
        ws_port.emit_binary(reg.endpoint_url, res_wire)
        res = await bin_task
        assert res == WsBinRes(tag="x", data=b"\x00\xff!", mutable=bytearray(b"ok"))

        # Mixed batch sends WCPB bytes
        batch_task = asyncio.create_task(
            batch(
                ws_echo_bin(client, WsBinReq(tag="b", payload=b"\x01")),
                ws_add_one(client, WsScalarReq(n=2)),
            )
        )
        await asyncio.sleep(0)
        sent_batch = ws_port.sent_frames(reg.endpoint_url)[-1]
        assert isinstance(sent_batch, bytes)
        batch_req = decode_wcpb(sent_batch)
        b_id_0 = batch_req[0]["id"]
        b_id_1 = batch_req[1]["id"]
        rb = _FrameBuilder()
        be, bm = rb.encode_value(WsBinRes(tag="b", data=b"\x01!", mutable=bytearray(b"m")), {})
        ws_port.emit_binary(
            reg.endpoint_url,
            encode_wcpb(
                [
                    {"jsonrpc": "2.0", "result": be, "meta": bm, "id": b_id_0},
                    {"jsonrpc": "2.0", "result": {"n": 3}, "id": b_id_1},
                ],
                rb,
            ),
        )
        b_out = await batch_task
        assert b_out == (WsBinRes(tag="b", data=b"\x01!", mutable=bytearray(b"m")), WsScalarRes(n=3))

        # Binary notify
        await notify(ws_notify_bin(client, WsBinReq(tag="n", payload=b"\x09")))
        assert isinstance(ws_port.sent_frames(reg.endpoint_url)[-1], bytes)
    finally:
        client.close()
        _active_di_scope.reset(token)
        scope.dispose()
