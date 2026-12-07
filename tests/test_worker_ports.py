# browser-dualrun: skip
"""Tests for WorkerPort / WorkerConnection abstractions and browser/server provisions."""

from __future__ import annotations

import asyncio
import gc
import inspect
import json
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest

from webcompy.exception import WebComPyException
from webcompy.ports import WORKER_PORT_KEY, WorkerConnection, WorkerDescriptor, WorkerPort
from webcompy_server.ports import ServerWorkerPort


@dataclass(frozen=True)
class _FakeDescriptor:
    name: str
    script: str | None = "/workers/sample.py"
    entrypoint: str = "sample.worker"
    config: dict[str, Any] | None = None


def test_worker_port_is_exportable_from_webcompy_ports() -> None:
    assert WorkerPort is not None
    assert WorkerConnection is not None
    assert WorkerDescriptor is not None
    assert WORKER_PORT_KEY is not None


def test_worker_port_and_connection_cannot_be_instantiated_directly() -> None:
    with pytest.raises(TypeError):
        WorkerPort()  # type: ignore[abstract]
    with pytest.raises(TypeError):
        WorkerConnection()  # type: ignore[abstract]


def test_worker_port_module_isolates_components_signals_and_worker_runtime() -> None:
    import webcompy.ports._worker as port_module

    source = inspect.getsource(port_module)
    assert "webcompy.components" not in source
    assert "webcompy.signal" not in source
    assert "webcompy.worker" not in source


def test_browser_worker_port_constructor_is_guarded_outside_browser() -> None:
    from webcompy.ports._browser._worker import BrowserWorkerPort

    with pytest.raises(WebComPyException):
        BrowserWorkerPort()


@pytest.mark.asyncio
async def test_server_worker_port_returns_noop_connection() -> None:
    port = ServerWorkerPort()
    assert port.noop is True
    conn = await port.spawn(_FakeDescriptor(name="calc"))
    assert conn.noop is True
    assert conn.ready is False
    received: list[Any] = []
    errors: list[Exception] = []
    conn.on_message(lambda payload, bufs: received.append((payload, bufs)))
    conn.on_error(errors.append)
    conn.send('{"rpc":{}}', (b"abc",))
    await conn.close()
    await conn.close()
    assert received == []
    assert errors == []


class _FakeProxy:
    def __init__(self, fn: Any) -> None:
        self.fn = fn
        self.destroyed = False

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self.fn(*args, **kwargs)

    def destroy(self) -> None:
        self.destroyed = True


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


class _FakeChannel:
    def __init__(self) -> None:
        self.port1 = _FakePort()
        self.port2 = _FakePort()


class _FakeUint8Array:
    def __init__(self, data: Any) -> None:
        if isinstance(data, (bytes, bytearray)):
            raw = bytes(data)
        elif hasattr(data, "_raw"):
            raw = data._raw
        else:
            raw = bytes(data)
        self._raw = raw
        self.buffer = _FakeArrayBuffer(raw)
        self.byteOffset = 0
        self.byteLength = len(raw)
        self.length = len(raw)

    def to_bytes(self) -> bytes:
        return self._raw


class _FakeArrayBuffer:
    def __init__(self, raw: bytes) -> None:
        self._raw = raw
        self.byteLength = len(raw)

    def slice(self, start: int, end: int) -> _FakeArrayBuffer:
        return _FakeArrayBuffer(self._raw[start:end])


class _FakePyWorker:
    def __init__(self, script_url: str, *, type: str, config: Any) -> None:
        self.script_url = script_url
        self.worker_type = type
        self.config = config
        self.onerror: Any = None
        self.terminated = False
        self.posted: list[tuple[Any, Any]] = []
        self.ready: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self.ready.set_result(None)

    def postMessage(self, msg: Any, transfer: Any = None) -> None:
        self.posted.append((msg, transfer))

    def terminate(self) -> None:
        self.terminated = True


def _make_fake_browser(monkeypatch: pytest.MonkeyPatch):
    proxies: list[_FakeProxy] = []
    channels: list[_FakeChannel] = []
    workers: list[_FakePyWorker] = []

    def _create_proxy(fn: Any) -> _FakeProxy:
        p = _FakeProxy(fn)
        proxies.append(p)
        return p

    def _to_js(obj: Any, *, dict_converter: Any = None) -> Any:
        return obj

    def _new_channel() -> _FakeChannel:
        ch = _FakeChannel()
        channels.append(ch)
        return ch

    def _spawn_worker(script_url: str, *, type: str, config: Any) -> _FakePyWorker:
        w = _FakePyWorker(script_url, type=type, config=config)
        workers.append(w)
        return w

    py_cfg_el = SimpleNamespace(
        getAttribute=lambda name: (
            json.dumps(
                {
                    "interpreter": "/_pyscript/pyodide/pyodide.mjs",
                    "lockFileURL": "/_pyscript/pyodide/pyodide-lock.json",
                    "packages": ["/_webcompy-app-package/webcompy-0.1.0-py3-none-any.whl"],
                    "files": {"/_webcompy-app-package/webcompy.zip": "./_wc_fw/*"},
                }
            )
            if name == "config"
            else None
        )
    )

    fake_browser = SimpleNamespace(
        window=SimpleNamespace(
            location=SimpleNamespace(origin="https://example.test", href="https://example.test/app"),
            URL=SimpleNamespace(
                new=lambda rel, base: SimpleNamespace(
                    href=(f"https://example.test{rel}" if str(rel).startswith("/") else str(rel))
                )
            ),
        ),
        document=SimpleNamespace(
            querySelector=lambda sel: py_cfg_el if sel == 'script[type="py"][config]' else None,
        ),
        Object=SimpleNamespace(fromEntries=dict),
        MessageChannel=SimpleNamespace(new=_new_channel),
        Uint8Array=SimpleNamespace(new=_FakeUint8Array),
        pyscript=SimpleNamespace(
            PyWorker=_spawn_worker,
            ffi=SimpleNamespace(create_proxy=_create_proxy, to_js=_to_js),
        ),
    )

    import webcompy.ports._browser._worker as bw_mod

    monkeypatch.setattr(bw_mod, "ENVIRONMENT", "pyscript")
    monkeypatch.setattr(bw_mod, "_raw_browser", fake_browser)
    return bw_mod, proxies, channels, workers


@pytest.mark.asyncio
async def test_browser_worker_port_handshake_messaging_and_explicit_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, proxies, channels, workers = _make_fake_browser(monkeypatch)
    port = bw_mod.BrowserWorkerPort()

    loop = asyncio.get_running_loop()

    async def _send_ready_after_init() -> None:
        while not workers or not workers[0].posted:
            await asyncio.sleep(0)
        channels[0].port1.onmessage(SimpleNamespace(data=SimpleNamespace(type="__webcompy_ready__")))

    ready_task = loop.create_task(_send_ready_after_init())
    conn = await port.spawn(_FakeDescriptor(name="math", script="/workers/math.py"))
    await ready_task

    assert conn.ready is True
    assert conn.noop is False
    w = workers[0]
    ch = channels[0]
    assert w.script_url == "https://example.test/workers/math.py"
    assert w.config["sync_main_only"] is True
    assert w.config["interpreter"] == "https://example.test/_pyscript/pyodide/pyodide.mjs"
    assert w.config["files"] == {"https://example.test/_webcompy-app-package/webcompy.zip": "./_wc_fw/*"}
    assert w.posted[0][0] == {"type": "wc_init", "name": "math"}
    assert w.posted[0][1] == [ch.port2]
    assert ch.port1.started is True

    # Buffer message arriving before listener attachment is flushed cleanly on registration.
    ch.port1.onmessage(
        SimpleNamespace(
            data=SimpleNamespace(
                type="wc_rpc",
                payload='{"rpc":{"id":1}}',
                buffers=[_FakeArrayBuffer(b"xyz")],
            )
        )
    )
    delivered: list[tuple[str, tuple[bytes, ...]]] = []
    conn.on_message(lambda p, b: delivered.append((p, b)))
    assert delivered == [('{"rpc":{"id":1}}', (b"xyz",))]

    conn.send('{"rpc":{"id":2}}', (b"1234",))
    sent_msg, sent_transfer = ch.port1.posted[-1]
    assert sent_msg["type"] == "wc_rpc"
    assert sent_msg["payload"] == '{"rpc":{"id":2}}'
    assert len(sent_transfer) == 1
    assert sent_transfer[0]._raw == b"1234"

    await conn.close()
    assert conn.ready is False
    assert ch.port1.onmessage is None
    assert ch.port1.onmessageerror is None
    assert w.onerror is None
    assert ch.port1.closed is True
    assert w.terminated is True
    assert len(proxies) == 3
    assert all(p.destroyed for p in proxies)

    with pytest.raises(WebComPyException):
        conn.send("after-close")


@pytest.mark.asyncio
async def test_browser_worker_port_handshake_failure_destroys_proxies_and_terminates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, proxies, channels, workers = _make_fake_browser(monkeypatch)
    port = bw_mod.BrowserWorkerPort()

    loop = asyncio.get_running_loop()

    async def _trigger_error() -> None:
        while not workers or workers[0].onerror is None:
            await asyncio.sleep(0)
        workers[0].onerror(SimpleNamespace(message="worker boot failure"))

    err_task = loop.create_task(_trigger_error())

    with pytest.raises(WebComPyException, match="worker boot failure"):
        await port.spawn(_FakeDescriptor(name="broken", script="/workers/broken.py"))
    await err_task

    assert workers[0].terminated is True
    assert channels[0].port1.closed is True
    assert proxies == [] or all(p.destroyed for p in proxies)


@pytest.mark.asyncio
async def test_browser_worker_port_requires_script_url(monkeypatch: pytest.MonkeyPatch) -> None:
    bw_mod, _proxies, _channels, _workers = _make_fake_browser(monkeypatch)
    port = bw_mod.BrowserWorkerPort()

    with pytest.raises(WebComPyException, match="script URL"):
        await port.spawn(_FakeDescriptor(name="missing", script=None))


def test_worker_connection_minimal_documented_subclass_instantiates() -> None:
    class _MinimalConn(WorkerConnection):
        @property
        def ready(self) -> bool:
            return True

        def send(self, payload: str, buffers: Any = ()) -> None:
            return None

        def on_message(self, callback: Any) -> None:
            return None

        def on_error(self, callback: Any) -> None:
            return None

        async def close(self) -> None:
            return None

    conn = _MinimalConn()
    assert conn.noop is False
    assert conn.ready is True
    conn._close_sync()


@pytest.mark.asyncio
async def test_browser_worker_port_spawn_cancellation_cleans_up_resources_and_port2(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, proxies, channels, workers = _make_fake_browser(monkeypatch)
    orig_pyworker = bw_mod._raw_browser.pyscript.PyWorker

    def _pending_ready_worker(script_url: str, *, type: str, config: Any) -> _FakePyWorker:
        w = orig_pyworker(script_url, type=type, config=config)
        w.ready = asyncio.get_running_loop().create_future()
        return w

    bw_mod._raw_browser.pyscript.PyWorker = _pending_ready_worker
    port = bw_mod.BrowserWorkerPort()

    loop = asyncio.get_running_loop()
    spawn_task = loop.create_task(port.spawn(_FakeDescriptor(name="cancel-me", script="/workers/c.py")))
    await asyncio.sleep(0)
    assert workers and workers[0].posted == []
    spawn_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await spawn_task

    assert workers[0].terminated is True
    assert channels[0].port1.closed is True
    assert channels[0].port2.closed is True
    assert all(p.destroyed for p in proxies)


@pytest.mark.asyncio
async def test_browser_worker_port_onerror_during_pending_ready_fails_immediately_without_unretrieved_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, proxies, channels, workers = _make_fake_browser(monkeypatch)
    orig_pyworker = bw_mod._raw_browser.pyscript.PyWorker

    def _pending_ready_worker(script_url: str, *, type: str, config: Any) -> _FakePyWorker:
        w = orig_pyworker(script_url, type=type, config=config)
        w.ready = asyncio.get_running_loop().create_future()
        return w

    bw_mod._raw_browser.pyscript.PyWorker = _pending_ready_worker
    port = bw_mod.BrowserWorkerPort()

    loop = asyncio.get_running_loop()
    loop_errors: list[dict[str, Any]] = []
    prev_handler = loop.get_exception_handler()
    loop.set_exception_handler(lambda _loop, ctx: loop_errors.append(ctx))
    try:

        async def _trigger_error() -> None:
            while not workers or workers[0].onerror is None:
                await asyncio.sleep(0)
            workers[0].onerror(SimpleNamespace(message="boot syntax error"))

        err_task = loop.create_task(_trigger_error())
        with pytest.raises(WebComPyException, match="boot syntax error"):
            await asyncio.wait_for(
                port.spawn(_FakeDescriptor(name="syntax-broken", script="/workers/broken.py")),
                timeout=1.0,
            )
        await err_task

        assert workers[0].terminated is True
        assert channels[0].port1.closed is True
        assert channels[0].port2.closed is True
        assert all(p.destroyed for p in proxies)

        await asyncio.sleep(0)
        gc.collect()
        assert loop_errors == []
    finally:
        loop.set_exception_handler(prev_handler)


@pytest.mark.asyncio
async def test_browser_worker_port_ready_reject_after_onerror_retrieves_ready_future_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, _proxies, channels, workers = _make_fake_browser(monkeypatch)
    orig_pyworker = bw_mod._raw_browser.pyscript.PyWorker
    loop = asyncio.get_running_loop()
    loop_errors: list[dict[str, Any]] = []
    prev_handler = loop.get_exception_handler()
    loop.set_exception_handler(lambda _loop, ctx: loop_errors.append(ctx))
    try:
        # Scenario 1: worker_ready_future fails via onerror, then py_worker.ready rejects as well.
        def _pending_ready_worker(script_url: str, *, type: str, config: Any) -> _FakePyWorker:
            w = orig_pyworker(script_url, type=type, config=config)
            w.ready = loop.create_future()
            return w

        bw_mod._raw_browser.pyscript.PyWorker = _pending_ready_worker
        port = bw_mod.BrowserWorkerPort()

        async def _fail_both() -> None:
            while not workers or workers[0].onerror is None:
                await asyncio.sleep(0)
            workers[0].onerror(SimpleNamespace(message="boot crash"))
            workers[0].ready.set_exception(RuntimeError("ready rejected"))

        t1 = loop.create_task(_fail_both())
        with pytest.raises(WebComPyException, match="boot crash"):
            await port.spawn(_FakeDescriptor(name="reject-ready", script="/workers/r1.py"))
        await t1

        # Scenario 2: onerror sets ready_future exception before postMessage raises, so ready_future is unawaited.
        def _error_on_post_worker(script_url: str, *, type: str, config: Any) -> _FakePyWorker:
            w = orig_pyworker(script_url, type=type, config=config)

            def _failing_post(_msg: Any, _transfer: Any = None) -> None:
                w.onerror(SimpleNamespace(message="error during init post"))
                raise RuntimeError("postMessage failed")

            w.postMessage = _failing_post  # type: ignore[method-assign]
            return w

        bw_mod._raw_browser.pyscript.PyWorker = _error_on_post_worker
        port2 = bw_mod.BrowserWorkerPort()
        with pytest.raises(WebComPyException, match="postMessage failed"):
            await port2.spawn(_FakeDescriptor(name="post-fail", script="/workers/r2.py"))

        assert channels[1].port1.closed is True
        assert channels[1].port2.closed is True

        await asyncio.sleep(0)
        gc.collect()
        assert loop_errors == []
    finally:
        loop.set_exception_handler(prev_handler)


def _install_worker_meta(
    monkeypatch: pytest.MonkeyPatch,
    bw_mod: Any,
    meta_content: str | None,
    *,
    location_href: str | None = None,
) -> None:
    orig_query = bw_mod._raw_browser.document.querySelector
    meta_el = (
        None
        if meta_content is None
        else SimpleNamespace(getAttribute=lambda name: meta_content if name == "content" else None)
    )

    def _query(sel: str) -> Any:
        if sel == 'meta[name="webcompy-workers"]':
            return meta_el
        return orig_query(sel)

    monkeypatch.setattr(bw_mod._raw_browser.document, "querySelector", _query)
    if location_href is not None:
        monkeypatch.setattr(bw_mod._raw_browser.window.location, "href", location_href)


@pytest.mark.asyncio
async def test_browser_worker_port_resolves_omitted_and_empty_script_from_meta(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, _proxies, channels, workers = _make_fake_browser(monkeypatch)
    _install_worker_meta(
        monkeypatch,
        bw_mod,
        json.dumps({"math": "/sub/_webcompy-worker/math-1234abcd.py", "other": "/sub/_webcompy-worker/other-0000.py"}),
        location_href="https://example.test/sub/page",
    )
    port = bw_mod.BrowserWorkerPort()
    loop = asyncio.get_running_loop()

    async def _send_ready(idx: int) -> None:
        while len(workers) <= idx or not workers[idx].posted:
            await asyncio.sleep(0)
        channels[idx].port1.onmessage(SimpleNamespace(data=SimpleNamespace(type="__webcompy_ready__")))

    t1 = loop.create_task(_send_ready(0))
    conn1 = await port.spawn(_FakeDescriptor(name="math", script=None, entrypoint="worker_app.workers:worker"))
    await t1
    assert workers[0].script_url == "https://example.test/sub/_webcompy-worker/math-1234abcd.py"
    await conn1.close()

    t2 = loop.create_task(_send_ready(1))
    conn2 = await port.spawn(_FakeDescriptor(name="other", script="   ", entrypoint="worker_app.workers:other"))
    await t2
    assert workers[1].script_url == "https://example.test/sub/_webcompy-worker/other-0000.py"
    await conn2.close()


@pytest.mark.asyncio
async def test_browser_worker_port_explicit_script_overrides_meta(monkeypatch: pytest.MonkeyPatch) -> None:
    bw_mod, _proxies, channels, workers = _make_fake_browser(monkeypatch)
    _install_worker_meta(
        monkeypatch,
        bw_mod,
        json.dumps({"math": "/_webcompy-worker/math-1234abcd.py"}),
    )
    port = bw_mod.BrowserWorkerPort()
    loop = asyncio.get_running_loop()

    async def _send_ready() -> None:
        while not workers or not workers[0].posted:
            await asyncio.sleep(0)
        channels[0].port1.onmessage(SimpleNamespace(data=SimpleNamespace(type="__webcompy_ready__")))

    ready_task = loop.create_task(_send_ready())
    conn = await port.spawn(_FakeDescriptor(name="math", script="/custom/override.py"))
    await ready_task
    assert workers[0].script_url == "https://example.test/custom/override.py"
    await conn.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "meta_content",
    [
        None,
        "",
        "{invalid json",
        '["math"]',
        json.dumps({"other": "/_webcompy-worker/other-0000.py"}),
    ],
)
async def test_browser_worker_port_meta_resolution_errors_name_worker(
    monkeypatch: pytest.MonkeyPatch,
    meta_content: str | None,
) -> None:
    bw_mod, _proxies, _channels, _workers = _make_fake_browser(monkeypatch)
    _install_worker_meta(monkeypatch, bw_mod, meta_content)
    port = bw_mod.BrowserWorkerPort()

    with pytest.raises(WebComPyException, match="calc_worker"):
        await port.spawn(_FakeDescriptor(name="calc_worker", script=None))
