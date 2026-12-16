from __future__ import annotations

import asyncio
import importlib.util
import json
import subprocess
import sys
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx
import pytest

import webcompy_cli._browser_test_harness as harness_mod
import webcompy_testing.browser_runner._runner as runner_mod
from webcompy_cli._browser_probes import DualRunSweepResult, run_dualrun_sweep, write_dualrun_artifact
from webcompy_cli._browser_test_harness import (
    _HARNESS_MPY_WHEEL_FILENAME,
    build_mpy_config,
    create_harness_app,
    generate_harness_html,
    resolve_runtime_mode,
    worker_bootstrap_lines,
)
from webcompy_cli._pyodide_lock import get_pyodide_version
from webcompy_cli._wheel_builder import _MPY_PACKAGE_STUB_INIT
from webcompy_server._html import PYSCRIPT_VERSION, get_runtime_asset_prefix
from webcompy_testing.browser_runner import bootstrap_worker

BASE_URL = "http://127.0.0.1:8123/"


def _make_fake_port_pair():
    inbox_a: list[Any] = []
    inbox_b: list[Any] = []

    class _FakePort:
        def __init__(self, my_inbox: list[Any], peer_inbox: list[Any], peer_holder: list[Any]) -> None:
            self.onmessage: Any = None
            self.started = False
            self._my_inbox = my_inbox
            self._peer_inbox = peer_inbox
            self._peer_holder = peer_holder
            self._listeners: list[Any] = []

        def start(self) -> None:
            self.started = True

        def close(self) -> None:
            self.onmessage = None

        def addEventListener(self, event_type: str, listener: Any) -> None:
            if event_type == "message":
                self._listeners.append(listener)

        def removeEventListener(self, event_type: str, listener: Any) -> None:
            if event_type == "message" and listener in self._listeners:
                self._listeners.remove(listener)

        def postMessage(self, data: Any, _transfer: Any = None) -> None:
            peer = self._peer_holder[0]
            event = type("MsgEvent", (), {"data": data, "ports": []})()
            peer._my_inbox.append(event)
            if callable(peer.onmessage):
                peer.onmessage(event)
            for listener in list(peer._listeners):
                listener(event)

    holder_a: list[Any] = [None]
    holder_b: list[Any] = [None]
    port_a = _FakePort(inbox_a, inbox_b, holder_b)
    port_b = _FakePort(inbox_b, inbox_a, holder_a)
    holder_a[0] = port_a
    holder_b[0] = port_b
    return port_a, port_b


class TestResolveRuntimeModeAndConfigs:
    def test_resolve_runtime_mode_default_and_values(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.delenv("WEBCOMPY_BROWSER_RUNTIME_MODE", raising=False)
        assert resolve_runtime_mode() == "pyodide"

        monkeypatch.setenv("WEBCOMPY_BROWSER_RUNTIME_MODE", "micropython-worker")
        assert resolve_runtime_mode() == "micropython-worker"

        monkeypatch.setenv("WEBCOMPY_BROWSER_RUNTIME_MODE", "invalid")
        with pytest.raises(ValueError, match="Unsupported browser runtime mode"):
            resolve_runtime_mode()

    def test_build_mpy_config_wheel_mode(self):
        cfg = build_mpy_config(base_url=BASE_URL, supply_mode="wheel", pyscript_version="2026.7.3")
        assert cfg["interpreter"] == "http://127.0.0.1:8123/_webcompy-assets/2026.7.3/micropython/micropython.mjs"
        assert cfg["files"] == {
            f"http://127.0.0.1:8123/_webcompy-test/wheels/{_HARNESS_MPY_WHEEL_FILENAME}": "./*",
        }
        assert "packages" not in cfg

    def test_build_mpy_config_source_mode_mounts_only_mpy_renderer_and_stub(self):
        fw_files = {
            "webcompy": [
                "webcompy/__init__.py",
                "webcompy/app/_app.py",
                "webcompy/_mpy_renderer/__init__.py",
                "webcompy/_mpy_renderer/boot.py",
            ],
            "webcompy_server": ["webcompy_server/_html.py"],
        }
        cfg = build_mpy_config(
            base_url=BASE_URL,
            supply_mode="source",
            framework_files=fw_files,
            pyscript_version="2026.7.3",
        )
        assert cfg["files"] == {
            "http://127.0.0.1:8123/_webcompy-test/mpy-stub/__init__.py": "./webcompy/__init__.py",
            "http://127.0.0.1:8123/_webcompy-test/files/webcompy/webcompy/_mpy_renderer/__init__.py": "./webcompy/_mpy_renderer/__init__.py",
            "http://127.0.0.1:8123/_webcompy-test/files/webcompy/webcompy/_mpy_renderer/boot.py": "./webcompy/_mpy_renderer/boot.py",
        }

    def test_build_mpy_config_source_mode_requires_inventory(self):
        with pytest.raises(ValueError, match="framework_files"):
            build_mpy_config(base_url=BASE_URL, supply_mode="source")

    def test_worker_bootstrap_lines_modes(self):
        wheel_src = worker_bootstrap_lines("wheel")
        assert "_wc_src" not in wheel_src
        assert "from webcompy_testing.browser_runner import bootstrap_worker" in wheel_src
        assert "bootstrap_worker()" in wheel_src

        src_mode = worker_bootstrap_lines("source")
        assert 'sys.path.insert(0, "/home/pyodide/_wc_src")' in src_mode
        assert "bootstrap_worker()" in src_mode

    def test_generate_harness_html_hybrid_structure(self):
        py_cfg = {"packages": ["micropip"], "interpreter": "/x/pyodide.mjs"}
        mpy_cfg = {"files": {"/w/webcompy_mpy-0+harness.zip": "./*"}, "interpreter": "/x/micropython.mjs"}
        html_str = generate_harness_html(
            py_cfg,
            base_url=BASE_URL,
            source_mounted=False,
            pyscript_version="2026.7.3",
            runtime_mode="micropython-worker",
            mpy_config=mpy_cfg,
        )
        assert "__webcompy_test_console__" in html_str
        assert "window.__wcp_js_gate=" in html_str
        assert 'id="wc-harness-config"' in html_str
        assert '<script type="mpy" async config="' in html_str
        assert '<script type="py"' not in html_str


class TestCreateHarnessAppHybridRoutes:
    @pytest.mark.parametrize("supply_mode", ["wheel", "source"])
    def test_create_harness_app_hybrid_routes_and_conditional_download(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        supply_mode: str,
    ):
        repo_root = Path(__file__).resolve().parent.parent
        download_calls: list[dict[str, Any]] = []

        cache_root = tmp_path / "cache"
        rt_dir = cache_root / "runtime-assets" / PYSCRIPT_VERSION / "pyscript"
        (rt_dir / "micropython").mkdir(parents=True)
        (rt_dir / "pyodide").mkdir(parents=True)
        core_js = rt_dir / "core.js"
        core_css = rt_dir / "core.css"
        mpy_mjs = rt_dir / "micropython" / "micropython.mjs"
        mpy_wasm = rt_dir / "micropython" / "micropython.wasm"
        py_mjs = rt_dir / "pyodide" / "pyodide.mjs"
        core_js.write_text("export default {}", encoding="utf-8")
        core_css.write_text("body{}", encoding="utf-8")
        mpy_mjs.write_text("export default {}", encoding="utf-8")
        mpy_wasm.write_bytes(b"\x00asm")
        py_mjs.write_text("export default {}", encoding="utf-8")

        lock_path = cache_root / "pyodide-lock" / f"pyodide-lock-{get_pyodide_version(PYSCRIPT_VERSION)}.json"
        lock_path.parent.mkdir(parents=True)
        lock_path.write_text(json.dumps({"packages": {}}), encoding="utf-8")

        def _fake_download(pyodide_version: str, pyscript_version: str, cache_dir: Path, **kwargs: Any):
            download_calls.append({"kwargs": kwargs})
            assets: dict[str, tuple[Path, str]] = {
                "core.js": (core_js, "0" * 64),
                "core.css": (core_css, "1" * 64),
                "pyodide/pyodide.mjs": (py_mjs, "2" * 64),
            }
            if kwargs.get("include_micropython"):
                assets["micropython/micropython.mjs"] = (mpy_mjs, "3" * 64)
                assets["micropython/micropython.wasm"] = (mpy_wasm, "4" * 64)
            return assets

        monkeypatch.setattr(harness_mod, "download_runtime_assets", _fake_download)

        harness = create_harness_app(
            repo_root,
            cache_root,
            base_url=BASE_URL,
            supply_mode=supply_mode,  # type: ignore[arg-type]
            runtime_mode="micropython-worker",
        )
        assert harness.runtime_mode == "micropython-worker"
        assert download_calls[-1]["kwargs"] == {"include_micropython": True}
        assert _HARNESS_MPY_WHEEL_FILENAME not in harness.wheel_filenames

        prefix = get_runtime_asset_prefix(PYSCRIPT_VERSION)

        async def _verify() -> None:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=harness.asgi),
                base_url="http://127.0.0.1:8123",
            ) as client:
                page = await client.get("/testharness")
                assert page.status_code == 200
                assert '<meta name="webcompy-workers" content="' in page.text
                assert "__webcompy_executor__" in page.text
                assert "_wc_executor.py" in page.text
                assert '<script type="mpy" async config="' in page.text
                assert '<script type="py"' not in page.text

                worker_resp = await client.get("/_webcompy-test/app_worker.py")
                assert worker_resp.status_code == 200
                assert "bootstrap_worker()" in worker_resp.text

                exec_resp = await client.get("/_webcompy-worker/_wc_executor.py")
                assert exec_resp.status_code == 200
                assert "text/x-python" in exec_resp.headers["content-type"]
                assert "run_worker(executor_worker)" in exec_resp.text

                mjs_resp = await client.get(f"/{prefix}/micropython/micropython.mjs")
                assert mjs_resp.status_code == 200
                wasm_resp = await client.get(f"/{prefix}/micropython/micropython.wasm")
                assert wasm_resp.status_code == 200

                if supply_mode == "wheel":
                    mpy_zip = await client.get(f"/_webcompy-test/wheels/{_HARNESS_MPY_WHEEL_FILENAME}")
                    assert mpy_zip.status_code == 200
                    with zipfile.ZipFile(BytesIO(mpy_zip.content)) as zf:
                        names = set(zf.namelist())
                        assert "webcompy/__init__.py" in names
                        assert zf.read("webcompy/__init__.py") == _MPY_PACKAGE_STUB_INIT
                        assert "webcompy/_mpy_renderer/boot.py" in names
                else:
                    stub_resp = await client.get("/_webcompy-test/mpy-stub/__init__.py")
                    assert stub_resp.status_code == 200
                    assert stub_resp.content == _MPY_PACKAGE_STUB_INIT

        asyncio.run(_verify())


class TestWorkerRunnerAndPytestShim:
    def test_ensure_pytest_shim_activates_in_worker_emscripten(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(runner_mod, "IS_EMSCRIPTEN", True)
        monkeypatch.setattr(importlib.util, "find_spec", lambda _name: None)
        saved = sys.modules.pop("pytest", None)
        try:
            runner_mod._ensure_pytest_shim()
            assert "pytest" in sys.modules
            shim = sys.modules["pytest"]
            assert hasattr(shim, "mark")
            assert hasattr(shim.mark, "parametrize")
        finally:
            if saved is not None:
                sys.modules["pytest"] = saved
            else:
                sys.modules.pop("pytest", None)

    def test_bootstrap_worker_executes_run_one_and_evaluate(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        mod_file = tmp_path / "hybrid_worker_sample_test.py"
        mod_file.write_text(
            "def test_dom_mutation(app, dom_root):\n"
            "    from webcompy.di import inject\n"
            "    from webcompy.ports._keys import DOM_PORT_KEY\n"
            "    port = inject(DOM_PORT_KEY)\n"
            "    span = port.create_element('span')\n"
            "    span.setAttribute('data-ok', 'yes')\n"
            "    dom_root.appendChild(span)\n"
            "    print('worker-printed')\n",
            encoding="utf-8",
        )
        monkeypatch.syspath_prepend(str(tmp_path))

        fake_worker_global = type("FakeWorkerGlobal", (), {"onmessage": None})()
        fake_js = type("FakeJs", (), {"Object": type("Obj", (), {"fromEntries": staticmethod(dict)})()})()
        port_main, port_worker = _make_fake_port_pair()

        async def _fake_eval(code: str, globals: dict[str, Any] | None = None):
            return eval(code, globals)

        async def _drive() -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
            bootstrap_worker(worker_global=fake_worker_global, js_mod=fake_js, eval_fn=_fake_eval)

            received: list[dict[str, Any]] = []
            ready_ev = asyncio.Event()
            run_ev = asyncio.Event()
            eval_ev = asyncio.Event()

            def _on_main_msg(ev: Any) -> None:
                data = ev.data
                if not isinstance(data, dict):
                    return
                received.append(data)
                t = data.get("type")
                if t == "__webcompy_ready__":
                    ready_ev.set()
                elif t == "harness_result":
                    run_ev.set()
                elif t == "harness_eval_result":
                    eval_ev.set()

            port_main.onmessage = _on_main_msg
            assert callable(fake_worker_global.onmessage)
            init_ev = type("InitEvent", (), {"data": {"type": "wc_init", "name": "__app__"}, "ports": [port_worker]})()
            fake_worker_global.onmessage(init_ev)
            await ready_ev.wait()

            port_main.postMessage(
                {
                    "type": "harness_run_one",
                    "req_id": 1,
                    "test_id": "hybrid_worker_sample_test.py::test_dom_mutation",
                    "head_snapshot": [],
                    "snapshot": None,
                }
            )
            await run_ev.wait()

            port_main.postMessage(
                {
                    "type": "harness_evaluate",
                    "req_id": 2,
                    "code": "21 + 21",
                }
            )
            await eval_ev.wait()
            run_res = json.loads(next(m["payload"] for m in received if m.get("type") == "harness_result"))
            eval_res = json.loads(next(m["payload"] for m in received if m.get("type") == "harness_eval_result"))
            return received, run_res, eval_res

        received, run_res, eval_res = asyncio.run(_drive())
        patches = [m for m in received if m.get("type") == "patch"]
        assert any("data-ok" in p["jsonl"] for p in patches)
        assert run_res["status"] == "passed"
        assert "worker-printed" in run_res["stdout"]
        assert eval_res["result_repr"] == "42"
        assert eval_res["exc_type"] is None

    def test_bootstrap_worker_binds_xworker_on_main_module(self, monkeypatch: pytest.MonkeyPatch):
        fake_xw = type("FakeXWorker", (), {"onmessage": None})()
        fake_js = type("FakeJs", (), {"Object": type("Obj", (), {"fromEntries": staticmethod(dict)})()})()
        fake_main = type(sys)("__main__")

        monkeypatch.setattr(runner_mod, "IS_EMSCRIPTEN", True)
        monkeypatch.setattr(runner_mod, "IS_WORKER", True)
        monkeypatch.setattr(runner_mod, "_resolve_worker_xworker", lambda: fake_xw)
        monkeypatch.setitem(sys.modules, "__main__", fake_main)

        bootstrap_worker(
            js_mod=fake_js,
            to_js=lambda v, **_kw: v,
            create_proxy=lambda fn: fn,
        )

        assert getattr(fake_main, "xworker", None) is fake_xw
        assert callable(fake_xw.onmessage)


class TestDualRunRuntimeModeAndShell:
    def test_write_dualrun_artifact_and_sweep_include_runtime_mode(self, tmp_path: Path):
        res = DualRunSweepResult(eligible_count=1, runtime_mode="micropython-worker")
        path = write_dualrun_artifact(res, tmp_path / "artifacts")
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["runtime_mode"] == "micropython-worker"

        (tmp_path / "tests").mkdir()
        driver = type("Driver", (), {"run_one": lambda self, tid: json.dumps({"status": "passed"})})()
        sweep = run_dualrun_sweep(
            repo_root=tmp_path,
            driver=driver,
            artifacts_dir=tmp_path / "out",
            runtime_mode="micropython-worker",
        )
        assert sweep.runtime_mode == "micropython-worker"
        out_json = json.loads((tmp_path / "out" / "browser-dualrun.json").read_text(encoding="utf-8"))
        assert out_json["runtime_mode"] == "micropython-worker"

    def test_run_browser_tests_shell_validates_runtime_mode(self):
        script = Path(__file__).resolve().parent.parent / "scripts" / "run-browser-tests.sh"
        bad = subprocess.run(
            ["bash", str(script), "--runtime-mode", "invalid"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert bad.returncode != 0
        assert "invalid --runtime-mode" in bad.stderr

    def test_hybrid_harness_script_resets_patch_applier_and_brokers_peers(self):
        script = harness_mod._HARNESS_MPY_MAIN_SCRIPT
        assert "def _reset_applier():" in script
        assert "old.dispose()" in script
        assert "applier_ref[0] = _make_applier(snap_info)" in script
        assert "applier = applier_ref[0]" in script
        assert "_reset_applier()" in script
        assert 'if mtype == "wc_peer_request":' in script
        assert 'broker.handle_peer_request("__app__", "__app__", _send_worker, data)' in script
        assert 'if mtype == "wc_peer_release":' in script
        assert "broker.handle_peer_release(raw_lease)" in script
        assert 'broker.release_owner("__app__")' in script
        assert '"get_broker_stats"' in script
        assert "broker.dedicated_leases" in script
        assert 'gate.to_py_json(snap_ref[0]["head_snapshot"])' in script

    def test_create_harness_app_pyodide_serves_executor_worker_route(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        repo_root = Path(__file__).resolve().parent.parent
        cache_root = tmp_path / "cache"
        rt_dir = cache_root / "runtime-assets" / PYSCRIPT_VERSION / "pyscript"
        (rt_dir / "pyodide").mkdir(parents=True)
        core_js = rt_dir / "core.js"
        core_css = rt_dir / "core.css"
        py_mjs = rt_dir / "pyodide" / "pyodide.mjs"
        core_js.write_text("export default {}", encoding="utf-8")
        core_css.write_text("body{}", encoding="utf-8")
        py_mjs.write_text("export default {}", encoding="utf-8")

        lock_path = cache_root / "pyodide-lock" / f"pyodide-lock-{get_pyodide_version(PYSCRIPT_VERSION)}.json"
        lock_path.parent.mkdir(parents=True)
        lock_path.write_text(json.dumps({"packages": {}}), encoding="utf-8")

        monkeypatch.setattr(
            harness_mod,
            "download_runtime_assets",
            lambda *_args, **_kwargs: {
                "core.js": (core_js, "0" * 64),
                "core.css": (core_css, "1" * 64),
                "pyodide/pyodide.mjs": (py_mjs, "2" * 64),
            },
        )

        harness = create_harness_app(repo_root, cache_root, base_url=BASE_URL, supply_mode="source")

        async def _verify() -> None:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=harness.asgi),
                base_url="http://127.0.0.1:8123",
            ) as client:
                page = await client.get("/testharness")
                assert page.status_code == 200
                assert "__webcompy_executor__" in page.text
                exec_resp = await client.get("/_webcompy-worker/_wc_executor.py")
                assert exec_resp.status_code == 200
                assert "run_worker(executor_worker)" in exec_resp.text

        asyncio.run(_verify())
