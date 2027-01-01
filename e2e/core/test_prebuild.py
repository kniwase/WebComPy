from __future__ import annotations

import json
import os
import pathlib
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer

import pytest
from conftest import _maybe_local_runtime_args, _QuietHandler, _wait_for_pyscript_init
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e

PROJECT_ROOT = pathlib.Path(__file__).parent.parent.parent
E2E_DIR = pathlib.Path(__file__).parent


def _resolve_prebuild_tmp_dir() -> pathlib.Path:
    env_dir = os.environ.get("E2E_TMP_DIR")
    if env_dir:
        return pathlib.Path(env_dir) / f"prebuild-{os.getpid()}"
    return PROJECT_ROOT / ".tmp" / f"e2e-prebuild-{os.getpid()}"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _e2e_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(E2E_DIR) + os.pathsep + env.get("PYTHONPATH", "")
    return env


def _run_cli_prebuild(
    config_attr: str,
    out_dir: pathlib.Path,
    prerender: str,
    runtime_args: list[str] | None = None,
) -> None:
    resolved_runtime_args = runtime_args or []
    if config_attr == "config_all":
        runtime_serving: str | None = None
        for idx, arg in enumerate(resolved_runtime_args):
            if arg == "--runtime-serving" and idx + 1 < len(resolved_runtime_args):
                runtime_serving = resolved_runtime_args[idx + 1]
                break
        runtime_serving_assign = f"cfg.runtime_serving = {runtime_serving!r}; " if runtime_serving else ""
        code = (
            "from prebuild_config import config_all as cfg; "
            + runtime_serving_assign
            + "from webcompy_cli import prebuild_app; "
            f"prebuild_app(cfg.app, cfg, output_dir={str(out_dir)!r})"
        )
        cmd = ["uv", "run", "--project", str(PROJECT_ROOT), "python", "-c", code]
    else:
        cmd = [
            "uv",
            "run",
            "--project",
            str(PROJECT_ROOT),
            "python",
            "-m",
            "webcompy",
            "prebuild",
            "--config",
            "prebuild_config",
            "--out",
            str(out_dir),
            "--prerender",
            prerender,
            *resolved_runtime_args,
        ]
    res = subprocess.run(cmd, cwd=str(E2E_DIR), env=_e2e_env(), capture_output=True, text=True, check=False)
    assert res.returncode == 0, f"Prebuild failed:\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"


def _start_prebuilt_uvicorn(
    prebuilt_dir: pathlib.Path,
    port: int,
    *,
    log_dir: pathlib.Path,
    app_var: str = "app",
    serve_assets: bool = True,
) -> tuple[subprocess.Popen[str], pathlib.Path]:
    log_path = log_dir / f"uvicorn-{port}.log"
    code = (
        "import uvicorn; "
        "import prebuild_app.app as app_mod; "
        "from prebuild_config import _api_app; "
        "from webcompy_server import create_prebuilt_asgi_app; "
        f"target_app = getattr(app_mod, {app_var!r}); "
        "asgi = create_prebuilt_asgi_app("
        f"target_app, {str(prebuilt_dir)!r}, "
        "mounts={'/api': _api_app()}, "
        f"serve_assets={serve_assets!r}); "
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
    ready_url = f"http://127.0.0.1:{port}/api/ping"
    for _ in range(90):
        try:
            with urllib.request.urlopen(ready_url, timeout=2) as resp:
                if resp.status == 200:
                    log_file.close()
                    return proc, log_path
        except Exception:
            if proc.poll() is not None:
                log_file.close()
                pytest.fail(f"Prebuilt server exited prematurely:\n{log_path.read_text(encoding='utf-8')}")
            time.sleep(0.5)
    log_file.close()
    proc.terminate()
    pytest.fail(f"Prebuilt server failed to start:\n{log_path.read_text(encoding='utf-8')}")


def _stop_proc(proc: subprocess.Popen[str]) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


@pytest.fixture(scope="module")
def prebuilt_dirs(pytestconfig: pytest.Config):
    runtime_args = _maybe_local_runtime_args(pytestconfig, E2E_DIR / "prebuild_app" / ".webcompy_modules")
    base_dir = _resolve_prebuild_tmp_dir()
    if base_dir.exists():
        shutil.rmtree(base_dir)
    base_dir.mkdir(parents=True, exist_ok=True)

    dir_none = base_dir / "out-none"
    dir_static = base_dir / "out-static"
    dir_all = base_dir / "out-all"

    _run_cli_prebuild("config", dir_none, "none", runtime_args)
    _run_cli_prebuild("config", dir_static, "static", runtime_args)
    _run_cli_prebuild("config_all", dir_all, "all", runtime_args)

    yield {"base": base_dir, "none": dir_none, "static": dir_static, "all": dir_all}

    if base_dir.exists():
        shutil.rmtree(base_dir)


def test_prebuild_e2e_modes(serving_mode: str, prebuilt_dirs: dict[str, pathlib.Path], page: Page, console_messages):
    if serving_mode == "static":
        public_dir = prebuilt_dirs["all"] / "public"
        handler_class = partial(_QuietHandler, directory=str(public_dir))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_class)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            page.goto(f"http://127.0.0.1:{port}/")
            _wait_for_pyscript_init(page, console_messages)
            expect(page.locator("[data-testid='home-page'] h1")).to_have_text("Prebuild Home")
            expect(page.locator("[data-testid='count']")).to_have_text("0")
            page.click("[data-testid='inc-btn']")
            expect(page.locator("[data-testid='count']")).to_have_text("1")

            page.click("[data-testid='nav-dynamic']")
            expect(page.locator("[data-testid='dyn-page'] h1")).to_have_text("Dynamic Page")
            expect(page.locator("[data-testid='dyn-resource']")).to_have_text("dynamic-resource-ok")
        finally:
            server.shutdown()
            server.server_close()
        return

    # serving_mode == "prod": verify none, static (hybrid), all (serve_assets=True), and all (serve_assets=False)

    # 1) prerender="none" (dynamic SSR)
    none_manifest = json.loads((prebuilt_dirs["none"] / "prebuild.json").read_text(encoding="utf-8"))
    assert none_manifest["ssr_enabled"] is True
    assert none_manifest["prerendered_routes"] == {}

    port_none = _free_port()
    proc_none, _ = _start_prebuilt_uvicorn(
        prebuilt_dirs["none"], port_none, log_dir=prebuilt_dirs["base"], app_var="app", serve_assets=True
    )
    try:
        page.goto(f"http://127.0.0.1:{port_none}/")
        _wait_for_pyscript_init(page, console_messages)
        expect(page.locator("[data-testid='home-page'] h1")).to_have_text("Prebuild Home")
        page.click("[data-testid='inc-btn']")
        expect(page.locator("[data-testid='count']")).to_have_text("1")
    finally:
        _stop_proc(proc_none)

    # 2) prerender="static" (hybrid static + SSR fallback)
    static_manifest = json.loads((prebuilt_dirs["static"] / "prebuild.json").read_text(encoding="utf-8"))
    assert static_manifest["ssr_enabled"] is True
    assert static_manifest["prerendered_routes"] == {"": "index.html"}
    assert not (prebuilt_dirs["static"] / "public" / "dynamic" / "index.html").exists()

    port_static = _free_port()
    proc_static, _ = _start_prebuilt_uvicorn(
        prebuilt_dirs["static"], port_static, log_dir=prebuilt_dirs["base"], app_var="app", serve_assets=True
    )
    try:
        page.goto(f"http://127.0.0.1:{port_static}/")
        _wait_for_pyscript_init(page, console_messages)
        expect(page.locator("[data-testid='count']")).to_have_text("0")

        page.goto(f"http://127.0.0.1:{port_static}/dynamic")
        _wait_for_pyscript_init(page, console_messages)
        expect(page.locator("[data-testid='dyn-page'] h1")).to_have_text("Dynamic Page")
        expect(page.locator("[data-testid='dyn-resource']")).to_have_text("dynamic-resource-ok")
        page.click("[data-testid='dyn-inc-btn']")
        expect(page.locator("[data-testid='dyn-count']")).to_have_text("11")
    finally:
        _stop_proc(proc_static)

    # 3) prerender="all" (SSG HTML + live RPC & API mount)
    all_manifest = json.loads((prebuilt_dirs["all"] / "prebuild.json").read_text(encoding="utf-8"))
    assert all_manifest["ssr_enabled"] is False
    assert all_manifest["has_404_html"] is True

    port_all = _free_port()
    proc_all, _ = _start_prebuilt_uvicorn(
        prebuilt_dirs["all"], port_all, log_dir=prebuilt_dirs["base"], app_var="app_all", serve_assets=True
    )
    try:
        page.goto(f"http://127.0.0.1:{port_all}/")
        _wait_for_pyscript_init(page, console_messages)
        expect(page.locator("[data-testid='home-page'] h1")).to_have_text("Prebuild Home")
        page.click("[data-testid='inc-btn']")
        expect(page.locator("[data-testid='count']")).to_have_text("1")

        page.click("[data-testid='rpc-btn']")
        expect(page.locator("[data-testid='rpc-result']")).to_have_text("hello:WebComPy")

        page.click("[data-testid='api-btn']")
        expect(page.locator("[data-testid='api-result']")).to_have_text("api:ok")

        req_404 = urllib.request.Request(
            f"http://127.0.0.1:{port_all}/missing-page",
            headers={"Accept": "text/html"},
        )
        with pytest.raises(urllib.error.HTTPError) as exc_404:
            urllib.request.urlopen(req_404, timeout=5)
        assert exc_404.value.code == 404
        assert "not-found-page" in exc_404.value.read().decode("utf-8")
    finally:
        _stop_proc(proc_all)

    # 4) prerender="all" with serve_assets=False (API/RPC only; assets & HTML return 404)
    port_no_assets = _free_port()
    proc_no_assets, _ = _start_prebuilt_uvicorn(
        prebuilt_dirs["all"], port_no_assets, log_dir=prebuilt_dirs["base"], app_var="app_all", serve_assets=False
    )
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port_no_assets}/api/ping", timeout=5) as r_api:
            assert r_api.status == 200
            assert r_api.read() == b"api:ok"

        rpc_req = urllib.request.Request(
            f"http://127.0.0.1:{port_no_assets}/_webcompy-rpc",
            data=json.dumps({"jsonrpc": "2.0", "method": "greet", "params": {"name": "Worker"}, "id": 1}).encode(
                "utf-8"
            ),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(rpc_req, timeout=5) as r_rpc:
            assert r_rpc.status == 200
            assert json.loads(r_rpc.read().decode("utf-8"))["result"] == "hello:Worker"

        from webcompy.ui._styles import ui_style_asset_url

        hashed_index_css = ui_style_asset_url("/", "index.css")
        for offloaded_path in ("/", hashed_index_css, "/_webcompy-ui/index.css"):
            with pytest.raises(urllib.error.HTTPError) as exc_offloaded:
                urllib.request.urlopen(f"http://127.0.0.1:{port_no_assets}{offloaded_path}", timeout=5)
            assert exc_offloaded.value.code == 404
    finally:
        _stop_proc(proc_no_assets)
