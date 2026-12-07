from __future__ import annotations

import json
import os
import pathlib
import shutil
import socket
import subprocess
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
