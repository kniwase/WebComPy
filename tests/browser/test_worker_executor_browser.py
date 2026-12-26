"""End-to-end Direct Pyodide browser tests for WorkerPoolExecutor and use_worker_executor.

Top-level imports stay strictly CPython-importable and avoid browser/test-only
modules (``js``, ``pyodide``, ``pytest``, ``webcompy_testing``) so the same module
can be imported both by tests and inside the built-in executor PyWorker.
"""

from __future__ import annotations

import asyncio
import contextlib
import functools
import time
import uuid
from dataclasses import dataclass
from typing import Any, cast

from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.elements.types._element import Element
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY, WORKER_PORT_KEY
from webcompy.rpc import RpcError
from webcompy.template import render_template
from webcompy.utils._environment import IS_WORKER
from webcompy.worker import (
    WorkerExecutionError,
    WorkerPoolExecutor,
    as_completed,
    use_worker_executor,
)

_WORKER_INSTANCE_ID = uuid.uuid4().hex


@dataclass
class _CodecChunk:
    label: str
    raw: bytes
    buf: bytearray


class _PickleBox:
    def __init__(self, name: str, payload: bytes, nested: dict[str, int]) -> None:
        self.name = name
        self.payload = payload
        self.nested = nested

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, _PickleBox)
            and self.name == other.name
            and self.payload == other.payload
            and self.nested == other.nested
        )


def get_worker_instance_id() -> str:
    return _WORKER_INSTANCE_ID


def add_ints(a: int, b: int) -> int:
    return a + b


async def async_multiply(a: int, b: int) -> int:
    await asyncio.sleep(0.01)
    return a * b


def busy_compute_ms(ms: int, tag: str) -> tuple[str, str]:
    deadline = time.monotonic() + (ms / 1000.0)
    while time.monotonic() < deadline:
        pass
    return (_WORKER_INSTANCE_ID, tag)


def transform_codec_chunk(chunk: _CodecChunk) -> _CodecChunk:
    return _CodecChunk(
        label=f"{chunk.label}:ok",
        raw=bytes(chunk.raw[::-1]),
        buf=bytearray(bytes(chunk.buf).upper()),
    )


def transform_pickle_box(box: _PickleBox, scale: int = 1) -> _PickleBox:
    return _PickleBox(
        name=f"{box.name}:scaled",
        payload=box.payload[::-1],
        nested={k: v * scale for k, v in box.nested.items()},
    )


def raise_domain_error(msg: str) -> None:
    raise ValueError(f"boom:{msg}")


class _BrowserRootHost(Element):
    def _get_belonging_component(self) -> str:
        return ""

    def _get_belonging_components(self) -> tuple[()]:
        return ()


async def test_browser_worker_executor_parallel_slots_and_fifo_queue(app) -> None:
    async with WorkerPoolExecutor(max_workers=2, min_workers=0, idle_timeout=30.0) as pool:
        await asyncio.wait_for(pool.warm_up(2), timeout=60.0)

        pair = await asyncio.wait_for(
            asyncio.gather(
                pool.submit(busy_compute_ms, 450, "p1"),
                pool.submit(busy_compute_ms, 450, "p2"),
            ),
            timeout=60.0,
        )
        assert [tag for _wid, tag in pair] == ["p1", "p2"]
        distinct_pair_workers = {wid for wid, _tag in pair}
        assert len(distinct_pair_workers) == 2

        four_futs = [pool.submit(busy_compute_ms, 150, f"q{i}") for i in range(4)]
        four_results = await asyncio.wait_for(asyncio.gather(*four_futs), timeout=60.0)
        assert [tag for _wid, tag in four_results] == ["q0", "q1", "q2", "q3"]
        fifo_workers = {wid for wid, _tag in four_results}
        assert len(fifo_workers) <= 2

        collected: list[int] = []
        async for value in pool.map(add_ints, [1, 2, 3], [10, 20, 30]):
            collected.append(value)
        assert collected == [11, 22, 33]

        completed_values: list[int] = []
        async for fut in as_completed(
            [
                pool.submit(async_multiply, 3, 4),
                pool.submit(functools.partial(async_multiply, 5), 6),
            ]
        ):
            completed_values.append(cast("Any", await fut))
        assert sorted(completed_values) == [12, 30]


def _install_frame_spy(port: Any, recorded_frames: list[tuple[str, int]]) -> Any:
    orig_spawn = port.spawn
    orig_spawn_dedicated = getattr(port, "_spawn_dedicated", None)

    def _wrap_conn(conn: Any) -> Any:
        orig_send = conn.send

        def _spy_send(payload: str, buffers: Any = ()) -> None:
            recorded_frames.append((payload, len(buffers)))
            orig_send(payload, buffers)

        conn.send = _spy_send
        return conn

    async def _spy_spawn(worker: Any) -> Any:
        return _wrap_conn(await orig_spawn(worker))

    port.spawn = _spy_spawn
    if callable(orig_spawn_dedicated):

        async def _spy_spawn_dedicated(worker: Any) -> Any:
            return _wrap_conn(await orig_spawn_dedicated(worker))

        port._spawn_dedicated = _spy_spawn_dedicated

    def _restore() -> None:
        port.spawn = orig_spawn
        if orig_spawn_dedicated is not None:
            port._spawn_dedicated = orig_spawn_dedicated

    return _restore


async def test_browser_worker_executor_codec_transferable_and_zero_main_relay(app) -> None:
    port = inject(WORKER_PORT_KEY)
    marker = b"WC_ZERO_COPY_MARKER_" * 64
    recorded_frames: list[tuple[str, int]] = []
    restore_spy = _install_frame_spy(port, recorded_frames)

    sent_ctrl: list[dict[str, Any]] = []
    recv_ctrl: list[dict[str, Any]] = []
    transport: Any = None
    orig_send_ctrl: Any = None
    unsub_ctrl: Any = None

    if IS_WORKER and hasattr(port, "_transport"):
        transport = port._transport
        orig_send_ctrl = transport.send_control

        def _spy_send_ctrl(msg: dict[str, Any]) -> None:
            sent_ctrl.append(dict(msg))
            orig_send_ctrl(msg)

        def _on_ctrl(msg: dict[str, Any], _transferred: Any) -> None:
            recv_ctrl.append(dict(msg))

        transport.send_control = _spy_send_ctrl
        unsub_ctrl = transport.on_control(_on_ctrl)

    try:
        async with WorkerPoolExecutor(max_workers=1, min_workers=0, serializer="codec", port=port) as pool:
            chunk = _CodecChunk(label="zero", raw=marker, buf=bytearray(b"transferable-buf"))
            res = await asyncio.wait_for(pool.submit(transform_codec_chunk, chunk), timeout=60.0)
            assert res.label == "zero:ok"
            assert res.raw == marker[::-1]
            assert isinstance(res.raw, bytes)
            assert res.buf == bytearray(b"TRANSFERABLE-BUF")
            assert isinstance(res.buf, bytearray)

        assert recorded_frames, "Expected at least one outbound RPC frame over WorkerConnection"
        payload_text, buffer_count = recorded_frames[0]
        assert buffer_count >= 2
        assert "WC_ZERO_COPY_MARKER" not in payload_text

        if IS_WORKER and transport is not None:
            sent_types = [m.get("type") for m in sent_ctrl]
            recv_types = [m.get("type") for m in recv_ctrl]
            assert "wc_peer_request" in sent_types
            assert "wc_peer_ready" in recv_types
            assert "wc_rpc" not in sent_types
            assert "wc_rpc" not in recv_types
            assert "WC_ZERO_COPY_MARKER" not in repr(sent_ctrl)
            assert "WC_ZERO_COPY_MARKER" not in repr(recv_ctrl)
    finally:
        restore_spy()
        if transport is not None:
            if orig_send_ctrl is not None:
                transport.send_control = orig_send_ctrl
            if callable(unsub_ctrl):
                unsub_ctrl()


async def test_browser_worker_executor_pickle_mode_and_partial(app) -> None:
    port = inject(WORKER_PORT_KEY)
    recorded_frames: list[tuple[str, int]] = []
    restore_spy = _install_frame_spy(port, recorded_frames)

    try:
        async with WorkerPoolExecutor(max_workers=1, min_workers=0, serializer="pickle", port=port) as pool:
            box = _PickleBox(name="custom", payload=b"PICKLE_BIN_PAYLOAD_1234", nested={"a": 3, "b": 7})
            bound_fn = functools.partial(transform_pickle_box, scale=10)
            res = await asyncio.wait_for(pool.submit(bound_fn, box), timeout=60.0)
            assert res == _PickleBox(
                name="custom:scaled",
                payload=b"4321_DAOLYAP_NIB_ELKCIP",
                nested={"a": 30, "b": 70},
            )
        assert recorded_frames and recorded_frames[0][1] >= 1
        assert "PICKLE_BIN_PAYLOAD" not in recorded_frames[0][0]
    finally:
        restore_spy()


async def test_browser_worker_executor_force_cancel_terminates_cpu_loop_and_recovers(app) -> None:
    async with WorkerPoolExecutor(max_workers=2, min_workers=0, idle_timeout=30.0) as pool:
        await asyncio.wait_for(pool.warm_up(2), timeout=60.0)

        fut_long = pool.submit(busy_compute_ms, 20_000, "long")
        fut_sibling = pool.submit(get_worker_instance_id)

        sibling_id = await asyncio.wait_for(fut_sibling, timeout=30.0)
        assert isinstance(sibling_id, str) and len(sibling_id) > 0
        await asyncio.sleep(0.05)

        assert fut_long.cancel(force=False) is False
        assert fut_long.done() is False

        assert fut_long.cancel(force=True) is True
        cancelled_raised = False
        try:
            await asyncio.wait_for(fut_long, timeout=5.0)
        except asyncio.CancelledError:
            cancelled_raised = True
        assert cancelled_raised is True
        assert fut_long.cancelled() is True

        rep_fut_1 = pool.submit(busy_compute_ms, 10, "rep1")
        rep_fut_2 = pool.submit(busy_compute_ms, 10, "rep2")
        res1, res2 = await asyncio.wait_for(asyncio.gather(rep_fut_1, rep_fut_2), timeout=60.0)
        assert res1[1] == "rep1"
        assert res2[1] == "rep2"


async def test_browser_worker_executor_idle_timeout_reclaims_workers(app) -> None:
    async with WorkerPoolExecutor(max_workers=2, min_workers=0, idle_timeout=0.5) as pool:
        id_before = await asyncio.wait_for(pool.submit(get_worker_instance_id), timeout=60.0)
        await asyncio.sleep(1.0)
        id_after = await asyncio.wait_for(pool.submit(get_worker_instance_id), timeout=60.0)
        assert id_after != id_before


async def test_browser_use_worker_executor_lifecycle_validation_and_error_recovery(app, dom_root) -> None:
    holders: dict[str, WorkerPoolExecutor] = {}

    @define_component()
    def ExecSiblingA(context: ComponentContext[None]):
        holders["a"] = use_worker_executor(max_workers=2, min_workers=0, shared=True)
        return render_template("<span>ExecA</span>", {})

    @define_component()
    def ExecSiblingB(context: ComponentContext[None]):
        holders["b"] = use_worker_executor(max_workers=2, min_workers=0, shared=True)
        return render_template("<span>ExecB</span>", {})

    scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
    dom_port = inject(DOM_PORT_KEY)
    host = _BrowserRootHost("div")
    host._node_cache = dom_port.query_selector("[data-webcompy-test-root]")
    host._mounted = True

    comp_a = ExecSiblingA(None)
    comp_b = ExecSiblingB(None)
    try:
        for idx, comp in enumerate((comp_a, comp_b)):
            comp._parent = host
            comp._node_idx = idx
            await comp._render()
        await scheduler.await_pending()

        assert holders["a"] is not None
        assert await asyncio.wait_for(holders["a"].submit(add_ints, 20, 22), timeout=60.0) == 42

        bad_type_raised = False
        try:
            holders["a"].submit(lambda x: x, 1)
        except TypeError:
            bad_type_raised = True
        assert bad_type_raised is True

        remote_err: WorkerExecutionError | None = None
        try:
            await asyncio.wait_for(holders["a"].submit(raise_domain_error, "bad"), timeout=30.0)
        except WorkerExecutionError as exc:
            remote_err = exc
        assert remote_err is not None
        assert remote_err.remote_type == "ValueError"
        assert "boom:bad" in remote_err.remote_message
        assert bool(remote_err.remote_traceback)

        assert await asyncio.wait_for(holders["b"].submit(add_ints, 3, 4), timeout=30.0) == 7

        comp_a._remove_element()
        assert await asyncio.wait_for(holders["b"].submit(add_ints, 5, 6), timeout=30.0) == 11

        comp_b._remove_element()
        closed_err_raised = False
        try:
            holders["b"].submit(add_ints, 1, 1)
        except RpcError:
            closed_err_raised = True
        assert closed_err_raised is True
    finally:
        for comp in (comp_a, comp_b):
            with contextlib.suppress(Exception):
                comp._remove_element()
