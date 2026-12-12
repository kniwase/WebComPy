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
    def __init__(self, script_url: str, *, type: str, config: Any, version: str | None = None) -> None:
        self.script_url = script_url
        self.worker_type = type
        self.config = config
        self.version = version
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

    def _spawn_worker(script_url: str, *, type: str, config: Any, version: str | None = None) -> _FakePyWorker:
        w = _FakePyWorker(script_url, type=type, config=config, version=version)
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

    def _pending_ready_worker(script_url: str, *, type: str, config: Any, version: str | None = None) -> _FakePyWorker:
        w = orig_pyworker(script_url, type=type, config=config, version=version)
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

    def _pending_ready_worker(script_url: str, *, type: str, config: Any, version: str | None = None) -> _FakePyWorker:
        w = orig_pyworker(script_url, type=type, config=config, version=version)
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
        def _pending_ready_worker(
            script_url: str, *, type: str, config: Any, version: str | None = None
        ) -> _FakePyWorker:
            w = orig_pyworker(script_url, type=type, config=config, version=version)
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
        def _error_on_post_worker(
            script_url: str, *, type: str, config: Any, version: str | None = None
        ) -> _FakePyWorker:
            w = orig_pyworker(script_url, type=type, config=config, version=version)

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


def _install_page_elements(
    monkeypatch: pytest.MonkeyPatch,
    bw_mod: Any,
    *,
    py_config: str | None = None,
    has_py_config: bool = True,
    mpy_config: str | None = None,
    workers_meta: str | None = None,
    worker_configs_meta: str | None = None,
    location_href: str | None = None,
) -> None:
    def _make_el(attr_name: str, value: str | None) -> Any:
        if value is None:
            return None
        return SimpleNamespace(getAttribute=lambda name: value if name == attr_name else None)

    py_el = _make_el("config", py_config) if has_py_config else None
    mpy_el = _make_el("config", mpy_config)
    workers_el = _make_el("content", workers_meta)
    worker_configs_el = _make_el("content", worker_configs_meta)

    def _query(sel: str) -> Any:
        if sel == 'script[type="py"][config]':
            return py_el
        if sel == 'script[type="mpy"][config]':
            return mpy_el
        if sel == 'meta[name="webcompy-workers"]':
            return workers_el
        if sel == 'meta[name="webcompy-worker-configs"]':
            return worker_configs_el
        return None

    monkeypatch.setattr(bw_mod._raw_browser.document, "querySelector", _query)
    if location_href is not None:
        monkeypatch.setattr(bw_mod._raw_browser.window.location, "href", location_href)


async def _spawn_and_complete(
    port: Any,
    descriptor: Any,
    workers: list[_FakePyWorker],
    channels: list[_FakeChannel],
) -> tuple[Any, _FakePyWorker]:
    loop = asyncio.get_running_loop()
    idx = len(workers)

    async def _send_ready() -> None:
        while len(workers) <= idx or not workers[idx].posted:
            await asyncio.sleep(0)
        channels[idx].port1.onmessage(SimpleNamespace(data=SimpleNamespace(type="__webcompy_ready__")))

    ready_task = loop.create_task(_send_ready())
    conn = await port.spawn(descriptor)
    await ready_task
    return conn, workers[idx]


@pytest.mark.asyncio
async def test_browser_worker_port_merges_page_zip_config_with_worker_packages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    bw_mod, _proxies, channels, workers = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        py_config=json.dumps(
            {
                "interpreter": "/_pyscript/pyodide/pyodide.mjs",
                "lockFileURL": "/_pyscript/pyodide/pyodide-lock.json",
                "files": {"/_webcompy-app-package/app.zip": "./*"},
                "experimental_create_proxy": "auto",
            }
        ),
    )
    port = bw_mod.BrowserWorkerPort()
    worker_config_input: dict[str, Any] = {"packages": ["numpy"], "files": {"/extra.py": "./extra.py"}}
    worker = WebWorker("compute", script="/workers/compute.py", config=worker_config_input)

    conn, spawned = await _spawn_and_complete(port, worker, workers, channels)
    await conn.close()

    assert spawned.config == {
        "interpreter": "https://example.test/_pyscript/pyodide/pyodide.mjs",
        "lockFileURL": "https://example.test/_pyscript/pyodide/pyodide-lock.json",
        "files": {
            "https://example.test/_webcompy-app-package/app.zip": "./*",
            "https://example.test/extra.py": "./extra.py",
        },
        "packages": ["numpy"],
        "experimental_create_proxy": "auto",
        "sync_main_only": True,
    }
    assert worker_config_input == {"packages": ["numpy"], "files": {"/extra.py": "./extra.py"}}


@pytest.mark.asyncio
async def test_browser_worker_port_three_layer_merge_meta_and_explicit_overrides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    bw_mod, _proxies, channels, workers = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        py_config=json.dumps(
            {
                "interpreter": "/_pyscript/pyodide/pyodide.mjs",
                "lockFileURL": "/_pyscript/pyodide/pyodide-lock.json",
                "files": {
                    "/_webcompy-app-package/webcompy.zip": "./_wc_fw/*",
                    "/_webcompy-app-package/app.zip": "./_wc_app/*",
                },
                "js_modules": {
                    "main": {"/static/base.js": "baseMod"},
                    "worker": {"/static/page_w.js": "pageW"},
                },
            }
        ),
        worker_configs_meta=json.dumps(
            {
                "compute": {
                    "packages": ["numpy", "/_webcompy-assets/packages/numpy.whl"],
                    "files": {"/_webcompy-app-package/worker_compute_deps.zip": "./_wc_worker_deps/*"},
                    "lockFileURL": "/_pyscript/worker-lock.json",
                    "js_modules": {"worker": {"/static/meta_w.js": "metaW"}},
                },
                "other": {"packages": ["pandas"]},
            }
        ),
    )
    port = bw_mod.BrowserWorkerPort()
    worker = WebWorker(
        "compute",
        script="/workers/compute.py",
        config={
            "packages": [
                "https://example.test/_webcompy-assets/packages/numpy.whl",
                "//cdn.example.test/scipy.whl",
                "scipy",
            ],
            "files": {"/extra.py": "./extra.py"},
            "js_modules": {"worker": {"/static/override_w.js": "overrideW"}},
        },
    )

    conn, spawned = await _spawn_and_complete(port, worker, workers, channels)
    await conn.close()

    assert spawned.script_url == "https://example.test/workers/compute.py"
    assert spawned.config["interpreter"] == "https://example.test/_pyscript/pyodide/pyodide.mjs"
    assert spawned.config["lockFileURL"] == "https://example.test/_pyscript/worker-lock.json"
    assert spawned.config["files"] == {
        "https://example.test/_webcompy-app-package/webcompy.zip": "./_wc_fw/*",
        "https://example.test/_webcompy-app-package/app.zip": "./_wc_app/*",
        "https://example.test/_webcompy-app-package/worker_compute_deps.zip": "./_wc_worker_deps/*",
        "https://example.test/extra.py": "./extra.py",
    }
    assert spawned.config["packages"] == [
        "numpy",
        "https://example.test/_webcompy-assets/packages/numpy.whl",
        "//cdn.example.test/scipy.whl",
        "scipy",
    ]
    assert spawned.config["js_modules"] == {
        "main": {"https://example.test/static/base.js": "baseMod"},
        "worker": {
            "https://example.test/static/page_w.js": "pageW",
            "https://example.test/static/meta_w.js": "metaW",
            "https://example.test/static/override_w.js": "overrideW",
        },
    }


@pytest.mark.asyncio
async def test_browser_worker_port_omits_empty_packages_and_supports_none_unsetting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    bw_mod, _proxies, channels, workers = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        py_config=json.dumps(
            {
                "interpreter": "/_pyscript/pyodide/pyodide.mjs",
                "lockFileURL": "/_pyscript/pyodide/pyodide-lock.json",
                "files": {"/_webcompy-app-package/app.zip": "./*"},
                "packages": ["old-pkg"],
            }
        ),
        worker_configs_meta=json.dumps({"other": {"packages": ["scipy"]}}),
    )
    port = bw_mod.BrowserWorkerPort()
    worker = WebWorker(
        "zip-only",
        script="/workers/zip_only.py",
        config={"packages": None, "lockFileURL": None, "experimental_create_proxy": "auto"},
    )
    conn, spawned = await _spawn_and_complete(port, worker, workers, channels)
    await conn.close()

    assert "packages" not in spawned.config
    assert "lockFileURL" not in spawned.config
    assert spawned.config["files"] == {"https://example.test/_webcompy-app-package/app.zip": "./*"}

    _install_page_elements(
        monkeypatch,
        bw_mod,
        py_config=json.dumps({"interpreter": "/pyodide.mjs", "files": {"/app.zip": "./*"}}),
    )
    worker2 = WebWorker("empty-pkgs", script="/workers/empty.py", config={"packages": []})
    conn2, spawned2 = await _spawn_and_complete(port, worker2, workers, channels)
    await conn2.close()
    assert "packages" not in spawned2.config


@pytest.mark.asyncio
async def test_browser_worker_port_inherit_config_false_replaces_page_and_meta_but_keeps_script_resolution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    bw_mod, _proxies, channels, workers = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        py_config="{invalid page json",
        workers_meta=json.dumps({"isolated": "/_webcompy-worker/isolated-1234abcd.py"}),
        worker_configs_meta="{invalid meta json",
    )
    port = bw_mod.BrowserWorkerPort()
    worker = WebWorker(
        "isolated",
        entrypoint="app.workers:isolated",
        config={"files": {"/only.py": "./only.py"}, "packages": []},
        inherit_config=False,
    )

    conn, spawned = await _spawn_and_complete(port, worker, workers, channels)
    await conn.close()

    assert spawned.script_url == "https://example.test/_webcompy-worker/isolated-1234abcd.py"
    assert spawned.config == {
        "files": {"https://example.test/only.py": "./only.py"},
        "sync_main_only": True,
        "experimental_create_proxy": "auto",
    }

    worker_none_cfg = WebWorker("isolated", script="/custom.py", config=None, inherit_config=False)
    conn2, spawned2 = await _spawn_and_complete(port, worker_none_cfg, workers, channels)
    await conn2.close()
    assert spawned2.config == {
        "sync_main_only": True,
        "experimental_create_proxy": "auto",
    }


@pytest.mark.asyncio
async def test_browser_worker_port_absent_py_config_degrades_to_empty_base(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    bw_mod, _proxies, channels, workers = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        has_py_config=False,
        mpy_config=json.dumps({"files": {"/should_not_inherit.py": "./bad.py"}, "packages": ["bad-mpy-pkg"]}),
        worker_configs_meta=json.dumps(
            {
                "compute": {
                    "interpreter": "/_pyscript/pyodide/pyodide.mjs",
                    "files": {"/worker.zip": "./*"},
                }
            }
        ),
    )
    port = bw_mod.BrowserWorkerPort()
    worker = WebWorker("compute", script="/workers/compute.py", config={"packages": ["numpy"]})

    conn, spawned = await _spawn_and_complete(port, worker, workers, channels)
    await conn.close()

    assert spawned.config == {
        "interpreter": "https://example.test/_pyscript/pyodide/pyodide.mjs",
        "files": {"https://example.test/worker.zip": "./*"},
        "packages": ["numpy"],
        "sync_main_only": True,
        "experimental_create_proxy": "auto",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad_meta",
    [
        "{not-json",
        '["compute"]',
        json.dumps({"compute": None}),
        json.dumps({"compute": "invalid"}),
        json.dumps({"compute": ["numpy"]}),
    ],
)
async def test_browser_worker_port_malformed_worker_configs_meta_errors_name_worker(
    monkeypatch: pytest.MonkeyPatch,
    bad_meta: str,
) -> None:
    bw_mod, _proxies, _channels, _workers = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        has_py_config=False,
        worker_configs_meta=bad_meta,
    )
    port = bw_mod.BrowserWorkerPort()

    with pytest.raises(WebComPyException, match="compute"):
        await port.spawn(_FakeDescriptor(name="compute", script="/workers/compute.py"))


@pytest.mark.asyncio
async def test_browser_worker_port_validates_config_fields_and_descriptor_inherit_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, _proxies, channels, workers = _make_fake_browser(monkeypatch)
    port = bw_mod.BrowserWorkerPort()

    custom_descriptor = _FakeDescriptor(name="w", script="/w.py", config={"packages": ["numpy"]})
    conn, spawned = await _spawn_and_complete(port, custom_descriptor, workers, channels)
    await conn.close()
    assert spawned.config["files"] == {"https://example.test/_webcompy-app-package/webcompy.zip": "./_wc_fw/*"}
    assert spawned.config["packages"] == [
        "https://example.test/_webcompy-app-package/webcompy-0.1.0-py3-none-any.whl",
        "numpy",
    ]

    with pytest.raises(WebComPyException, match="packages"):
        await port.spawn(_FakeDescriptor(name="w", script="/w.py", config={"packages": "numpy"}))

    with pytest.raises(WebComPyException, match="files"):
        await port.spawn(_FakeDescriptor(name="w", script="/w.py", config={"files": ["bad"]}))

    bad_descriptor = SimpleNamespace(
        name="w",
        script="/w.py",
        entrypoint="",
        config=None,
        inherit_config="yes",
    )
    with pytest.raises(WebComPyException, match="inherit_config"):
        await port.spawn(bad_descriptor)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_browser_worker_port_handles_jsnull_query_selector_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    class _FakeJsNull:
        def __bool__(self) -> bool:
            return False

    fake_jsnull = _FakeJsNull()
    bw_mod, _proxies, channels, workers = _make_fake_browser(monkeypatch)
    monkeypatch.setattr(
        bw_mod._raw_browser.pyscript.ffi,
        "is_none",
        lambda obj: obj is None or obj is fake_jsnull,
        raising=False,
    )
    monkeypatch.setattr(bw_mod._raw_browser.document, "querySelector", lambda _sel: fake_jsnull)

    port = bw_mod.BrowserWorkerPort()
    worker = WebWorker("no-meta", script="/workers/no_meta.py", config={"packages": ["numpy"]})
    conn, spawned = await _spawn_and_complete(port, worker, workers, channels)
    await conn.close()
    assert spawned.config == {
        "packages": ["numpy"],
        "sync_main_only": True,
        "experimental_create_proxy": "auto",
    }

    with pytest.raises(WebComPyException, match="no-meta"):
        await port.spawn(WebWorker("no-meta", entrypoint="app.workers:no_meta"))


@pytest.mark.asyncio
async def test_browser_worker_port_layer_clearing_and_field_validation_edge_cases(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    bw_mod, _proxies, channels, workers = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        py_config=json.dumps(
            {
                "files": {
                    "/_webcompy-app-package/webcompy.zip": "./_wc_fw/*",
                    "/_webcompy-app-package/app.zip": "./*",
                },
                "js_modules": {
                    "main": {"/a.js": "modA", "/b.js": "modB"},
                    "worker": {"/w.js": "modW"},
                },
            }
        ),
        worker_configs_meta=json.dumps(
            {
                "clear-keys": {
                    "files": {"/_webcompy-app-package/app.zip": None},
                    "js_modules": {"main": {"/a.js": None}, "worker": {"/w.js": None}},
                },
                "clear-whole": {
                    "files": None,
                    "js_modules": None,
                },
            }
        ),
    )
    port = bw_mod.BrowserWorkerPort()

    w1 = WebWorker(
        "clear-keys",
        script="/workers/clear_keys.py",
        config={"js_modules": {"main": {"/c.js": "modC"}}},
    )
    conn1, spawned1 = await _spawn_and_complete(port, w1, workers, channels)
    await conn1.close()
    assert spawned1.config["files"] == {
        "https://example.test/_webcompy-app-package/webcompy.zip": "./_wc_fw/*",
    }
    assert spawned1.config["js_modules"] == {
        "main": {
            "https://example.test/b.js": "modB",
            "https://example.test/c.js": "modC",
        }
    }

    w2 = WebWorker("clear-whole", script="/workers/clear_whole.py")
    conn2, spawned2 = await _spawn_and_complete(port, w2, workers, channels)
    await conn2.close()
    assert "files" not in spawned2.config
    assert "js_modules" not in spawned2.config

    for bad_cfg in (
        {"interpreter": 123},
        {"lockFileURL": ["bad"]},
        {"js_modules": ["not-a-mapping"]},
        {"packages": bytearray(b"numpy")},
    ):
        with pytest.raises(WebComPyException):
            await port.spawn(WebWorker("bad-cfg", script="/w.py", config=bad_cfg))

    for bad_page_cfg in ("{invalid json", '["not-an-object"]'):
        _install_page_elements(monkeypatch, bw_mod, py_config=bad_page_cfg)
        with pytest.raises(WebComPyException):
            await port.spawn(WebWorker("bad-page", script="/w.py"))


@pytest.mark.asyncio
async def test_browser_worker_port_forwards_version_and_interpreter_to_pyworker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    bw_mod, _proxies, channels, workers = _make_fake_browser(monkeypatch)
    port = bw_mod.BrowserWorkerPort()

    _install_page_elements(
        monkeypatch,
        bw_mod,
        py_config=json.dumps(
            {
                "interpreter": "/sub/_webcompy-assets/2026.7.3/pyodide/pyodide.mjs",
                "lockFileURL": "/sub/_webcompy-assets/2026.7.3/pyodide/pyodide-lock.json",
            }
        ),
    )
    conn_interp, spawned_interp = await _spawn_and_complete(
        port,
        WebWorker("interp", script="/workers/i.py"),
        workers,
        channels,
    )
    await conn_interp.close()
    assert spawned_interp.version == "https://example.test/sub/_webcompy-assets/2026.7.3/pyodide/pyodide.mjs"

    conn_ver, spawned_ver = await _spawn_and_complete(
        port,
        WebWorker("ver", script="/workers/v.py", config={"version": "/custom/pyodide/pyodide.mjs"}),
        workers,
        channels,
    )
    await conn_ver.close()
    assert spawned_ver.version == "https://example.test/custom/pyodide/pyodide.mjs"

    conn_none, spawned_none = await _spawn_and_complete(
        port,
        WebWorker("bare", script="/workers/b.py", inherit_config=False),
        workers,
        channels,
    )
    await conn_none.close()
    assert spawned_none.version is None

    with pytest.raises(WebComPyException, match="version"):
        await port.spawn(WebWorker("bad-ver", script="/workers/bv.py", config={"version": 123}, inherit_config=False))


@pytest.mark.asyncio
async def test_peer_channel_request_default_hooks_and_server_port_bridge_noop() -> None:
    from webcompy.ports import PeerChannelRequest

    req = PeerChannelRequest(req_id=7, target="local-db", shared=False, entrypoint="app.db:worker")
    assert req.req_id == 7
    assert req.target == "local-db"
    assert req.shared is False
    assert req.inherit_config is True

    server_port = ServerWorkerPort()
    server_conn = await server_port.spawn(_FakeDescriptor(name="db"))
    server_conn.on_peer_request(lambda _req: None)
    server_conn.on_peer_release(lambda _lease: None)
    server_conn.reject_peer_request(7, "ignored")
    assert server_port.bridge_peer(server_conn, server_conn, req_id=7, lease_id="l1") is None

    class _BasePort(WorkerPort):
        async def spawn(self, worker: WorkerDescriptor) -> WorkerConnection:
            return server_conn

    with pytest.raises(NotImplementedError):
        _BasePort().bridge_peer(server_conn, server_conn, req_id=1)


@pytest.mark.asyncio
async def test_browser_worker_port_peer_brokering_and_bridge_peer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.ports import PeerChannelRequest

    bw_mod, _proxies, channels, workers = _make_fake_browser(monkeypatch)
    port = bw_mod.BrowserWorkerPort()

    caller_conn, _caller_w = await _spawn_and_complete(
        port, _FakeDescriptor(name="caller", script="/workers/caller.py"), workers, channels
    )
    target_conn, _target_w = await _spawn_and_complete(
        port, _FakeDescriptor(name="target", script="/workers/target.py"), workers, channels
    )
    caller_port = channels[0].port1
    target_port = channels[1].port1

    buffered_cfg = SimpleNamespace(to_py=lambda: {"packages": ["sqlite3"]})
    caller_port.onmessage(
        SimpleNamespace(
            data=SimpleNamespace(
                type="wc_peer_request",
                req_id=42,
                target="target",
                shared=False,
                script=None,
                entrypoint="app.target:worker",
                config=buffered_cfg,
                inherit_config=False,
            )
        )
    )
    caller_port.onmessage(SimpleNamespace(data=SimpleNamespace(type="wc_peer_release", lease_id="lease-99")))

    seen_requests: list[PeerChannelRequest] = []
    seen_releases: list[str] = []
    caller_conn.on_peer_request(seen_requests.append)
    caller_conn.on_peer_release(seen_releases.append)
    assert len(seen_requests) == 1
    assert seen_requests[0] == PeerChannelRequest(
        req_id=42,
        target="target",
        shared=False,
        script=None,
        entrypoint="app.target:worker",
        config={"packages": ["sqlite3"]},
        inherit_config=False,
    )
    assert seen_releases == ["lease-99"]

    port.bridge_peer(caller_conn, target_conn, req_id=42, lease_id="lease-99")
    bridged_channel = channels[2]
    assert target_port.posted[-1] == ({"type": "wc_peer_attach"}, [bridged_channel.port2])
    assert caller_port.posted[-1] == (
        {"type": "wc_peer_ready", "req_id": 42, "lease_id": "lease-99"},
        [bridged_channel.port1],
    )

    caller_conn.reject_peer_request(43, "target missing")
    assert caller_port.posted[-1] == ({"type": "wc_peer_error", "req_id": 43, "error": "target missing"}, None)

    orig_post = caller_port.postMessage
    caller_port.postMessage = lambda _msg, _tr=None: (_ for _ in ()).throw(RuntimeError("transfer boom"))  # type: ignore[method-assign]
    with pytest.raises(WebComPyException, match="transfer boom"):
        port.bridge_peer(caller_conn, target_conn, req_id=44, lease_id="lease-err")
    caller_port.postMessage = orig_post  # type: ignore[method-assign]
    assert channels[3].port1.posted == [({"type": "wc_peer_close"}, None)]
    assert channels[3].port1.closed is True
    assert channels[3].port2.closed is False

    orig_target_post = target_port.postMessage
    target_port.postMessage = lambda _msg, _tr=None: (_ for _ in ()).throw(RuntimeError("attach boom"))  # type: ignore[method-assign]
    with pytest.raises(WebComPyException, match="attach boom"):
        port.bridge_peer(caller_conn, target_conn, req_id=48, lease_id="lease-err-2")
    target_port.postMessage = orig_target_post  # type: ignore[method-assign]
    assert channels[4].port1.posted == []
    assert channels[4].port1.closed is True
    assert channels[4].port2.closed is True

    class _OtherConn(WorkerConnection):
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

    with pytest.raises(WebComPyException, match="BrowserWorkerConnection"):
        port.bridge_peer(_OtherConn(), target_conn, req_id=45)

    await caller_conn.close()
    caller_conn.reject_peer_request(46, "closed")
    with pytest.raises(WebComPyException, match="ready"):
        port.bridge_peer(caller_conn, target_conn, req_id=47)
    await target_conn.close()
