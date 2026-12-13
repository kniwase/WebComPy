from __future__ import annotations

import time
import uuid
from dataclasses import dataclass

_EXECUTOR_SLOT_ID = uuid.uuid4().hex


@dataclass
class ExecBinaryReq:
    label: str
    payload: bytes
    buf: bytearray


@dataclass
class ExecBinaryRes:
    label: str
    reversed_payload: bytes
    upper_buf: bytearray


class PicklePayload:
    def __init__(self, title: str, data: bytes, values: list[int]) -> None:
        self.title = title
        self.data = data
        self.values = values


def get_executor_slot_id() -> str:
    return _EXECUTOR_SLOT_ID


def busy_compute_ms(ms: int, tag: str) -> str:
    deadline = time.monotonic() + (ms / 1000.0)
    while time.monotonic() < deadline:
        pass
    return f"{_EXECUTOR_SLOT_ID}:{tag}"


def transform_exec_binary(req: ExecBinaryReq) -> ExecBinaryRes:
    return ExecBinaryRes(
        label=f"{req.label}:exec",
        reversed_payload=bytes(req.payload[::-1]),
        upper_buf=bytearray(bytes(req.buf).upper()),
    )


def process_pickle_payload(item: PicklePayload, factor: int) -> PicklePayload:
    return PicklePayload(
        title=f"{item.title}:pickled",
        data=bytes(item.data[::-1]),
        values=[v * factor for v in item.values],
    )


def raise_exec_failure(detail: str) -> None:
    raise ValueError(f"executor-fail:{detail}")
