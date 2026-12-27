from __future__ import annotations

import asyncio
import functools
import sys
import types
import warnings
from dataclasses import dataclass
from typing import Any, cast

import pytest

import webcompy
import webcompy.worker
from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope, inject, provide
from webcompy.di._keys import _WORKER_CLIENT_POOL_KEY
from webcompy.elements import raw as html
from webcompy.elements import switch
from webcompy.ports._keys import WORKER_PORT_KEY
from webcompy.rpc import Procedure, RpcError
from webcompy.signal import use_state
from webcompy.utils._environment import _live_client_cv
from webcompy.worker import (
    WebWorker,
    WorkerExecutionError,
    WorkerFuture,
    WorkerPoolExecutor,
    as_completed,
    inject_worker_peer,
    use_worker_executor,
)
from webcompy.worker._composable import _WorkerClientPool
from webcompy.worker._definition import EXECUTOR_WORKER_NAME
from webcompy.worker._executor import _default_max_workers
from webcompy.worker._executor_worker import EXEC_CALLABLE_METHOD, _ExecRequest, _ExecResponse
from webcompy_server.ports import ServerWorkerPort
from webcompy_testing import InProcessWorkerPort, TestRenderer


@dataclass
class _Packet:
    tag: str
    payload: bytes


@dataclass
class _NumParam:
    value: int


@dataclass
class _NumResult:
    value: int


@dataclass
class _ListParam:
    values: list[int]


class _CustomBox:
    def __init__(self, label: str, items: list[int]) -> None:
        self.label = label
        self.items = items

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, _CustomBox):
            return False
        return self.label == other.label and self.items == other.items


def _square(x: int) -> int:
    return x * x


async def _async_add(a: int, b: int, scale: int = 1) -> int:
    await asyncio.sleep(0)
    return (a + b) * scale


def _flip_packet(packet: _Packet) -> _Packet:
    return _Packet(tag=packet.tag.upper(), payload=packet.payload[::-1])


def _transform_box(box: _CustomBox, extra: bytes) -> tuple[_CustomBox, int]:
    return _CustomBox(box.label + "!", [v + 1 for v in box.items]), len(extra)


def _raise_math_error(msg: str) -> None:
    raise ZeroDivisionError(msg)


async def _sleep_and_return(tag: str, delay: float) -> str:
    await asyncio.sleep(delay)
    return tag


def _add_pair(a: int, b: int) -> int:
    return a + b


class _Ops:
    factor = 3

    @staticmethod
    def triple(x: int) -> int:
        return x * 3

    @classmethod
    def by_factor(cls, x: int) -> int:
        return x * cls.factor

    def instance_mul(self, x: int) -> int:
        return x * self.factor


_helper_worker = WebWorker("executor-test-helper")
_double_proc = Procedure("double", _NumParam, _NumResult)


@_helper_worker.bind(_double_proc)
async def _double_impl(params: _NumParam) -> _NumResult:
    return _NumResult(value=params.value * 2)


async def _call_helper_peer(n: int) -> int:
    client = inject_worker_peer(_helper_worker)
    res = await client.call("double", _NumParam(value=n), result_type=_NumResult)
    return res.value + 1


_fanout_worker = WebWorker("executor-test-fanout")
_fanout_proc = Procedure("fanout", _ListParam, _NumResult)


@_fanout_worker.bind(_fanout_proc)
async def _fanout_impl(params: _ListParam) -> _NumResult:
    async with WorkerPoolExecutor(max_workers=2) as pool:
        total = 0
        async for value in pool.map(_square, params.values):
            total += value
        return _NumResult(value=total)


class TestPublicExportsAndDefaults:
    def test_lazy_and_worker_package_exports(self) -> None:
        for name in (
            "WorkerExecutionError",
            "WorkerFuture",
            "WorkerPoolExecutor",
            "as_completed",
            "use_worker_executor",
        ):
            assert getattr(webcompy, name) is getattr(webcompy.worker, name)
            assert name in webcompy.__all__
            assert name in webcompy.worker.__all__

    @pytest.mark.parametrize(
        ("hw", "expected"),
        [
            (None, 2),
            (0, 2),
            (-4, 2),
            (True, 2),
            (1, 1),
            (2, 1),
            (4, 3),
            (8, 4),
            (16, 4),
        ],
    )
    def test_default_max_workers_from_window_and_self(
        self,
        monkeypatch: pytest.MonkeyPatch,
        hw: Any,
        expected: int,
    ) -> None:
        nav = types.SimpleNamespace(hardwareConcurrency=hw)
        fake_js = types.SimpleNamespace(window=types.SimpleNamespace(navigator=nav))
        monkeypatch.setitem(sys.modules, "js", fake_js)
        assert _default_max_workers() == expected

        worker_js = types.SimpleNamespace()
        cast("Any", worker_js).self = types.SimpleNamespace(navigator=nav)
        monkeypatch.setitem(sys.modules, "js", worker_js)
        assert _default_max_workers() == expected


class TestInProcessAutoResolution:
    @pytest.mark.asyncio
    async def test_auto_resolves_without_register_and_respects_override(self) -> None:
        port = InProcessWorkerPort(resolve_entrypoints=False)
        async with WorkerPoolExecutor(max_workers=2, port=port) as ex:
            assert await ex.submit(_square, 9) == 81
        assert len(port.active_connections) == 0

        override_port = InProcessWorkerPort(resolve_entrypoints=False)
        custom = WebWorker(EXECUTOR_WORKER_NAME)
        from webcompy.rpc._registry import ProcedureInfo

        async def _custom_exec(req: Any) -> _ExecResponse:
            return _ExecResponse(ok=True, serializer=req.serializer, result="custom-override")

        custom.rpc._procedures[EXEC_CALLABLE_METHOD] = ProcedureInfo(
            name=EXEC_CALLABLE_METHOD,
            func=_custom_exec,
            param_schemas={"req": _ExecRequest},
            param_order=["req"],
            required=frozenset({"req"}),
            result_schema=_ExecResponse,
            is_async=True,
            is_streaming=False,
        )
        override_port.register(custom)

        async with WorkerPoolExecutor(max_workers=1, port=override_port) as custom_ex:
            res = await custom_ex.submit(_square, 5)
            assert res == "custom-override"
        assert len(override_port.active_connections) == 0


class TestWorkerPoolExecutorCore:
    @pytest.mark.asyncio
    async def test_callable_validation_and_callable_variants(self) -> None:
        port = InProcessWorkerPort()
        async with WorkerPoolExecutor(max_workers=2, port=port) as ex:

            def _local_fn(x: int) -> int:
                return x

            def _fake_main(x: int) -> int:
                return x

            _fake_main.__module__ = "__main__"

            with pytest.raises(TypeError, match="lambda"):
                ex.submit(lambda x: x, 1)
            with pytest.raises(TypeError, match="Local"):
                ex.submit(_local_fn, 1)
            with pytest.raises(TypeError, match="__main__"):
                ex.submit(_fake_main, 1)
            with pytest.raises(TypeError, match="Bound instance methods"):
                ex.submit(_Ops().instance_mul, 4)

            assert ex.max_workers == 2
            assert ex.min_workers == 0
            assert len(port.active_connections) == 0

            f_sync = ex.submit(_square, 6)
            f_async = ex.submit(_async_add, 3, 4, scale=2)
            f_static = ex.submit(_Ops.triple, 5)
            f_cls = ex.submit(_Ops.by_factor, 4)
            f_partial = ex.submit(functools.partial(_async_add, 10), 5, scale=3)

            assert await asyncio.gather(f_sync, f_async, f_static, f_cls, f_partial) == [36, 14, 15, 12, 45]

    @pytest.mark.asyncio
    async def test_codec_and_pickle_modes(self) -> None:
        port = InProcessWorkerPort()
        async with WorkerPoolExecutor(max_workers=2, serializer="codec", port=port) as codec_ex:
            pkt = _Packet(tag="abc", payload=b"\x01\x02\x03")
            out = await codec_ex.submit(_flip_packet, pkt)
            assert out == _Packet(tag="ABC", payload=b"\x03\x02\x01")
            with pytest.raises(TypeError, match="Unsupported type"):
                codec_ex.submit(_transform_box, _CustomBox("x", [1]), b"raw")

        async with WorkerPoolExecutor(max_workers=2, serializer="pickle", port=port) as pickle_ex:
            box_out, extra_len = await pickle_ex.submit(_transform_box, _CustomBox("hi", [1, 2]), b"data")
            assert box_out == _CustomBox("hi!", [2, 3])
            assert extra_len == 4

        with pytest.raises(ValueError, match="Unsupported serializer"):
            WorkerPoolExecutor(serializer=cast("Any", "msgpack"), port=port)

    @pytest.mark.asyncio
    async def test_remote_exception_metadata_and_slot_reuse(self) -> None:
        port = InProcessWorkerPort()
        async with WorkerPoolExecutor(max_workers=1, port=port) as ex:
            bad = ex.submit(_raise_math_error, "divide by zero")
            with pytest.raises(WorkerExecutionError) as exc_info:
                await bad.result()

            err = exc_info.value
            assert err.remote_type == "ZeroDivisionError"
            assert err.remote_message == "divide by zero"
            assert "ZeroDivisionError: divide by zero" in err.remote_traceback

            exc_via_method = await bad.exception()
            assert isinstance(exc_via_method, WorkerExecutionError)
            assert len(port.active_connections) == 1

            assert await ex.submit(_square, 7) == 49
            assert len(port.active_connections) == 1

    @pytest.mark.asyncio
    async def test_future_result_timeout_does_not_cancel_and_force_cancel_terminates(self) -> None:
        port = InProcessWorkerPort()
        async with WorkerPoolExecutor(max_workers=1, port=port) as ex:
            fut = ex.submit(_sleep_and_return, "slow-ok", 0.08)
            with pytest.raises(TimeoutError):
                await cast("Any", fut.result(timeout=0.01))
            assert not fut.cancelled()
            assert await fut.result() == "slow-ok"

            slow1 = ex.submit(_sleep_and_return, "hang", 5.0)
            slow2 = ex.submit(_sleep_and_return, "after-cancel", 0.01)
            await asyncio.sleep(0.02)

            assert slow1.running() is True
            assert slow1.cancel(force=False) is False
            assert slow1.cancel(force=True) is True
            assert slow1.cancelled() is True
            assert slow1.done() is True

            assert await slow2 == "after-cancel"

    @pytest.mark.asyncio
    async def test_map_ordered_unordered_backpressure_and_as_completed(self) -> None:
        port = InProcessWorkerPort()
        async with WorkerPoolExecutor(max_workers=3, port=port) as ex:
            callback_seen: list[WorkerFuture[str]] = []
            f_fast = ex.submit(_sleep_and_return, "fast", 0.01)
            f_med = ex.submit(_sleep_and_return, "med", 0.05)
            f_fast.add_done_callback(cast("Any", callback_seen.append))

            completed_order = [await f async for f in ex.as_completed([f_med, f_fast, f_fast])]
            assert completed_order == ["fast", "med"]
            assert callback_seen == [f_fast]

            empty_list = [f async for f in as_completed([])]
            assert empty_list == []

            ordered_results = [
                v
                async for v in ex.map(
                    _sleep_and_return,
                    ["first", "second", "third"],
                    [0.06, 0.01, 0.03],
                    ordered=True,
                    max_in_flight=2,
                )
            ]
            assert ordered_results == ["first", "second", "third"]

            unordered_results = [
                v
                async for v in ex.map(
                    _sleep_and_return,
                    ["slow", "fast", "mid"],
                    [0.08, 0.01, 0.04],
                    ordered=False,
                    max_in_flight=3,
                )
            ]
            assert unordered_results[0] == "fast"
            assert set(unordered_results) == {"slow", "fast", "mid"}

            zipped_sum = [v async for v in ex.map(_add_pair, [1, 2, 3], [10, 20, 30])]
            assert zipped_sum == [11, 22, 33]

            with pytest.raises(ValueError, match="at least one iterable"):
                ex.map(_square)
            with pytest.raises(ValueError, match="max_in_flight"):
                ex.map(_square, [1, 2], max_in_flight=0)
            with pytest.raises(TimeoutError):
                _ = [v async for v in ex.map(_sleep_and_return, ["late"], [0.2], timeout=0.02)]

            blockers = [ex.submit(_sleep_and_return, f"b{i}", 0.12) for i in range(ex.max_workers)]
            await asyncio.sleep(0.01)
            orig_submit = ex.submit
            mapped_futures = []

            def _recording_submit(fn, *args, **kwargs):
                fut = orig_submit(fn, *args, **kwargs)
                mapped_futures.append(fut)
                return fut

            ex.__dict__["submit"] = _recording_submit
            try:
                with pytest.raises(TimeoutError):
                    _ = [v async for v in ex.map(_square, [5], ordered=True, timeout=0.0)]
            finally:
                ex.__dict__.pop("submit", None)
            assert len(mapped_futures) == 1
            with pytest.raises(asyncio.CancelledError):
                await mapped_futures[0].result()
            await asyncio.gather(*(b.result() for b in blockers))


class TestWorkerExecutorCompositionAndPeers:
    @pytest.mark.asyncio
    async def test_inject_worker_peer_inside_executor_and_executor_inside_worker_server(self) -> None:
        port = InProcessWorkerPort()
        port.register(_helper_worker)
        port.register(_fanout_worker)

        async with WorkerPoolExecutor(max_workers=2, port=port) as ex:
            assert await ex.submit(_call_helper_peer, 10) == 21

        pool = _WorkerClientPool()
        fanout_client = pool.acquire_dedicated(_fanout_worker, port)
        try:
            await fanout_client.connect()
            res = await fanout_client.call("fanout", _ListParam(values=[1, 2, 3, 4]), result_type=_NumResult)
            assert res.value == 30
        finally:
            pool.dispose()
        assert len(port.active_connections) == 0

    @pytest.mark.asyncio
    async def test_use_worker_executor_shared_lifecycle_and_serializer_conflict(self) -> None:
        captured: dict[str, Any] = {}

        @define_component()
        def ChildA(ctx: ComponentContext[None]) -> Any:
            del ctx
            captured["a"] = use_worker_executor(max_workers=2, serializer="codec", shared=True)
            captured["pool"] = inject(_WORKER_CLIENT_POOL_KEY)
            return html.P({}, "A")

        @define_component()
        def ChildB(ctx: ComponentContext[None]) -> Any:
            del ctx
            captured["b"] = use_worker_executor(max_workers=2, serializer="codec", shared=True)
            return html.P({}, "B")

        @define_component()
        def ChildDedicated(ctx: ComponentContext[None]) -> Any:
            del ctx
            captured["ded"] = use_worker_executor(max_workers=1, shared=False)
            return html.P({}, "Ded")

        show_a = show_b = show_ded = None

        @define_component()
        def TestRoot(ctx: ComponentContext[None]) -> Any:
            del ctx
            nonlocal show_a, show_b, show_ded
            show_a = use_state(lambda: True)
            show_b = use_state(lambda: True)
            show_ded = use_state(lambda: True)
            return html.DIV(
                {},
                switch({"case": show_a, "generator": lambda: ChildA(None)}, default=lambda: html.SPAN({}, "no-a")),
                switch({"case": show_b, "generator": lambda: ChildB(None)}, default=lambda: html.SPAN({}, "no-b")),
                switch(
                    {"case": show_ded, "generator": lambda: ChildDedicated(None)}, default=lambda: html.SPAN({}, "no-d")
                ),
            )

        rendered = TestRenderer.render(TestRoot)
        port = rendered.worker_port
        assert isinstance(port, InProcessWorkerPort)
        try:
            ex_a = captured["a"]
            ex_b = captured["b"]
            ex_ded = captured["ded"]
            assert ex_a._pool is ex_b._pool
            assert ex_ded._pool is not ex_a._pool

            assert await ex_a.submit(_square, 4) == 16
            assert await ex_b.submit(_square, 5) == 25
            assert await ex_ded.submit(_square, 6) == 36

            with pytest.raises(ValueError, match="Conflicting serializer"):
                client_pool = captured["pool"]
                assert isinstance(client_pool, _WorkerClientPool)
                client_pool.acquire_shared_executor(port, serializer="pickle")
            with pytest.raises(ValueError, match="max_workers"):
                client_pool.acquire_shared_executor(port, max_workers=0)
            with pytest.raises(ValueError, match="idle_timeout"):
                client_pool.acquire_shared_executor(port, idle_timeout=-1)

            assert show_ded is not None
            show_ded.value = False
            await asyncio.sleep(0)
            assert ex_ded.closed is True

            assert show_a is not None
            show_a.value = False
            await asyncio.sleep(0)
            assert ex_a.closed is True
            assert ex_b.closed is False
            assert await ex_b.submit(_square, 8) == 64

            assert show_b is not None
            show_b.value = False
            await asyncio.sleep(0)
            assert ex_b.closed is True
        finally:
            rendered.close()

        assert len(port.active_connections) == 0

    @pytest.mark.asyncio
    async def test_render_context_dispose_closes_active_executors(self) -> None:
        captured: dict[str, WorkerPoolExecutor] = {}

        @define_component()
        def TestApp(ctx: ComponentContext[None]) -> Any:
            del ctx
            captured["ex"] = use_worker_executor(max_workers=2, shared=True)
            return html.DIV({}, "ok")

        rendered = TestRenderer.render(TestApp)
        port = rendered.worker_port
        assert isinstance(port, InProcessWorkerPort)
        ex = captured["ex"]
        assert await ex.submit(_square, 3) == 9
        assert len(port.active_connections) == 1

        rendered.close()
        assert ex.closed is True
        assert len(port.active_connections) == 0

    def test_ssr_noop_warns_and_returns_closed_executor(self) -> None:
        ssr_port = ServerWorkerPort()
        client_pool = _WorkerClientPool()
        token = _live_client_cv.set(False)
        try:
            with DIScope():
                provide(WORKER_PORT_KEY, ssr_port)
                provide(_WORKER_CLIENT_POOL_KEY, client_pool)
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    ex = use_worker_executor(max_workers=2)
                assert any(
                    issubclass(w.category, UserWarning) and "use_worker_executor" in str(w.message) for w in caught
                )
                assert ex.closed is True
                with pytest.raises(RpcError, match="shut down"):
                    ex.submit(_square, 2)

                with warnings.catch_warnings(record=True) as invalid_caught:
                    warnings.simplefilter("always")
                    with pytest.raises(ValueError, match="max_workers"):
                        use_worker_executor(max_workers=0)
                    with pytest.raises(ValueError, match="idle_timeout"):
                        use_worker_executor(idle_timeout=True)
                assert len(invalid_caught) == 0
        finally:
            _live_client_cv.reset(token)
            client_pool.dispose()

    def test_dedicated_executor_rejects_bool_idle_timeout(self) -> None:
        port = InProcessWorkerPort()
        client_pool = _WorkerClientPool()
        token = _live_client_cv.set(True)
        try:
            with DIScope():
                provide(WORKER_PORT_KEY, port)
                provide(_WORKER_CLIENT_POOL_KEY, client_pool)
                with pytest.raises(ValueError, match="idle_timeout"):
                    use_worker_executor(idle_timeout=True, shared=False)
        finally:
            _live_client_cv.reset(token)
            client_pool.dispose()

    @pytest.mark.asyncio
    async def test_dispose_interrupts_draining_pools_without_spawning_replacements(self) -> None:
        port1 = InProcessWorkerPort()
        client_pool1 = _WorkerClientPool()
        token = _live_client_cv.set(True)
        try:
            ex = client_pool1.acquire_shared_executor(port1, max_workers=1)
            slow_fut = ex.submit(_sleep_and_return, "draining", 5.0)
            queued_fut = ex.submit(_square, 2)
            await asyncio.sleep(0.02)
            assert len(port1.active_connections) == 1

            shutdown_task = asyncio.create_task(ex.shutdown(wait=True, cancel_futures=False))
            await asyncio.sleep(0.01)

            client_pool1.dispose()
            await asyncio.wait_for(shutdown_task, timeout=1.0)
            assert ex.closed is True
            assert len(port1.active_connections) == 0
            assert len(port1.spawn_calls) == 1
            assert queued_fut.cancelled()
            assert slow_fut.done()
        finally:
            _live_client_cv.reset(token)
            client_pool1.dispose()

        port2 = InProcessWorkerPort()
        client_pool2 = _WorkerClientPool()
        token2 = _live_client_cv.set(True)
        try:
            ded = client_pool2.acquire_dedicated_executor(port2, max_workers=1)
            slow2 = ded.submit(_sleep_and_return, "wait-false", 5.0)
            queued2 = ded.submit(_square, 3)
            await asyncio.sleep(0.02)
            assert len(port2.active_connections) == 1

            await ded.shutdown(wait=False, cancel_futures=False)
            assert len(client_pool2._dedicated_executors or ()) == 1

            client_pool2.dispose()
            await asyncio.sleep(0.02)
            assert len(port2.active_connections) == 0
            assert len(port2.spawn_calls) == 1
            assert slow2.done()
            assert queued2.done()
        finally:
            _live_client_cv.reset(token2)
            client_pool2.dispose()

        port3 = InProcessWorkerPort()
        client_pool3 = _WorkerClientPool()
        token3 = _live_client_cv.set(True)
        try:
            ded3 = client_pool3.acquire_dedicated_executor(port3, max_workers=1)
            fast_fut = ded3.submit(_sleep_and_return, "done", 0.04)
            await asyncio.sleep(0.01)

            await ded3.shutdown(wait=False, cancel_futures=False)
            assert len(client_pool3._dedicated_executors or ()) == 1
            assert await fast_fut.result() == "done"
            await asyncio.sleep(0.02)
            assert not client_pool3._dedicated_executors
            assert len(port3.active_connections) == 0

            client_pool3.dispose()
            with pytest.raises(RpcError, match="disposed"):
                client_pool3.acquire_dedicated(WebWorker("x"), port3)
        finally:
            _live_client_cv.reset(token3)
            client_pool3.dispose()

    @pytest.mark.asyncio
    async def test_non_finite_timeout_and_idle_timeout_rejected(self) -> None:
        port = InProcessWorkerPort()
        for bad in (float("nan"), float("inf"), float("-inf")):
            with pytest.raises(ValueError, match="idle_timeout"):
                WorkerPoolExecutor(idle_timeout=bad, port=port)
            with pytest.raises(ValueError, match="timeout"):
                as_completed([], timeout=bad)

        async with WorkerPoolExecutor(max_workers=1, port=port) as ex:
            for bad in (float("nan"), float("inf"), float("-inf")):
                with pytest.raises(ValueError, match="timeout"):
                    ex.map(_square, [1, 2], timeout=bad)

    @pytest.mark.asyncio
    async def test_wait_for_and_waiter_cancel_preserve_future_and_force_cancel(self) -> None:
        port = InProcessWorkerPort()
        async with WorkerPoolExecutor(max_workers=2, port=port) as ex:
            fut = ex.submit(_sleep_and_return, "slow", 5.0)
            await asyncio.sleep(0.02)
            assert fut.running() is True
            assert len(port.active_connections) == 1

            with pytest.raises(TimeoutError):
                await asyncio.wait_for(cast("Any", fut), timeout=0.02)

            assert fut.cancelled() is False
            assert fut.done() is False
            assert fut.running() is True
            assert len(port.active_connections) == 1

            assert fut.cancel(force=True) is True
            assert fut.cancelled() is True
            assert len(port.active_connections) == 0

            shared_fut = ex.submit(_sleep_and_return, "ok", 0.08)
            waiter1 = asyncio.create_task(shared_fut.result())
            waiter2 = asyncio.create_task(shared_fut.exception())
            waiter3 = asyncio.create_task(asyncio.wait_for(shared_fut, timeout=1.0))
            await asyncio.sleep(0.01)

            waiter1.cancel()
            with pytest.raises(asyncio.CancelledError):
                await cast("Any", waiter1)

            assert shared_fut.cancelled() is False
            assert await waiter2 is None
            assert await waiter3 == "ok"
