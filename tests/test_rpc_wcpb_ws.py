"""Unit and ASGI integration tests for WebSocket WCPB framing and stream backpressure."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import pytest
from starlette.testclient import TestClient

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


def _build_ws_app() -> tuple[ProcedureRegistry, Any, list[bytes]]:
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
        for idx in range(req.n):
            yield WsBinEvent(seq=idx, chunk=bytes([idx % 256, 0xFF]))
            await asyncio.sleep(0)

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
        ws.send_text(
            json.dumps({"jsonrpc": "2.0", "method": "ws_stream_bin", "params": {"n": 2}, "id": 3, "stream": True})
        )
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


@pytest.mark.asyncio
async def test_ws_stream_backpressure_does_not_starve_ping_or_cancel() -> None:
    from starlette.applications import Starlette
    from starlette.routing import WebSocketRoute

    from webcompy_server.rpc._streams import DEFAULT_MAX_PENDING_STREAM_FRAMES

    reg = ProcedureRegistry()
    produced: list[int] = []
    closed_event = asyncio.Event()

    @reg.bind(ws_stream_bin)
    async def _stream(req: WsScalarReq) -> AsyncIterator[WsBinEvent]:
        try:
            for idx in range(req.n):
                produced.append(idx)
                yield WsBinEvent(seq=idx, chunk=bytes([idx % 256, 0xFF]) * 512)
        finally:
            closed_event.set()

    app = Starlette(routes=[WebSocketRoute(reg.endpoint_url, create_rpc_ws_endpoint(reg))])
    inbound: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    accepted = asyncio.Event()
    ack_received = asyncio.Event()
    first_binary_in_flight = asyncio.Event()
    release_send = asyncio.Event()
    ping_processed = asyncio.Event()
    pong_seen = asyncio.Event()

    stream_id: str | None = None
    binary_sent_count = 0
    binary_sent_before_pong: int | None = None
    saw_stream_done = False
    ping_dispatched = False

    async def receive() -> dict[str, Any]:
        nonlocal ping_dispatched
        if ping_dispatched:
            ping_processed.set()
            ping_dispatched = False
        msg = await inbound.get()
        text = msg.get("text")
        if isinstance(text, str) and "_webcompy.ping" in text:
            ping_dispatched = True
        return msg

    async def send(event: dict[str, Any]) -> None:
        nonlocal stream_id, binary_sent_count, binary_sent_before_pong, saw_stream_done
        event_type = event["type"]
        if event_type == "websocket.accept":
            accepted.set()
            return
        if event_type != "websocket.send":
            return
        raw_bytes = event.get("bytes")
        if raw_bytes is not None:
            first_binary_in_flight.set()
            await release_send.wait()
            decoded = decode_wcpb(raw_bytes)
            assert decoded["method"] == "_webcompy.event"
            binary_sent_count += 1
            return
        text = event.get("text")
        if text is not None:
            parsed = json.loads(text)
            result = parsed.get("result")
            if isinstance(result, dict) and "stream_id" in result:
                stream_id = result["stream_id"]
                ack_received.set()
            elif parsed.get("method") == "_webcompy.pong":
                binary_sent_before_pong = binary_sent_count
                pong_seen.set()
                release_send.clear()
            elif parsed.get("method") == "_webcompy.stream_done":
                saw_stream_done = True

    scope: dict[str, Any] = {
        "type": "websocket",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "scheme": "ws",
        "path": reg.endpoint_url,
        "raw_path": reg.endpoint_url.encode(),
        "query_string": b"",
        "headers": [],
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
        "subprotocols": [],
    }
    server_task = asyncio.create_task(app(scope, receive, send))
    try:
        inbound.put_nowait({"type": "websocket.connect"})
        await asyncio.wait_for(accepted.wait(), timeout=2.0)

        inbound.put_nowait(
            {
                "type": "websocket.receive",
                "text": json.dumps(
                    {"jsonrpc": "2.0", "method": "ws_stream_bin", "params": {"n": 1000}, "id": 10, "stream": True}
                ),
            }
        )
        await asyncio.wait_for(ack_received.wait(), timeout=2.0)
        await asyncio.wait_for(first_binary_in_flight.wait(), timeout=2.0)
        for _ in range(20):
            await asyncio.sleep(0)
        assert len(produced) == DEFAULT_MAX_PENDING_STREAM_FRAMES + 1

        inbound.put_nowait(
            {
                "type": "websocket.receive",
                "text": json.dumps({"jsonrpc": "2.0", "method": "_webcompy.ping", "params": {}}),
            }
        )
        await asyncio.wait_for(ping_processed.wait(), timeout=2.0)
        assert len(produced) == DEFAULT_MAX_PENDING_STREAM_FRAMES + 1

        release_send.set()
        await asyncio.wait_for(pong_seen.wait(), timeout=2.0)
        assert binary_sent_before_pong == DEFAULT_MAX_PENDING_STREAM_FRAMES

        assert stream_id is not None
        inbound.put_nowait(
            {
                "type": "websocket.receive",
                "text": json.dumps(
                    {"jsonrpc": "2.0", "method": "_webcompy.stream_cancel", "params": {"stream_id": stream_id}}
                ),
            }
        )
        await asyncio.wait_for(closed_event.wait(), timeout=2.0)
        assert len(produced) < 1000
        assert not saw_stream_done
    finally:
        release_send.set()
        if not server_task.done():
            inbound.put_nowait({"type": "websocket.disconnect", "code": 1000})
        await asyncio.wait_for(server_task, timeout=2.0)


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
        res_wire = encode_wcpb(
            {"jsonrpc": "2.0", "result": res_enc, "meta": res_meta, "id": decoded_req["id"]}, res_builder
        )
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
