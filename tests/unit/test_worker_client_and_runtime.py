"""Tests for WorkerClient, WorkerServer runtime dispatch, streaming cancellation, and error propagation."""

from __future__ import annotations

import ast
import asyncio
import pathlib
from collections.abc import AsyncIterator, Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any, cast

import pytest

from webcompy.exception import WebComPyException
from webcompy.ports._worker import WorkerConnection
from webcompy.rpc import Procedure, RpcError, StreamingProcedure, Subscription, batch, notify
from webcompy.worker import WebWorker, WorkerClient, WorkerServer, run_worker


@dataclass
class _BytesJob:
    label: str
    data: bytes
    buf: bytearray


@dataclass
class _BytesOut:
    ok: bool
    echo: bytes
    mut: bytearray


@dataclass
class _RangeParams:
    count: int


@dataclass
class _Chunk:
    idx: int
    payload: bytes


class _LoopbackConnection(WorkerConnection):
    """In-memory bidirectional connection linking WorkerClient and WorkerServer."""

    def __init__(self, worker: WebWorker) -> None:
        self._ready = True
        self._closed = False
        self._on_message: Callable[[str, tuple[bytes, ...]], None] | None = None
        self._on_error: Callable[[Exception], None] | None = None
        self.sent_frames: list[tuple[str, tuple[bytes, ...]]] = []
        self.closed_calls = 0
        self.server = WorkerServer(
            worker,
            self._deliver_from_worker,
            task_runner=lambda coro: asyncio.get_running_loop().create_task(coro),
        )

    @property
    def ready(self) -> bool:
        return self._ready and not self._closed

    def _deliver_from_worker(self, raw_frame: str, buffers: tuple[bytes, ...]) -> None:
        if self._closed:
            return
        cb = self._on_message
        if cb is not None:
            cb(raw_frame, tuple(bytes(b) for b in buffers))

    def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None:
        if not self.ready:
            raise WebComPyException("connection closed")
        copied = tuple(bytes(b) for b in buffers)
        self.sent_frames.append((payload, copied))
        loop = asyncio.get_running_loop()
        loop.call_soon(self.server.handle_message, payload, copied)

    def on_message(self, callback: Callable[[str, tuple[bytes, ...]], None]) -> None:
        self._on_message = callback

    def on_error(self, callback: Callable[[Exception], None]) -> None:
        self._on_error = callback

    def trigger_error(self, exc: Exception) -> None:
        self._ready = False
        if self._on_error is not None:
            self._on_error(exc)

    def _close_sync(self) -> None:
        self._closed = True
        self._ready = False
        self.closed_calls += 1
        self.server.close()

    async def close(self) -> None:
        self._close_sync()


def _make_worker() -> tuple[WebWorker, dict[str, Any], list[bool]]:
    notifications: dict[str, Any] = {}
    cancelled_flags: list[bool] = []
    worker = WebWorker("test-worker")

    echo_bin = Procedure("echo_bin", _BytesJob, _BytesOut)
    slow_proc = Procedure("slow", _RangeParams, int)
    boom_proc = Procedure("boom", _RangeParams, int)
    record_proc = Procedure("record", _RangeParams, int)
    stream_sync = StreamingProcedure("stream_sync", _RangeParams, _Chunk)
    stream_async = StreamingProcedure("stream_async", _RangeParams, _Chunk)
    stream_boom = StreamingProcedure("stream_boom", _RangeParams, _Chunk)

    @worker.bind(echo_bin)
    async def _echo_bin(p: _BytesJob) -> _BytesOut:
        return _BytesOut(ok=True, echo=p.data[::-1], mut=bytearray(p.buf.upper()))

    @worker.bind(slow_proc)
    async def _slow(p: _RangeParams) -> int:
        await asyncio.sleep(p.count)
        return p.count

    @worker.bind(boom_proc)
    def _boom(p: _RangeParams) -> int:
        if p.count < 0:
            raise RpcError(-32005, "negative input", {"got": p.count})
        raise RuntimeError("secret crash")

    @worker.bind(record_proc)
    def _record(p: _RangeParams) -> int:
        notifications["last"] = notifications.get("last", 0) + p.count
        return notifications["last"]

    @worker.bind(stream_sync)
    def _stream_sync(p: _RangeParams) -> Iterator[_Chunk]:
        try:
            for i in range(p.count):
                yield _Chunk(idx=i, payload=f"sync-{i}".encode())
        finally:
            cancelled_flags.append(True)

    @worker.bind(stream_async)
    async def _stream_async(p: _RangeParams) -> AsyncIterator[_Chunk]:
        try:
            for i in range(p.count):
                await asyncio.sleep(0)
                yield _Chunk(idx=i, payload=f"async-{i}".encode())
        finally:
            cancelled_flags.append(True)

    @worker.bind(stream_boom)
    async def _stream_boom(p: _RangeParams) -> AsyncIterator[_Chunk]:
        yield _Chunk(idx=0, payload=b"head")
        raise RpcError(-32005, "stream boom", {"idx": 1})

    return worker, notifications, cancelled_flags


def test_no_bare_asyncio_scheduling_in_worker_package() -> None:
    worker_dir = (
        pathlib.Path(__file__).resolve().parent.parent.parent / "packages" / "webcompy" / "src" / "webcompy" / "worker"
    )
    for py_file in worker_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "asyncio"
            ):
                assert node.func.attr not in {"create_task", "ensure_future"}, (
                    f"Disallowed bare asyncio scheduling in {py_file.name}: {node.func.attr}"
                )


@pytest.mark.asyncio
async def test_worker_client_procedure_binary_batch_notify_and_subscribe() -> None:
    worker, notifications, _ = _make_worker()
    conn = _LoopbackConnection(worker)
    client = WorkerClient(conn, registry=worker.rpc)

    echo_bin = Procedure("echo_bin", _BytesJob, _BytesOut)
    record_proc = Procedure("record", _RangeParams, int)
    boom_proc = Procedure("boom", _RangeParams, int)
    missing_proc = Procedure("missing", _RangeParams, int)
    sub = Subscription("ticker", _RangeParams, int)

    res = await echo_bin(client, _BytesJob(label="x", data=b"abcd", buf=bytearray(b"hi")))
    assert res == _BytesOut(ok=True, echo=b"dcba", mut=bytearray(b"HI"))
    assert isinstance(res.mut, bytearray)

    b_bin = await batch(
        echo_bin(client, _BytesJob(label="a", data=b"12", buf=bytearray(b"ab"))),
        echo_bin(client, _BytesJob(label="b", data=b"345", buf=bytearray(b"cde"))),
    )
    assert b_bin == (
        _BytesOut(ok=True, echo=b"21", mut=bytearray(b"AB")),
        _BytesOut(ok=True, echo=b"543", mut=bytearray(b"CDE")),
    )

    b_ok = await batch(
        record_proc(client, _RangeParams(2)),
        record_proc(client, _RangeParams(3)),
    )
    assert b_ok == (2, 5)

    b_mixed = await batch(
        record_proc(client, _RangeParams(1)),
        missing_proc(client, _RangeParams(0)),
        boom_proc(client, _RangeParams(1)),
        return_exceptions=True,
    )
    assert b_mixed[0] == 6
    assert isinstance(b_mixed[1], RpcError)
    assert b_mixed[1].code == -32601
    assert isinstance(b_mixed[2], RpcError)
    assert b_mixed[2].code == -32603
    assert b_mixed[2].message == "Internal error"

    await notify(record_proc(client, _RangeParams(10)), record_proc(client, _RangeParams(20)))
    await asyncio.sleep(0.02)
    assert notifications["last"] == 36

    with pytest.raises(RpcError, match="Subscriptions are not supported"):
        sub(client, _RangeParams(1))

    await client.close()


@pytest.mark.asyncio
async def test_worker_client_streaming_and_early_cancel() -> None:
    worker, _, cancelled_flags = _make_worker()
    conn = _LoopbackConnection(worker)
    client = WorkerClient(conn, registry=worker.rpc)

    stream_async = StreamingProcedure("stream_async", _RangeParams, _Chunk)
    stream_sync = StreamingProcedure("stream_sync", _RangeParams, _Chunk)
    stream_boom = StreamingProcedure("stream_boom", _RangeParams, _Chunk)

    chunks = [chunk async for chunk in stream_async(client, _RangeParams(3))]
    assert chunks == [
        _Chunk(idx=0, payload=b"async-0"),
        _Chunk(idx=1, payload=b"async-1"),
        _Chunk(idx=2, payload=b"async-2"),
    ]

    cancelled_flags.clear()
    s = stream_sync(client, _RangeParams(50))
    first = await s.__anext__()
    assert first == _Chunk(idx=0, payload=b"sync-0")
    s.close()
    await asyncio.sleep(0.02)
    assert cancelled_flags == [True]

    err_stream = stream_boom(client, _RangeParams(1))
    assert await err_stream.__anext__() == _Chunk(idx=0, payload=b"head")
    with pytest.raises(RpcError) as exc_info:
        await err_stream.__anext__()
    assert exc_info.value.code == -32005
    assert "stream boom" in exc_info.value.message
    assert exc_info.value.data == {"idx": 1}

    await client.close()


@pytest.mark.asyncio
async def test_worker_crash_and_close_reject_pending_futures_and_future_calls() -> None:
    worker, _, _ = _make_worker()
    conn = _LoopbackConnection(worker)
    client = WorkerClient(conn, registry=worker.rpc)
    slow_proc = Procedure("slow", _RangeParams, int)

    async def _invoke_slow() -> int:
        return await slow_proc(client, _RangeParams(60))

    pending_task = asyncio.get_running_loop().create_task(_invoke_slow())
    await asyncio.sleep(0.01)
    conn.trigger_error(WebComPyException("worker died unexpectedly"))

    with pytest.raises(RpcError, match="worker died unexpectedly"):
        await pending_task

    assert client.closed is True
    with pytest.raises(RpcError, match="closed"):
        await slow_proc(client, _RangeParams(1))
    with pytest.raises(RpcError, match="closed"):
        await notify(slow_proc(client, _RangeParams(1)))
    with pytest.raises(RpcError, match="closed"):
        client.stream("stream_async", _RangeParams(1), result_type=_Chunk)


def test_run_worker_rejects_non_worker_runtime() -> None:
    worker = WebWorker("not-a-worker")
    with pytest.raises(WebComPyException, match="only be called inside a browser Web Worker"):
        run_worker(worker)


@pytest.mark.asyncio
async def test_run_worker_binds_worker_host_control_port_and_handles_rpc(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys
    import types

    import webcompy.worker._runtime as rt

    worker, _, _ = _make_worker()

    class _FakeUint8Array:
        @staticmethod
        def new(raw: Any) -> Any:
            data = bytes(raw)
            buf = types.SimpleNamespace(byteLength=len(data), raw=data, slice=lambda s, e: data[s:e])
            return types.SimpleNamespace(
                buffer=buf,
                byteOffset=0,
                byteLength=len(data),
                length=len(data),
                to_bytes=lambda: data,
            )

    posted: list[tuple[Any, Any]] = []
    started = False

    class _FakePort:
        def __init__(self) -> None:
            self.onmessage: Any = None
            self.onmessageerror: Any = None

        def start(self) -> None:
            nonlocal started
            started = True

        def close(self) -> None:
            pass

        def postMessage(self, msg: Any, transfer: Any = None) -> None:
            posted.append((msg, transfer))

    port = _FakePort()

    fake_js = types.ModuleType("js")
    cast("Any", fake_js).Object = types.SimpleNamespace(fromEntries=lambda d: dict(d))
    cast("Any", fake_js).Uint8Array = _FakeUint8Array
    cast("Any", fake_js).__webcompy_worker_host__ = types.SimpleNamespace(controlPort=port)

    fake_pyodide = types.ModuleType("pyodide")
    fake_pyodide_ffi = types.ModuleType("pyodide.ffi")
    cast("Any", fake_pyodide_ffi).create_proxy = lambda fn: fn
    cast("Any", fake_pyodide_ffi).to_js = lambda val, dict_converter=None: (
        dict_converter(val.items()) if dict_converter and isinstance(val, dict) else val
    )
    cast("Any", fake_pyodide).ffi = fake_pyodide_ffi

    monkeypatch.setitem(sys.modules, "js", fake_js)
    monkeypatch.setitem(sys.modules, "pyodide", fake_pyodide)
    monkeypatch.setitem(sys.modules, "pyodide.ffi", fake_pyodide_ffi)
    monkeypatch.setattr(rt, "IS_WORKER", True)
    monkeypatch.setattr(rt, "_aio_run_task", lambda coro: asyncio.get_running_loop().create_task(coro))

    server = run_worker(worker)
    try:
        assert started is True
        assert callable(port.onmessage)
        assert posted[0][0] == {"type": "__webcompy_ready__"}

        rpc_frame = '{"rpc": {"jsonrpc": "2.0", "id": 7, "method": "record", "params": {"count": 9}}}'
        port.onmessage(
            types.SimpleNamespace(data=types.SimpleNamespace(type="wc_rpc", payload=rpc_frame, buffers=None))
        )
        await asyncio.sleep(0.02)

        assert len(posted) == 2
        assert posted[1][0]["type"] == "wc_rpc"
        assert '"result": 9' in posted[1][0]["payload"]
    finally:
        server.close()


def test_run_worker_raises_when_worker_host_or_control_port_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys
    import types

    import webcompy.worker._runtime as rt
    from webcompy.di._scope import _get_app_di_scope

    worker, _, _ = _make_worker()
    proxies_created: list[Any] = []

    def _create_proxy(fn: Any) -> Any:
        proxies_created.append(fn)
        return fn

    fake_js = types.ModuleType("js")
    cast("Any", fake_js).Object = types.SimpleNamespace(fromEntries=lambda d: dict(d))
    fake_pyodide = types.ModuleType("pyodide")
    fake_pyodide_ffi = types.ModuleType("pyodide.ffi")
    cast("Any", fake_pyodide_ffi).create_proxy = _create_proxy
    cast("Any", fake_pyodide_ffi).to_js = lambda val, dict_converter=None: (
        dict_converter(val.items()) if dict_converter and isinstance(val, dict) else val
    )
    cast("Any", fake_pyodide).ffi = fake_pyodide_ffi

    monkeypatch.setitem(sys.modules, "js", fake_js)
    monkeypatch.setitem(sys.modules, "pyodide", fake_pyodide)
    monkeypatch.setitem(sys.modules, "pyodide.ffi", fake_pyodide_ffi)
    monkeypatch.setattr(rt, "IS_WORKER", True)

    prev_scope = _get_app_di_scope()
    with pytest.raises(WebComPyException, match="__webcompy_worker_host__"):
        run_worker(worker)
    assert _get_app_di_scope() is prev_scope
    assert proxies_created == []

    cast("Any", fake_js).__webcompy_worker_host__ = types.SimpleNamespace(controlPort=None)
    with pytest.raises(WebComPyException, match="controlPort"):
        run_worker(worker)
    assert _get_app_di_scope() is prev_scope
    assert proxies_created == []


@pytest.mark.asyncio
async def test_lazy_stream_spawn_failure_fails_all_streams_cleanly() -> None:
    from webcompy.ports._worker import WorkerPort
    from webcompy.rpc._stream import RpcStreamState
    from webcompy.worker._client import _WorkerSession

    class _FailingPort(WorkerPort):
        async def spawn(self, worker: Any) -> Any:
            raise WebComPyException("missing script URL")

    worker, _, _ = _make_worker()
    session = _WorkerSession(port=_FailingPort(), worker=worker)
    c1 = WorkerClient._from_session(session, worker.rpc)
    c2 = WorkerClient._from_session(session, worker.rpc)

    s1 = c1.stream("stream_async", _RangeParams(2), result_type=_Chunk)
    s2 = c2.stream("stream_async", _RangeParams(2), result_type=_Chunk)

    with pytest.raises(RpcError, match="missing script URL"):
        await s1.__anext__()
    assert s1.state.value == RpcStreamState.FAILED
    # Subsequent iteration terminates immediately rather than hanging
    with pytest.raises(StopAsyncIteration):
        await asyncio.wait_for(s1.__anext__(), timeout=0.5)

    # Sibling unstarted stream on the failed session also transitioned cleanly
    with pytest.raises(RpcError, match="missing script URL"):
        await asyncio.wait_for(s2.__anext__(), timeout=0.5)
    assert s2.state.value == RpcStreamState.FAILED
    assert session._streams == {}


@pytest.mark.asyncio
async def test_lazy_stream_pre_failed_session_and_send_error_states() -> None:
    from webcompy.ports._worker import WorkerPort
    from webcompy.rpc._stream import RpcStreamState
    from webcompy.worker._client import _WorkerSession

    worker, _, _ = _make_worker()

    class _NoopSpawnPort(WorkerPort):
        async def spawn(self, worker: Any) -> Any:
            return _LoopbackConnection(worker)

    session = _WorkerSession(port=_NoopSpawnPort(), worker=worker)
    client = WorkerClient._from_session(session, worker.rpc)
    stream = client.stream("stream_async", _RangeParams(2), result_type=_Chunk)
    # Fail session before stream is ever iterated
    session._on_error(WebComPyException("crash before start"))

    with pytest.raises(RpcError, match="crash before start"):
        await stream.__anext__()
    assert stream.state.value == RpcStreamState.FAILED
    with pytest.raises(StopAsyncIteration):
        await stream.__anext__()

    # Send error inside _starter transitions once to FAILED and ends on next __anext__
    class _SendFailConn(_LoopbackConnection):
        def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None:
            raise OSError("broken pipe")

    class _SendFailPort(WorkerPort):
        async def spawn(self, worker: Any) -> Any:
            return _SendFailConn(worker)

    s2_session = _WorkerSession(port=_SendFailPort(), worker=worker)
    c2 = WorkerClient._from_session(s2_session, worker.rpc)
    s2 = c2.stream("stream_async", _RangeParams(1), result_type=_Chunk)
    with pytest.raises(RpcError, match="broken pipe"):
        await s2.__anext__()
    assert s2.state.value == RpcStreamState.FAILED
    with pytest.raises(StopAsyncIteration):
        await asyncio.wait_for(s2.__anext__(), timeout=0.5)
    assert s2_session._streams == {}


@pytest.mark.asyncio
async def test_batch_rollback_unretrieved_futures_closed_ready_and_unhashable_cancel() -> None:
    worker, _, _ = _make_worker()
    conn = _LoopbackConnection(worker)
    client = WorkerClient(conn, registry=worker.rpc)

    echo_bin = Procedure("echo_bin", _BytesJob, _BytesOut)
    slow_proc = Procedure("slow", _RangeParams, int)

    # Second entry encoding failure leaves no leaked in-flight futures
    with pytest.raises(WebComPyException):
        await batch(
            echo_bin(client, _BytesJob(label="ok", data=b"12", buf=bytearray(b"ab"))),
            slow_proc(client, _RangeParams(cast("Any", object()))),
        )
    assert client._session._in_flight == {}

    # Early failure with return_exceptions=False retrieves unawaited future exceptions cleanly
    async def _fail_batch() -> None:
        await batch(
            slow_proc(client, _RangeParams(30)),
            slow_proc(client, _RangeParams(30)),
            return_exceptions=False,
        )

    t = asyncio.get_running_loop().create_task(_fail_batch())
    await asyncio.sleep(0.01)
    conn.trigger_error(WebComPyException("batch abort"))
    with pytest.raises(RpcError, match="batch abort"):
        await t
    assert client.closed is True

    # Client wrapped around an unready connection immediately reports closed=True
    dead_conn = _LoopbackConnection(worker)
    dead_conn._close_sync()
    dead_client = WorkerClient(dead_conn, registry=worker.rpc)
    assert dead_client.closed is True

    # WorkerServer tolerates unhashable STREAM_CANCEL_METHOD id payloads safely
    srv = WorkerServer(worker, lambda _f, _b: None)
    srv.handle_message('{"rpc": {"jsonrpc": "2.0", "method": "_webcompy.stream_cancel", "params": {"id": ["bad"]}}}')
    srv.close()


@pytest.mark.asyncio
async def test_shared_session_closed_lease_during_spawn_does_not_dispatch() -> None:
    from webcompy.ports._worker import WorkerPort
    from webcompy.worker._client import _WorkerSession

    worker, _, _ = _make_worker()
    spawn_gate = asyncio.Event()
    spawned: list[_LoopbackConnection] = []

    target_worker = worker

    class _GatedPort(WorkerPort):
        async def spawn(self, worker: Any, **kwargs: Any) -> Any:
            await spawn_gate.wait()
            conn = _LoopbackConnection(target_worker)
            spawned.append(conn)
            return conn

    async def _noop_release() -> None:
        return None

    session = _WorkerSession(port=_GatedPort(), worker=worker)
    c1 = WorkerClient._from_session(session, worker.rpc, release_sync=lambda: None, release_async=_noop_release)
    c2 = WorkerClient._from_session(session, worker.rpc, release_sync=lambda: None, release_async=_noop_release)

    record_proc = Procedure("record", _RangeParams, int)

    async def _call_proc() -> Any:
        return await record_proc(c1, _RangeParams(1))

    t_conn = asyncio.create_task(c1.connect())
    t_call = asyncio.create_task(_call_proc())
    t_notify = asyncio.create_task(c1.notify("record", _RangeParams(2)))
    t_batch = asyncio.create_task(batch(record_proc(c1, _RangeParams(3))))
    t_batch_notify = asyncio.create_task(notify(record_proc(c1, _RangeParams(4))))
    s1 = c1.stream("stream_async", _RangeParams(2), result_type=_Chunk)
    t_stream = asyncio.create_task(s1.__anext__())

    # Allow c1 tasks to enter ensure_connected() before closing c1 while c2 keeps session alive.
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    await c1.close()
    assert c2.closed is False

    spawn_gate.set()

    for task in (t_conn, t_call, t_notify, t_batch, t_batch_notify):
        with pytest.raises(RpcError, match="closed"):
            await task

    with pytest.raises(StopAsyncIteration):
        await t_stream

    assert len(spawned) == 1
    assert spawned[0].sent_frames == []
    assert session._in_flight == {}
    assert session._streams == {}

    # Sibling lease c2 remains fully operational on the shared session.
    assert await record_proc(c2, _RangeParams(5)) == 5
    await c2._session.close()


@pytest.mark.asyncio
async def test_bool_ids_do_not_collide_with_int_id_one() -> None:
    from webcompy.rpc._errors import INTERNAL_ERROR, SERVER_ERROR
    from webcompy.rpc._stream import STREAM_DONE_METHOD, STREAM_ERROR_METHOD, RpcStream
    from webcompy.worker._client import STREAM_ITEM_METHOD

    worker, _, _ = _make_worker()

    # WorkerServer: STREAM_CANCEL_METHOD with bool True must NOT cancel active stream id=1.
    sent: list[str] = []
    srv = WorkerServer(
        worker,
        lambda raw, _b: sent.append(raw),
        task_runner=lambda coro: asyncio.get_running_loop().create_task(coro),
    )
    srv.handle_message(
        '{"rpc": {"jsonrpc": "2.0", "id": 1, "method": "stream_async", "stream": true, "params": {"count": 2}}}'
    )
    await asyncio.sleep(0)
    srv.handle_message('{"rpc": {"jsonrpc": "2.0", "method": "_webcompy.stream_cancel", "params": {"id": true}}}')
    await asyncio.sleep(0.02)
    srv.close()
    assert any(STREAM_DONE_METHOD in frame for frame in sent)

    # _WorkerSession: bool ids and bool error codes must be ignored rather than matching id=1.
    conn = _LoopbackConnection(worker)
    client = WorkerClient(conn, registry=worker.rpc)
    loop = asyncio.get_running_loop()
    fut: asyncio.Future[Any] = loop.create_future()
    client._session._in_flight[1] = (client, fut)

    stream = RpcStream[Any]()
    client._session._streams[1] = (client, stream)

    conn._deliver_from_worker('{"rpc": {"jsonrpc": "2.0", "id": true, "result": 99}}', ())
    conn._deliver_from_worker(
        f'{{"rpc": {{"jsonrpc": "2.0", "method": "{STREAM_ITEM_METHOD}", "params": {{"id": true, "data": 1}}}}}}',
        (),
    )
    conn._deliver_from_worker(
        f'{{"rpc": {{"jsonrpc": "2.0", "method": "{STREAM_DONE_METHOD}", "params": {{"id": true}}}}}}',
        (),
    )
    conn._deliver_from_worker(
        f'{{"rpc": {{"jsonrpc": "2.0", "method": "{STREAM_ERROR_METHOD}", "params": {{"id": true, "code": 1, "message": "nope"}}}}}}',
        (),
    )
    conn._deliver_from_worker(
        '{"rpc": {"jsonrpc": "2.0", "id": true, "error": {"code": true, "message": "bad"}}}',
        (),
    )

    assert not fut.done()
    assert 1 in client._session._in_flight
    assert 1 in client._session._streams
    assert stream._done is False

    # Bool error codes on real stream id=1 fall back to INTERNAL_ERROR / SERVER_ERROR.
    client._session._in_flight.pop(1)
    conn._deliver_from_worker(
        f'{{"rpc": {{"jsonrpc": "2.0", "method": "{STREAM_ERROR_METHOD}", "params": {{"id": 1, "code": true, "message": "notif bool code"}}}}}}',
        (),
    )
    with pytest.raises(RpcError) as exc1:
        await stream.__anext__()
    assert exc1.value.code == INTERNAL_ERROR

    stream2 = RpcStream[Any]()
    client._session._streams[1] = (client, stream2)
    conn._deliver_from_worker(
        '{"rpc": {"jsonrpc": "2.0", "id": 1, "error": {"code": true, "message": "resp bool code"}}}',
        (),
    )
    with pytest.raises(RpcError) as exc2:
        await stream2.__anext__()
    assert exc2.value.code == SERVER_ERROR

    await client.close()


@pytest.mark.asyncio
async def test_worker_server_multi_channel_multiplexing_and_isolated_cancellation() -> None:
    import json

    from webcompy.di import DIScope
    from webcompy.rpc._stream import STREAM_DONE_METHOD
    from webcompy.worker._client import STREAM_ITEM_METHOD

    worker = WebWorker("multi-channel")
    started: list[str] = []
    cancelled: list[str] = []
    release_events = {"a": asyncio.Event(), "b": asyncio.Event()}
    slow_stream = StreamingProcedure("slow_stream", _RangeParams, int)

    @worker.bind(slow_stream)
    async def _slow_stream(p: _RangeParams) -> AsyncIterator[int]:
        tag = "a" if p.count == 1 else "b"
        started.append(tag)
        try:
            yield p.count * 10
            await release_events[tag].wait()
            yield p.count * 10 + 1
        except asyncio.CancelledError:
            cancelled.append(tag)
            raise

    parent_scope = DIScope()
    server = WorkerServer(
        worker,
        task_runner=lambda coro: asyncio.get_running_loop().create_task(coro),
        parent_scope=parent_scope,
    )
    ch0_out: list[str] = []
    ch1_out: list[str] = []
    ch2_out: list[str] = []

    ch0 = server.attach_channel(lambda raw, _b: ch0_out.append(raw))
    ch1 = server.attach_channel(lambda raw, _b: ch1_out.append(raw))
    assert ch0 == 0
    assert ch1 == 1

    server.detach_channel(ch0)
    ch2 = server.attach_channel(lambda raw, _b: ch2_out.append(raw))
    assert ch2 == 2

    server.handle_message(
        json.dumps(
            {"rpc": {"jsonrpc": "2.0", "id": 1, "method": "slow_stream", "stream": True, "params": {"count": 1}}}
        ),
        channel_id=ch0,
    )
    assert ch0_out == []

    server.handle_message(
        json.dumps(
            {"rpc": {"jsonrpc": "2.0", "id": 1, "method": "slow_stream", "stream": True, "params": {"count": 1}}}
        ),
        channel_id=ch1,
    )
    server.handle_message(
        json.dumps(
            {"rpc": {"jsonrpc": "2.0", "id": 1, "method": "slow_stream", "stream": True, "params": {"count": 2}}}
        ),
        channel_id=ch2,
    )
    await asyncio.sleep(0.01)
    assert sorted(started) == ["a", "b"]

    server.handle_message(
        json.dumps({"rpc": {"jsonrpc": "2.0", "method": "_webcompy.stream_cancel", "params": {"id": 1}}}),
        channel_id=ch1,
    )
    await asyncio.sleep(0.01)
    assert cancelled == ["a"]

    release_events["b"].set()
    await asyncio.sleep(0.01)

    assert len(ch1_out) == 1
    assert any(STREAM_ITEM_METHOD in raw and '"data": 20' in raw for raw in ch2_out)
    assert any(STREAM_ITEM_METHOD in raw and '"data": 21' in raw for raw in ch2_out)
    assert any(STREAM_DONE_METHOD in raw for raw in ch2_out)

    cancelled.clear()
    release_events["a"] = asyncio.Event()
    release_events["b"] = asyncio.Event()
    ch1_out.clear()
    ch2_out.clear()
    server.handle_message(
        json.dumps(
            {"rpc": {"jsonrpc": "2.0", "id": 5, "method": "slow_stream", "stream": True, "params": {"count": 1}}}
        ),
        channel_id=ch1,
    )
    server.handle_message(
        json.dumps(
            {"rpc": {"jsonrpc": "2.0", "id": 5, "method": "slow_stream", "stream": True, "params": {"count": 2}}}
        ),
        channel_id=ch2,
    )
    await asyncio.sleep(0.01)
    server.detach_channel(ch1)
    await asyncio.sleep(0.01)
    assert cancelled == ["a"]
    release_events["b"].set()
    await asyncio.sleep(0.01)
    assert any(STREAM_DONE_METHOD in raw for raw in ch2_out)

    server.close()
    assert server.di_scope._disposed is True
    assert parent_scope._children == []


@pytest.mark.asyncio
async def test_worker_server_hierarchical_di_and_per_call_async_exit_stack() -> None:
    import contextlib
    import json

    from webcompy.di import DIScope, InjectKey, inject, provide
    from webcompy.di._keys import _WORKER_PEER_POOL_KEY

    parent_key = InjectKey[str]("parent-key")
    worker_key = InjectKey[str]("worker-key")
    call_local_key = InjectKey[str]("call-local")

    events: list[str] = []
    call_gate = asyncio.Event()

    worker = WebWorker("di-worker")
    isolated_proc = Procedure("isolated", _RangeParams, str)
    boom_proc = Procedure("boom_di", _RangeParams, int)
    stream_di = StreamingProcedure("stream_di", _RangeParams, int)

    @worker.bind(isolated_proc)
    async def _isolated(p: _RangeParams) -> str:
        provide(call_local_key, f"val-{p.count}")
        stack = inject(contextlib.AsyncExitStack)
        tag = f"val-{p.count}"

        async def _cleanup() -> None:
            events.append(f"exit:{tag}:seen={inject(call_local_key)}")

        stack.push_async_callback(_cleanup)
        await call_gate.wait()
        return f"{inject(parent_key)}/{inject(worker_key)}/{inject(call_local_key)}"

    @worker.bind(boom_proc)
    async def _boom_di(p: _RangeParams) -> int:
        provide(call_local_key, f"boom-{p.count}")
        stack = inject(contextlib.AsyncExitStack)

        async def _cleanup() -> None:
            events.append(f"boom_cleanup:{inject(call_local_key)}")

        stack.push_async_callback(_cleanup)
        raise RuntimeError("handler failed")

    @worker.bind(stream_di)
    async def _stream_di(p: _RangeParams) -> AsyncIterator[int]:
        provide(call_local_key, "stream-val")
        stack = inject(contextlib.AsyncExitStack)

        async def _cleanup() -> None:
            events.append(f"stream_cleanup:{inject(call_local_key)}")

        stack.push_async_callback(_cleanup)
        yield 1
        await asyncio.sleep(10)

    parent_scope = DIScope({parent_key: "from-parent"})
    server = WorkerServer(
        worker,
        task_runner=lambda coro: asyncio.get_running_loop().create_task(coro),
        parent_scope=parent_scope,
    )
    server.di_scope.provide(worker_key, "from-worker")

    pool_closed = False

    class _FakePool:
        def close_sync(self) -> None:
            nonlocal pool_closed
            pool_closed = True

    server.di_scope.provide(_WORKER_PEER_POOL_KEY, _FakePool())

    outputs: list[str] = []
    ch = server.attach_channel(lambda raw, _b: outputs.append(raw))

    server.handle_message(
        json.dumps({"rpc": {"jsonrpc": "2.0", "id": 1, "method": "isolated", "params": {"count": 1}}}),
        channel_id=ch,
    )
    server.handle_message(
        json.dumps({"rpc": {"jsonrpc": "2.0", "id": 2, "method": "isolated", "params": {"count": 2}}}),
        channel_id=ch,
    )
    await asyncio.sleep(0.01)
    call_gate.set()
    await asyncio.sleep(0.02)

    assert len(outputs) == 2
    assert any('"result": "from-parent/from-worker/val-1"' in raw for raw in outputs)
    assert any('"result": "from-parent/from-worker/val-2"' in raw for raw in outputs)
    assert "exit:val-1:seen=val-1" in events
    assert "exit:val-2:seen=val-2" in events
    assert server.di_scope.inject(call_local_key, default=None) is None
    assert server.di_scope._children == []

    outputs.clear()
    server.handle_message(
        json.dumps({"rpc": {"jsonrpc": "2.0", "id": 3, "method": "boom_di", "params": {"count": 9}}}),
        channel_id=ch,
    )
    await asyncio.sleep(0.02)
    assert "boom_cleanup:boom-9" in events
    assert server.di_scope._children == []

    server.handle_message(
        json.dumps({"rpc": {"jsonrpc": "2.0", "id": 4, "method": "stream_di", "stream": True, "params": {"count": 1}}}),
        channel_id=ch,
    )
    await asyncio.sleep(0.01)
    server.handle_message(
        json.dumps({"rpc": {"jsonrpc": "2.0", "method": "_webcompy.stream_cancel", "params": {"id": 4}}}),
        channel_id=ch,
    )
    await asyncio.sleep(0.02)
    assert "stream_cleanup:stream-val" in events
    assert server.di_scope._children == []

    server.close()
    assert pool_closed is True
    assert server.di_scope._disposed is True
