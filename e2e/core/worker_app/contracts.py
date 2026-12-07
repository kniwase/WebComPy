from __future__ import annotations

from dataclasses import dataclass

from webcompy.rpc import Procedure, StreamingProcedure


@dataclass
class AddParams:
    a: int
    b: int


@dataclass
class BinaryReq:
    label: str
    data: bytes
    buf: bytearray


@dataclass
class BinaryRes:
    label: str
    reversed_bytes: bytes
    upper_buf: bytearray


@dataclass
class StreamParams:
    count: int


@dataclass
class StreamChunk:
    index: int
    payload: bytes


add_proc = Procedure("math.add", AddParams, int)
binary_proc = Procedure("math.binary", BinaryReq, BinaryRes)
record_notify_proc = Procedure("math.record_notify", StreamParams, int)
get_stats_proc = Procedure("math.get_stats", StreamParams, int)
stream_proc = StreamingProcedure("math.stream", StreamParams, StreamChunk)
cancel_stream_proc = StreamingProcedure("math.cancel_stream", StreamParams, StreamChunk)
