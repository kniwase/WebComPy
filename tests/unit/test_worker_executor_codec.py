"""Tests for reserved built-in executor worker, callable validation, and codec/pickle round-trips."""

from __future__ import annotations

import asyncio
import functools
import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, cast

import pytest

from tests.unit.test_worker_client_and_runtime import _LoopbackConnection
from webcompy.rpc import Procedure
from webcompy.worker import WebWorker, WorkerClient, WorkerRegistry, WorkerServer
from webcompy.worker._definition import EXECUTOR_WORKER_NAME
from webcompy.worker._executor_worker import (
    EXEC_CALLABLE_METHOD,
    _decode_exec_response,
    _encode_exec_request,
    _ExecResponse,
    _validate_and_unwrap_callable,
    executor_worker,
)


@dataclass(frozen=True)
class _InnerPayload:
    tag: str
    blob: bytes
    computed: int = field(init=False, default=0)

    def __post_init__(self) -> None:
        if not isinstance(self.blob, bytes):
            raise TypeError("blob must be bytes")
        object.__setattr__(self, "computed", len(self.blob))


@dataclass
class _OuterPayload:
    created: datetime
    items: tuple[_InnerPayload, ...]
    buf: bytearray
    slash_map: dict[str, _InnerPayload]


class _CustomPicklable:
    def __init__(self, label: str, data: bytes) -> None:
        self.label = label
        self.data = data

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _CustomPicklable) and self.label == other.label and self.data == other.data


class _MathOps:
    factor = 3

    @staticmethod
    def add_static(a: int, b: int) -> int:
        return a + b

    @classmethod
    def scale_cls(cls, value: int, offset: int = 0) -> int:
        return value * cls.factor + offset

    def instance_method(self, value: int) -> int:
        return value + 1


class _DerivedMathOps(_MathOps):
    factor = 10


def _sync_combine(a: int, b: int, *, multiplier: int = 1) -> int:
    return (a + b) * multiplier


async def _async_transform(payload: _OuterPayload, suffix: bytes) -> _OuterPayload:
    await asyncio.sleep(0)
    first = payload.items[0]
    new_inner = _InnerPayload(tag=f"{first.tag}:ok", blob=first.blob + suffix)
    return _OuterPayload(
        created=payload.created,
        items=(new_inner,),
        buf=bytearray(payload.buf.upper()),
        slash_map={"a/b~c": new_inner},
    )


def _echo_pickle(obj: _CustomPicklable, extra: bytes) -> _CustomPicklable:
    return _CustomPicklable(f"{obj.label}:done", obj.data + extra)


def _failing_fn(msg: str) -> None:
    raise ValueError(f"boom:{msg}")


def test_registry_rejects_reserved_executor_worker_name() -> None:
    reg = WorkerRegistry()
    with pytest.raises(ValueError, match="reserved"):
        reg.register(WebWorker(EXECUTOR_WORKER_NAME, entrypoint="my_app.workers:w"))


def test_builtin_executor_worker_declaration_and_internal_procedure() -> None:
    assert executor_worker.name == "__webcompy_executor__"
    assert executor_worker.entrypoint == "webcompy.worker._executor_worker:executor_worker"
    assert executor_worker.inherit_config is True
    assert executor_worker.rpc.get(EXEC_CALLABLE_METHOD) is not None


def test_validate_and_unwrap_callable_accepts_supported_forms() -> None:
    mod, qual, args, kwargs = _validate_and_unwrap_callable(_sync_combine)
    assert mod == __name__
    assert qual == "_sync_combine"
    assert args == ()
    assert kwargs == {}

    mod_a, qual_a, _, _ = _validate_and_unwrap_callable(_async_transform)
    assert mod_a == __name__
    assert qual_a == "_async_transform"

    mod_s, qual_s, _, _ = _validate_and_unwrap_callable(_MathOps.add_static)
    assert mod_s == __name__
    assert qual_s == "_MathOps.add_static"

    mod_c, qual_c, _, _ = _validate_and_unwrap_callable(_DerivedMathOps.scale_cls)
    assert mod_c == __name__
    assert qual_c == "_DerivedMathOps.scale_cls"

    nested = functools.partial(
        functools.partial(_sync_combine, 2, multiplier=4),
        5,
        multiplier=7,
    )
    mod_p, qual_p, args_p, kwargs_p = _validate_and_unwrap_callable(nested)
    assert mod_p == __name__
    assert qual_p == "_sync_combine"
    assert args_p == (2, 5)
    assert kwargs_p == {"multiplier": 7}


def test_validate_and_unwrap_callable_rejects_invalid_targets() -> None:
    def _local_fn() -> int:
        return 1

    class _LocalClass:
        @classmethod
        def make(cls) -> int:
            return 1

    def _main_fn() -> int:
        return 1

    _main_fn.__module__ = "__main__"

    def _no_mod_fn() -> int:
        return 1

    _no_mod_fn.__module__ = cast("Any", None)  # type: ignore[assignment]

    for bad in (
        123,
        lambda x: x,
        _local_fn,
        functools.partial(lambda x: x, 1),
        functools.partial(_local_fn),
        _LocalClass.make,
        _main_fn,
        _no_mod_fn,
        _MathOps().instance_method,
    ):
        with pytest.raises(TypeError):
            _validate_and_unwrap_callable(bad)


@pytest.mark.asyncio
async def test_codec_dataclass_and_binary_transferable_roundtrip() -> None:
    conn = _LoopbackConnection(executor_worker)
    client = WorkerClient(conn, registry=executor_worker.rpc)
    try:
        mod, qual, b_args, b_kwargs = _validate_and_unwrap_callable(_async_transform)
        ts = datetime(2026, 12, 13, 9, 30, 0)
        outer = _OuterPayload(
            created=ts,
            items=(_InnerPayload(tag="item", blob=b"\x00\x01\xff"),),
            buf=bytearray(b"hello"),
            slash_map={"k/1~2": _InnerPayload(tag="map", blob=b"yz")},
        )
        req = _encode_exec_request(mod, qual, (*b_args, outer, memoryview(b"-end")), b_kwargs, serializer="codec")
        resp = await client.call(EXEC_CALLABLE_METHOD, req, result_type=_ExecResponse)
        assert resp.ok is True
        result = _decode_exec_response(resp)
        assert isinstance(result, _OuterPayload)
        assert result.created == ts
        assert isinstance(result.buf, bytearray)
        assert result.buf == bytearray(b"HELLO")
        assert isinstance(result.items[0], _InnerPayload)
        assert result.items[0].blob == b"\x00\x01\xff-end"
        assert result.items[0].computed == 7
        assert result.slash_map["a/b~c"].blob == b"\x00\x01\xff-end"

        raw_frame, bufs = conn.sent_frames[-1]
        assert len(bufs) == 4
        assert b"\x00\x01\xff" in bufs
        assert b"-end" in bufs
        assert json.loads(raw_frame).get("bin")
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_pickle_transferable_roundtrip_and_non_base64() -> None:
    conn = _LoopbackConnection(executor_worker)
    client = WorkerClient(conn, registry=executor_worker.rpc)
    try:
        mod, qual, b_args, b_kwargs = _validate_and_unwrap_callable(_echo_pickle)
        obj = _CustomPicklable("pickled", b"\x10\x20\x30")
        req = _encode_exec_request(mod, qual, (*b_args, obj, b"\x40"), b_kwargs, serializer="pickle")
        resp = await client.call(EXEC_CALLABLE_METHOD, req, result_type=_ExecResponse)
        assert resp.ok is True
        result = _decode_exec_response(resp)
        assert result == _CustomPicklable("pickled:done", b"\x10\x20\x30\x40")

        raw_frame, bufs = conn.sent_frames[-1]
        assert len(bufs) == 1
        frame_obj = json.loads(raw_frame)
        assert "/params/payload" in frame_obj["bin"]
        assert frame_obj["rpc"]["params"]["payload"] is None
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_inherited_classmethod_partial_and_remote_exception_metadata() -> None:
    conn = _LoopbackConnection(executor_worker)
    client = WorkerClient(conn, registry=executor_worker.rpc)
    try:
        fn = functools.partial(_DerivedMathOps.scale_cls, offset=5)
        mod, qual, b_args, b_kwargs = _validate_and_unwrap_callable(fn)
        req = _encode_exec_request(mod, qual, (*b_args, 4), b_kwargs, serializer="codec")
        resp = await client.call(EXEC_CALLABLE_METHOD, req, result_type=_ExecResponse)
        assert resp.ok is True
        assert _decode_exec_response(resp) == 45

        mod_e, qual_e, _, _ = _validate_and_unwrap_callable(_failing_fn)
        req_e = _encode_exec_request(mod_e, qual_e, ("oops",), {}, serializer="codec")
        resp_e = await client.call(EXEC_CALLABLE_METHOD, req_e, result_type=_ExecResponse)
        assert resp_e.ok is False
        assert resp_e.exc_type == "ValueError"
        assert resp_e.exc_message == "boom:oops"
        assert resp_e.exc_traceback is not None
        assert "_failing_fn" in resp_e.exc_traceback
        assert "ValueError: boom:oops" in resp_e.exc_traceback

        req_bad_mod = _encode_exec_request("nonexistent_webcompy_mod_xyz", "fn", (), {}, serializer="codec")
        resp_bad = await client.call(EXEC_CALLABLE_METHOD, req_bad_mod, result_type=_ExecResponse)
        assert resp_bad.ok is False
        assert "nonexistent_webcompy_mod_xyz" in (resp_bad.exc_message or "")
    finally:
        await client.close()


def test_local_dataclass_rejected_in_codec_mode() -> None:
    @dataclass
    class _LocalDC:
        x: int

    with pytest.raises(TypeError, match="serializer='pickle'"):
        _encode_exec_request(__name__, "_sync_combine", (_LocalDC(1),), {}, serializer="codec")


def test_procedure_constructor_still_forbids_internal_prefix() -> None:
    with pytest.raises(ValueError, match="reserved"):
        Procedure("_webcompy.custom", _OuterPayload, int)
    assert isinstance(WorkerServer(executor_worker), WorkerServer)


@pytest.mark.asyncio
async def test_resolution_failure_with_multi_arg_exception_preserves_original_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise_unicode_decode(_module: str, _qualname: str) -> object:
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")

    monkeypatch.setattr("webcompy.worker._executor_worker._resolve_qualname", _raise_unicode_decode)
    conn = _LoopbackConnection(executor_worker)
    client = WorkerClient(conn, registry=executor_worker.rpc)
    try:
        req = _encode_exec_request("fake.module", "fn", (), {}, serializer="codec")
        resp = await client.call(EXEC_CALLABLE_METHOD, req, result_type=_ExecResponse)
        assert resp.ok is False
        assert resp.exc_type == "UnicodeDecodeError"
        assert "Failed to resolve fake.module:fn" in (resp.exc_message or "")
        assert "invalid start byte" in (resp.exc_message or "")
    finally:
        await client.close()
