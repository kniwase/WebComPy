# browser-dualrun: skip
"""Tests for WorkerPort / WorkerConnection abstractions and browser/server provisions."""

from __future__ import annotations

import inspect
import json
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, cast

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
        cast("Any", WorkerPort)()  # type: ignore[abstract]
    with pytest.raises(TypeError):
        cast("Any", WorkerConnection)()  # type: ignore[abstract]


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


class _FakeJsWorker:
    def __init__(self) -> None:
        self.onerror: Any = None


class _FakeWorkerHandle:
    def __init__(self, options: dict[str, Any], port: _FakePort) -> None:
        self.options = options
        self.name = options.get("name", "")
        self.role = options.get("role", "compute")
        self.runtime = "pyodide"
        self.port = port
        self.worker = _FakeJsWorker()
        self.terminated = False

    def terminate(self) -> None:
        self.terminated = True


def _make_fake_browser(
    monkeypatch: pytest.MonkeyPatch,
    *,
    manifest: dict[str, Any] | None = None,
):
    import sys
    from types import ModuleType

    proxies: list[_FakeProxy] = []
    channels: list[_FakeChannel] = []
    handles: list[_FakeWorkerHandle] = []
    spawn_calls: list[dict[str, Any]] = []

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

    async def _spawn_worker(options: dict[str, Any]) -> _FakeWorkerHandle:
        spawn_calls.append(options)
        ch = _new_channel()
        handle = _FakeWorkerHandle(options, ch.port1)
        handles.append(handle)
        return handle

    default_manifest = manifest or {
        "schema_version": 2,
        "pyodide": {
            "index_url": "https://example.test/_webcompy-assets/314.0.3/pyodide/",
            "lockfile_url": "https://example.test/_webcompy-assets/314.0.3/pyodide/pyodide-lock.json",
            "packages": ["/_webcompy-app-package/webcompy-0.1.0-py3-none-any.whl"],
            "files": {"/_webcompy-app-package/webcompy.zip": "./_wc_fw"},
        },
        "workers": {"entries": {}},
    }
    manifest_el = SimpleNamespace(textContent=json.dumps(default_manifest))

    def _query(sel: str) -> Any:
        if sel == "#wc-manifest":
            return manifest_el
        return None

    js_mod = ModuleType("js")
    cast("Any", js_mod).Object = SimpleNamespace(fromEntries=dict)  # type: ignore[attr-defined]
    pyodide_mod = ModuleType("pyodide")
    ffi_mod = ModuleType("pyodide.ffi")
    cast("Any", ffi_mod).create_proxy = _create_proxy  # type: ignore[attr-defined]
    cast("Any", ffi_mod).to_js = _to_js  # type: ignore[attr-defined]
    cast("Any", ffi_mod).jsnull = None  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "js", js_mod)
    monkeypatch.setitem(sys.modules, "pyodide", pyodide_mod)
    monkeypatch.setitem(sys.modules, "pyodide.ffi", ffi_mod)

    worker_host = SimpleNamespace(spawn=_spawn_worker)
    host = SimpleNamespace(workerHost=worker_host)
    fake_browser = SimpleNamespace(
        globalThis=SimpleNamespace(__webcompy_host__=host),
        window=SimpleNamespace(
            location=SimpleNamespace(origin="https://example.test", href="https://example.test/app"),
            URL=SimpleNamespace(
                new=lambda rel, base: SimpleNamespace(
                    href=(f"https://example.test{rel}" if str(rel).startswith("/") else str(rel))
                )
            ),
        ),
        document=SimpleNamespace(querySelector=_query),
        Object=SimpleNamespace(fromEntries=dict),
        MessageChannel=SimpleNamespace(new=_new_channel),
        Uint8Array=SimpleNamespace(new=_FakeUint8Array),
        pyodide=SimpleNamespace(ffi=ffi_mod),
    )

    import webcompy.ports._browser._worker as bw_mod

    monkeypatch.setattr(bw_mod, "IS_BROWSER_MAIN", True)
    monkeypatch.setattr(bw_mod, "_raw_browser", fake_browser)
    return bw_mod, proxies, channels, handles, spawn_calls


def _install_page_elements(
    monkeypatch: pytest.MonkeyPatch,
    bw_mod: Any,
    *,
    manifest: dict[str, Any] | None = None,
    has_manifest: bool = True,
    workers_meta: str | None = None,
    worker_configs_meta: str | None = None,
    location_href: str | None = None,
) -> None:
    def _make_meta(value: str | None) -> Any:
        if value is None:
            return None
        return SimpleNamespace(getAttribute=lambda name: value if name == "content" else None)

    manifest_el = (
        None
        if not has_manifest
        else SimpleNamespace(
            textContent=json.dumps(
                manifest
                if manifest is not None
                else {
                    "schema_version": 2,
                    "pyodide": {"index_url": "https://example.test/_webcompy-assets/314.0.3/pyodide/"},
                    "workers": {"entries": {}},
                }
            )
        )
    )
    workers_el = _make_meta(workers_meta)
    worker_configs_el = _make_meta(worker_configs_meta)

    def _query(sel: str) -> Any:
        if sel == "#wc-manifest":
            return manifest_el
        if sel == 'meta[name="webcompy-workers"]':
            return workers_el
        if sel == 'meta[name="webcompy-worker-configs"]':
            return worker_configs_el
        return None

    monkeypatch.setattr(bw_mod._raw_browser.document, "querySelector", _query)
    if location_href is not None:
        monkeypatch.setattr(bw_mod._raw_browser.window.location, "href", location_href)


@pytest.mark.asyncio
async def test_browser_worker_port_handshake_messaging_and_explicit_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, proxies, channels, handles, spawn_calls = _make_fake_browser(monkeypatch)
    port = bw_mod.BrowserWorkerPort()

    conn = await port.spawn(_FakeDescriptor(name="math", script="/workers/math.py"))

    assert conn.ready is True
    assert conn.noop is False
    h = handles[0]
    ch = channels[0]
    assert spawn_calls[0] == {
        "name": "math",
        "role": "compute",
        "script_url": "https://example.test/workers/math.py",
    }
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
    assert h.worker.onerror is None
    assert ch.port1.closed is True
    assert h.terminated is True
    assert len(proxies) == 3
    assert all(p.destroyed for p in proxies)

    with pytest.raises(WebComPyException):
        conn.send("after-close")


@pytest.mark.asyncio
async def test_browser_worker_port_requires_worker_host(monkeypatch: pytest.MonkeyPatch) -> None:
    bw_mod, _proxies, _channels, _handles, _calls = _make_fake_browser(monkeypatch)
    monkeypatch.setattr(bw_mod._raw_browser, "globalThis", SimpleNamespace())
    port = bw_mod.BrowserWorkerPort()

    with pytest.raises(WebComPyException, match="workerHost"):
        await port.spawn(_FakeDescriptor(name="missing-host", script="/workers/a.py"))


@pytest.mark.asyncio
async def test_browser_worker_port_spawn_failure_propagates_as_webcompy_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, _proxies, _channels, _handles, _calls = _make_fake_browser(monkeypatch)

    async def _failing_spawn(_options: dict[str, Any]) -> Any:
        raise RuntimeError("worker boot failure")

    monkeypatch.setattr(bw_mod._raw_browser.globalThis.__webcompy_host__.workerHost, "spawn", _failing_spawn)
    port = bw_mod.BrowserWorkerPort()

    with pytest.raises(WebComPyException, match="worker boot failure"):
        await port.spawn(_FakeDescriptor(name="broken", script="/workers/broken.py"))


@pytest.mark.asyncio
async def test_browser_worker_port_handler_setup_failure_cleans_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, proxies, channels, handles, _calls = _make_fake_browser(monkeypatch)
    orig_spawn = bw_mod._raw_browser.globalThis.__webcompy_host__.workerHost.spawn

    async def _bad_port_spawn(options: dict[str, Any]) -> _FakeWorkerHandle:
        h = await orig_spawn(options)
        h.port.start = lambda: (_ for _ in ()).throw(RuntimeError("start boom"))  # type: ignore[method-assign]
        return h

    monkeypatch.setattr(bw_mod._raw_browser.globalThis.__webcompy_host__.workerHost, "spawn", _bad_port_spawn)
    port = bw_mod.BrowserWorkerPort()

    with pytest.raises(WebComPyException, match="start boom"):
        await port.spawn(_FakeDescriptor(name="bad-start", script="/workers/s.py"))

    assert handles[0].terminated is True
    assert channels[0].port1.closed is True
    assert handles[0].worker.onerror is None
    assert len(proxies) == 3
    assert all(p.destroyed for p in proxies)


@pytest.mark.asyncio
async def test_browser_worker_port_executor_role_and_error_delivery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, _proxies, channels, _handles, spawn_calls = _make_fake_browser(monkeypatch)
    port = bw_mod.BrowserWorkerPort()

    conn = await port.spawn(_FakeDescriptor(name="__webcompy_executor__", script=None, entrypoint=""))
    assert spawn_calls[0]["role"] == "executor"

    seen_errors: list[Exception] = []
    conn.on_error(seen_errors.append)
    channels[0].port1.onmessage(SimpleNamespace(data=SimpleNamespace(type="wc_error", error="exec boom")))
    assert len(seen_errors) == 1
    assert "exec boom" in str(seen_errors[0])
    assert conn.ready is False
    await conn.close()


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
async def test_browser_worker_port_omits_entrypoint_when_manifest_has_entry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, _proxies, _channels, _handles, spawn_calls = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        manifest={
            "schema_version": 2,
            "pyodide": {"index_url": "https://example.test/_webcompy-assets/314.0.3/pyodide/"},
            "workers": {
                "entries": {
                    "math": {"script_url": "/sub/_webcompy-worker/math-1234abcd.py", "role": "compute"},
                }
            },
        },
        location_href="https://example.test/sub/page",
    )
    port = bw_mod.BrowserWorkerPort()
    conn1 = await port.spawn(_FakeDescriptor(name="math", script=None, entrypoint="worker_app.workers:worker"))
    await conn1.close()
    assert "script_url" not in spawn_calls[0]
    assert "entrypoint" not in spawn_calls[0]

    conn2 = await port.spawn(_FakeDescriptor(name="dynamic", script="   ", entrypoint="worker_app.workers:dyn"))
    await conn2.close()
    assert spawn_calls[1]["entrypoint"] == "worker_app.workers:dyn"


@pytest.mark.asyncio
async def test_browser_worker_port_resolves_meta_and_explicit_script_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, _proxies, _channels, _handles, spawn_calls = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        workers_meta=json.dumps({"math": "/_webcompy-worker/math-1234abcd.py"}),
    )
    port = bw_mod.BrowserWorkerPort()

    conn1 = await port.spawn(_FakeDescriptor(name="math", script=None))
    await conn1.close()
    assert spawn_calls[0]["script_url"] == "https://example.test/_webcompy-worker/math-1234abcd.py"

    conn2 = await port.spawn(_FakeDescriptor(name="math", script="/custom/override.py"))
    await conn2.close()
    assert spawn_calls[1]["script_url"] == "https://example.test/custom/override.py"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "meta_content",
    [
        "",
        "{invalid json",
        '["math"]',
        json.dumps({"calc_worker": ""}),
    ],
)
async def test_browser_worker_port_meta_resolution_errors_name_worker(
    monkeypatch: pytest.MonkeyPatch,
    meta_content: str,
) -> None:
    bw_mod, _proxies, _channels, _handles, _calls = _make_fake_browser(monkeypatch)
    _install_page_elements(monkeypatch, bw_mod, workers_meta=meta_content)
    port = bw_mod.BrowserWorkerPort()

    with pytest.raises(WebComPyException, match="calc_worker"):
        await port.spawn(_FakeDescriptor(name="calc_worker", script=None))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("manifest", "workers_meta"),
    [
        (None, None),
        (
            {
                "schema_version": 2,
                "pyodide": {"index_url": "https://example.test/_webcompy-assets/314.0.3/pyodide/"},
                "workers": {"entries": {}},
            },
            None,
        ),
        (
            {
                "schema_version": 2,
                "pyodide": {"index_url": "https://example.test/_webcompy-assets/314.0.3/pyodide/"},
                "workers": {"entries": {"orphan_worker": {"role": "compute"}}},
            },
            None,
        ),
        (None, json.dumps({"other_worker": "/_webcompy-worker/other.py"})),
    ],
)
async def test_browser_worker_port_fails_fast_when_compute_worker_lacks_script_entrypoint_and_manifest(
    monkeypatch: pytest.MonkeyPatch,
    manifest: dict[str, object] | None,
    workers_meta: str | None,
) -> None:
    bw_mod, _proxies, _channels, _handles, spawn_calls = _make_fake_browser(monkeypatch)
    _install_page_elements(monkeypatch, bw_mod, manifest=manifest, workers_meta=workers_meta)
    port = bw_mod.BrowserWorkerPort()

    with pytest.raises(WebComPyException, match="orphan_worker"):
        await port.spawn(_FakeDescriptor(name="orphan_worker", script=None, entrypoint=""))

    assert spawn_calls == []


@pytest.mark.asyncio
async def test_browser_worker_port_merges_meta_and_explicit_config_layers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    bw_mod, _proxies, _channels, _handles, spawn_calls = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        worker_configs_meta=json.dumps(
            {
                "compute": {
                    "interpreter": "/_webcompy-assets/314.0.3/pyodide/pyodide.mjs",
                    "packages": ["numpy", "/_webcompy-assets/packages/numpy.whl"],
                    "files": {"/_webcompy-app-package/worker_compute_deps.zip": "./_wc_worker_deps/*"},
                    "lockFileURL": "/_webcompy-assets/worker-lock.json",
                    "js_modules": {"/static/meta_w.js": "metaW"},
                }
            }
        ),
    )
    port = bw_mod.BrowserWorkerPort()
    worker_input: dict[str, Any] = {
        "packages": ["https://example.test/_webcompy-assets/packages/numpy.whl", "scipy"],
        "files": {"/extra.py": "./extra.py"},
        "js_modules": {"/static/override_w.js": "overrideW"},
    }
    worker = WebWorker("compute", script="/workers/compute.py", config=worker_input)

    conn = await port.spawn(worker)
    await conn.close()

    cfg = spawn_calls[0]["config"]
    assert cfg["index_url"] == "https://example.test/_webcompy-assets/314.0.3/pyodide/"
    assert cfg["interpreter"] == "https://example.test/_webcompy-assets/314.0.3/pyodide/pyodide.mjs"
    assert cfg["lockFileURL"] == "https://example.test/_webcompy-assets/worker-lock.json"
    assert cfg["files"] == {
        "https://example.test/_webcompy-app-package/worker_compute_deps.zip": "./_wc_worker_deps/*",
        "https://example.test/extra.py": "./extra.py",
    }
    assert cfg["packages"] == [
        "numpy",
        "https://example.test/_webcompy-assets/packages/numpy.whl",
        "scipy",
    ]
    assert cfg["js_modules"] == {
        "https://example.test/static/meta_w.js": "metaW",
        "https://example.test/static/override_w.js": "overrideW",
    }
    assert "sync_main_only" not in cfg
    assert "experimental_create_proxy" not in cfg
    assert worker_input["packages"] == ["https://example.test/_webcompy-assets/packages/numpy.whl", "scipy"]


@pytest.mark.asyncio
async def test_browser_worker_port_preserves_lockfile_none_clearing_and_empty_packages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    bw_mod, _proxies, _channels, _handles, spawn_calls = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        worker_configs_meta=json.dumps({"zip-only": {"lockFileURL": "/old-lock.json"}}),
    )
    port = bw_mod.BrowserWorkerPort()

    worker = WebWorker(
        "zip-only",
        script="/workers/zip_only.py",
        config={"packages": None, "lockFileURL": None},
    )
    conn = await port.spawn(worker)
    await conn.close()
    assert spawn_calls[0]["config"]["packages"] is None
    assert "lockFileURL" not in spawn_calls[0]["config"]
    assert spawn_calls[0]["config"]["lockfile_url"] is None
    assert "sync_main_only" not in spawn_calls[0]["config"]
    assert "experimental_create_proxy" not in spawn_calls[0]["config"]

    worker2 = WebWorker("empty-pkgs", script="/workers/empty.py", config={"packages": []})
    conn2 = await port.spawn(worker2)
    await conn2.close()
    assert "packages" not in spawn_calls[1]["config"]


@pytest.mark.asyncio
async def test_browser_worker_port_preserves_file_js_module_tombstones_and_interpreter_precedence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    bw_mod, _proxies, _channels, _handles, spawn_calls = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        worker_configs_meta=json.dumps(
            {
                "override": {
                    "index_url": "/old/pyodide/",
                    "files": {"/old.zip": "./old", "/keep.py": "./keep.py"},
                    "js_modules": {"/old.js": "oldMod", "/keep.js": "keepMod"},
                },
                "clear-all": {
                    "files": {"/a.zip": "./a"},
                    "js_modules": {"/a.js": "a"},
                },
            }
        ),
    )
    port = bw_mod.BrowserWorkerPort()

    worker = WebWorker(
        "override",
        script="/workers/override.py",
        config={
            "interpreter": "/new/pyodide/pyodide.mjs",
            "files": {"/old.zip": None, "/new.py": "./new.py"},
            "js_modules": {"/old.js": None},
        },
    )
    conn = await port.spawn(worker)
    await conn.close()
    cfg = spawn_calls[0]["config"]
    assert cfg["index_url"] == "https://example.test/new/pyodide/"
    assert cfg["files"] == {
        "https://example.test/keep.py": "./keep.py",
        "https://example.test/new.py": "./new.py",
        "https://example.test/old.zip": None,
    }
    assert cfg["js_modules"] == {
        "https://example.test/keep.js": "keepMod",
        "https://example.test/old.js": None,
    }

    worker_clear = WebWorker(
        "clear-all",
        script="/workers/clear.py",
        config={"files": None, "js_modules": None},
    )
    conn2 = await port.spawn(worker_clear)
    await conn2.close()
    cfg2 = spawn_calls[1]["config"]
    assert cfg2["files"] is None
    assert cfg2["js_modules"] is None


@pytest.mark.asyncio
async def test_browser_worker_port_preserves_reset_fields_after_none_clear(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    bw_mod, _proxies, _channels, _handles, spawn_calls = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        worker_configs_meta=json.dumps(
            {
                "replace-all": {
                    "packages": None,
                    "files": None,
                    "js_modules": None,
                },
                "empty-after-clear": {
                    "packages": None,
                    "files": None,
                    "js_modules": None,
                },
            }
        ),
    )
    port = bw_mod.BrowserWorkerPort()

    worker_replace = WebWorker(
        "replace-all",
        script="/workers/replace.py",
        config={
            "packages": ["scipy"],
            "files": {"/extra.py": "./extra.py", "/dropped.py": None},
            "js_modules": {"/extra.js": "extraMod", "/dropped.js": None},
        },
    )
    conn = await port.spawn(worker_replace)
    await conn.close()
    assert spawn_calls[0]["reset_fields"] == ["packages", "files", "js_modules"]
    cfg = spawn_calls[0]["config"]
    assert cfg["packages"] == ["scipy"]
    assert cfg["files"] == {"https://example.test/extra.py": "./extra.py"}
    assert cfg["js_modules"] == {"https://example.test/extra.js": "extraMod"}

    worker_empty = WebWorker(
        "empty-after-clear",
        script="/workers/empty.py",
        config={
            "packages": [],
            "files": {},
            "js_modules": {},
        },
    )
    conn2 = await port.spawn(worker_empty)
    await conn2.close()
    assert "reset_fields" not in spawn_calls[1]
    cfg2 = spawn_calls[1]["config"]
    assert cfg2["packages"] is None
    assert cfg2["files"] is None
    assert cfg2["js_modules"] is None


@pytest.mark.asyncio
async def test_browser_worker_port_normalizes_each_config_layer_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    bw_mod, _proxies, _channels, _handles, _spawn_calls = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        worker_configs_meta=json.dumps({"once": {"packages": ["numpy"]}}),
    )
    original_normalize = bw_mod._normalize_config_layer
    calls: list[dict[str, object]] = []

    def _counting_normalize(raw: object, origin: str, *, worker_name: str = "") -> dict[str, object]:
        calls.append({"raw": raw, "origin": origin, "worker_name": worker_name})
        return original_normalize(raw, origin, worker_name=worker_name)

    monkeypatch.setattr(bw_mod, "_normalize_config_layer", _counting_normalize)
    port = bw_mod.BrowserWorkerPort()

    worker = WebWorker("once", script="/workers/once.py", config={"packages": ["scipy"]})
    conn = await port.spawn(worker)
    await conn.close()
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_browser_worker_port_inherit_config_false_builds_isolated_pyodide_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from webcompy.worker import WebWorker

    bw_mod, _proxies, _channels, _handles, spawn_calls = _make_fake_browser(monkeypatch)
    _install_page_elements(
        monkeypatch,
        bw_mod,
        manifest={
            "schema_version": 2,
            "pyodide": {"index_url": "https://example.test/sub/_webcompy-assets/314.0.3/pyodide/"},
            "workers": {"entries": {"isolated": {"script_url": "/_webcompy-worker/isolated-1234abcd.py"}}},
        },
        worker_configs_meta="{invalid meta json",
    )
    port = bw_mod.BrowserWorkerPort()

    worker = WebWorker(
        "isolated",
        entrypoint="app.workers:isolated",
        config={"files": {"/only.py": "./only.py"}, "packages": []},
        inherit_config=False,
    )
    conn = await port.spawn(worker)
    await conn.close()
    assert "config" not in spawn_calls[0]
    assert spawn_calls[0]["pyodide"] == {
        "index_url": "https://example.test/sub/_webcompy-assets/314.0.3/pyodide/",
        "files": {"https://example.test/only.py": "./only.py"},
    }

    worker_interp = WebWorker(
        "isolated-interp",
        script="/custom.py",
        config={
            "interpreter": "/custom/pyodide/pyodide.mjs",
            "lockfile_url": "/custom/pyodide-lock.json",
            "packages": ["micropip"],
            "files": {"/app.zip": "./_wc_app/*"},
            "js_modules": {"/m.js": "mod", "/drop.js": None},
        },
        inherit_config=False,
    )
    conn2 = await port.spawn(worker_interp)
    await conn2.close()
    assert spawn_calls[1]["pyodide"] == {
        "index_url": "https://example.test/custom/pyodide/",
        "lockfile_url": "https://example.test/custom/pyodide-lock.json",
        "packages": ["micropip"],
        "files": {"https://example.test/app.zip": "./_wc_app"},
        "js_modules": {"https://example.test/m.js": "mod"},
    }

    worker_bare = WebWorker("bare", script="/bare.py", config=None, inherit_config=False)
    conn3 = await port.spawn(worker_bare)
    await conn3.close()
    assert spawn_calls[2]["pyodide"] == {
        "index_url": "https://example.test/sub/_webcompy-assets/314.0.3/pyodide/",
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
    bw_mod, _proxies, _channels, _handles, _calls = _make_fake_browser(monkeypatch)
    _install_page_elements(monkeypatch, bw_mod, worker_configs_meta=bad_meta)
    port = bw_mod.BrowserWorkerPort()

    with pytest.raises(WebComPyException, match="compute"):
        await port.spawn(_FakeDescriptor(name="compute", script="/workers/compute.py"))


@pytest.mark.asyncio
async def test_browser_worker_port_validates_config_fields_and_descriptor_inherit_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bw_mod, _proxies, _channels, _handles, _calls = _make_fake_browser(monkeypatch)
    port = bw_mod.BrowserWorkerPort()

    with pytest.raises(WebComPyException, match="packages"):
        await port.spawn(_FakeDescriptor(name="w", script="/w.py", config={"packages": "numpy"}))

    with pytest.raises(WebComPyException, match="files"):
        await port.spawn(_FakeDescriptor(name="w", script="/w.py", config={"files": ["bad"]}))

    for bad_cfg in (
        {"interpreter": 123},
        {"lockFileURL": ["bad"]},
        {"js_modules": ["not-a-mapping"]},
        {"js_modules": {"worker": {"/static/meta_w.js": "metaW"}}},
        {"js_modules": {"/m.js": 123}},
        {"js_modules": {"/m.js": ["mod"]}},
        {"js_modules": {"/m.js": True}},
        {"packages": bytearray(b"numpy")},
    ):
        with pytest.raises(WebComPyException, match="bad-cfg"):
            await port.spawn(_FakeDescriptor(name="bad-cfg", script="/w.py", config=bad_cfg))

    with pytest.raises(WebComPyException, match="bad-iso"):
        await port.spawn(
            SimpleNamespace(
                name="bad-iso",
                script="/w.py",
                entrypoint="",
                config={"js_modules": {"worker": {"/a.js": "modA"}}},
                inherit_config=False,
            )  # type: ignore[arg-type]
        )

    _install_page_elements(
        monkeypatch,
        bw_mod,
        worker_configs_meta=json.dumps({"bad-meta-js": {"js_modules": {"worker": {"/a.js": "modA"}}}}),
    )
    with pytest.raises(WebComPyException, match="bad-meta-js"):
        await port.spawn(_FakeDescriptor(name="bad-meta-js", script="/w.py"))
    _install_page_elements(monkeypatch, bw_mod)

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
    bw_mod, _proxies, _channels, _handles, spawn_calls = _make_fake_browser(monkeypatch)
    monkeypatch.setattr(bw_mod, "is_js_none", lambda obj: obj is None or obj is fake_jsnull)
    monkeypatch.setattr(bw_mod._raw_browser.document, "querySelector", lambda _sel: fake_jsnull)

    port = bw_mod.BrowserWorkerPort()
    worker = WebWorker("no-meta", script="/workers/no_meta.py", config={"packages": ["numpy"]})
    conn = await port.spawn(worker)
    await conn.close()
    assert spawn_calls[0]["config"] == {"packages": ["numpy"]}
    assert "sync_main_only" not in spawn_calls[0]["config"]
    assert "experimental_create_proxy" not in spawn_calls[0]["config"]

    conn2 = await port.spawn(WebWorker("no-meta", entrypoint="app.workers:no_meta"))
    await conn2.close()
    assert spawn_calls[1]["entrypoint"] == "app.workers:no_meta"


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

    bw_mod, _proxies, channels, _handles, _calls = _make_fake_browser(monkeypatch)
    port = bw_mod.BrowserWorkerPort()

    caller_conn = await port.spawn(_FakeDescriptor(name="caller", script="/workers/caller.py"))
    target_conn = await port.spawn(_FakeDescriptor(name="target", script="/workers/target.py"))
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


def test_build_inherited_worker_config_collapse_and_tombstones() -> None:
    from webcompy.ports._browser._worker import _build_inherited_worker_config

    cfg_restored, resets_restored = _build_inherited_worker_config(
        [
            {
                "lockFileURL": None,
                "packages": None,
                "files": {"/a.py": None, "/b.py": "./b.py"},
                "js_modules": {"/m1.js": None, "/m2.js": "m2"},
            },
            {
                "interpreter": "/rt/pyodide/pyodide.mjs",
                "lockfile_url": "/new-lock.json",
                "packages": ["scipy"],
                "files": {"/a.py": "./a.py"},
                "js_modules": {"/m1.js": "m1"},
            },
        ],
        "https://example.test",
        worker_name="helper-test",
    )
    assert resets_restored == ["packages"]
    assert cfg_restored["index_url"] == "https://example.test/rt/pyodide/"
    assert cfg_restored["lockfile_url"] == "https://example.test/new-lock.json"
    assert cfg_restored["packages"] == ["scipy"]
    assert cfg_restored["files"] == {
        "https://example.test/b.py": "./b.py",
        "https://example.test/a.py": "./a.py",
    }
    assert cfg_restored["js_modules"] == {
        "https://example.test/m2.js": "m2",
        "https://example.test/m1.js": "m1",
    }

    cfg_tombstone_only, resets_tombstone = _build_inherited_worker_config(
        [{"files": {"/drop.py": None}, "js_modules": {"/drop.js": None}}],
        "https://example.test",
    )
    assert resets_tombstone == []
    assert cfg_tombstone_only["files"] == {"https://example.test/drop.py": None}
    assert cfg_tombstone_only["js_modules"] == {"https://example.test/drop.js": None}

    cfg_cleared_empty, resets_cleared_empty = _build_inherited_worker_config(
        [
            {"packages": None, "files": None, "js_modules": None},
            {"packages": [], "files": {}, "js_modules": {}},
        ],
        "https://example.test",
    )
    assert resets_cleared_empty == []
    assert cfg_cleared_empty["packages"] is None
    assert cfg_cleared_empty["files"] is None
    assert cfg_cleared_empty["js_modules"] is None
