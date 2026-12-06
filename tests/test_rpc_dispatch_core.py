from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable, Iterator, Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import pytest

from webcompy.hydration._transfer_meta import _qualified_type_name, encode_with_meta
from webcompy.rpc import Procedure, RpcError, StreamingProcedure
from webcompy.rpc._dispatch import (
    _classify_stream_call,
    dispatch_payload,
    run_stream_call,
)
from webcompy.rpc._errors import (
    INTERNAL_ERROR,
    INVALID_PARAMS,
    INVALID_REQUEST,
    METHOD_NOT_FOUND,
)
from webcompy.rpc._registry import ProcedureRegistry


@dataclass
class AddParams:
    a: int
    b: int = 0


@dataclass
class EmptyParams:
    pass


@dataclass
class CountParams:
    n: int


class CustomVal:
    def __init__(self, tag: str) -> None:
        self.tag = tag


@dataclass
class CustomParams:
    val: CustomVal


def _add(p: AddParams) -> int:
    return p.a + p.b


async def _async_add(p: AddParams) -> int:
    await asyncio.sleep(0)
    return p.a + p.b


def _boom(_p: EmptyParams) -> int:
    raise RuntimeError("secret internal failure")


def _echo_custom(p: CustomParams) -> CustomParams:
    if not isinstance(p.val, CustomVal):
        raise TypeError(f"expected CustomVal, got {type(p.val).__name__}")
    return p


class TestDispatchPayloadCore:
    @pytest.mark.asyncio
    async def test_single_and_async_call_with_defaults(self) -> None:
        registry = ProcedureRegistry()
        registry.bind(Procedure("add", AddParams, int), _add)
        registry.bind(Procedure("async_add", AddParams, int), _async_add)

        res1 = await dispatch_payload({"jsonrpc": "2.0", "method": "add", "params": {"a": 5}, "id": 1}, registry)
        assert res1 == {"jsonrpc": "2.0", "result": 5, "id": 1}

        res2 = await dispatch_payload(
            {"jsonrpc": "2.0", "method": "async_add", "params": {"a": 2, "b": 3}, "id": "two"},
            registry,
        )
        assert res2 == {"jsonrpc": "2.0", "result": 5, "id": "two"}

    @pytest.mark.asyncio
    async def test_batch_notifications_and_empty_batch(self) -> None:
        called: list[int] = []
        registry = ProcedureRegistry()

        def _record(p: AddParams) -> int:
            called.append(p.a + p.b)
            return p.a + p.b

        registry.bind(Procedure("record", AddParams, int), _record)

        assert (
            await dispatch_payload(
                {"jsonrpc": "2.0", "method": "record", "params": {"a": 10}},
                registry,
            )
            is None
        )
        assert called == [10]

        batch_notif_only = await dispatch_payload(
            [
                {"jsonrpc": "2.0", "method": "record", "params": {"a": 1}},
                {"jsonrpc": "2.0", "method": "record", "params": {"a": 2}},
            ],
            registry,
        )
        assert batch_notif_only is None
        assert called == [10, 1, 2]

        assert await dispatch_payload([], registry) == {
            "jsonrpc": "2.0",
            "error": {"code": INVALID_REQUEST, "message": "Invalid Request"},
            "id": None,
        }

        mixed = await dispatch_payload(
            [
                {"jsonrpc": "2.0", "method": "record", "params": {"a": 3}, "id": 1},
                {"jsonrpc": "2.0", "method": "missing", "id": 2},
                {"jsonrpc": "2.0", "method": "record", "params": {"a": 4}},
            ],
            registry,
        )
        assert mixed == [
            {"jsonrpc": "2.0", "result": 3, "id": 1},
            {"jsonrpc": "2.0", "error": {"code": METHOD_NOT_FOUND, "message": "Method not found"}, "id": 2},
        ]

    @pytest.mark.asyncio
    async def test_malformed_envelopes_and_param_validation(self) -> None:
        registry = ProcedureRegistry()
        registry.bind(Procedure("add", AddParams, int), _add)
        registry.bind(Procedure("boom", EmptyParams, int), _boom)

        assert await dispatch_payload("bad", registry) == {
            "jsonrpc": "2.0",
            "error": {"code": INVALID_REQUEST, "message": "Invalid Request"},
            "id": None,
        }
        assert await dispatch_payload({"jsonrpc": "2.0", "method": "add", "id": True}, registry) == {
            "jsonrpc": "2.0",
            "error": {"code": INVALID_REQUEST, "message": "Invalid Request"},
            "id": None,
        }
        err_array = await dispatch_payload({"jsonrpc": "2.0", "method": "add", "params": [1, 2], "id": 1}, registry)
        assert isinstance(err_array, dict)
        assert err_array["error"]["code"] == INVALID_PARAMS

        err_extra = await dispatch_payload(
            {"jsonrpc": "2.0", "method": "add", "params": {"a": 1, "extra": 9}, "id": 2},
            registry,
        )
        assert isinstance(err_extra, dict)
        assert err_extra["error"]["code"] == INVALID_PARAMS

        err_boom = await dispatch_payload({"jsonrpc": "2.0", "method": "boom", "params": {}, "id": 3}, registry)
        assert err_boom == {
            "jsonrpc": "2.0",
            "error": {"code": INTERNAL_ERROR, "message": "Internal error"},
            "id": 3,
        }

    @pytest.mark.asyncio
    async def test_strict_meta_allowlist_and_custom_result_encoder_hook(self) -> None:
        registry = ProcedureRegistry()
        custom_tag = _qualified_type_name(CustomVal)
        registry.register_type_handler(
            CustomVal,
            lambda v: {"tag": v.tag},
            lambda raw: CustomVal(tag=raw["tag"]),
        )
        registry.bind(Procedure("echo_custom", CustomParams, CustomParams), _echo_custom)

        rejected = await dispatch_payload(
            {
                "jsonrpc": "2.0",
                "method": "echo_custom",
                "params": {"val": {"tag": "x"}},
                "meta": {"/val": "builtins.eval"},
                "id": 1,
            },
            registry,
        )
        assert isinstance(rejected, dict)
        assert rejected["error"]["code"] == INVALID_PARAMS
        assert "unknown type tag" in rejected["error"]["message"] or "unknown type tag" in rejected["error"]["data"]

        ok = await dispatch_payload(
            {
                "jsonrpc": "2.0",
                "method": "echo_custom",
                "params": {"val": {"tag": "ok"}},
                "meta": {"/val": custom_tag},
                "id": 2,
            },
            registry,
        )
        assert ok == {"jsonrpc": "2.0", "result": {"val": {"tag": "ok"}}, "meta": {"/val": custom_tag}, "id": 2}

        captured_buffers: list[bytes] = []

        def _offloading_encoder(
            value: Any,
            type_handlers: Mapping[type, tuple[str, Callable[[Any], Any]]],
        ) -> tuple[Any, dict[str, str] | None]:
            if isinstance(value, CustomParams):
                captured_buffers.append(value.val.tag.encode("utf-8"))
                return {"val": {"tag": "offloaded"}}, {"/val": custom_tag}
            return encode_with_meta(value, type_handlers=type_handlers)

        custom = await dispatch_payload(
            {
                "jsonrpc": "2.0",
                "method": "echo_custom",
                "params": {"val": {"tag": "bin"}},
                "meta": {"/val": custom_tag},
                "id": 3,
            },
            registry,
            result_encoder=_offloading_encoder,
        )
        assert custom == {
            "jsonrpc": "2.0",
            "result": {"val": {"tag": "offloaded"}},
            "meta": {"/val": custom_tag},
            "id": 3,
        }
        assert captured_buffers == [b"bin"]


class TestStreamDispatchAndRunner:
    @pytest.mark.asyncio
    async def test_classify_and_run_async_and_sync_generators(self) -> None:
        registry = ProcedureRegistry()

        async def _async_stream(p: CountParams) -> AsyncIterator[Decimal]:
            for i in range(p.n):
                yield Decimal(f"{i}.5")

        def _sync_stream(p: CountParams) -> Iterator[int]:
            yield from range(p.n)

        registry.bind(StreamingProcedure("async_dec", CountParams, Decimal), _async_stream)
        registry.bind(StreamingProcedure("sync_int", CountParams, int), _sync_stream)

        assert (
            _classify_stream_call({"jsonrpc": "2.0", "method": "async_dec", "params": {"n": 2}, "id": 1}, registry)
            is None
        )
        bad = _classify_stream_call(
            {"jsonrpc": "2.0", "method": "async_dec", "params": "bad", "id": 1, "stream": True},
            registry,
        )
        assert isinstance(bad, dict) and bad["error"]["code"] == INVALID_PARAMS

        call_async = _classify_stream_call(
            {"jsonrpc": "2.0", "method": "async_dec", "params": {"n": 2}, "id": 1, "stream": True},
            registry,
        )
        assert call_async is not None and not isinstance(call_async, dict)

        items: list[tuple[Any, dict[str, str] | None]] = []
        done: list[bool] = []
        errors: list[tuple[int, str, Any, bool]] = []

        async def _on_item(data: Any, meta: dict[str, str] | None) -> None:
            items.append((data, meta))

        await run_stream_call(
            call_async,
            registry,
            on_item=_on_item,
            on_done=lambda: done.append(True),
            on_error=lambda c, m, d, r: errors.append((c, m, d, r)),
        )
        assert items == [("0.5", {"": "decimal"}), ("1.5", {"": "decimal"})]
        assert done == [True]
        assert errors == []

        call_sync = _classify_stream_call(
            {"jsonrpc": "2.0", "method": "sync_int", "params": {"n": 2}, "id": 2, "stream": True},
            registry,
        )
        assert call_sync is not None and not isinstance(call_sync, dict)

        sync_items: list[Any] = []
        sync_done: list[bool] = []
        await run_stream_call(
            call_sync,
            registry,
            on_item=lambda data, _meta: sync_items.append(data),
            on_done=lambda: sync_done.append(True),
            on_error=lambda c, m, d, r: errors.append((c, m, d, r)),
            item_encoder=lambda v, th: (v * 10, None),
        )
        assert sync_items == [0, 10]
        assert sync_done == [True]
        assert errors == []

    @pytest.mark.asyncio
    async def test_stream_errors_and_cancellation_close_generator(self) -> None:
        registry = ProcedureRegistry()
        closed_flags: list[str] = []

        async def _fail_rpc(_p: EmptyParams) -> AsyncIterator[int]:
            try:
                yield 1
                raise RpcError(-32001, "domain error", {"step": 2})
            finally:
                closed_flags.append("rpc_err_closed")

        async def _fail_unhandled(_p: EmptyParams) -> AsyncIterator[int]:
            try:
                yield 7
                raise ValueError("secret stack info")
            finally:
                closed_flags.append("unhandled_closed")

        async def _hang(_p: EmptyParams) -> AsyncIterator[int]:
            try:
                yield 99
                await asyncio.sleep(60)
            finally:
                closed_flags.append("cancelled_closed")

        registry.bind(StreamingProcedure("fail_rpc", EmptyParams, int), _fail_rpc)
        registry.bind(StreamingProcedure("fail_unhandled", EmptyParams, int), _fail_unhandled)
        registry.bind(StreamingProcedure("hang", EmptyParams, int), _hang)

        for method, expected_err in [
            ("fail_rpc", (-32001, "domain error", {"step": 2}, True)),
            ("fail_unhandled", (INTERNAL_ERROR, "Internal error", None, False)),
        ]:
            call = _classify_stream_call(
                {"jsonrpc": "2.0", "method": method, "params": {}, "id": 1, "stream": True},
                registry,
            )
            assert call is not None and not isinstance(call, dict)
            got_items: list[Any] = []
            got_done: list[bool] = []
            got_errs: list[tuple[int, str, Any, bool]] = []
            await run_stream_call(
                call,
                registry,
                on_item=lambda d, _m, _items=got_items: _items.append(d),
                on_done=lambda _done=got_done: _done.append(True),
                on_error=lambda c, m, d, r, _errs=got_errs: _errs.append((c, m, d, r)),
            )
            assert len(got_items) == 1
            assert got_done == []
            assert got_errs == [expected_err]

        hang_call = _classify_stream_call(
            {"jsonrpc": "2.0", "method": "hang", "params": {}, "id": 1, "stream": True},
            registry,
        )
        assert hang_call is not None and not isinstance(hang_call, dict)
        hang_items: list[Any] = []
        hang_done: list[bool] = []
        hang_errs: list[Any] = []
        first_seen = asyncio.Event()

        def _on_hang_item(data: Any, _meta: dict[str, str] | None) -> None:
            hang_items.append(data)
            first_seen.set()

        task = asyncio.create_task(
            run_stream_call(
                hang_call,
                registry,
                on_item=_on_hang_item,
                on_done=lambda: hang_done.append(True),
                on_error=lambda c, m, d, r: hang_errs.append((c, m, d, r)),
            )
        )
        await first_seen.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        assert hang_items == [99]
        assert hang_done == []
        assert hang_errs == []
        assert closed_flags == ["rpc_err_closed", "unhandled_closed", "cancelled_closed"]

    @pytest.mark.asyncio
    async def test_sync_stream_error_and_cancellation_close_generator(self) -> None:
        registry = ProcedureRegistry()
        closed_flags: list[str] = []

        def _sync_fail(_p: EmptyParams) -> Iterator[int]:
            try:
                yield 1
                raise RpcError(-32002, "sync domain failure", {"step": 1})
            finally:
                closed_flags.append("sync_err_closed")

        def _sync_hang(_p: EmptyParams) -> Iterator[int]:
            try:
                yield from range(100)
            finally:
                closed_flags.append("sync_cancelled_closed")

        registry.bind(StreamingProcedure("sync_fail", EmptyParams, int), _sync_fail)
        registry.bind(StreamingProcedure("sync_hang", EmptyParams, int), _sync_hang)

        fail_call = _classify_stream_call(
            {"jsonrpc": "2.0", "method": "sync_fail", "params": {}, "id": 1, "stream": True},
            registry,
        )
        assert fail_call is not None and not isinstance(fail_call, dict)
        got_items: list[Any] = []
        got_done: list[bool] = []
        got_errs: list[tuple[int, str, Any, bool]] = []
        await run_stream_call(
            fail_call,
            registry,
            on_item=lambda d, _m: got_items.append(d),
            on_done=lambda: got_done.append(True),
            on_error=lambda c, m, d, r: got_errs.append((c, m, d, r)),
        )
        assert got_items == [1]
        assert got_done == []
        assert got_errs == [(-32002, "sync domain failure", {"step": 1}, True)]

        hang_call = _classify_stream_call(
            {"jsonrpc": "2.0", "method": "sync_hang", "params": {}, "id": 2, "stream": True},
            registry,
        )
        assert hang_call is not None and not isinstance(hang_call, dict)
        hang_items: list[Any] = []
        first_seen = asyncio.Event()

        def _on_sync_item(data: Any, _meta: dict[str, str] | None) -> None:
            hang_items.append(data)
            first_seen.set()

        task = asyncio.create_task(
            run_stream_call(
                hang_call,
                registry,
                on_item=_on_sync_item,
                on_done=lambda: None,
                on_error=lambda _c, _m, _d, _r: None,
            )
        )
        await first_seen.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        assert hang_items == [0]
        assert closed_flags == ["sync_err_closed", "sync_cancelled_closed"]
