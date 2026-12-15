"""Dual-mode (pyodide + micropython-worker) browser tests for WCPB RPC and worker relay.

Top-level imports stay strictly CPython-importable and avoid browser/test-only
modules (``js``, ``pyodide``, ``pytest``, ``webcompy_testing``) so the same
module can be imported in the test harness and inside worker executors.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from webcompy.di import inject
from webcompy.di._keys import RPC_REGISTRY_KEY
from webcompy.ports import ByteFetchStream, Response
from webcompy.ports._keys import FETCH_MIDDLEWARE_KEY, FETCH_PORT_KEY
from webcompy.ports._middleware import FetchMiddlewareRegistry, FetchRequest
from webcompy.rpc import (
    WCPB_FRAME_MEDIA_TYPE,
    WCPB_STREAM_MEDIA_TYPE,
    Procedure,
    ProcedureRegistry,
    RpcHttpClient,
    StreamingProcedure,
    batch,
    decode_wcpb,
    encode_wcpb,
)
from webcompy.rpc._binary_codec import _FrameBuilder, encode_wcpb_stream_chunk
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


_echo_bin = Procedure("browser_echo_bin", _BinReq, _BinRes)
_scalar_add = Procedure("browser_scalar_add", _ScalarReq, _ScalarRes)
_stream_bin = StreamingProcedure("browser_stream_bin", _ScalarReq, _BinChunk)


def _process_binary_in_worker(data: bytes) -> bytes:
    return bytes(reversed(data))


class _SyntheticByteStream(ByteFetchStream):
    def __init__(self, chunks: list[bytes]) -> None:
        super().__init__(200, {"content-type": WCPB_STREAM_MEDIA_TYPE}, True)
        self._chunks = list(chunks)

    async def __anext__(self) -> bytes:
        if self._closed or not self._chunks:
            raise StopAsyncIteration
        await asyncio.sleep(0)
        return self._chunks.pop(0)


async def test_wcpb_http_unary_batch_stream_and_cancel_in_browser(app: Any) -> None:
    reg = inject(RPC_REGISTRY_KEY)
    assert isinstance(reg, ProcedureRegistry)
    fetch_port = inject(FETCH_PORT_KEY)
    assert fetch_port.noop is False
    mw_reg = inject(FETCH_MIDDLEWARE_KEY)
    assert isinstance(mw_reg, FetchMiddlewareRegistry)

    # Verify Uint8Array is exposed in browser/worker globals
    inner_port = getattr(fetch_port, "_inner", fetch_port)
    assert getattr(inner_port._browser, "Uint8Array", None) is not None

    seen_content_types: list[str] = []

    async def _wcpb_server_interceptor(req: FetchRequest, nxt: Any) -> Any:
        if req.url != reg.endpoint_url:
            return await nxt(req)
        ct = (req.headers or {}).get("Content-Type", "")
        seen_content_types.append(ct)
        if ct == WCPB_FRAME_MEDIA_TYPE:
            assert isinstance(req.body, bytes)
            payload = decode_wcpb(req.body)
        else:
            import json

            assert isinstance(req.body, str)
            payload = json.loads(req.body)

        if isinstance(payload, list):
            rb = _FrameBuilder()
            r0, m0 = rb.encode_value(
                _BinRes(
                    label=payload[0]["params"]["label"],
                    data=payload[0]["params"]["payload"] + b"!",
                    mutable=bytearray(b"\x00\xff"),
                ),
                {},
            )
            r1 = {"count": payload[1]["params"]["count"] + 1}
            wire = encode_wcpb(
                [
                    {"jsonrpc": "2.0", "result": r0, "meta": m0, "id": payload[0]["id"]},
                    {"jsonrpc": "2.0", "result": r1, "id": payload[1]["id"]},
                ],
                rb,
            )
            return Response(
                text="",
                content=wire,
                headers={"content-type": WCPB_FRAME_MEDIA_TYPE},
                status_code=200,
                status_text="OK",
                ok=True,
            )

        if payload.get("stream") is True:
            count = payload["params"]["count"]
            chunks: list[bytes] = []
            for idx in range(count):
                ib = _FrameBuilder()
                iv, im = ib.encode_value(_BinChunk(seq=idx, raw=bytes([idx, 0xFE, 0xFF])), {})
                chunks.append(encode_wcpb_stream_chunk({"type": "item", "data": iv, "meta": im}, ib))
            chunks.append(encode_wcpb_stream_chunk({"type": "done"}))
            wire_all = b"".join(chunks)
            return _SyntheticByteStream([wire_all[:7], wire_all[7:]])

        rb = _FrameBuilder()
        r0, m0 = rb.encode_value(
            _BinRes(
                label=payload["params"]["label"],
                data=payload["params"]["payload"] + b"!",
                mutable=bytearray(b"\xfe\xff"),
            ),
            {},
        )
        wire = encode_wcpb({"jsonrpc": "2.0", "result": r0, "meta": m0, "id": payload["id"]}, rb)
        return Response(
            text="",
            content=wire,
            headers={"content-type": WCPB_FRAME_MEDIA_TYPE},
            status_code=200,
            status_text="OK",
            ok=True,
        )

    mw_reg.use(_wcpb_server_interceptor)
    client = RpcHttpClient()

    res = await _echo_bin(client, _BinReq(label="u", payload=b"\x00\x01\xff"))
    assert res == _BinRes(label="u", data=b"\x00\x01\xff!", mutable=bytearray(b"\xfe\xff"))
    assert isinstance(res.mutable, bytearray)

    b0, b1 = await batch(
        _echo_bin(client, _BinReq(label="b", payload=b"\x89PNG")),
        _scalar_add(client, _ScalarReq(count=41)),
    )
    assert b0 == _BinRes(label="b", data=b"\x89PNG!", mutable=bytearray(b"\x00\xff"))
    assert b1 == _ScalarRes(count=42)

    stream = _stream_bin(client, _ScalarReq(count=3))
    items = [item async for item in stream]
    assert items == [
        _BinChunk(seq=0, raw=b"\x00\xfe\xff"),
        _BinChunk(seq=1, raw=b"\x01\xfe\xff"),
        _BinChunk(seq=2, raw=b"\x02\xfe\xff"),
    ]

    # Mid-stream cancellation
    cancel_stream = _stream_bin(client, _ScalarReq(count=5))
    first = await cancel_stream.__anext__()
    assert first.seq == 0
    cancel_stream.close()

    assert WCPB_FRAME_MEDIA_TYPE in seen_content_types

    # Zero-copy Transferable relay of WCPB bytes to a WorkerPoolExecutor worker
    pool = WorkerPoolExecutor(max_workers=1)
    try:
        relayed = await pool.run(_process_binary_in_worker, res.data)
        assert relayed == bytes(reversed(b"\x00\x01\xff!"))
    finally:
        pool.shutdown()
