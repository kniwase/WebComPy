from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from webcompy.worker import WebWorker
from worker_app.contracts import (
    AddParams,
    BinaryReq,
    BinaryRes,
    StreamChunk,
    StreamParams,
    add_proc,
    binary_proc,
    cancel_stream_proc,
    get_stats_proc,
    record_notify_proc,
    stream_proc,
)

worker = WebWorker("math", entrypoint="worker_app.workers:worker")

_state = {
    "notify_total": 0,
    "cancelled_count": 0,
}


@worker.bind(add_proc)
def _add(params: AddParams) -> int:
    return params.a + params.b


@worker.bind(binary_proc)
async def _binary(params: BinaryReq) -> BinaryRes:
    return BinaryRes(
        label=f"{params.label}:done",
        reversed_bytes=bytes(params.data[::-1]),
        upper_buf=bytearray(params.buf.upper()),
    )


@worker.bind(record_notify_proc)
def _record_notify(params: StreamParams) -> int:
    _state["notify_total"] += params.count
    return _state["notify_total"]


@worker.bind(get_stats_proc)
def _get_stats(params: StreamParams) -> int:
    if params.count == 1:
        return _state["notify_total"]
    return _state["cancelled_count"]


@worker.bind(stream_proc)
async def _stream(params: StreamParams) -> AsyncIterator[StreamChunk]:
    for i in range(params.count):
        await asyncio.sleep(0)
        yield StreamChunk(index=i, payload=f"step-{i}".encode())


@worker.bind(cancel_stream_proc)
async def _cancel_stream(params: StreamParams) -> AsyncIterator[StreamChunk]:
    try:
        for i in range(params.count):
            yield StreamChunk(index=i, payload=f"tick-{i}".encode())
            await asyncio.sleep(0.05)
    finally:
        _state["cancelled_count"] += 1
