"""Unit tests for worker DI inheritance, Single-Writer multiplexing, and inject_worker_peer."""

from __future__ import annotations

import asyncio
import contextlib
import sys
import types
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import pytest

from webcompy.components import define_component
from webcompy.di import DIScope, InjectionError, InjectKey, inject
from webcompy.elements import raw as html
from webcompy.exception import WebComPyException
from webcompy.ports import Response
from webcompy.ports._keys import WORKER_PORT_KEY
from webcompy.rpc import Procedure, RpcError, StreamingProcedure
from webcompy.worker import WebWorker, WorkerClient, inject_worker_peer, run_worker, use_worker
from webcompy_testing import FakeFetchPort, InProcessWorkerPort, TestRenderer, create_test_app


@dataclass
class _PutParams:
    key: str
    value: bytes


@dataclass
class _GetParams:
    key: str


@dataclass
class _ComputeParams:
    key: str
    data: bytes
    buf: bytearray
    shared: bool = True


@dataclass
class _ComputeResult:
    echo: bytes
    upper: bytearray
    stored_ok: bool


@dataclass
class _StreamParams:
    prefix: str
    count: int


@dataclass
class _StreamChunk:
    idx: int
    payload: bytes


@dataclass
class _SlowParams:
    delay: float


def _ok_resp(text: str = "ok") -> Response:
    return Response(text=text, headers={}, status_code=200, status_text="OK", ok=True)


def _build_db_and_compute_workers() -> tuple[WebWorker, WebWorker, dict[str, Any]]:
    db_state: dict[str, Any] = {
        "rows": {},
        "writes": 0,
        "fetch_calls": 0,
        "dedicated_cleanups": [],
        "stream_cancels": 0,
        "peer_handles": [],
    }
    fetch_service_key = InjectKey[FakeFetchPort]("worker-fake-fetch")
    cleanup_log_key = InjectKey[list[str]]("cleanup-log")

    db_put = Procedure("db.put", _PutParams, int)
    db_get = Procedure("db.get", _GetParams, bytes)
    db_slow = Procedure("db.slow", _SlowParams, int)
    db_stream = StreamingProcedure("db.stream", _StreamParams, _StreamChunk)

    compute_and_store = Procedure("compute.store", _ComputeParams, _ComputeResult)
    compute_slow_peer = Procedure("compute.slow_peer", _SlowParams, int)
    compute_stream = StreamingProcedure("compute.stream", _StreamParams, _StreamChunk)
    compute_self = Procedure("compute.self", _GetParams, bytes)
    compute_missing = Procedure("compute.missing", _GetParams, bytes)
    compute_dedicated = Procedure("compute.dedicated", _PutParams, int)

    db_worker = WebWorker("local-db")
    compute_worker = WebWorker("compute")

    @db_worker.bind(db_put)
    async def _db_put(p: _PutParams) -> int:
        fetch_port = inject(fetch_service_key, default=None)
        if fetch_port is not None:
            resp = await fetch_port.fetch(f"/audit/{p.key}")
            assert resp.ok
            db_state["fetch_calls"] += 1
        db_state["rows"][p.key] = bytes(p.value)
        db_state["writes"] += 1
        return db_state["writes"]

    @db_worker.bind(db_get)
    def _db_get(p: _GetParams) -> bytes:
        return db_state["rows"].get(p.key, b"")

    @db_worker.bind(db_slow)
    async def _db_slow(p: _SlowParams) -> int:
        await asyncio.sleep(p.delay)
        return 1

    @db_worker.bind(db_stream)
    async def _db_stream(p: _StreamParams) -> AsyncIterator[_StreamChunk]:
        try:
            for i in range(p.count):
                await asyncio.sleep(0)
                yield _StreamChunk(idx=i, payload=f"{p.prefix}-{i}".encode())
                if i == 0 and p.count > 10:
                    await asyncio.sleep(10)
        except asyncio.CancelledError:
            db_state["stream_cancels"] += 1
            raise

    @compute_worker.bind(compute_and_store)
    async def _compute_store(p: _ComputeParams) -> _ComputeResult:
        db = inject_worker_peer("local-db", shared=p.shared)
        db_state["peer_handles"].append(db)
        await db_put(db, _PutParams(key=p.key, value=p.data[::-1]))
        stored = await db_get(db, _GetParams(key=p.key))
        await db.close()
        return _ComputeResult(
            echo=stored,
            upper=bytearray(p.buf.upper()),
            stored_ok=stored == p.data[::-1],
        )

    @compute_worker.bind(compute_slow_peer)
    async def _compute_slow_peer(p: _SlowParams) -> int:
        db = inject_worker_peer("local-db", shared=True)
        return await db_slow(db, p)

    @compute_worker.bind(compute_stream)
    async def _compute_stream(p: _StreamParams) -> AsyncIterator[_StreamChunk]:
        db = inject_worker_peer("local-db")
        async for chunk in db_stream(db, _StreamParams(prefix=p.prefix, count=p.count)):
            yield chunk

    @compute_worker.bind(compute_self)
    async def _compute_self(p: _GetParams) -> bytes:
        peer = inject_worker_peer("compute")
        return await db_get(peer, _GetParams(key=p.key))

    @compute_worker.bind(compute_missing)
    async def _compute_missing(p: _GetParams) -> bytes:
        peer = inject_worker_peer("non-existent-worker")
        return await db_get(peer, _GetParams(key=p.key))

    @compute_worker.bind(compute_dedicated)
    async def _compute_dedicated(p: _PutParams) -> int:
        stack = inject(contextlib.AsyncExitStack)
        log = inject(cleanup_log_key)
        dedicated_holder: list[WorkerClient] = []
        stack.callback(lambda: db_state["dedicated_cleanups"].append(dedicated_holder[0].closed))
        dedicated_client = inject_worker_peer(db_worker, shared=False)
        dedicated_holder.append(dedicated_client)
        res = await db_put(dedicated_client, p)
        log.append(f"handler-done:{res}")
        return res

    db_state["fetch_service_key"] = fetch_service_key
    db_state["cleanup_log_key"] = cleanup_log_key
    db_state["procs"] = {
        "db_put": db_put,
        "db_get": db_get,
        "db_slow": db_slow,
        "db_stream": db_stream,
        "compute_store": compute_and_store,
        "compute_slow_peer": compute_slow_peer,
        "compute_stream": compute_stream,
        "compute_self": compute_self,
        "compute_missing": compute_missing,
        "compute_dedicated": compute_dedicated,
    }
    return db_worker, compute_worker, db_state


@pytest.mark.asyncio
async def test_test_renderer_single_writer_sharing_between_ui_and_peer_worker() -> None:
    db_worker, compute_worker, state = _build_db_and_compute_workers()
    fake_fetch = FakeFetchPort(
        responses={
            ("GET", "/audit/alpha"): _ok_resp("audited"),
            ("GET", "/audit/beta"): _ok_resp("audited"),
        }
    )

    captured: dict[str, WorkerClient] = {}

    @define_component("single-writer-ui")
    def SingleWriterUi(context):
        captured["ui_db"] = use_worker(db_worker, shared=True)
        captured["compute"] = use_worker(compute_worker, shared=True)
        return html.DIV({}, "single-writer")

    parent_scope = DIScope({state["fetch_service_key"]: fake_fetch, state["cleanup_log_key"]: []})
    with TestRenderer.render(SingleWriterUi, parent_scope=parent_scope) as rendered:
        port = rendered.worker_port
        assert isinstance(port, InProcessWorkerPort)
        port.register(db_worker)
        port.register(compute_worker)

        ui_db = captured["ui_db"]
        comp = captured["compute"]
        procs = state["procs"]

        res = await procs["compute_store"](
            comp,
            _ComputeParams(key="alpha", data=b"abcd", buf=bytearray(b"xy"), shared=True),
        )
        assert res == _ComputeResult(echo=b"dcba", upper=bytearray(b"XY"), stored_ok=True)
        assert state["fetch_calls"] == 1

        ui_loaded = await procs["db_get"](ui_db, _GetParams(key="alpha"))
        assert ui_loaded == b"dcba"

        assert await procs["db_put"](ui_db, _PutParams(key="beta", value=b"ui-written")) == 2
        assert len(port._shared_entries) == 2
        db_entry = port._shared_entries["local-db"]
        assert len(db_entry.channels) == 2

        await procs["compute_store"](
            comp,
            _ComputeParams(key="beta", data=b"1234", buf=bytearray(b"z"), shared=True),
        )
        assert len(db_entry.channels) == 2
        assert port.spawn_calls.count("local-db") == 1

        s_ui = procs["db_stream"](ui_db, _StreamParams(prefix="ui", count=20))
        s_peer = procs["compute_stream"](comp, _StreamParams(prefix="peer", count=3))
        assert await s_ui.__anext__() == _StreamChunk(idx=0, payload=b"ui-0")
        peer_chunks = [c async for c in s_peer]
        assert peer_chunks == [
            _StreamChunk(idx=0, payload=b"peer-0"),
            _StreamChunk(idx=1, payload=b"peer-1"),
            _StreamChunk(idx=2, payload=b"peer-2"),
        ]
        s_ui.close()
        await asyncio.sleep(0.02)
        assert state["stream_cancels"] == 1

    assert state["rows"]["beta"] == b"4321"


@pytest.mark.asyncio
async def test_standalone_in_process_peer_di_validation_dedicated_and_failures(
    caplog: pytest.LogCaptureFixture,
) -> None:
    db_worker, compute_worker, state = _build_db_and_compute_workers()
    cleanup_log: list[str] = []
    fake_fetch = FakeFetchPort(
        responses={
            ("GET", "/audit/k1"): _ok_resp(),
            ("GET", "/audit/ded"): _ok_resp(),
            ("GET", "/audit/recover"): _ok_resp(),
        }
    )

    parent_scope = DIScope({state["cleanup_log_key"]: cleanup_log, state["fetch_service_key"]: fake_fetch})
    port = InProcessWorkerPort(parent_scope=parent_scope)
    port.register(db_worker)
    port.register(compute_worker)

    comp_conn = await port.spawn(compute_worker)
    comp_client = WorkerClient(comp_conn, registry=compute_worker.rpc)
    procs = state["procs"]

    out = await procs["compute_store"](
        comp_client,
        _ComputeParams(key="k1", data=memoryview(bytearray(b"hello")).tobytes(), buf=bytearray(b"ab")),
    )
    assert out == _ComputeResult(echo=b"olleh", upper=bytearray(b"AB"), stored_ok=True)
    assert state["rows"]["k1"] == b"olleh"

    dedicated_writes = await procs["compute_dedicated"](comp_client, _PutParams(key="ded", value=b"v1"))
    assert dedicated_writes == 2
    assert cleanup_log == ["handler-done:2"]
    assert state["dedicated_cleanups"] == [True]

    with pytest.raises(RpcError) as self_exc:
        await procs["compute_self"](comp_client, _GetParams(key="k1"))
    assert self_exc.value.code == -32603
    assert "cannot target itself" in caplog.text

    caplog.clear()
    with pytest.raises(RpcError) as missing_exc:
        await procs["compute_missing"](comp_client, _GetParams(key="k1"))
    assert missing_exc.value.code == -32000
    assert "No WebWorker registered for worker 'non-existent-worker'" in missing_exc.value.message

    caplog.clear()

    async def _call_slow() -> int:
        return await procs["compute_slow_peer"](comp_client, _SlowParams(delay=30.0))

    mid_flight = asyncio.create_task(_call_slow())
    await asyncio.sleep(0.02)
    port.fail_worker("local-db", WebComPyException("db crashed mid-flight"))
    with pytest.raises(RpcError) as crash_exc:
        await asyncio.wait_for(mid_flight, timeout=2.0)
    assert crash_exc.value.code == -32000
    assert "db crashed mid-flight" in crash_exc.value.message

    caplog.clear()
    port.fail_worker("local-db", WebComPyException("db startup fail"))
    with pytest.raises(RpcError) as startup_exc:
        await procs["compute_store"](
            comp_client,
            _ComputeParams(key="k2", data=b"aa", buf=bytearray(b"bb"), shared=True),
        )
    assert startup_exc.value.code == -32000
    assert "db startup fail" in startup_exc.value.message

    recovered = await procs["compute_store"](
        comp_client,
        _ComputeParams(key="recover", data=b"xy", buf=bytearray(b"ok"), shared=True),
    )
    assert recovered == _ComputeResult(echo=b"yx", upper=bytearray(b"OK"), stored_ok=True)

    await comp_client.close()
    assert port.active_connections == []


def test_inject_worker_peer_validation_sync_self_target_conflict_and_outside_scope() -> None:
    db_worker, compute_worker, _ = _build_db_and_compute_workers()
    port = InProcessWorkerPort()
    port.register(db_worker)
    port.register(compute_worker)

    with pytest.raises(InjectionError):
        inject_worker_peer("local-db")

    for bad_target in ("", "   ", "\t\n"):
        with pytest.raises(ValueError, match="non-empty string"):
            inject_worker_peer(bad_target)
    for bad_type in (123, None, object()):
        with pytest.raises(TypeError, match="target must be"):
            inject_worker_peer(bad_type)  # type: ignore[arg-type]
    for bad_shared in ("yes", 1, None):
        with pytest.raises(TypeError, match="shared must be"):
            inject_worker_peer("local-db", shared=bad_shared)  # type: ignore[arg-type]

    @define_component("ssr-peer-root")
    def _Root(ctx):
        return html.DIV({}, "root")

    app = create_test_app(root_component=_Root)
    app.workers.register(WebWorker("registered-peer", script="/workers/reg.py"))
    ctx = app.create_render_context()
    try:
        ssr_handle = inject_worker_peer("registered-peer")
        assert ssr_handle.closed is True
    finally:
        ctx.dispose()

    live_ctx = app.create_render_context()
    live_ctx.provide(WORKER_PORT_KEY, port)
    try:
        c_by_name = inject_worker_peer("local-db", shared=True)
        c_by_decl = inject_worker_peer(db_worker, shared=True)
        assert c_by_name.closed is False
        assert c_by_decl.closed is False

        with pytest.raises(ValueError, match="Conflicting WebWorker"):
            inject_worker_peer(WebWorker("local-db", script="/other.py"), shared=True)

        async def _verify_render_ctx() -> None:
            res = await Procedure("db.put", _PutParams, int)(c_by_name, _PutParams(key="ctx", value=b"ok"))
            assert res == 1
            got = await Procedure("db.get", _GetParams, bytes)(c_by_decl, _GetParams(key="ctx"))
            assert got == b"ok"

        asyncio.run(_verify_render_ctx())
    finally:
        live_ctx.dispose()

    from webcompy.di._keys import _WORKER_PEER_POOL_KEY
    from webcompy.worker._peer import _PeerClientPool, _PeerControlBridge

    class _NoopBridge(_PeerControlBridge):
        async def request_peer(self, **_kw: Any) -> Any:
            raise AssertionError("not expected")

    pool = _PeerClientPool("alpha", _NoopBridge())
    worker_scope = DIScope({_WORKER_PEER_POOL_KEY: pool})
    with worker_scope:
        with pytest.raises(WebComPyException, match="cannot target itself"):
            inject_worker_peer("alpha")
        with pytest.raises(WebComPyException, match="cannot target itself"):
            inject_worker_peer(WebWorker("alpha"))

        _p1 = inject_worker_peer(WebWorker("beta", script="/b1.py"), shared=True)
        with pytest.raises(ValueError, match="Conflicting WebWorker"):
            inject_worker_peer(WebWorker("beta", script="/b2.py"), shared=True)
    pool.close_sync()
    worker_scope.dispose()


@pytest.mark.asyncio
async def test_run_worker_p2p_control_bridge_attach_and_teardown(monkeypatch: pytest.MonkeyPatch) -> None:
    import webcompy.worker._runtime as rt
    from webcompy.di._scope import _get_app_di_scope
    from webcompy.worker._codec import _FrameBuilder, unpack_frame

    class _FakeUint8Array:
        @staticmethod
        def new(raw: Any) -> Any:
            data = bytes(raw.raw if hasattr(raw, "raw") else raw)
            buf = types.SimpleNamespace(byteLength=len(data), raw=data, slice=lambda s, e: data[s:e])
            return types.SimpleNamespace(
                buffer=buf,
                byteOffset=0,
                byteLength=len(data),
                length=len(data),
                to_bytes=lambda: data,
            )

    proxies_created: list[Any] = []

    class _FakeProxy:
        def __init__(self, fn: Any) -> None:
            self.fn = fn
            self.destroyed = False

        def __call__(self, *args: Any, **kwargs: Any) -> Any:
            return self.fn(*args, **kwargs)

        def destroy(self) -> None:
            self.destroyed = True

    def _create_proxy(fn: Any) -> _FakeProxy:
        p = _FakeProxy(fn)
        proxies_created.append(p)
        return p

    fake_js = types.ModuleType("js")
    fake_js.Object = types.SimpleNamespace(fromEntries=lambda d: dict(d))  # type: ignore[attr-defined]
    fake_js.Uint8Array = _FakeUint8Array  # type: ignore[attr-defined]

    fake_xworker = types.SimpleNamespace(onmessage=None)
    fake_polyscript = types.ModuleType("polyscript")
    fake_polyscript.xworker = fake_xworker  # type: ignore[attr-defined]

    fake_pyodide = types.ModuleType("pyodide")
    fake_pyodide_ffi = types.ModuleType("pyodide.ffi")
    fake_pyodide_ffi.create_proxy = _create_proxy  # type: ignore[attr-defined]
    fake_pyodide_ffi.to_js = lambda val, dict_converter=None: (  # type: ignore[attr-defined]
        dict_converter(val.items()) if dict_converter and isinstance(val, dict) else val
    )
    fake_pyodide.ffi = fake_pyodide_ffi  # type: ignore[attr-defined]

    fake_main = types.ModuleType("__main__")
    monkeypatch.setitem(sys.modules, "js", fake_js)
    monkeypatch.setitem(sys.modules, "polyscript", fake_polyscript)
    monkeypatch.setitem(sys.modules, "pyodide", fake_pyodide)
    monkeypatch.setitem(sys.modules, "pyodide.ffi", fake_pyodide_ffi)
    monkeypatch.setitem(sys.modules, "__main__", fake_main)
    monkeypatch.setattr(rt, "IS_WORKER", True)
    monkeypatch.setattr(rt, "_aio_run_task", lambda coro: asyncio.get_running_loop().create_task(coro))

    class _FakePorts(list):
        @property
        def length(self) -> int:
            return len(self)

    class _FakePort:
        def __init__(self) -> None:
            self.onmessage: Any = None
            self.onmessageerror: Any = None
            self.started = False
            self.closed = False
            self.posted: list[tuple[Any, Any]] = []

        def start(self) -> None:
            self.started = True

        def close(self) -> None:
            self.closed = True

        def postMessage(self, msg: Any, transfer: Any = None) -> None:
            self.posted.append((msg, transfer))

    caller_worker = WebWorker("caller-js")
    ping_proc = Procedure("peer.ping", _GetParams, bytes)
    ask_proc = Procedure("ask", _PutParams, bytes)
    env_key = InjectKey[str]("parent-env")

    @caller_worker.bind(ping_proc)
    def _ping(p: _GetParams) -> bytes:
        return f"{inject(env_key)}:{p.key}".encode()

    @caller_worker.bind(ask_proc)
    async def _ask(p: _PutParams) -> bytes:
        peer = inject_worker_peer("target-js", shared=False)
        res = await ping_proc(peer, _GetParams(key=p.key))
        await peer.close()
        return res

    parent_scope = DIScope({env_key: "browser-test"})
    prev_app_scope = _get_app_di_scope()
    server = run_worker(caller_worker, parent_scope=parent_scope)
    try:
        assert _get_app_di_scope() is server.di_scope

        control_port = _FakePort()
        fake_xworker.onmessage(
            types.SimpleNamespace(data=types.SimpleNamespace(type="wc_init"), ports=_FakePorts([control_port]))
        )
        assert control_port.started is True

        peer_port2 = _FakePort()
        fake_xworker.onmessage(
            types.SimpleNamespace(
                data=types.SimpleNamespace(type="wc_peer_attach"),
                ports=_FakePorts([peer_port2]),
            )
        )
        assert peer_port2.started is True
        assert peer_port2.posted[0][0] == {"type": "__webcompy_ready__"}

        peer_port2.onmessage(
            types.SimpleNamespace(
                data=types.SimpleNamespace(
                    type="wc_rpc",
                    payload='{"rpc": {"jsonrpc": "2.0", "id": 11, "method": "peer.ping", "params": {"key": "hello"}}}',
                    buffers=None,
                )
            )
        )
        await asyncio.sleep(0.02)
        assert len(peer_port2.posted) == 2
        assert peer_port2.posted[1][0]["type"] == "wc_rpc"
        assert "buffers" in peer_port2.posted[1][0]

        p2p_port1 = _FakePort()

        async def _broker_simulator() -> None:
            while len(control_port.posted) < 2:
                await asyncio.sleep(0)
            req_msg = control_port.posted[-1][0]
            assert req_msg["type"] == "wc_peer_request"
            assert req_msg["target"] == "target-js"
            assert req_msg["shared"] is False
            control_port.onmessage(
                types.SimpleNamespace(
                    data=types.SimpleNamespace(type="wc_peer_ready", req_id=req_msg["req_id"], lease_id="lease-7"),
                    ports=_FakePorts([p2p_port1]),
                )
            )
            while not p2p_port1.started:
                await asyncio.sleep(0)
            p2p_port1.onmessage(types.SimpleNamespace(data=types.SimpleNamespace(type="__webcompy_ready__")))
            while len(p2p_port1.posted) < 1:
                await asyncio.sleep(0)
            rpc_frame = p2p_port1.posted[-1][0]
            assert rpc_frame["type"] == "wc_rpc"

            builder = _FrameBuilder()
            json_res, meta = builder.encode_value(b"pong-bytes", {})
            reply_raw, reply_bufs = builder.finalize({"jsonrpc": "2.0", "id": 1, "result": json_res, "meta": meta})
            p2p_port1.onmessage(
                types.SimpleNamespace(
                    data=types.SimpleNamespace(
                        type="wc_rpc",
                        payload=reply_raw,
                        buffers=[_FakeUint8Array.new(buf).buffer for buf in reply_bufs],
                    )
                )
            )

        sim_task = asyncio.create_task(_broker_simulator())
        req_builder = _FrameBuilder()
        req_params, req_meta = req_builder.encode_value(_PutParams(key="k", value=b"in"), {})
        raw_req, bufs_req = req_builder.finalize(
            {"jsonrpc": "2.0", "id": 22, "method": "ask", "params": req_params, "meta": req_meta}
        )
        control_port.onmessage(
            types.SimpleNamespace(
                data=types.SimpleNamespace(
                    type="wc_rpc",
                    payload=raw_req,
                    buffers=[_FakeUint8Array.new(b).buffer for b in bufs_req],
                )
            )
        )
        await asyncio.wait_for(sim_task, timeout=2.0)
        await asyncio.sleep(0.02)

        assert any(
            msg.get("type") == "wc_peer_release" and msg.get("lease_id") == "lease-7"
            for msg, _ in control_port.posted
            if isinstance(msg, dict)
        )
        assert p2p_port1.closed is True
        rpc_replies = [
            msg
            for msg, _ in control_port.posted
            if isinstance(msg, dict) and msg.get("type") == "wc_rpc" and '"id": 22' in str(msg.get("payload", ""))
        ]
        assert len(rpc_replies) == 1
        reply_frame = unpack_frame(
            rpc_replies[0]["payload"],
            tuple(b.raw for b in rpc_replies[0].get("buffers", ())),
        )
        assert isinstance(reply_frame, dict)
        assert reply_frame["id"] == 22

        peer_port2.onmessage(types.SimpleNamespace(data=types.SimpleNamespace(type="wc_peer_close")))
        assert peer_port2.closed is True

        peer_port_teardown = _FakePort()
        fake_xworker.onmessage(
            types.SimpleNamespace(
                data=types.SimpleNamespace(type="wc_peer_attach"),
                ports=_FakePorts([peer_port_teardown]),
            )
        )
        assert peer_port_teardown.started is True
        assert peer_port_teardown.closed is False

        orphan_ded_port = _FakePort()
        control_port.onmessage(
            types.SimpleNamespace(
                data=types.SimpleNamespace(type="wc_peer_ready", req_id=999, lease_id="lease-cancelled"),
                ports=_FakePorts([orphan_ded_port]),
            )
        )
        assert orphan_ded_port.posted == [({"type": "wc_peer_close"}, None)]
        assert orphan_ded_port.closed is True
        assert control_port.posted[-1][0] == {"type": "wc_peer_release", "lease_id": "lease-cancelled"}

        posted_before_shared_orphan = len(control_port.posted)
        orphan_shared_port = _FakePort()
        control_port.onmessage(
            types.SimpleNamespace(
                data=types.SimpleNamespace(type="wc_peer_ready", req_id=1000, lease_id=None),
                ports=_FakePorts([orphan_shared_port]),
            )
        )
        assert orphan_shared_port.posted == [({"type": "wc_peer_close"}, None)]
        assert orphan_shared_port.closed is True
        assert len(control_port.posted) == posted_before_shared_orphan
    finally:
        server.close()

    assert peer_port_teardown.closed is True
    assert peer_port_teardown.posted[-1][0] == {"type": "wc_error", "error": "Peer worker closed"}
    assert _get_app_di_scope() is prev_app_scope
    assert control_port.closed is True
    assert fake_xworker.onmessage is None
    assert all(p.destroyed for p in proxies_created)


def test_shared_inject_worker_peer_uses_weak_lease_set() -> None:
    import gc

    from webcompy.di._keys import _WORKER_PEER_POOL_KEY
    from webcompy.worker._peer import _PeerClientPool, _PeerControlBridge

    class _NoopBridge(_PeerControlBridge):
        async def request_peer(self, **_kw: Any) -> Any:
            raise AssertionError("not expected")

    pool = _PeerClientPool("compute", _NoopBridge())
    scope = DIScope({_WORKER_PEER_POOL_KEY: pool})
    with scope:
        held = inject_worker_peer("local-db", shared=True)
        session = held._session
        assert len(session._leases) == 1

        def _spawn_ephemeral() -> None:
            for _ in range(500):
                inject_worker_peer("local-db", shared=True)

        _spawn_ephemeral()
        gc.collect()
        assert len(session._leases) == 1

        del held
        gc.collect()
        assert len(session._leases) == 0

        kept = inject_worker_peer("local-db", shared=True)
        assert kept.closed is False
        pool.close_sync()
        assert kept.closed is True
    scope.dispose()


@pytest.mark.asyncio
async def test_peer_worker_connection_cancel_during_wait_ready_notifies_target_and_releases_lease() -> None:
    from webcompy.worker._peer import _PeerWorkerConnection

    proxies: list[Any] = []

    class _FakeProxy:
        def __init__(self, fn: Any) -> None:
            self.fn = fn
            self.destroyed = False

        def destroy(self) -> None:
            self.destroyed = True

    def _create_proxy(fn: Any) -> _FakeProxy:
        p = _FakeProxy(fn)
        proxies.append(p)
        return p

    class _FakePort:
        def __init__(self) -> None:
            self.onmessage: Any = None
            self.onmessageerror: Any = None
            self.started = False
            self.closed = False
            self.posted: list[tuple[Any, Any]] = []

        def start(self) -> None:
            self.started = True

        def close(self) -> None:
            self.closed = True

        def postMessage(self, msg: Any, transfer: Any = None) -> None:
            self.posted.append((msg, transfer))

    def _to_js(val: Any, dict_converter: Any = None) -> Any:
        if dict_converter is not None and isinstance(val, dict):
            return dict_converter(val.items())
        return val

    fake_js = types.SimpleNamespace(Object=types.SimpleNamespace(fromEntries=dict))
    port = _FakePort()
    released: list[str] = []
    conn = _PeerWorkerConnection(
        js_mod=fake_js,
        to_js=_to_js,
        create_proxy=_create_proxy,
        port=port,
        lease_id="lease-wait",
        release_cb=released.append,
    )
    task = asyncio.create_task(conn.wait_ready())
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert port.posted[-1][0] == {"type": "wc_peer_close"}
    assert port.closed is True
    assert released == ["lease-wait"]
    assert all(p.destroyed for p in proxies)
