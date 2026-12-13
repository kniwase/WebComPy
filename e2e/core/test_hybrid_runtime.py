from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
from functools import partial
from http.server import HTTPServer

import pytest
from playwright.sync_api import Route, expect

from e2e.core.conftest import E2E_DIR, PROJECT_ROOT, _QuietHandler, _wait_for_pyscript_init

pytestmark = pytest.mark.e2e


@pytest.fixture(autouse=True)
def _require_micropython_worker(runtime_mode: str):
    if runtime_mode != "micropython-worker":
        pytest.skip("Hybrid runtime E2E tests require --runtime-mode=micropython-worker")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture
def hybrid_passthrough_url(serving_mode: str, runtime_mode: str):
    if runtime_mode != "micropython-worker":
        pytest.skip("Hybrid runtime E2E tests require --runtime-mode=micropython-worker")

    base_tmp = pathlib.Path(os.environ.get("E2E_TMP_DIR", str(PROJECT_ROOT / ".tmp" / "e2e-hybrid")))
    work_dir = base_tmp / f"hybrid-passthrough-{serving_mode}"
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["PYTHONPATH"] = str(E2E_DIR) + os.pathsep + env.get("PYTHONPATH", "")

    if serving_mode == "prod":
        port = _free_port()
        log_path = work_dir / "server.log"
        log_file = log_path.open("w")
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
                "hybrid_passthrough_config",
                "--port",
                str(port),
                "--runtime-mode",
                runtime_mode,
            ],
            cwd=str(E2E_DIR),
            stdout=log_file,
            stderr=subprocess.STDOUT,
            env=env,
        )
        base_url = f"http://127.0.0.1:{port}/"
        try:
            for _ in range(120):
                try:
                    urllib.request.urlopen(base_url, timeout=5)
                    break
                except Exception:
                    if proc.poll() is not None:
                        log_file.close()
                        pytest.fail(
                            f"Passthrough hybrid server exited prematurely ({proc.returncode}):\n{log_path.read_text()}"
                        )
                    time.sleep(0.5)
            else:
                log_file.close()
                pytest.fail(f"Passthrough hybrid server did not start within 60s:\n{log_path.read_text()}")
            yield base_url
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
            log_file.close()
            shutil.rmtree(work_dir, ignore_errors=True)
    else:
        dist_dir = work_dir / "dist"
        result = subprocess.run(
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
                "hybrid_passthrough_config",
                "--dist",
                str(dist_dir),
                "--runtime-mode",
                runtime_mode,
            ],
            cwd=str(E2E_DIR),
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"Passthrough generate failed:\nstdout: {result.stdout}\nstderr: {result.stderr}"
        handler_class = partial(_QuietHandler, directory=str(dist_dir))
        server = HTTPServer(("127.0.0.1", 0), handler_class)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base_url = f"http://127.0.0.1:{port}/"
        try:
            for _ in range(30):
                try:
                    urllib.request.urlopen(base_url, timeout=2)
                    break
                except Exception:
                    time.sleep(0.2)
            yield base_url
        finally:
            server.shutdown()
            server.server_close()
            shutil.rmtree(work_dir, ignore_errors=True)


def _fetch_hybrid_html(server_url: str, path: str = "hybrid") -> str:
    url = f"{server_url.rstrip('/')}/{path.lstrip('/')}"
    with urllib.request.urlopen(url, timeout=15) as resp:
        return resp.read().decode("utf-8")


def _extract_wc_manifest(html_text: str) -> dict:
    match = re.search(r'<script type="application/json" id="wc-manifest">(.*?)</script>', html_text, re.DOTALL)
    assert match is not None, "Expected <script type='application/json' id='wc-manifest'> in hybrid HTML"
    return json.loads(match.group(1).replace("<\\/", "</"))


def test_hybrid_ssr_html_structure(server_url: str):
    html_text = _fetch_hybrid_html(server_url)
    head_html = html_text.split("</head>", 1)[0]

    assert '<script type="py"' not in html_text
    assert '<script type="mpy"' in html_text
    assert "window.__wcp_js_gate=" in html_text
    assert "FIXED_CEILING" not in html_text
    assert "resetWatchdog" not in html_text
    assert "eval(" not in html_text

    assert "core.js" in head_html
    assert "webcompy_mpy-" in head_html
    assert "https://pyscript.net/releases/" not in head_html or "/micropython/" not in head_html
    if "/_webcompy-assets/" in head_html:
        assert "micropython/micropython.mjs" in head_html
        assert "micropython/micropython.wasm" in head_html
    assert "pyodide.asm.wasm" not in head_html
    assert "python_stdlib.zip" not in head_html
    assert "pyodide.mjs" not in head_html

    manifest = _extract_wc_manifest(html_text)
    assert manifest["v"] == 1
    assert manifest["states"] == {"open": False}
    assert any(
        b.get("state") == "open" and b.get("kind") == "attr" and b.get("target") == "aria-expanded"
        for b in manifest["bindings"]
    )
    assert any(
        listener.get("mode") == "local" and listener.get("action") == ["toggle", "open"]
        for listener in manifest["listeners"]
    )
    assert any(listener.get("mode") == "replay" for listener in manifest["listeners"])
    assert manifest["app_worker"]["script"].endswith(".py")
    assert "_wc_app_worker-" in manifest["app_worker"]["script"]

    meta_match = re.search(r'<meta name="webcompy-workers" content="([^"]+)">', html_text)
    assert meta_match is not None
    workers_meta = json.loads(meta_match.group(1).replace("&quot;", '"'))
    assert "hybrid_compute" in workers_meta


def test_hybrid_phase1_local_ui_and_event_replay(page, hybrid_passthrough_url: str, console_messages):
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    held_routes: list[Route] = []

    def _hold_worker(route: Route) -> None:
        held_routes.append(route)

    page.route("**/_webcompy-worker/_wc_app_worker-*.py", _hold_worker)
    try:
        page.goto(f"{hybrid_passthrough_url.rstrip('/')}/hybrid", wait_until="domcontentloaded")

        toggle_btn = page.locator("[data-testid='hybrid-local-toggle']")
        local_status = page.locator("[data-testid='hybrid-local-status']")
        replay_btn = page.locator("[data-testid='hybrid-replay-btn']")
        replay_count = page.locator("[data-testid='hybrid-replay-count']")

        expect(toggle_btn).to_have_attribute("aria-expanded", "false", timeout=120_000)
        expect(local_status).to_have_text("Closed")
        expect(page.locator("#webcompy-loading")).to_be_visible()
        expect(page.locator("#webcompy-loading")).to_have_attribute("data-wc-interaction", "passthrough")

        toggle_btn.click()
        expect(toggle_btn).to_have_attribute("aria-expanded", "true")
        expect(toggle_btn).to_have_class(re.compile(r"\bis-open\b"))
        expect(local_status).to_have_text("Open")

        replay_btn.click()
        replay_btn.click()
        expect(replay_count).to_have_text("0")

        assert held_routes, "Expected App Worker bootstrap request to be held during Phase 1 check"
        for route in held_routes:
            route.continue_()
        held_routes.clear()
        page.unroute("**/_webcompy-worker/_wc_app_worker-*.py", _hold_worker)

        _wait_for_pyscript_init(page, console_messages)
        expect(replay_count).to_have_text("2", timeout=30_000)
    finally:
        for route in held_routes:
            route.continue_()
        page.unroute("**/_webcompy-worker/_wc_app_worker-*.py")

    errors = [m for m in console_messages if m.type == "error"]
    assert errors == [], f"Unexpected browser console errors: {[m.format() for m in errors]}"
    mismatch_warnings = [m for m in console_messages if "Hydration mismatches" in m.text]
    assert mismatch_warnings == [], f"Unexpected hydration mismatches: {[m.format() for m in mismatch_warnings]}"
    assert page_errors == [], f"Unexpected page errors: {page_errors}"


def test_hybrid_phase2_signals_repeat_routing_popstate_and_worker_rpc(page, server_url: str, console_messages):
    page_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))

    page.goto(f"{server_url.rstrip('/')}/hybrid")
    _wait_for_pyscript_init(page, console_messages)

    expect(page.locator("[data-testid='hybrid-page']")).to_be_visible()

    sig_count = page.locator("[data-testid='hybrid-signal-count']")
    expect(sig_count).to_have_text("0")
    page.locator("[data-testid='hybrid-signal-inc-btn']").click()
    page.locator("[data-testid='hybrid-signal-inc-btn']").click()
    expect(sig_count).to_have_text("2")

    items = page.locator("[data-testid='hybrid-list-item']")
    expect(items).to_have_count(2)
    expect(items.nth(0)).to_have_text("alpha")
    expect(items.nth(1)).to_have_text("beta")

    page.locator("[data-testid='hybrid-list-add']").click()
    expect(items).to_have_count(3)
    expect(items.nth(2)).to_have_text("item-3")

    page.locator("[data-testid='hybrid-list-remove']").click()
    expect(items).to_have_count(2)

    page.locator("[data-testid='hybrid-to-reactive']").click()
    expect(page).to_have_url(re.compile(r"/reactive/?$"))
    expect(page.locator("[data-testid='reactive-page']")).to_be_visible()

    page.go_back()
    expect(page).to_have_url(re.compile(r"/hybrid/?$"))
    expect(page.locator("[data-testid='hybrid-page']")).to_be_visible()

    page.go_forward()
    expect(page).to_have_url(re.compile(r"/reactive/?$"))
    expect(page.locator("[data-testid='reactive-page']")).to_be_visible()

    page.go_back()
    expect(page.locator("[data-testid='hybrid-page']")).to_be_visible()

    page.locator("[data-testid='hybrid-rpc-btn']").click()
    expect(page.locator("[data-testid='hybrid-rpc-result']")).to_have_text("HELLO HYBRID", timeout=60_000)
    expect(page.locator("[data-testid='hybrid-rpc-error']")).to_have_text("")

    errors = [m for m in console_messages if m.type == "error"]
    assert errors == [], f"Unexpected browser console errors: {[m.format() for m in errors]}"
    assert page_errors == [], f"Unexpected page errors: {page_errors}"
