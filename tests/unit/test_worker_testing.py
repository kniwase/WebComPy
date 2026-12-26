"""Tests for InProcessWorkerPort and TestRenderer worker integration."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from typing import Any

import pytest

from webcompy.components import define_component
from webcompy.di._keys import _WORKER_CLIENT_POOL_KEY
from webcompy.elements import raw as html
from webcompy.exception import WebComPyException
from webcompy.rpc import Procedure, RpcError, StreamingProcedure, Subscription, batch, notify
from webcompy.worker import WebWorker, WorkerClient, use_worker
from webcompy_testing import InProcessWorkerConnection, InProcessWorkerPort, TestRenderer


@dataclass
class _BinJob:
    tag: str
    data: bytes
    buf: bytearray


@dataclass
class _BinOut:
    tag: str
    reversed_data: bytes
    upper_buf: bytearray


@dataclass
class _CountParams:
    count: int


@dataclass
class _StreamChunk:
    idx: int
    raw: bytes


@dataclass
class _MockDescriptor:
    name: str
    script: str | None = None
    entrypoint: str = "demo.worker"
    config: dict[str, Any] | None = None


def _build_math_worker() -> tuple[WebWorker, dict[str, Any], list[bool]]:
    state: dict[str, Any] = {"sum": 0}
    cancelled: list[bool] = []
    worker = WebWorker("math-worker")

    echo_bin = Procedure("echo_bin", _BinJob, _BinOut)
    add_proc = Procedure("add", _CountParams, int)
    crash_proc = Procedure("crash", _CountParams, int)
    slow_proc = Procedure("slow", _CountParams, int)
    stream_sync = StreamingProcedure("stream_sync", _CountParams, _StreamChunk)
    stream_fail = StreamingProcedure("stream_fail", _CountParams, _StreamChunk)

    @worker.bind(echo_bin)
    async def _echo_bin(job: _BinJob) -> _BinOut:
        return _BinOut(
            tag=f"{job.tag}:ok",
            reversed_data=bytes(memoryview(job.data)[::-1]),
            upper_buf=bytearray(job.buf.upper()),
        )

    @worker.bind(add_proc)
    def _add(p: _CountParams) -> int:
        state["sum"] += p.count
        return state["sum"]

    @worker.bind(crash_proc)
    def _crash(p: _CountParams) -> int:
        raise RuntimeError(f"boom {p.count}")

    @worker.bind(slow_proc)
    async def _slow(p: _CountParams) -> int:
        await asyncio.sleep(p.count)
        return p.count

    @worker.bind(stream_sync)
    def _stream_sync(p: _CountParams) -> Iterator[_StreamChunk]:
        try:
            for i in range(p.count):
                yield _StreamChunk(idx=i, raw=f"chunk-{i}".encode())
        finally:
            cancelled.append(True)

    @worker.bind(stream_fail)
    async def _stream_fail(p: _CountParams) -> AsyncIterator[_StreamChunk]:
        yield _StreamChunk(idx=0, raw=b"head")
        raise RpcError(-32010, "stream failure", {"step": p.count})

    return worker, state, cancelled


def test_test_renderer_exposes_worker_port_and_keeps_pool_lazy() -> None:
    @define_component("plain-no-worker")
    def PlainComp(context):
        return html.DIV({}, "hello")

    with TestRenderer.render(PlainComp) as rendered:
        assert isinstance(rendered.worker_port, InProcessWorkerPort)
        assert rendered.worker_port.spawn_calls == []
        assert rendered.worker_port.active_connections == []
        raw_pool = rendered._scope._providers.get(_WORKER_CLIENT_POOL_KEY)
        assert callable(raw_pool)


def test_test_renderer_component_executes_worker_rpc_transferables_streams_and_disposes() -> None:
    worker, state, cancelled = _build_math_worker()
    captured: list[WorkerClient] = []

    @define_component("worker-consumer")
    def WorkerConsumer(context):
        captured.append(use_worker(worker))
        return html.DIV({}, "consumer")

    echo_bin = Procedure("echo_bin", _BinJob, _BinOut)
    add_proc = Procedure("add", _CountParams, int)
    crash_proc = Procedure("crash", _CountParams, int)
    stream_sync = StreamingProcedure("stream_sync", _CountParams, _StreamChunk)
    stream_fail = StreamingProcedure("stream_fail", _CountParams, _StreamChunk)
    sub = Subscription("ticker", _CountParams, int)

    rendered = TestRenderer.render(WorkerConsumer)
    try:
        port = rendered.worker_port
        assert isinstance(port, InProcessWorkerPort)
        assert len(captured) == 1
        client = captured[0]

        async def _exercise() -> None:
            view_src = bytearray(b"abcd")
            out = await echo_bin(
                client,
                _BinJob(tag="t", data=memoryview(view_src).tobytes(), buf=bytearray(b"ab")),
            )
            assert out == _BinOut(tag="t:ok", reversed_data=b"dcba", upper_buf=bytearray(b"AB"))
            assert port.spawn_calls == ["math-worker"]
            assert len(port.active_connections) == 1
            conn = port.active_connections[0]
            assert isinstance(conn, InProcessWorkerConnection)
            assert any(len(bufs) > 0 for _, bufs in conn.sent_frames)
            assert any(len(bufs) > 0 for _, bufs in conn.received_frames)

            batch_res = await batch(
                add_proc(client, _CountParams(2)),
                crash_proc(client, _CountParams(9)),
                return_exceptions=True,
            )
            assert batch_res[0] == 2
            assert isinstance(batch_res[1], RpcError)
            assert batch_res[1].code == -32603
            assert batch_res[1].message == "Internal error"

            await notify(add_proc(client, _CountParams(5)))
            await asyncio.sleep(0.02)
            assert state["sum"] == 7

            with pytest.raises(RpcError, match="Subscriptions are not supported"):
                sub(client, _CountParams(1))

            stream_items = [item async for item in stream_sync(client, _CountParams(3))]
            assert stream_items == [
                _StreamChunk(idx=0, raw=b"chunk-0"),
                _StreamChunk(idx=1, raw=b"chunk-1"),
                _StreamChunk(idx=2, raw=b"chunk-2"),
            ]

            cancelled.clear()
            early = stream_sync(client, _CountParams(100))
            assert await early.__anext__() == _StreamChunk(idx=0, raw=b"chunk-0")
            early.close()
            await asyncio.sleep(0.02)
            assert cancelled == [True]

            failing = stream_fail(client, _CountParams(42))
            assert await failing.__anext__() == _StreamChunk(idx=0, raw=b"head")
            with pytest.raises(RpcError) as exc_info:
                await failing.__anext__()
            assert exc_info.value.code == -32010
            assert exc_info.value.data == {"step": 42}

        asyncio.run(_exercise())
        assert len(port.active_connections) == 1
    finally:
        rendered.close()

    assert port.active_connections == []
    assert captured[0].closed is True


@pytest.mark.asyncio
async def test_in_process_worker_port_register_fail_worker_and_errors() -> None:
    worker, _, _ = _build_math_worker()
    override = WebWorker("math-worker")
    double_proc = Procedure("double", _CountParams, int)

    @override.bind(double_proc)
    def _double(p: _CountParams) -> int:
        return p.count * 2

    port = InProcessWorkerPort()
    port.register(override)

    # Descriptor-only spawn resolves via registered worker override
    conn = await port.spawn(_MockDescriptor(name="math-worker"))
    client = WorkerClient(conn, registry=override.rpc)
    assert await double_proc(client, _CountParams(7)) == 14
    assert port.spawn_calls == ["math-worker"]
    assert len(port.active_connections) == 1

    # Inject active worker crash mid-flight
    port.register(worker)
    conn2 = await port.spawn(worker)
    client2 = WorkerClient(conn2, registry=worker.rpc)
    slow_proc = Procedure("slow", _CountParams, int)

    async def _invoke_slow() -> int:
        return await slow_proc(client2, _CountParams(30))

    pending = asyncio.get_running_loop().create_task(_invoke_slow())
    await asyncio.sleep(0.01)

    port.fail_worker("math-worker", WebComPyException("simulated crash"))
    with pytest.raises(RpcError, match="simulated crash"):
        await pending
    assert port.active_connections == []
    assert client.closed is True
    assert client2.closed is True

    # Failure queued before spawn raises on next spawn()
    port.fail_worker("math-worker", RuntimeError("startup crashed"))
    with pytest.raises(RuntimeError, match="startup crashed"):
        await port.spawn(worker)

    # Unregistered non-WebWorker descriptor raises cleanly
    with pytest.raises(WebComPyException, match="No WebWorker registered"):
        await port.spawn(_MockDescriptor(name="unknown-worker"))

    # noop=True port degrades gracefully even for unregistered descriptor stubs
    noop_port = InProcessWorkerPort(noop=True)
    noop_conn = await noop_port.spawn(_MockDescriptor(name="unknown-worker"))
    assert noop_conn.noop is True
    assert noop_conn.ready is False
    assert noop_port.active_connections == []


def _write_split_worker_fixture(
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
    pkg_name: str,
    *,
    broken_impl_import: bool = False,
) -> tuple[Any, Any]:
    import sys

    pkg_dir = tmp_path / pkg_name
    pkg_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "contracts.py").write_text(
        "\n".join(
            [
                "from dataclasses import dataclass",
                "from webcompy.rpc import Procedure",
                "from webcompy.worker import WebWorker",
                "",
                "@dataclass",
                "class MulParams:",
                "    value: int",
                "",
                "mul_proc = Procedure('split.mul', MulParams, int)",
                f"contract_worker = WebWorker('split-worker', entrypoint='{pkg_name}.impl:worker')",
                f"nested_worker = WebWorker('nested-worker', entrypoint='{pkg_name}.impl:holder.worker')",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    if broken_impl_import:
        (pkg_dir / "impl.py").write_text("import nonexistent_heavy_native_dep\n", encoding="utf-8")
    else:
        (pkg_dir / "impl.py").write_text(
            "\n".join(
                [
                    "from types import SimpleNamespace",
                    "from webcompy.worker import WebWorker",
                    f"from {pkg_name}.contracts import MulParams, mul_proc",
                    "",
                    "import_tracker = {'imported': True}",
                    "worker = WebWorker('split-worker')",
                    "",
                    "@worker.bind(mul_proc)",
                    "def _mul(p: MulParams) -> int:",
                    "    return p.value * 3",
                    "",
                    "nested = WebWorker('nested-worker')",
                    "",
                    "@nested.bind(mul_proc)",
                    "def _nested_mul(p: MulParams) -> int:",
                    "    return p.value * 5",
                    "",
                    "holder = SimpleNamespace(worker=nested)",
                    "not_a_worker = object()",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
    (pkg_dir / "mocks.py").write_text(
        "\n".join(
            [
                "from webcompy.worker import WebWorker",
                f"from {pkg_name}.contracts import MulParams, mul_proc",
                "",
                "mock_split = WebWorker('split-worker')",
                "",
                "@mock_split.bind(mul_proc)",
                "def _mock_split(p: MulParams) -> int:",
                "    return p.value * 10",
                "",
                "mock_nested = WebWorker('nested-worker')",
                "",
                "@mock_nested.bind(mul_proc)",
                "def _mock_nested(p: MulParams) -> int:",
                "    return p.value + 100",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    for mod_name in list(sys.modules):
        if mod_name == pkg_name or mod_name.startswith(f"{pkg_name}."):
            monkeypatch.delitem(sys.modules, mod_name, raising=False)
    import importlib

    contracts = importlib.import_module(f"{pkg_name}.contracts")
    return contracts, sys.modules


@pytest.mark.asyncio
async def test_in_process_worker_port_default_avoids_importing_entrypoint_and_allows_mocks(
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import importlib

    contracts, loaded_modules = _write_split_worker_fixture(
        tmp_path,
        monkeypatch,
        "split_mock_pkg",
        broken_impl_import=True,
    )
    mocks = importlib.import_module("split_mock_pkg.mocks")
    port = InProcessWorkerPort()
    assert port.resolve_entrypoints is False

    port.register(mocks.mock_split)
    conn = await port.spawn(contracts.contract_worker)
    client = WorkerClient(conn, registry=mocks.mock_split.rpc)
    assert await contracts.mul_proc(client, contracts.MulParams(4)) == 40
    assert "split_mock_pkg.impl" not in loaded_modules
    await client.close()


@pytest.mark.asyncio
async def test_in_process_worker_port_register_entrypoint_explicit_and_alias(
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    contracts, _loaded = _write_split_worker_fixture(tmp_path, monkeypatch, "split_explicit_pkg")
    port = InProcessWorkerPort()

    resolved = port.register_entrypoint("split_explicit_pkg.impl:worker")
    assert resolved.name == "split-worker"

    conn = await port.spawn(contracts.contract_worker)
    client = WorkerClient(conn)
    assert await contracts.mul_proc(client, contracts.MulParams(7)) == 21
    await client.close()

    aliased = port.register_entrypoint("split_explicit_pkg.impl:holder.worker", name="aliased-name")
    assert aliased.name == "nested-worker"
    conn2 = await port.spawn(_MockDescriptor(name="aliased-name"))
    client2 = WorkerClient(conn2)
    assert await contracts.mul_proc(client2, contracts.MulParams(7)) == 35
    await client2.close()

    port2 = InProcessWorkerPort()
    resolved_from_desc = port2.register_entrypoint(contracts.nested_worker)
    assert resolved_from_desc.name == "nested-worker"
    conn3 = await port2.spawn(contracts.nested_worker)
    client3 = WorkerClient(conn3)
    assert await contracts.mul_proc(client3, contracts.MulParams(3)) == 15
    await client3.close()


@pytest.mark.asyncio
async def test_in_process_worker_port_resolve_entrypoints_lazy_caches_respects_register_and_noop(
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import importlib

    contracts, loaded_modules = _write_split_worker_fixture(tmp_path, monkeypatch, "split_lazy_pkg")

    port = InProcessWorkerPort(resolve_entrypoints=True)
    assert port.resolve_entrypoints is True
    assert "split_lazy_pkg.impl" not in loaded_modules

    conn = await port.spawn(contracts.contract_worker)
    assert "split_lazy_pkg.impl" in loaded_modules
    cached_worker = port._workers["split-worker"]
    client = WorkerClient(conn)
    assert await contracts.mul_proc(client, contracts.MulParams(6)) == 18
    await client.close()

    conn_again = await port.spawn(contracts.contract_worker)
    assert port._workers["split-worker"] is cached_worker
    await conn_again.close()

    mocks = importlib.import_module("split_lazy_pkg.mocks")
    override_port = InProcessWorkerPort(resolve_entrypoints=True)
    override_port.register(mocks.mock_nested)
    conn_over = await override_port.spawn(contracts.nested_worker)
    client_over = WorkerClient(conn_over)
    assert await contracts.mul_proc(client_over, contracts.MulParams(5)) == 105
    await client_over.close()

    contracts_noop, loaded_noop = _write_split_worker_fixture(
        tmp_path,
        monkeypatch,
        "split_noop_pkg",
        broken_impl_import=True,
    )
    noop_port = InProcessWorkerPort(noop=True, resolve_entrypoints=True)
    noop_conn = await noop_port.spawn(contracts_noop.contract_worker)
    assert noop_conn.noop is True
    assert "split_noop_pkg.impl" not in loaded_noop


@pytest.mark.asyncio
async def test_in_process_worker_port_entrypoint_validation_errors(
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _write_split_worker_fixture(tmp_path, monkeypatch, "split_err_pkg")

    for bad_flag in (1, "yes", None):
        with pytest.raises(TypeError, match="resolve_entrypoints"):
            InProcessWorkerPort(resolve_entrypoints=bad_flag)  # type: ignore[arg-type]

    port = InProcessWorkerPort()
    for bad_entry in ("", "no_colon", "a:b:c", ":worker", "mod:", "123bad:w", "split_err_pkg.impl:def"):
        with pytest.raises(WebComPyException, match="Invalid worker entrypoint"):
            port.register_entrypoint(bad_entry)

    with pytest.raises(WebComPyException, match="Failed to import"):
        port.register_entrypoint("split_err_pkg.missing_mod:worker")

    with pytest.raises(WebComPyException, match="missing attribute"):
        port.register_entrypoint("split_err_pkg.impl:missing_attr")

    with pytest.raises(WebComPyException, match="expected WebWorker"):
        port.register_entrypoint("split_err_pkg.impl:not_a_worker")

    with pytest.raises(ValueError, match="non-empty"):
        port.register_entrypoint("split_err_pkg.impl:worker", name="  ")

    lazy_port = InProcessWorkerPort(resolve_entrypoints=True)
    with pytest.raises(WebComPyException, match="No WebWorker registered"):
        await lazy_port.spawn(_MockDescriptor(name="missing", entrypoint=""))
    with pytest.raises(WebComPyException, match="Invalid worker entrypoint"):
        await lazy_port.spawn(WebWorker("bad", entrypoint="invalid_format"))
    with pytest.raises(WebComPyException, match="Invalid worker entrypoint"):
        await lazy_port.spawn(WebWorker("bad-space", entrypoint="   "))
    with pytest.raises(WebComPyException, match="Invalid worker entrypoint"):
        await lazy_port.spawn(_MockDescriptor(name="bad-int", entrypoint=123))  # type: ignore[arg-type]

    # Plain unbound WebWorker with entrypoint == "" retains fallback for unknown-method RPC checks
    plain_conn = await lazy_port.spawn(WebWorker("plain"))
    plain_client = WorkerClient(plain_conn)
    with pytest.raises(RpcError, match="Method not found"):
        await Procedure("missing.method", _CountParams, int)(plain_client, _CountParams(1))
    await plain_client.close()


@pytest.mark.asyncio
async def test_in_process_worker_port_fail_worker_matches_aliased_entrypoint_and_test_renderer(
    tmp_path: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.di._scope import DIScope
    from webcompy.ports._keys import WORKER_PORT_KEY

    contracts, _loaded = _write_split_worker_fixture(tmp_path, monkeypatch, "split_alias_fail_pkg")
    port = InProcessWorkerPort()
    port.register_entrypoint("split_alias_fail_pkg.impl:holder.worker", name="aliased-name")

    conn = await port.spawn(_MockDescriptor(name="aliased-name"))
    assert conn.worker_name == "aliased-name"
    errors: list[Exception] = []
    conn.on_error(errors.append)
    port.fail_worker("aliased-name", WebComPyException("alias crash"))
    assert len(errors) == 1
    assert "alias crash" in str(errors[0])
    assert port.active_connections == []

    # End-to-end TestRenderer integration with explicit DI WORKER_PORT_KEY(resolve_entrypoints=True)
    di_port = InProcessWorkerPort(resolve_entrypoints=True)
    captured_clients: list[WorkerClient] = []

    @define_component("split-renderer-consumer")
    def SplitConsumer(context):
        captured_clients.append(use_worker(contracts.contract_worker))
        return html.DIV({}, "split")

    with TestRenderer.render(SplitConsumer, parent_scope=DIScope({WORKER_PORT_KEY: di_port})) as rendered:
        assert rendered.worker_port is di_port
        assert len(captured_clients) == 1
        assert await contracts.mul_proc(captured_clients[0], contracts.MulParams(9)) == 27
        assert di_port.spawn_calls == ["split-worker"]


@pytest.mark.asyncio
async def test_in_process_worker_port_parent_scope_sharing_and_dedicated_isolation() -> None:
    import contextlib

    from webcompy.di import DIScope, InjectKey, inject

    with pytest.raises(TypeError, match="parent_scope"):
        InProcessWorkerPort(parent_scope="bad")  # type: ignore[arg-type]

    cfg_key = InjectKey[str]("worker-cfg")
    cleaned: list[str] = []
    state_worker = WebWorker("shared-state")
    bump_proc = Procedure("bump", _CountParams, int)
    read_cfg_proc = Procedure("read_cfg", _CountParams, str)
    counter = {"n": 0}

    @state_worker.bind(bump_proc)
    def _bump(p: _CountParams) -> int:
        counter["n"] += p.count
        return counter["n"]

    @state_worker.bind(read_cfg_proc)
    async def _read_cfg(p: _CountParams) -> str:
        stack = inject(contextlib.AsyncExitStack)
        val = inject(cfg_key)
        stack.push_async_callback(lambda: _async_record(cleaned, f"{val}:{p.count}"))
        return f"{val}:{p.count}"

    async def _async_record(out: list[str], item: str) -> None:
        out.append(item)

    parent_scope = DIScope({cfg_key: "test-env"})
    port = InProcessWorkerPort(parent_scope=parent_scope)

    c1 = await port.spawn(state_worker)
    c2 = await port.spawn(state_worker)
    assert c1.server is c2.server

    client1 = WorkerClient(c1)
    client2 = WorkerClient(c2)
    assert await bump_proc(client1, _CountParams(3)) == 3
    assert await bump_proc(client2, _CountParams(4)) == 7
    assert await read_cfg_proc(client1, _CountParams(9)) == "test-env:9"
    assert cleaned == ["test-env:9"]

    d1 = await port._spawn_dedicated(state_worker)
    assert d1.server is not c1.server

    await client1.close()
    assert c2.server._closed is False
    assert await bump_proc(client2, _CountParams(1)) == 8
    await client2.close()
    assert c1.server._closed is True
    await d1.close()


def test_test_renderer_inherits_parent_scope_and_fake_ports_into_worker_handlers() -> None:
    import contextlib

    from webcompy.di import DIScope, InjectKey, inject
    from webcompy.ports import Response
    from webcompy.ports._keys import FETCH_PORT_KEY
    from webcompy_testing import FakeFetchPort

    secret_key = InjectKey[str]("fake-service")
    worker = WebWorker("di-renderer-worker")
    read_di = Procedure("read_di", _CountParams, str)
    teardown_log: list[str] = []

    @worker.bind(read_di)
    async def _read_di(p: _CountParams) -> str:
        fetch_port = inject(FETCH_PORT_KEY)
        stack = inject(contextlib.AsyncExitStack)

        async def _cleanup() -> None:
            teardown_log.append(f"cleaned:{p.count}")

        stack.push_async_callback(_cleanup)
        resp = await fetch_port.fetch("/api/worker-di")
        return f"{inject(secret_key)}:{resp.text}"

    captured: list[WorkerClient] = []

    @define_component("worker-di-consumer")
    def WorkerDiConsumer(context):
        captured.append(use_worker(worker))
        return html.DIV({}, "worker-di")

    fake_fetch = FakeFetchPort(
        responses={
            ("GET", "/api/worker-di"): Response(
                text="ok-from-fake",
                headers={},
                status_code=200,
                status_text="OK",
                ok=True,
            )
        }
    )
    parent_scope = DIScope({secret_key: "from-parent", FETCH_PORT_KEY: fake_fetch})

    with TestRenderer.render(WorkerDiConsumer, parent_scope=parent_scope) as rendered:
        port = rendered.worker_port
        assert isinstance(port, InProcessWorkerPort)
        assert len(captured) == 1
        result = asyncio.run(read_di(captured[0], _CountParams(5)))
        assert result == "from-parent:ok-from-fake"
        assert teardown_log == ["cleaned:5"]
        assert len(port.active_connections) == 1
    assert port.active_connections == []
