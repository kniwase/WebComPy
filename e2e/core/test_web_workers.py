from __future__ import annotations

import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer

import pytest
from conftest import _maybe_local_runtime_args, _QuietHandler, _wait_for_pyscript_init
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e

PROJECT_ROOT = pathlib.Path(__file__).parent.parent.parent
E2E_DIR = pathlib.Path(__file__).parent


def _resolve_worker_tmp_dir() -> pathlib.Path:
    env_dir = os.environ.get("E2E_TMP_DIR")
    if env_dir:
        return pathlib.Path(env_dir) / f"web-workers-{os.getpid()}"
    return PROJECT_ROOT / ".tmp" / f"e2e-web-workers-{os.getpid()}"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _e2e_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(E2E_DIR) + os.pathsep + env.get("PYTHONPATH", "")
    return env


def _stop_proc(proc: subprocess.Popen[str]) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def _start_prod_server(
    port: int,
    log_dir: pathlib.Path,
    runtime_args: list[str] | None = None,
) -> subprocess.Popen[str]:
    log_path = log_dir / f"worker-prod-{port}.log"
    log_file = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [
            "uv",
            "run",
            "--project",
            str(PROJECT_ROOT),
            "python",
            "-m",
            "webcompy",
            "start",
            "--config",
            "worker_config",
            "--port",
            str(port),
            *(runtime_args or []),
        ],
        cwd=str(E2E_DIR),
        env=_e2e_env(),
        stdout=log_file,
        stderr=subprocess.STDOUT,
        text=True,
    )
    for _ in range(120):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
                if resp.status == 200:
                    log_file.close()
                    return proc
        except Exception:
            if proc.poll() is not None:
                log_file.close()
                pytest.fail(f"Prod worker server exited prematurely:\n{log_path.read_text(encoding='utf-8')}")
            time.sleep(0.5)
    log_file.close()
    _stop_proc(proc)
    pytest.fail(f"Prod worker server failed to start:\n{log_path.read_text(encoding='utf-8')}")


def _start_prebuilt_server(prebuilt_dir: pathlib.Path, port: int, log_dir: pathlib.Path) -> subprocess.Popen[str]:
    log_path = log_dir / f"worker-prebuilt-{port}.log"
    code = (
        "import uvicorn; "
        "import worker_app.app as app_mod; "
        "from webcompy_server import create_prebuilt_asgi_app; "
        f"asgi = create_prebuilt_asgi_app(app_mod.app, {str(prebuilt_dir)!r}); "
        f"uvicorn.run(asgi, host='127.0.0.1', port={port}, log_level='warning')"
    )
    log_file = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        ["uv", "run", "--project", str(PROJECT_ROOT), "python", "-c", code],
        cwd=str(E2E_DIR),
        env=_e2e_env(),
        stdout=log_file,
        stderr=subprocess.STDOUT,
        text=True,
    )
    for _ in range(90):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=2) as resp:
                if resp.status == 200:
                    log_file.close()
                    return proc
        except Exception:
            if proc.poll() is not None:
                log_file.close()
                pytest.fail(f"Prebuilt worker server exited prematurely:\n{log_path.read_text(encoding='utf-8')}")
            time.sleep(0.5)
    log_file.close()
    _stop_proc(proc)
    pytest.fail(f"Prebuilt worker server failed to start:\n{log_path.read_text(encoding='utf-8')}")


def _verify_worker_page(
    page: Page,
    base_url: str,
    console_messages: list,
    *,
    expect_utf8_charset: bool,
) -> None:
    page_errors: list[str] = []

    def _on_page_error(err) -> None:
        page_errors.append(str(err))

    page.on("pageerror", _on_page_error)
    try:
        page.goto(base_url)
        _wait_for_pyscript_init(page, console_messages)

        assert page.evaluate("window.crossOriginIsolated") is False

        manifest = json.loads(page.locator("#wc-manifest").text_content() or "{}")
        entries = manifest["workers"]["entries"]
        assert "math" in entries
        worker_script_url = entries["math"]["script_url"]
        assert worker_script_url.startswith("/_webcompy-worker/math-")
        assert worker_script_url.endswith(".py")

        assert entries["__webcompy_executor__"] == {"role": "executor"}
        assert page.locator('meta[name="webcompy-workers"]').count() == 0

        script_resp = page.request.get(f"{base_url.rstrip('/')}{worker_script_url}")
        assert script_resp.status == 200
        content_type = script_resp.headers.get("content-type", "").lower()
        assert "text/x-python" in content_type
        if expect_utf8_charset:
            assert content_type == "text/x-python; charset=utf-8"

        page.click('[data-testid="run-worker-tests"]')
        expect(page.locator('[data-testid="status"]')).to_have_text("done", timeout=60_000)
        expect(page.locator('[data-testid="error"]')).to_have_text("")
        expect(page.locator('[data-testid="unary-result"]')).to_have_text("42")
        expect(page.locator('[data-testid="binary-result"]')).to_have_text("ok:done:dcba:HELLO:True")
        expect(page.locator('[data-testid="stream-result"]')).to_have_text("0:step-0,1:step-1,2:step-2|cancel:tick-0:1")
        expect(page.locator('[data-testid="batch-result"]')).to_have_text("15,15")
        expect(page.locator('[data-testid="notify-result"]')).to_have_text("33")

        page.click('[data-testid="run-executor-tests"]')
        expect(page.locator('[data-testid="executor-status"]')).to_have_text("done", timeout=90_000)
        expect(page.locator('[data-testid="executor-unexpected-error"]')).to_have_text("")
        expect(page.locator('[data-testid="executor-parallel"]')).to_have_text("True:a,b")
        expect(page.locator('[data-testid="executor-binary"]')).to_have_text("z:exec:zyxw:CODEC:True")
        expect(page.locator('[data-testid="executor-pickle"]')).to_have_text("box:pickled:321:[10, 20]")
        expect(page.locator('[data-testid="executor-cancel"]')).to_have_text("False:True:True:True:True")
        expect(page.locator('[data-testid="executor-error"]')).to_have_text("ValueError:True:True")

        console_errors = [m for m in console_messages if m.type == "error"]
        assert not console_errors, f"Unexpected browser console errors: {[m.format() for m in console_errors]}"
        assert not page_errors, f"Unexpected page errors: {page_errors}"
    finally:
        page.remove_listener("pageerror", _on_page_error)


def test_web_workers_cli_e2e_modes(
    serving_mode: str,
    page: Page,
    console_messages,
    pytestconfig: pytest.Config,
) -> None:
    runtime_args = _maybe_local_runtime_args(pytestconfig, E2E_DIR / "worker_app" / ".webcompy_modules")
    tmp_base = _resolve_worker_tmp_dir()
    if tmp_base.exists():
        shutil.rmtree(tmp_base)
    tmp_base.mkdir(parents=True, exist_ok=True)

    try:
        if serving_mode == "static":
            dist_dir = tmp_base / "dist"
            res = subprocess.run(
                [
                    "uv",
                    "run",
                    "--project",
                    str(PROJECT_ROOT),
                    "python",
                    "-m",
                    "webcompy",
                    "generate",
                    "--config",
                    "worker_config",
                    "--dist",
                    str(dist_dir),
                    *runtime_args,
                ],
                cwd=str(E2E_DIR),
                env=_e2e_env(),
                capture_output=True,
                text=True,
                check=False,
            )
            assert res.returncode == 0, f"SSG generate failed:\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"

            worker_files = list((dist_dir / "_webcompy-worker").glob("math-*.py"))
            assert len(worker_files) == 1
            exec_files = list((dist_dir / "_webcompy-worker").glob("_wc_executor-*.py"))
            assert exec_files == []

            handler_class = partial(_QuietHandler, directory=str(dist_dir))
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler_class)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                _verify_worker_page(
                    page,
                    f"http://127.0.0.1:{port}/",
                    console_messages,
                    expect_utf8_charset=False,
                )
            finally:
                server.shutdown()
                server.server_close()
            return

        prod_port = _free_port()
        prod_proc = _start_prod_server(prod_port, tmp_base, runtime_args)
        try:
            _verify_worker_page(
                page,
                f"http://127.0.0.1:{prod_port}/",
                console_messages,
                expect_utf8_charset=True,
            )
        finally:
            _stop_proc(prod_proc)

        prebuilt_dir = tmp_base / "prebuilt"
        prebuild_res = subprocess.run(
            [
                "uv",
                "run",
                "--project",
                str(PROJECT_ROOT),
                "python",
                "-m",
                "webcompy",
                "prebuild",
                "--config",
                "worker_config",
                "--out",
                str(prebuilt_dir),
                "--prerender",
                "none",
                *runtime_args,
            ],
            cwd=str(E2E_DIR),
            env=_e2e_env(),
            capture_output=True,
            text=True,
            check=False,
        )
        assert prebuild_res.returncode == 0, (
            f"Prebuild failed:\nstdout:\n{prebuild_res.stdout}\nstderr:\n{prebuild_res.stderr}"
        )

        prebuilt_port = _free_port()
        prebuilt_proc = _start_prebuilt_server(prebuilt_dir, prebuilt_port, tmp_base)
        try:
            _verify_worker_page(
                page,
                f"http://127.0.0.1:{prebuilt_port}/",
                console_messages,
                expect_utf8_charset=True,
            )
        finally:
            _stop_proc(prebuilt_proc)
    finally:
        if tmp_base.exists():
            shutil.rmtree(tmp_base)


def _write_iso_helper(site_dir: pathlib.Path) -> None:
    site_dir.mkdir(parents=True, exist_ok=True)
    helper_dir = site_dir / "iso_helper"
    helper_dir.mkdir(parents=True, exist_ok=True)
    (helper_dir / "__init__.py").write_text(
        'def get_tag() -> str:\n    return "iso-helper-ok"\n',
        encoding="utf-8",
    )
    dist_info = site_dir / "iso_helper-1.0.0.dist-info"
    dist_info.mkdir(parents=True, exist_ok=True)
    (dist_info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: iso_helper\nVersion: 1.0.0\n",
        encoding="utf-8",
    )


def _create_isolated_worker_project(root: pathlib.Path) -> pathlib.Path:
    site_dir = root / "site_packages"
    _write_iso_helper(site_dir)

    pkg = root / "iso_app"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "static").mkdir(exist_ok=True)
    (pkg / "contracts.py").write_text(
        "from __future__ import annotations\n"
        "from dataclasses import dataclass\n"
        "from webcompy.rpc import Procedure\n"
        "from webcompy.worker import WebWorker\n\n"
        "@dataclass\n"
        "class ComputeParams:\n"
        "    values: list[int]\n"
        "    payload: bytes\n\n"
        "@dataclass\n"
        "class ComputeResult:\n"
        "    total: float\n"
        "    label: str\n"
        "    reversed_payload: bytes\n\n"
        'COMPUTE = Procedure("compute", ComputeParams, ComputeResult)\n'
        'compute_worker = WebWorker("compute", entrypoint="iso_app.workers:compute_worker")\n',
        encoding="utf-8",
    )
    (pkg / "workers.py").write_text(
        "from __future__ import annotations\n"
        "import iso_helper\n"
        "import numpy as np\n"
        "from iso_app.contracts import COMPUTE, ComputeParams, ComputeResult, compute_worker\n\n"
        "@compute_worker.bind(COMPUTE)\n"
        "def _compute(params: ComputeParams) -> ComputeResult:\n"
        "    arr = np.array(params.values, dtype=np.float64)\n"
        "    return ComputeResult(\n"
        "        total=float(arr.sum()),\n"
        "        label=iso_helper.get_tag(),\n"
        "        reversed_payload=params.payload[::-1],\n"
        "    )\n",
        encoding="utf-8",
    )
    (pkg / "app.py").write_text(
        "from __future__ import annotations\n"
        "import sys\n"
        "from iso_app.contracts import COMPUTE, ComputeParams, compute_worker\n"
        "from webcompy.app import WebComPyApp\n"
        "from webcompy.components import define_component, on_mounted\n"
        "from webcompy.elements import raw as html\n"
        "from webcompy.signal import use_state\n"
        "from webcompy.worker import use_worker\n\n"
        "@define_component()\n"
        "def IsoRoot(_ctx):\n"
        '    mounted_micropip = use_state(lambda: "unset")\n'
        '    after_micropip = use_state(lambda: "unset")\n'
        '    status = use_state(lambda: "idle")\n'
        '    result_text = use_state(lambda: "")\n'
        '    error_text = use_state(lambda: "")\n'
        "    worker = use_worker(compute_worker)\n\n"
        "    def _on_mount():\n"
        '        mounted_micropip.value = str("micropip" in sys.modules)\n\n'
        "    on_mounted(_on_mount)\n\n"
        "    async def on_run(_event):\n"
        '        status.value = "running"\n'
        '        error_text.value = ""\n'
        "        try:\n"
        '            res = await COMPUTE(worker, ComputeParams(values=[1, 2, 3, 4, 5], payload=b"HELLO"))\n'
        "            result_text.value = f\"{res.total:.1f}|{res.label}|{res.reversed_payload.decode('utf-8')}\"\n"
        '            after_micropip.value = str("micropip" in sys.modules)\n'
        '            status.value = "done"\n'
        "        except Exception as exc:\n"
        "            error_text.value = repr(exc)\n"
        '            status.value = "error"\n\n'
        "    return html.DIV(\n"
        "        {},\n"
        '        html.SPAN({"data-testid": "main-micropip"}, mounted_micropip),\n'
        '        html.SPAN({"data-testid": "after-micropip"}, after_micropip),\n'
        '        html.SPAN({"data-testid": "worker-status"}, status),\n'
        '        html.SPAN({"data-testid": "worker-result"}, result_text),\n'
        '        html.SPAN({"data-testid": "worker-error"}, error_text),\n'
        '        html.BUTTON({"data-testid": "run-compute", "@click": on_run}, "Run"),\n'
        "    )\n\n"
        "app = WebComPyApp(root_component=IsoRoot)\n"
        "app.workers.register(compute_worker)\n",
        encoding="utf-8",
    )
    (root / "iso_config.py").write_text(
        "import iso_app.app as app_module\n"
        "from webcompy_cli.config import WebComPyBuildConfig, WorkerBuildConfig\n\n"
        "config = WebComPyBuildConfig(\n"
        "    app_module,\n"
        "    dependencies=[],\n"
        '    workers={"compute": WorkerBuildConfig(dependencies=["numpy", "iso_helper"])},\n'
        ")\n",
        encoding="utf-8",
    )
    return site_dir


def _create_standalone_sub_project(root: pathlib.Path) -> pathlib.Path:
    site_dir = root / "site_packages"
    _write_iso_helper(site_dir)

    pkg = root / "sub_app"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "static").mkdir(exist_ok=True)
    (pkg / "contracts.py").write_text(
        "from __future__ import annotations\n"
        "from dataclasses import dataclass\n"
        "from webcompy.rpc import Procedure\n"
        "from webcompy.worker import WebWorker\n\n"
        "@dataclass\n"
        "class PlotParams:\n"
        "    count: int\n\n"
        "@dataclass\n"
        "class PlotResult:\n"
        "    png_len: int\n"
        "    magic: bytes\n"
        "    helper_tag: str\n\n"
        'RENDER_PLOT = Procedure("render_plot", PlotParams, PlotResult)\n'
        'plot_worker = WebWorker("plot", entrypoint="sub_app.workers:plot_worker")\n',
        encoding="utf-8",
    )
    (pkg / "workers.py").write_text(
        "from __future__ import annotations\n"
        "import io\n"
        "import iso_helper\n"
        "import matplotlib\n"
        'matplotlib.use("Agg")\n'
        "import matplotlib.pyplot as plt\n"
        "import numpy as np\n"
        "from sub_app.contracts import RENDER_PLOT, PlotParams, PlotResult, plot_worker\n\n"
        "@plot_worker.bind(RENDER_PLOT)\n"
        "def _render(params: PlotParams) -> PlotResult:\n"
        "    x = np.linspace(0.0, 1.0, params.count)\n"
        "    fig, ax = plt.subplots(figsize=(2, 2))\n"
        "    ax.plot(x, x**2)\n"
        "    buf = io.BytesIO()\n"
        '    fig.savefig(buf, format="png")\n'
        "    plt.close(fig)\n"
        "    data = buf.getvalue()\n"
        "    return PlotResult(png_len=len(data), magic=data[:8], helper_tag=iso_helper.get_tag())\n",
        encoding="utf-8",
    )
    (pkg / "app.py").write_text(
        "from __future__ import annotations\n"
        "import sys\n"
        "from sub_app.contracts import RENDER_PLOT, PlotParams, plot_worker\n"
        "from webcompy.app import WebComPyApp, WebComPyAppConfig\n"
        "from webcompy.components import define_component, on_mounted\n"
        "from webcompy.elements import raw as html\n"
        "from webcompy.signal import use_state\n"
        "from webcompy.worker import use_worker\n\n"
        "@define_component()\n"
        "def SubStandaloneRoot(_ctx):\n"
        '    mounted_micropip = use_state(lambda: "unset")\n'
        '    after_micropip = use_state(lambda: "unset")\n'
        '    status = use_state(lambda: "idle")\n'
        '    result_text = use_state(lambda: "")\n'
        '    error_text = use_state(lambda: "")\n'
        "    worker = use_worker(plot_worker)\n\n"
        "    def _on_mount():\n"
        '        mounted_micropip.value = str("micropip" in sys.modules)\n\n'
        "    on_mounted(_on_mount)\n\n"
        "    async def on_run(_event):\n"
        '        status.value = "running"\n'
        '        error_text.value = ""\n'
        "        try:\n"
        "            res = await RENDER_PLOT(worker, PlotParams(count=10))\n"
        '            result_text.value = f"{res.png_len}|{res.magic.hex()}|{res.helper_tag}"\n'
        '            after_micropip.value = str("micropip" in sys.modules)\n'
        '            status.value = "done"\n'
        "        except Exception as exc:\n"
        "            error_text.value = repr(exc)\n"
        '            status.value = "error"\n\n'
        "    return html.DIV(\n"
        "        {},\n"
        '        html.SPAN({"data-testid": "main-micropip"}, mounted_micropip),\n'
        '        html.SPAN({"data-testid": "after-micropip"}, after_micropip),\n'
        '        html.SPAN({"data-testid": "worker-status"}, status),\n'
        '        html.SPAN({"data-testid": "worker-result"}, result_text),\n'
        '        html.SPAN({"data-testid": "worker-error"}, error_text),\n'
        '        html.BUTTON({"data-testid": "run-plot", "@click": on_run}, "Plot"),\n'
        "    )\n\n"
        'app = WebComPyApp(root_component=SubStandaloneRoot, config=WebComPyAppConfig(base_url="/sub/"))\n'
        "app.workers.register(plot_worker)\n",
        encoding="utf-8",
    )
    (root / "sub_config.py").write_text(
        "import sub_app.app as app_module\n"
        "from webcompy_cli.config import WebComPyBuildConfig, WorkerBuildConfig\n\n"
        "config = WebComPyBuildConfig(\n"
        "    app_module,\n"
        "    dependencies=[],\n"
        "    standalone=True,\n"
        '    workers={"plot": WorkerBuildConfig(dependencies=["matplotlib", "numpy", "iso_helper"])},\n'
        ")\n",
        encoding="utf-8",
    )
    return site_dir


def _custom_project_env(root: pathlib.Path, site_dir: pathlib.Path) -> dict[str, str]:
    env = os.environ.copy()
    prefix = os.pathsep.join([str(site_dir), str(root)])
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{prefix}{os.pathsep}{existing}" if existing else prefix
    return env


def _start_custom_server(
    cmd: list[str],
    *,
    cwd: pathlib.Path,
    env: dict[str, str],
    probe_url: str,
    log_path: pathlib.Path,
    max_polls: int = 180,
) -> subprocess.Popen[str]:
    log_file = log_path.open("w", encoding="utf-8")
    proc = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdout=log_file, stderr=subprocess.STDOUT, text=True)
    for _ in range(max_polls):
        try:
            with urllib.request.urlopen(probe_url, timeout=5) as resp:
                if resp.status == 200:
                    log_file.close()
                    return proc
        except Exception:
            if proc.poll() is not None:
                log_file.close()
                pytest.fail(f"Custom worker server exited prematurely:\n{log_path.read_text(encoding='utf-8')}")
            time.sleep(0.5)
    log_file.close()
    _stop_proc(proc)
    pytest.fail(f"Custom worker server failed to start:\n{log_path.read_text(encoding='utf-8')}")


def _verify_isolated_worker_page(page: Page, base_url: str, console_messages: list) -> None:
    page_errors: list[str] = []
    seen_urls: list[str] = []

    def _on_page_error(err) -> None:
        page_errors.append(str(err))

    def _on_request(req) -> None:
        seen_urls.append(req.url)

    page.on("pageerror", _on_page_error)
    page.on("request", _on_request)
    try:
        page.goto(base_url)
        _wait_for_pyscript_init(page, console_messages)
        expect(page.locator('[data-testid="main-micropip"]')).to_have_text("False", timeout=30_000)

        manifest = json.loads(page.locator("#wc-manifest").text_content() or "{}")
        py_cfg = manifest["pyodide"]
        assert "files" in py_cfg
        assert any(url.endswith(".zip") for url in py_cfg["files"])
        assert "packages" not in py_cfg
        assert "lockfile_url" not in py_cfg

        preload_hrefs = [el.get_attribute("href") or "" for el in page.locator('link[rel="preload"]').all()]
        assert not any("worker_compute_deps" in href for href in preload_hrefs)

        entries = manifest["workers"]["entries"]
        assert page.locator('meta[name="webcompy-worker-configs"]').count() == 0
        assert "compute" in entries
        compute_cfg = entries["compute"]["config"]
        assert compute_cfg["packages"] == ["numpy"]
        assert any(
            url.startswith("/_webcompy-app-package/worker_compute_deps-") and target == "./_wc_worker_deps"
            for url, target in compute_cfg["files"].items()
        )

        assert not any(
            "worker_compute_deps" in url or "/numpy" in url or "_webcompy-worker/" in url for url in seen_urls
        )

        page.click('[data-testid="run-compute"]')
        expect(page.locator('[data-testid="worker-status"]')).to_have_text("done", timeout=90_000)
        expect(page.locator('[data-testid="worker-error"]')).to_have_text("")
        expect(page.locator('[data-testid="worker-result"]')).to_have_text("15.0|iso-helper-ok|OLLEH")
        expect(page.locator('[data-testid="after-micropip"]')).to_have_text("False")

        console_errors = [m for m in console_messages if m.type == "error"]
        assert not console_errors, f"Unexpected browser console errors: {[m.format() for m in console_errors]}"
        assert not page_errors, f"Unexpected page errors: {page_errors}"
    finally:
        page.remove_listener("request", _on_request)
        page.remove_listener("pageerror", _on_page_error)


def test_worker_per_worker_deps_isolated_modes(
    serving_mode: str,
    page: Page,
    console_messages,
    pytestconfig: pytest.Config,
) -> None:
    tmp_base = _resolve_worker_tmp_dir()
    iso_root = tmp_base / "isolated"
    if iso_root.exists():
        shutil.rmtree(iso_root)
    iso_root.mkdir(parents=True, exist_ok=True)
    site_dir = _create_isolated_worker_project(iso_root)
    env = _custom_project_env(iso_root, site_dir)
    runtime_args = _maybe_local_runtime_args(pytestconfig, iso_root / "iso_app" / ".webcompy_modules")

    try:
        if serving_mode == "static":
            dist_dir = iso_root / "dist"
            res = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "webcompy",
                    "generate",
                    "--config",
                    "iso_config",
                    "--dist",
                    str(dist_dir),
                    *runtime_args,
                ],
                cwd=str(iso_root),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            assert res.returncode == 0, f"Isolated SSG generate failed:\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
            handler_class = partial(_QuietHandler, directory=str(dist_dir))
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler_class)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                _verify_isolated_worker_page(page, f"http://127.0.0.1:{port}/", console_messages)
            finally:
                server.shutdown()
                server.server_close()
            return

        prod_port = _free_port()
        prod_proc = _start_custom_server(
            [
                sys.executable,
                "-m",
                "webcompy",
                "start",
                "--config",
                "iso_config",
                "--port",
                str(prod_port),
                *runtime_args,
            ],
            cwd=iso_root,
            env=env,
            probe_url=f"http://127.0.0.1:{prod_port}/",
            log_path=iso_root / "iso-prod.log",
        )
        try:
            _verify_isolated_worker_page(page, f"http://127.0.0.1:{prod_port}/", console_messages)
        finally:
            _stop_proc(prod_proc)

        prebuilt_dir = iso_root / "prebuilt"
        prebuild_res = subprocess.run(
            [
                sys.executable,
                "-m",
                "webcompy",
                "prebuild",
                "--config",
                "iso_config",
                "--out",
                str(prebuilt_dir),
                "--prerender",
                "none",
                *runtime_args,
            ],
            cwd=str(iso_root),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert prebuild_res.returncode == 0, (
            f"Isolated prebuild failed:\nstdout:\n{prebuild_res.stdout}\nstderr:\n{prebuild_res.stderr}"
        )

        prebuilt_port = _free_port()
        prebuilt_code = (
            "import uvicorn; "
            "import iso_app.app as app_mod; "
            "from webcompy_server import create_prebuilt_asgi_app; "
            f"asgi = create_prebuilt_asgi_app(app_mod.app, {str(prebuilt_dir)!r}); "
            f"uvicorn.run(asgi, host='127.0.0.1', port={prebuilt_port}, log_level='warning')"
        )
        prebuilt_proc = _start_custom_server(
            [sys.executable, "-c", prebuilt_code],
            cwd=iso_root,
            env=env,
            probe_url=f"http://127.0.0.1:{prebuilt_port}/",
            log_path=iso_root / "iso-prebuilt.log",
        )
        try:
            _verify_isolated_worker_page(page, f"http://127.0.0.1:{prebuilt_port}/", console_messages)
        finally:
            _stop_proc(prebuilt_proc)
    finally:
        if iso_root.exists():
            shutil.rmtree(iso_root)


def _verify_standalone_subpath_page(page: Page, origin: str, console_messages: list) -> None:
    page_errors: list[str] = []
    external_requests: list[str] = []
    seen_urls: list[str] = []
    allowed_prefixes = (f"{origin}/", "data:", "blob:")

    def _on_page_error(err) -> None:
        page_errors.append(str(err))

    def _on_request(req) -> None:
        seen_urls.append(req.url)
        if not req.url.startswith(allowed_prefixes):
            external_requests.append(req.url)

    page.on("pageerror", _on_page_error)
    page.on("request", _on_request)
    try:
        page.goto(f"{origin}/sub/")
        _wait_for_pyscript_init(page, console_messages)
        expect(page.locator('[data-testid="main-micropip"]')).to_have_text("False", timeout=30_000)
        assert not external_requests, f"External requests detected on initial load: {external_requests}"

        assert not any(
            "worker_plot_deps" in url or "matplotlib" in url or "_webcompy-worker/" in url for url in seen_urls
        )

        manifest = json.loads(page.locator("#wc-manifest").text_content() or "{}")
        entries = manifest["workers"]["entries"]
        assert page.locator('meta[name="webcompy-worker-configs"]').count() == 0
        assert "plot" in entries
        plot_cfg = entries["plot"]["config"]
        assert all(pkg.startswith("/sub/_webcompy-assets/packages/") for pkg in plot_cfg["packages"])
        assert "lockfile_url" not in plot_cfg
        assert "lockFileURL" not in plot_cfg
        assert any(
            url.startswith("/sub/_webcompy-app-package/worker_plot_deps-") and target == "./_wc_worker_deps"
            for url, target in plot_cfg["files"].items()
        )

        page.click('[data-testid="run-plot"]')
        expect(page.locator('[data-testid="worker-status"]')).to_have_text("done", timeout=120_000)
        expect(page.locator('[data-testid="worker-error"]')).to_have_text("")
        result_value = page.locator('[data-testid="worker-result"]').text_content() or ""
        parts = result_value.split("|")
        assert len(parts) == 3
        assert int(parts[0]) > 100
        assert parts[1] == "89504e470d0a1a0a"
        assert parts[2] == "iso-helper-ok"
        expect(page.locator('[data-testid="after-micropip"]')).to_have_text("False")
        assert not external_requests, f"External requests detected after worker execution: {external_requests}"

        console_errors = [m for m in console_messages if m.type == "error"]
        assert not console_errors, f"Unexpected browser console errors: {[m.format() for m in console_errors]}"
        assert not page_errors, f"Unexpected page errors: {page_errors}"
    finally:
        page.remove_listener("request", _on_request)
        page.remove_listener("pageerror", _on_page_error)


@pytest.mark.cdn
def test_worker_standalone_offline_subpath(page: Page, console_messages, pytestconfig: pytest.Config) -> None:

    tmp_base = _resolve_worker_tmp_dir()
    sub_root = tmp_base / "standalone_sub"
    if sub_root.exists():
        shutil.rmtree(sub_root)
    sub_root.mkdir(parents=True, exist_ok=True)
    site_dir = _create_standalone_sub_project(sub_root)
    env = _custom_project_env(sub_root, site_dir)
    runtime_args = _maybe_local_runtime_args(pytestconfig, sub_root / "sub_app" / ".webcompy_modules")

    try:
        serve_dir = sub_root / "serve_root"
        serve_dir.mkdir(parents=True, exist_ok=True)
        dist_dir = serve_dir / "sub"
        res = subprocess.run(
            [
                sys.executable,
                "-m",
                "webcompy",
                "generate",
                "--config",
                "sub_config",
                "--dist",
                str(dist_dir),
                *runtime_args,
            ],
            cwd=str(sub_root),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"Standalone SSG generate failed:\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"

        handler_class = partial(_QuietHandler, directory=str(serve_dir))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_class)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            _verify_standalone_subpath_page(page, f"http://127.0.0.1:{port}", console_messages)
        finally:
            server.shutdown()
            server.server_close()

        ssr_port = _free_port()
        ssr_proc = _start_custom_server(
            [
                sys.executable,
                "-m",
                "webcompy",
                "start",
                "--config",
                "sub_config",
                "--port",
                str(ssr_port),
                *runtime_args,
            ],
            cwd=sub_root,
            env=env,
            probe_url=f"http://127.0.0.1:{ssr_port}/sub/",
            log_path=sub_root / "standalone-ssr.log",
            max_polls=240,
        )
        try:
            _verify_standalone_subpath_page(page, f"http://127.0.0.1:{ssr_port}", console_messages)
        finally:
            _stop_proc(ssr_proc)
    finally:
        if sub_root.exists():
            shutil.rmtree(sub_root)


def _write_shared_contracts_pkg(site_dir: pathlib.Path) -> None:
    site_dir.mkdir(parents=True, exist_ok=True)
    pkg = site_dir / "shared_contracts"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text(
        "from __future__ import annotations\n"
        "from dataclasses import dataclass\n"
        "from webcompy.rpc import Procedure\n"
        "from webcompy.worker import WebWorker\n\n"
        "@dataclass\n"
        "class ExtCalcParams:\n"
        "    values: list[int]\n"
        "    payload: bytes\n\n"
        "@dataclass\n"
        "class ExtCalcResult:\n"
        "    total: float\n"
        "    reversed_payload: bytes\n"
        "    contract_tag: str\n\n"
        "@dataclass\n"
        "class PureEchoParams:\n"
        "    message: str\n\n"
        "@dataclass\n"
        "class PureEchoResult:\n"
        "    reply: str\n\n"
        'EXT_CALC = Procedure("ext_calc", ExtCalcParams, ExtCalcResult)\n'
        'PURE_ECHO = Procedure("pure_echo", PureEchoParams, PureEchoResult)\n'
        'ext_calc_worker = WebWorker("ext_calc", entrypoint="ext_compute.entry:worker")\n'
        'pure_ext_worker = WebWorker("pure_ext", entrypoint="ext_pure_worker.entry:worker")\n',
        encoding="utf-8",
    )
    dist_info = site_dir / "shared_contracts-1.0.0.dist-info"
    dist_info.mkdir(parents=True, exist_ok=True)
    (dist_info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: shared-contracts\nVersion: 1.0.0\n",
        encoding="utf-8",
    )


def _create_external_workspace_project(
    root: pathlib.Path, *, base_url: str = "/", standalone: bool = False
) -> pathlib.Path:
    site_dir = root / "site_packages"
    _write_shared_contracts_pkg(site_dir)

    apps_dir = root / "apps"
    main_pkg = apps_dir / "main_app"
    main_pkg.mkdir(parents=True, exist_ok=True)
    (main_pkg / "__init__.py").write_text("", encoding="utf-8")
    (main_pkg / "static").mkdir(exist_ok=True)
    (main_pkg / "app.py").write_text(
        "from __future__ import annotations\n"
        "import importlib.util\n"
        "import sys\n"
        "from shared_contracts import (\n"
        "    EXT_CALC,\n"
        "    PURE_ECHO,\n"
        "    ExtCalcParams,\n"
        "    PureEchoParams,\n"
        "    ext_calc_worker,\n"
        "    pure_ext_worker,\n"
        ")\n"
        "from webcompy.app import WebComPyApp, WebComPyAppConfig\n"
        "from webcompy.components import define_component, on_mounted\n"
        "from webcompy.elements import raw as html\n"
        "from webcompy.signal import use_state\n"
        "from webcompy.worker import use_worker\n\n"
        "@define_component()\n"
        "def ExtWorkspaceRoot(_ctx):\n"
        '    mounted_micropip = use_state(lambda: "unset")\n'
        '    after_micropip = use_state(lambda: "unset")\n'
        '    main_has_ext = use_state(lambda: "unset")\n'
        '    calc_status = use_state(lambda: "idle")\n'
        '    calc_result = use_state(lambda: "")\n'
        '    calc_error = use_state(lambda: "")\n'
        '    pure_status = use_state(lambda: "idle")\n'
        '    pure_result = use_state(lambda: "")\n'
        '    pure_error = use_state(lambda: "")\n'
        "    calc_handle = use_worker(ext_calc_worker)\n"
        "    pure_handle = use_worker(pure_ext_worker)\n\n"
        "    def _on_mount():\n"
        '        mounted_micropip.value = str("micropip" in sys.modules)\n'
        "        has_ext = (\n"
        '            importlib.util.find_spec("ext_compute") is not None\n'
        '            or importlib.util.find_spec("ext_pure_worker") is not None\n'
        "        )\n"
        "        main_has_ext.value = str(has_ext)\n\n"
        "    on_mounted(_on_mount)\n\n"
        "    async def on_run_calc(_event):\n"
        '        calc_status.value = "running"\n'
        '        calc_error.value = ""\n'
        "        try:\n"
        '            res = await EXT_CALC(calc_handle, ExtCalcParams(values=[2, 4, 6, 9], payload=b"OLLEH"))\n'
        "            calc_result.value = f\"{res.total:.1f}|{res.reversed_payload.decode('utf-8')}|{res.contract_tag}\"\n"
        '            after_micropip.value = str("micropip" in sys.modules)\n'
        '            calc_status.value = "done"\n'
        "        except Exception as exc:\n"
        "            calc_error.value = repr(exc)\n"
        '            calc_status.value = "error"\n\n'
        "    async def on_run_pure(_event):\n"
        '        pure_status.value = "running"\n'
        '        pure_error.value = ""\n'
        "        try:\n"
        '            res = await PURE_ECHO(pure_handle, PureEchoParams(message="isolated"))\n'
        "            pure_result.value = res.reply\n"
        '            after_micropip.value = str("micropip" in sys.modules)\n'
        '            pure_status.value = "done"\n'
        "        except Exception as exc:\n"
        "            pure_error.value = repr(exc)\n"
        '            pure_status.value = "error"\n\n'
        "    return html.DIV(\n"
        "        {},\n"
        '        html.SPAN({"data-testid": "main-micropip"}, mounted_micropip),\n'
        '        html.SPAN({"data-testid": "after-micropip"}, after_micropip),\n'
        '        html.SPAN({"data-testid": "main-has-ext"}, main_has_ext),\n'
        '        html.SPAN({"data-testid": "calc-status"}, calc_status),\n'
        '        html.SPAN({"data-testid": "calc-result"}, calc_result),\n'
        '        html.SPAN({"data-testid": "calc-error"}, calc_error),\n'
        '        html.SPAN({"data-testid": "pure-status"}, pure_status),\n'
        '        html.SPAN({"data-testid": "pure-result"}, pure_result),\n'
        '        html.SPAN({"data-testid": "pure-error"}, pure_error),\n'
        '        html.BUTTON({"data-testid": "run-calc", "@click": on_run_calc}, "Calc"),\n'
        '        html.BUTTON({"data-testid": "run-pure", "@click": on_run_pure}, "Pure"),\n'
        "    )\n\n"
        f"app = WebComPyApp(root_component=ExtWorkspaceRoot, config=WebComPyAppConfig(base_url={base_url!r}))\n"
        "app.workers.register(ext_calc_worker)\n"
        "app.workers.register(pure_ext_worker)\n",
        encoding="utf-8",
    )

    # Worker 1: src/ layout with pyproject.toml declaring numpy + shared-contracts + webcompy
    ext_compute_root = root / "workers" / "ext_compute_pkg"
    (ext_compute_root / "src" / "ext_compute").mkdir(parents=True, exist_ok=True)
    (ext_compute_root / "src" / "ext_compute" / "__init__.py").write_text("", encoding="utf-8")
    (ext_compute_root / "src" / "ext_compute" / "entry.py").write_text(
        "from __future__ import annotations\n"
        "import numpy as np\n"
        "from shared_contracts import EXT_CALC, ExtCalcParams, ExtCalcResult, ext_calc_worker\n\n"
        "worker = ext_calc_worker\n\n"
        "@worker.bind(EXT_CALC)\n"
        "def _calc(params: ExtCalcParams) -> ExtCalcResult:\n"
        "    arr = np.array(params.values, dtype=np.float64)\n"
        "    return ExtCalcResult(\n"
        "        total=float(arr.sum()),\n"
        "        reversed_payload=params.payload[::-1],\n"
        '        contract_tag="contract-v1",\n'
        "    )\n",
        encoding="utf-8",
    )
    (ext_compute_root / "pyproject.toml").write_text(
        '[project]\nname = "ext-compute-dist"\nversion = "0.1.0"\n'
        'dependencies = ["webcompy", "main-app", "ext-compute-dist", "shared-contracts", "numpy"]\n',
        encoding="utf-8",
    )

    # Worker 2: flat layout with zero third-party dependencies
    pure_root = root / "workers" / "pure_worker_pkg"
    (pure_root / "ext_pure_worker").mkdir(parents=True, exist_ok=True)
    (pure_root / "ext_pure_worker" / "__init__.py").write_text("", encoding="utf-8")
    (pure_root / "ext_pure_worker" / "entry.py").write_text(
        "from __future__ import annotations\n"
        "from shared_contracts import PURE_ECHO, PureEchoParams, PureEchoResult, pure_ext_worker\n\n"
        "worker = pure_ext_worker\n\n"
        "@worker.bind(PURE_ECHO)\n"
        "def _echo(params: PureEchoParams) -> PureEchoResult:\n"
        '    return PureEchoResult(reply=f"ext:{params.message.upper()}")\n',
        encoding="utf-8",
    )
    (pure_root / "pyproject.toml").write_text(
        '[project]\nname = "ext-pure-dist"\nversion = "0.1.0"\ndependencies = ["webcompy"]\n',
        encoding="utf-8",
    )

    (root / "ext_config.py").write_text(
        "import main_app.app as app_module\n"
        "from webcompy_cli.config import WebComPyBuildConfig, WorkerBuildConfig\n\n"
        "config = WebComPyBuildConfig(\n"
        "    app_module,\n"
        '    dependencies=["shared_contracts"],\n'
        f"    standalone={standalone!r},\n"
        "    workers={\n"
        '        "ext_calc": WorkerBuildConfig(package_path="../../workers/ext_compute_pkg"),\n'
        '        "pure_ext": WorkerBuildConfig(package_path="../../workers/pure_worker_pkg"),\n'
        "    },\n"
        ")\n",
        encoding="utf-8",
    )
    return site_dir


def _external_workspace_env(root: pathlib.Path, site_dir: pathlib.Path) -> dict[str, str]:
    env = os.environ.copy()
    # Keep workers/ completely OFF PYTHONPATH so neither CPython CLI nor site-packages sees ext_compute/ext_pure_worker.
    prefix = os.pathsep.join([str(site_dir), str(root / "apps"), str(root)])
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{prefix}{os.pathsep}{existing}" if existing else prefix
    return env


def _verify_external_workspace_page(
    page: Page,
    origin: str,
    console_messages: list,
    *,
    base_url: str = "/",
    standalone: bool = False,
) -> None:
    page_errors: list[str] = []
    seen_urls: list[str] = []
    external_requests: list[str] = []
    allowed_prefixes = (f"{origin}/", "data:", "blob:")

    def _on_page_error(err) -> None:
        page_errors.append(str(err))

    def _on_request(req) -> None:
        seen_urls.append(req.url)
        if standalone and not req.url.startswith(allowed_prefixes):
            external_requests.append(req.url)

    page.on("pageerror", _on_page_error)
    page.on("request", _on_request)
    try:
        page.goto(f"{origin}{base_url}")
        _wait_for_pyscript_init(page, console_messages)
        expect(page.locator('[data-testid="main-micropip"]')).to_have_text("False", timeout=30_000)
        expect(page.locator('[data-testid="main-has-ext"]')).to_have_text("False", timeout=15_000)
        if standalone:
            assert not external_requests, f"External requests detected on initial load: {external_requests}"

        manifest = json.loads(page.locator("#wc-manifest").text_content() or "{}")
        py_cfg = manifest["pyodide"]
        assert "files" in py_cfg
        assert any(url.endswith(".zip") for url in py_cfg["files"])
        assert "packages" not in py_cfg
        if standalone:
            assert py_cfg.get("lockfile_url", "").startswith(f"{base_url}_webcompy-assets/")
        else:
            assert "lockfile_url" not in py_cfg

        preload_hrefs = [el.get_attribute("href") or "" for el in page.locator('link[rel="preload"]').all()]
        assert not any("worker_ext_calc_deps" in href or "worker_pure_ext_deps" in href for href in preload_hrefs)

        entries = manifest["workers"]["entries"]
        assert page.locator('meta[name="webcompy-worker-configs"]').count() == 0
        assert "ext_calc" in entries
        assert "pure_ext" in entries
        ext_calc_cfg = entries["ext_calc"]["config"]
        pure_ext_cfg = entries["pure_ext"]["config"]
        assert "packages" not in pure_ext_cfg
        assert "lockfile_url" not in ext_calc_cfg
        assert "lockfile_url" not in pure_ext_cfg
        if standalone:
            assert all(pkg.startswith(f"{base_url}_webcompy-assets/packages/") for pkg in ext_calc_cfg["packages"])
        else:
            assert ext_calc_cfg["packages"] == ["numpy"]
        assert any(
            url.startswith(f"{base_url}_webcompy-app-package/worker_ext_calc_deps-") and target == "./_wc_worker_deps"
            for url, target in ext_calc_cfg["files"].items()
        )
        assert any(
            url.startswith(f"{base_url}_webcompy-app-package/worker_pure_ext_deps-") and target == "./_wc_worker_deps"
            for url, target in pure_ext_cfg["files"].items()
        )

        assert not any(
            "worker_ext_calc_deps" in url
            or "worker_pure_ext_deps" in url
            or "/numpy" in url
            or "_webcompy-worker/" in url
            for url in seen_urls
        )

        page.click('[data-testid="run-pure"]')
        expect(page.locator('[data-testid="pure-status"]')).to_have_text("done", timeout=90_000)
        expect(page.locator('[data-testid="pure-error"]')).to_have_text("")
        expect(page.locator('[data-testid="pure-result"]')).to_have_text("ext:ISOLATED")

        page.click('[data-testid="run-calc"]')
        expect(page.locator('[data-testid="calc-status"]')).to_have_text("done", timeout=120_000)
        expect(page.locator('[data-testid="calc-error"]')).to_have_text("")
        expect(page.locator('[data-testid="calc-result"]')).to_have_text("21.0|HELLO|contract-v1")
        expect(page.locator('[data-testid="after-micropip"]')).to_have_text("False")

        if standalone:
            assert not external_requests, f"External requests detected after worker execution: {external_requests}"

        console_errors = [m for m in console_messages if m.type == "error"]
        assert not console_errors, f"Unexpected browser console errors: {[m.format() for m in console_errors]}"
        assert not page_errors, f"Unexpected page errors: {page_errors}"
    finally:
        page.remove_listener("request", _on_request)
        page.remove_listener("pageerror", _on_page_error)


def test_external_worker_package_workspace_modes(
    serving_mode: str,
    page: Page,
    console_messages,
    pytestconfig: pytest.Config,
) -> None:
    tmp_base = _resolve_worker_tmp_dir()
    ext_root = tmp_base / "ext_workspace"
    if ext_root.exists():
        shutil.rmtree(ext_root)
    ext_root.mkdir(parents=True, exist_ok=True)
    site_dir = _create_external_workspace_project(ext_root)
    env = _external_workspace_env(ext_root, site_dir)
    runtime_args = _maybe_local_runtime_args(pytestconfig, ext_root / "apps" / "main_app" / ".webcompy_modules")

    try:
        if serving_mode == "static":
            dist_dir = ext_root / "dist"
            res = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "webcompy",
                    "generate",
                    "--config",
                    "ext_config",
                    "--dist",
                    str(dist_dir),
                    *runtime_args,
                ],
                cwd=str(ext_root),
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            assert res.returncode == 0, (
                f"External worker SSG generate failed:\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
            )
            handler_class = partial(_QuietHandler, directory=str(dist_dir))
            server = ThreadingHTTPServer(("127.0.0.1", 0), handler_class)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                _verify_external_workspace_page(page, f"http://127.0.0.1:{port}", console_messages)
            finally:
                server.shutdown()
                server.server_close()
            return

        prod_port = _free_port()
        prod_proc = _start_custom_server(
            [
                sys.executable,
                "-m",
                "webcompy",
                "start",
                "--config",
                "ext_config",
                "--port",
                str(prod_port),
                *runtime_args,
            ],
            cwd=ext_root,
            env=env,
            probe_url=f"http://127.0.0.1:{prod_port}/",
            log_path=ext_root / "ext-prod.log",
        )
        try:
            _verify_external_workspace_page(page, f"http://127.0.0.1:{prod_port}", console_messages)
        finally:
            _stop_proc(prod_proc)

        prebuilt_dir = ext_root / "prebuilt"
        prebuild_res = subprocess.run(
            [
                sys.executable,
                "-m",
                "webcompy",
                "prebuild",
                "--config",
                "ext_config",
                "--out",
                str(prebuilt_dir),
                "--prerender",
                "none",
                *runtime_args,
            ],
            cwd=str(ext_root),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert prebuild_res.returncode == 0, (
            f"External worker prebuild failed:\nstdout:\n{prebuild_res.stdout}\nstderr:\n{prebuild_res.stderr}"
        )

        prebuilt_port = _free_port()
        prebuilt_code = (
            "import uvicorn; "
            "import main_app.app as app_mod; "
            "from webcompy_server import create_prebuilt_asgi_app; "
            f"asgi = create_prebuilt_asgi_app(app_mod.app, {str(prebuilt_dir)!r}); "
            f"uvicorn.run(asgi, host='127.0.0.1', port={prebuilt_port}, log_level='warning')"
        )
        prebuilt_proc = _start_custom_server(
            [sys.executable, "-c", prebuilt_code],
            cwd=ext_root,
            env=env,
            probe_url=f"http://127.0.0.1:{prebuilt_port}/",
            log_path=ext_root / "ext-prebuilt.log",
        )
        try:
            _verify_external_workspace_page(page, f"http://127.0.0.1:{prebuilt_port}", console_messages)
        finally:
            _stop_proc(prebuilt_proc)
    finally:
        if ext_root.exists():
            shutil.rmtree(ext_root)


@pytest.mark.cdn
def test_external_worker_package_standalone_subpath(
    page: Page,
    console_messages,
    pytestconfig: pytest.Config,
) -> None:

    tmp_base = _resolve_worker_tmp_dir()
    ext_sub_root = tmp_base / "ext_standalone_sub"
    if ext_sub_root.exists():
        shutil.rmtree(ext_sub_root)
    ext_sub_root.mkdir(parents=True, exist_ok=True)
    site_dir = _create_external_workspace_project(ext_sub_root, base_url="/sub/", standalone=True)
    env = _external_workspace_env(ext_sub_root, site_dir)
    runtime_args = _maybe_local_runtime_args(
        pytestconfig,
        ext_sub_root / "apps" / "main_app" / ".webcompy_modules",
    )

    try:
        serve_dir = ext_sub_root / "serve_root"
        serve_dir.mkdir(parents=True, exist_ok=True)
        dist_dir = serve_dir / "sub"
        res = subprocess.run(
            [
                sys.executable,
                "-m",
                "webcompy",
                "generate",
                "--config",
                "ext_config",
                "--dist",
                str(dist_dir),
                *runtime_args,
            ],
            cwd=str(ext_sub_root),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, (
            f"External standalone SSG generate failed:\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        )

        handler_class = partial(_QuietHandler, directory=str(serve_dir))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_class)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            _verify_external_workspace_page(
                page,
                f"http://127.0.0.1:{port}",
                console_messages,
                base_url="/sub/",
                standalone=True,
            )
        finally:
            server.shutdown()
            server.server_close()

        ssr_port = _free_port()
        ssr_proc = _start_custom_server(
            [
                sys.executable,
                "-m",
                "webcompy",
                "start",
                "--config",
                "ext_config",
                "--port",
                str(ssr_port),
                *runtime_args,
            ],
            cwd=ext_sub_root,
            env=env,
            probe_url=f"http://127.0.0.1:{ssr_port}/sub/",
            log_path=ext_sub_root / "ext-standalone-ssr.log",
            max_polls=240,
        )
        try:
            _verify_external_workspace_page(
                page,
                f"http://127.0.0.1:{ssr_port}",
                console_messages,
                base_url="/sub/",
                standalone=True,
            )
        finally:
            _stop_proc(ssr_proc)
    finally:
        if ext_sub_root.exists():
            shutil.rmtree(ext_sub_root)
