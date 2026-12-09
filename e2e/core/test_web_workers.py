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
from conftest import _QuietHandler, _wait_for_pyscript_init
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


def _start_prod_server(port: int, log_dir: pathlib.Path) -> subprocess.Popen[str]:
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

        meta_content = page.locator('meta[name="webcompy-workers"]').get_attribute("content")
        assert meta_content is not None
        worker_map = json.loads(meta_content)
        assert "math" in worker_map
        worker_script_url = worker_map["math"]
        assert worker_script_url.startswith("/_webcompy-worker/math-")
        assert worker_script_url.endswith(".py")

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

        console_errors = [m for m in console_messages if m.type == "error"]
        assert not console_errors, f"Unexpected browser console errors: {[m.format() for m in console_errors]}"
        assert not page_errors, f"Unexpected page errors: {page_errors}"
    finally:
        page.remove_listener("pageerror", _on_page_error)


def test_web_workers_cli_e2e_modes(serving_mode: str, page: Page, console_messages) -> None:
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
        prod_proc = _start_prod_server(prod_port, tmp_base)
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
        "from webcompy.elements import html\n"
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
        "from webcompy.elements import html\n"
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

        py_cfg_raw = page.locator('script[type="py"]').get_attribute("config")
        assert py_cfg_raw is not None
        py_cfg = json.loads(py_cfg_raw)
        assert "files" in py_cfg
        assert any(url.endswith(".zip") for url in py_cfg["files"])
        assert "packages" not in py_cfg
        assert "lockFileURL" not in py_cfg

        preload_hrefs = [el.get_attribute("href") or "" for el in page.locator('link[rel="preload"]').all()]
        assert not any("worker_compute_deps" in href for href in preload_hrefs)

        meta_configs_raw = page.locator('meta[name="webcompy-worker-configs"]').get_attribute("content")
        assert meta_configs_raw is not None
        worker_configs = json.loads(meta_configs_raw)
        assert "compute" in worker_configs
        assert worker_configs["compute"]["packages"] == ["numpy"]
        assert any(
            url.startswith("/_webcompy-app-package/worker_compute_deps-") and target == "./_wc_worker_deps/*"
            for url, target in worker_configs["compute"]["files"].items()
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


def test_worker_per_worker_deps_isolated_modes(serving_mode: str, page: Page, console_messages) -> None:
    tmp_base = _resolve_worker_tmp_dir()
    iso_root = tmp_base / "isolated"
    if iso_root.exists():
        shutil.rmtree(iso_root)
    iso_root.mkdir(parents=True, exist_ok=True)
    site_dir = _create_isolated_worker_project(iso_root)
    env = _custom_project_env(iso_root, site_dir)

    try:
        if serving_mode == "static":
            dist_dir = iso_root / "dist"
            res = subprocess.run(
                [sys.executable, "-m", "webcompy", "generate", "--config", "iso_config", "--dist", str(dist_dir)],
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
            [sys.executable, "-m", "webcompy", "start", "--config", "iso_config", "--port", str(prod_port)],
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

        meta_configs_raw = page.locator('meta[name="webcompy-worker-configs"]').get_attribute("content")
        assert meta_configs_raw is not None
        worker_configs = json.loads(meta_configs_raw)
        assert "plot" in worker_configs
        assert all(pkg.startswith("/sub/_webcompy-assets/packages/") for pkg in worker_configs["plot"]["packages"])
        assert "lockFileURL" not in worker_configs["plot"]
        assert any(
            url.startswith("/sub/_webcompy-app-package/worker_plot_deps-") and target == "./_wc_worker_deps/*"
            for url, target in worker_configs["plot"]["files"].items()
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


@pytest.mark.skipif(os.environ.get("CI") == "true", reason="Requires external CDN access during standalone build")
def test_worker_standalone_offline_subpath(serving_mode: str, page: Page, console_messages) -> None:
    if serving_mode == "prod":
        return

    tmp_base = _resolve_worker_tmp_dir()
    sub_root = tmp_base / "standalone_sub"
    if sub_root.exists():
        shutil.rmtree(sub_root)
    sub_root.mkdir(parents=True, exist_ok=True)
    site_dir = _create_standalone_sub_project(sub_root)
    env = _custom_project_env(sub_root, site_dir)

    try:
        serve_dir = sub_root / "serve_root"
        serve_dir.mkdir(parents=True, exist_ok=True)
        dist_dir = serve_dir / "sub"
        res = subprocess.run(
            [sys.executable, "-m", "webcompy", "generate", "--config", "sub_config", "--dist", str(dist_dir)],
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
            [sys.executable, "-m", "webcompy", "start", "--config", "sub_config", "--port", str(ssr_port)],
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
