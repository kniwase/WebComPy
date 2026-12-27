"""Unit and ASGI integration tests for WebSocket WCPB framing and stream backpressure."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, cast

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
        ws.send_bytes(
            encode_wcpb(
                {
                    "jsonrpc": "2.0",
                    "method": "ws_echo_bin",
                    "params": WsBinReq(tag="b", payload=b"\x00\x01\xff"),
                    "id": 2,
                }
            )
        )
        raw = ws.receive_bytes()
        decoded = decode_wcpb(raw)
        assert decoded["id"] == 2
        assert decoded["result"]["data"] == b"\x00\x01\xff!"
        assert isinstance(decoded["result"]["mutable"], bytearray)

        # Binary notification
        ws.send_bytes(
            encode_wcpb(
                {
                    "jsonrpc": "2.0",
                    "method": "ws_notify_bin",
                    "params": WsBinReq(tag="n", payload=b"\x10\x20"),
                }
            )
        )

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
    server_task = asyncio.create_task(app(scope, receive, cast("Any", send)))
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

        from webcompy.rpc._binary_codec import _encode_wcpb_with_builder

        res_builder = _FrameBuilder()
        res_enc, res_meta = res_builder.encode_value(WsBinRes(tag="x", data=b"\x00\xff!", mutable=bytearray(b"ok")), {})
        res_wire = _encode_wcpb_with_builder(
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
            _encode_wcpb_with_builder(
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


@dataclass(frozen=True)
class WsSubBinParams:
    label: str
    token: bytes | bytearray


@pytest.mark.asyncio
async def test_ws_binary_subscription_params_rejoin_and_type_separation() -> None:
    from starlette.applications import Starlette
    from starlette.routing import WebSocketRoute

    ws_sub_bin_params = Subscription("ws_sub_bin_params", WsSubBinParams, WsBinEvent)
    reg = ProcedureRegistry()
    seen_starts: list[tuple[str, bytes | bytearray]] = []
    emit_more = asyncio.Event()
    produced_three = asyncio.Event()

    @reg.bind(ws_sub_bin_params)
    async def _sub_params(req: WsSubBinParams) -> AsyncIterator[WsBinEvent]:
        seen_starts.append((type(req.token).__name__, bytes(req.token)))
        yield WsBinEvent(seq=0, chunk=bytes(req.token))
        if len(seen_starts) == 1:
            await emit_more.wait()
            yield WsBinEvent(seq=1, chunk=b"\xaa\x01")
            yield WsBinEvent(seq=2, chunk=b"\xaa\x02")
            produced_three.set()
            await asyncio.sleep(5)
        else:
            await asyncio.sleep(5)

    app = Starlette(routes=[WebSocketRoute(reg.endpoint_url, create_rpc_ws_endpoint(reg))])

    async def _run_session(frames: list[str | bytes]) -> list[Any]:
        inbound: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        accepted = asyncio.Event()
        outbound: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

        async def receive() -> dict[str, Any]:
            return await inbound.get()

        async def send(event: dict[str, Any]) -> None:
            if event["type"] == "websocket.accept":
                accepted.set()
            elif event["type"] == "websocket.send":
                outbound.put_nowait(event)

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
        task = asyncio.create_task(app(scope, receive, cast("Any", send)))
        decoded_msgs: list[Any] = []
        try:
            inbound.put_nowait({"type": "websocket.connect"})
            await asyncio.wait_for(accepted.wait(), timeout=2.0)
            for item in frames:
                if isinstance(item, bytes):
                    inbound.put_nowait({"type": "websocket.receive", "bytes": item})
                else:
                    inbound.put_nowait({"type": "websocket.receive", "text": item})
                first = await asyncio.wait_for(outbound.get(), timeout=2.0)
                decoded_msgs.append(
                    decode_wcpb(first["bytes"]) if first.get("bytes") is not None else json.loads(first["text"])
                )
            for _ in range(10):
                await asyncio.sleep(0)
            while not outbound.empty():
                ev = outbound.get_nowait()
                decoded_msgs.append(decode_wcpb(ev["bytes"]) if ev.get("bytes") is not None else json.loads(ev["text"]))
            return decoded_msgs
        finally:
            if not task.done():
                inbound.put_nowait({"type": "websocket.disconnect", "code": 1000})
            await asyncio.wait_for(task, timeout=2.0)

    from webcompy.rpc._binary_codec import _encode_wcpb_with_builder

    b1 = _FrameBuilder()
    p1, m1 = b1.encode_value(WsSubBinParams(label="a", token=b"\x01\x02"), {})
    sub1_wire = _encode_wcpb_with_builder(
        {
            "jsonrpc": "2.0",
            "method": "_webcompy.subscribe",
            "params": {"method": "ws_sub_bin_params", "params": p1, "meta": m1},
            "id": 1,
        },
        b1,
    )
    msgs1 = await _run_session([sub1_wire])
    assert msgs1[0]["result"]["resync_required"] is False
    assert msgs1[1]["params"]["cursor"] == 1
    assert msgs1[1]["params"]["data"] == {"seq": 0, "chunk": b"\x01\x02"}

    emit_more.set()
    await asyncio.wait_for(produced_three.wait(), timeout=2.0)

    b2 = _FrameBuilder()
    p2, m2 = b2.encode_value(WsSubBinParams(label="a", token=b"\x01\x02"), {})
    sub2_wire = _encode_wcpb_with_builder(
        {
            "jsonrpc": "2.0",
            "method": "_webcompy.subscribe",
            "params": {"method": "ws_sub_bin_params", "params": p2, "meta": m2, "last_cursor": 1},
            "id": 2,
        },
        b2,
    )
    msgs2 = await _run_session([sub2_wire])
    assert msgs2[0]["result"]["resync_required"] is False
    replayed_seqs = [m["params"]["data"]["seq"] for m in msgs2[1:]]
    assert replayed_seqs == [1, 2]
    assert len(seen_starts) == 1

    b3 = _FrameBuilder()
    p3, m3 = b3.encode_value(WsSubBinParams(label="a", token=bytearray(b"\x01\x02")), {})
    sub3_wire = _encode_wcpb_with_builder(
        {
            "jsonrpc": "2.0",
            "method": "_webcompy.subscribe",
            "params": {"method": "ws_sub_bin_params", "params": p3, "meta": m3},
            "id": 3,
        },
        b3,
    )
    msgs3 = await _run_session([sub3_wire])
    assert msgs3[0]["result"]["resync_required"] is False
    assert msgs3[1]["params"]["cursor"] == 1
    assert len(seen_starts) == 2
    assert seen_starts[0] == ("bytes", b"\x01\x02")
    assert seen_starts[1] == ("bytearray", b"\x01\x02")


def test_ws_mixed_batch_binary_notify_and_validation() -> None:
    from webcompy.rpc._binary_codec import _encode_wcpb_with_builder

    reg, app, _ = _build_ws_app()
    client = TestClient(app)
    with client.websocket_connect(reg.endpoint_url) as ws:
        b1 = _FrameBuilder()
        p1, _ = b1.encode_value(WsBinReq(tag="n", payload=b"\x01\x02"), {})
        ws.send_bytes(
            _encode_wcpb_with_builder(
                [
                    {"jsonrpc": "2.0", "method": "ws_echo_bin", "params": p1},
                    {"jsonrpc": "2.0", "method": "ws_add_one", "params": {"n": 7}, "id": 1},
                ],
                b1,
            )
        )
        assert json.loads(ws.receive_text()) == [{"jsonrpc": "2.0", "result": {"n": 8}, "id": 1}]

        b2 = _FrameBuilder()
        p2a, _ = b2.encode_value(WsBinReq(tag="n2", payload=b"\x03"), {})
        p2b, _ = b2.encode_value(WsBinReq(tag="c2", payload=b"\x04\x05"), {})
        ws.send_bytes(
            _encode_wcpb_with_builder(
                [
                    {"jsonrpc": "2.0", "method": "ws_echo_bin", "params": p2a},
                    {"jsonrpc": "2.0", "method": "ws_echo_bin", "params": p2b, "id": 2},
                ],
                b2,
            )
        )
        decoded = decode_wcpb(ws.receive_bytes())
        assert len(decoded) == 1
        assert decoded[0]["id"] == 2
        assert decoded[0]["result"]["data"] == b"\x04\x05!"

    ws_port = FakeWebSocketPort()
    scope = DIScope()
    scope.provide(RPC_REGISTRY_KEY, reg)
    scope.provide(WEBSOCKET_PORT_KEY, ws_port)
    token = _active_di_scope.set(scope)
    try:
        with pytest.raises(ValueError, match="max_queue"):
            RpcWsClient(heartbeat_interval=None, max_queue=0)
        with pytest.raises(ValueError, match="reconnect_base_delay"):
            RpcWsClient(heartbeat_interval=None, reconnect_base_delay=0)
        with pytest.raises(ValueError, match="reconnect_max_delay"):
            RpcWsClient(heartbeat_interval=None, reconnect_max_delay=-1.0)
        with pytest.raises(ValueError, match="reconnect_max_attempts"):
            RpcWsClient(heartbeat_interval=None, reconnect_max_attempts=0)
    finally:
        _active_di_scope.reset(token)
        scope.dispose()


def test_ws_stream_error_data_encoding_and_sanitize_fallback() -> None:
    from starlette.applications import Starlette
    from starlette.routing import WebSocketRoute

    from webcompy.rpc import RpcError

    ws_err_bin = StreamingProcedure("ws_err_bin", WsScalarReq, WsBinEvent)
    ws_err_obj = StreamingProcedure("ws_err_obj", WsScalarReq, WsBinEvent)
    reg = ProcedureRegistry()

    @reg.bind(ws_err_bin)
    async def _err_bin(req: WsScalarReq) -> AsyncIterator[WsBinEvent]:
        if req.n < 0:
            yield WsBinEvent(seq=0, chunk=b"")
        raise RpcError(-32010, "ws binary err", {"blob": b"\xbe\xef"})

    @reg.bind(ws_err_obj)
    async def _err_obj(req: WsScalarReq) -> AsyncIterator[WsBinEvent]:
        if req.n < 0:
            yield WsBinEvent(seq=0, chunk=b"")
        raise RpcError(-32011, "ws unserializable", object())

    app = Starlette(routes=[WebSocketRoute(reg.endpoint_url, create_rpc_ws_endpoint(reg))])
    client = TestClient(app)
    with client.websocket_connect(reg.endpoint_url) as ws:
        ws.send_text(
            json.dumps({"jsonrpc": "2.0", "method": "ws_err_bin", "params": {"n": 1}, "id": 1, "stream": True})
        )
        ack1 = json.loads(ws.receive_text())
        assert "stream_id" in ack1["result"]
        err_frame_1 = decode_wcpb(ws.receive_bytes())
        assert err_frame_1["method"] == "_webcompy.stream_error"
        assert err_frame_1["params"]["code"] == -32010
        assert err_frame_1["params"]["message"] == "ws binary err"
        assert err_frame_1["params"]["data"] == {"blob": b"\xbe\xef"}

        ws.send_text(
            json.dumps({"jsonrpc": "2.0", "method": "ws_err_obj", "params": {"n": 1}, "id": 2, "stream": True})
        )
        ack2 = json.loads(ws.receive_text())
        assert "stream_id" in ack2["result"]
        err_frame_2 = json.loads(ws.receive_text())
        assert err_frame_2["method"] == "_webcompy.stream_error"
        assert err_frame_2["params"]["code"] == -32011
        assert err_frame_2["params"]["message"] == "ws unserializable"
        assert err_frame_2["params"]["data"] is None


@pytest.mark.asyncio
async def test_ws_stream_error_preserves_typed_transfer_meta() -> None:
    from datetime import UTC, datetime
    from decimal import Decimal

    from starlette.applications import Starlette
    from starlette.routing import WebSocketRoute

    from webcompy.rpc import RpcError

    typed_when = datetime(2026, 12, 15, 9, 15, tzinfo=UTC)
    ws_err_typed = StreamingProcedure("ws_err_typed", WsScalarReq, WsBinEvent)
    reg = ProcedureRegistry()

    @reg.bind(ws_err_typed)
    async def _err_typed(req: WsScalarReq) -> AsyncIterator[WsBinEvent]:
        if req.n < 0:
            yield WsBinEvent(seq=0, chunk=b"")
        raise RpcError(
            -32013,
            "ws typed err",
            {
                "amount": Decimal("45.67"),
                "when": typed_when,
                "blob": b"\xaa\xbb",
                "mut": bytearray(b"\xcc\xdd"),
            },
        )

    app = Starlette(routes=[WebSocketRoute(reg.endpoint_url, create_rpc_ws_endpoint(reg))])
    with TestClient(app).websocket_connect(reg.endpoint_url) as ws:
        ws.send_text(
            json.dumps({"jsonrpc": "2.0", "method": "ws_err_typed", "params": {"n": 1}, "id": 1, "stream": True})
        )
        ack = json.loads(ws.receive_text())
        emitted_err_bytes = ws.receive_bytes()

    ws_port = FakeWebSocketPort()
    scope = DIScope()
    scope.provide(RPC_REGISTRY_KEY, reg)
    scope.provide(WEBSOCKET_PORT_KEY, ws_port)
    token = _active_di_scope.set(scope)
    client: RpcWsClient | None = None
    try:
        client = RpcWsClient(heartbeat_interval=None)
        ws_port.emit_open(reg.endpoint_url)
        stream = ws_err_typed(client, WsScalarReq(n=1))
        task = asyncio.create_task(stream.__anext__())
        await asyncio.sleep(0)
        sent_req = json.loads(str(ws_port.sent_frames(reg.endpoint_url)[-1]))
        ws_port.emit_message(
            reg.endpoint_url,
            json.dumps({"jsonrpc": "2.0", "result": {"stream_id": ack["result"]["stream_id"]}, "id": sent_req["id"]}),
        )
        ws_port.emit_binary(reg.endpoint_url, emitted_err_bytes)
        with pytest.raises(RpcError) as exc_info:
            await task
        assert exc_info.value.code == -32013
        assert exc_info.value.message == "ws typed err"
        assert exc_info.value.data == {
            "amount": Decimal("45.67"),
            "when": typed_when,
            "blob": b"\xaa\xbb",
            "mut": bytearray(b"\xcc\xdd"),
        }
        assert isinstance(exc_info.value.data["amount"], Decimal)
        assert isinstance(exc_info.value.data["when"], datetime)
        assert isinstance(exc_info.value.data["mut"], bytearray)
    finally:
        if client is not None:
            client.close()
        _active_di_scope.reset(token)
        scope.dispose()


@pytest.mark.asyncio
async def test_ws_unary_binary_error_data_and_socket_survival() -> None:
    from datetime import UTC, datetime
    from decimal import Decimal

    from starlette.applications import Starlette
    from starlette.routing import WebSocketRoute

    from webcompy.rpc import RpcError

    typed_when = datetime(2026, 12, 16, 2, 0, tzinfo=UTC)
    ws_fail_bin = Procedure("ws_fail_bin", WsScalarReq, WsBinRes)
    ws_fail_unser = Procedure("ws_fail_unser", WsScalarReq, WsBinRes)
    reg, _, _ = _build_ws_app()

    @reg.bind(ws_fail_bin)
    async def _fail_bin(_req: WsScalarReq) -> WsBinRes:
        raise RpcError(
            -32030,
            "ws unary typed err",
            {
                "amount": Decimal("7.25"),
                "when": typed_when,
                "blob": b"\xde\xad",
                "mut": bytearray(b"\xbe\xef"),
            },
        )

    @reg.bind(ws_fail_unser)
    async def _fail_unser(_req: WsScalarReq) -> WsBinRes:
        raise RpcError(-32031, "ws unary unserializable", object())

    app = Starlette(routes=[WebSocketRoute(reg.endpoint_url, create_rpc_ws_endpoint(reg))])
    with TestClient(app).websocket_connect(reg.endpoint_url) as ws:
        ws.send_text(json.dumps({"jsonrpc": "2.0", "method": "ws_fail_bin", "params": {"n": 1}, "id": 10}))
        raw_err_frame = ws.receive_bytes()
        decoded_err = decode_wcpb(raw_err_frame)
        assert decoded_err["id"] == 10
        assert decoded_err["error"]["code"] == -32030
        assert decoded_err["error"]["data"]["blob"] == b"\xde\xad"
        assert isinstance(decoded_err["error"]["data"]["mut"], bytearray)

        ws.send_text(json.dumps({"jsonrpc": "2.0", "method": "ws_fail_unser", "params": {"n": 2}, "id": 11}))
        unser_err = json.loads(ws.receive_text())
        assert unser_err["id"] == 11
        assert unser_err["error"]["code"] == -32031
        assert "data" not in unser_err["error"]

        ws.send_text(json.dumps({"jsonrpc": "2.0", "method": "ws_add_one", "params": {"n": 9}, "id": 12}))
        assert json.loads(ws.receive_text()) == {"jsonrpc": "2.0", "result": {"n": 10}, "id": 12}

    ws_port = FakeWebSocketPort()
    scope = DIScope()
    scope.provide(RPC_REGISTRY_KEY, reg)
    scope.provide(WEBSOCKET_PORT_KEY, ws_port)
    token = _active_di_scope.set(scope)
    client: RpcWsClient | None = None
    try:
        client = RpcWsClient(heartbeat_interval=None)
        ws_port.emit_open(reg.endpoint_url)

        async def _call_fail_bin() -> WsBinRes:
            return await ws_fail_bin(client, WsScalarReq(n=1))

        task = asyncio.create_task(_call_fail_bin())
        await asyncio.sleep(0)
        sent = json.loads(str(ws_port.sent_frames(reg.endpoint_url)[-1]))
        retagged = decode_wcpb(raw_err_frame)
        retagged["id"] = sent["id"]
        ws_port.emit_binary(reg.endpoint_url, encode_wcpb(retagged))
        with pytest.raises(RpcError) as exc_info:
            await task
        assert exc_info.value.code == -32030
        assert exc_info.value.data == {
            "amount": Decimal("7.25"),
            "when": typed_when,
            "blob": b"\xde\xad",
            "mut": bytearray(b"\xbe\xef"),
        }
        assert isinstance(exc_info.value.data["amount"], Decimal)
        assert isinstance(exc_info.value.data["when"], datetime)
        assert isinstance(exc_info.value.data["mut"], bytearray)
    finally:
        if client is not None:
            client.close()
        _active_di_scope.reset(token)
        scope.dispose()


def test_ws_connection_send_batch_serialization_fallback() -> None:
    from webcompy_server.rpc._subscriptions import _Connection

    conn = _Connection.__new__(_Connection)
    conn.queue = asyncio.Queue()
    sent_callbacks: list[str] = []

    conn.send(
        [
            {"jsonrpc": "2.0", "result": object(), "id": 1},
            {"jsonrpc": "2.0", "method": "notify_only"},
            {"jsonrpc": "2.0", "result": object(), "id": 2},
        ],
        on_sent=lambda: sent_callbacks.append("done"),
    )
    wire, cb = conn.queue.get_nowait()
    assert isinstance(wire, str)
    parsed = json.loads(wire)
    assert parsed == [
        {"jsonrpc": "2.0", "error": {"code": -32603, "message": "Internal error"}, "id": 1},
        {"jsonrpc": "2.0", "error": {"code": -32603, "message": "Internal error"}, "id": 2},
    ]
    assert cb is not None
    cb()
    assert sent_callbacks == ["done"]


@pytest.mark.asyncio
async def test_ws_stream_error_fallback_when_connection_send_cannot_serialize() -> None:
    from webcompy.rpc import RpcError
    from webcompy.rpc._registry import ProcedureRegistry
    from webcompy_server.rpc._streams import StreamCallHub
    from webcompy_server.rpc._subscriptions import _Connection

    class _BadObj:
        pass

    reg = ProcedureRegistry()
    cast("Any", reg.meta_encoders)[_BadObj] = ("bad", lambda v: v, lambda v: v)

    fail_proc = StreamingProcedure("fail_unserializable_err", WsScalarReq, int)

    @reg.bind(fail_proc)
    async def fail_unserializable_err(req: WsScalarReq) -> AsyncIterator[int]:
        if req.n < 0:
            yield 0
        raise RpcError(-32099, "boom", data=_BadObj())

    conn = _Connection.__new__(_Connection)
    conn.queue = asyncio.Queue()
    conn.request_context = None
    conn.response_meta = None
    conn.conn_scope = None
    conn.stream_tasks = {}
    conn.subscriptions = {}

    assert conn.send({"jsonrpc": "2.0", "method": "_webcompy.stream_error", "params": {"bad": _BadObj()}}) is False

    from webcompy.rpc._dispatch import _StreamCall

    info = reg.get("fail_unserializable_err")
    assert info is not None
    hub = StreamCallHub(reg)
    await hub._run(
        conn,
        "s1",
        _StreamCall(req_id=1, info=info, kwargs={"req": WsScalarReq(n=1)}),
        (),
    )
    wire, _ = conn.queue.get_nowait()
    assert isinstance(wire, str)
    parsed = json.loads(wire)
    assert parsed["method"] == "_webcompy.stream_error"
    assert parsed["params"] == {"stream_id": "s1", "code": -32099, "message": "boom", "data": None}


class _WsBadItem:
    pass


@pytest.mark.asyncio
async def test_ws_stream_item_serialization_failure_emits_stream_error() -> None:
    from webcompy.rpc._dispatch import _StreamCall
    from webcompy.rpc._registry import ProcedureRegistry
    from webcompy_server.rpc._streams import StreamCallHub
    from webcompy_server.rpc._subscriptions import _Connection

    reg = ProcedureRegistry()
    cast("Any", reg.meta_encoders)[_WsBadItem] = ("bad_item", lambda v: v, lambda v: v)

    item_proc = StreamingProcedure("yield_unserializable_item", WsScalarReq, _WsBadItem)

    @reg.bind(item_proc)
    async def yield_unserializable_item(req: WsScalarReq) -> AsyncIterator[_WsBadItem]:
        yield _WsBadItem()

    conn = _Connection.__new__(_Connection)
    conn.queue = asyncio.Queue()
    conn.request_context = None
    conn.response_meta = None
    conn.conn_scope = None
    conn.stream_tasks = {}
    conn.subscriptions = {}

    info = reg.get("yield_unserializable_item")
    assert info is not None
    hub = StreamCallHub(reg)
    await hub._run(
        conn,
        "s2",
        _StreamCall(req_id=2, info=info, kwargs={"req": WsScalarReq(n=1)}),
        (),
    )
    wire, _ = conn.queue.get_nowait()
    assert isinstance(wire, str)
    parsed = json.loads(wire)
    assert parsed["method"] == "_webcompy.stream_error"
    assert parsed["params"]["stream_id"] == "s2"
    assert parsed["params"]["code"] == -32603
    assert conn.queue.empty()
