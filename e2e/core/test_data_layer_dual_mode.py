from __future__ import annotations

import os
import pathlib
import shutil
import socket
import sqlite3
import subprocess
import threading
import time
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer

import pytest
from conftest import _QuietHandler, _wait_for_pyscript_init
from playwright.sync_api import Page, expect

from webcompy.rpc import WCPB_FRAME_MEDIA_TYPE

pytestmark = pytest.mark.e2e

PROJECT_ROOT = pathlib.Path(__file__).parent.parent.parent
E2E_DIR = pathlib.Path(__file__).parent


def _resolve_tmp_dir() -> pathlib.Path:
    env_dir = os.environ.get("E2E_TMP_DIR")
    if env_dir:
        return pathlib.Path(env_dir) / f"data-layer-{os.getpid()}"
    return PROJECT_ROOT / ".tmp" / f"e2e-data-layer-{os.getpid()}"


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


def _start_prod_server(port: int, log_dir: pathlib.Path, *, runtime_mode: str) -> subprocess.Popen[str]:
    log_path = log_dir / f"data-layer-prod-{runtime_mode}-{port}.log"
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
            "data_layer_config",
            "--port",
            str(port),
            "--runtime-mode",
            runtime_mode,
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
                pytest.fail(f"Data-layer prod server exited prematurely:\n{log_path.read_text(encoding='utf-8')}")
            time.sleep(0.5)
    log_file.close()
    _stop_proc(proc)
    pytest.fail(f"Data-layer prod server failed to start:\n{log_path.read_text(encoding='utf-8')}")


@pytest.fixture
def data_layer_url(serving_mode: str, runtime_mode: str):
    tmp_base = _resolve_tmp_dir()
    if tmp_base.exists():
        shutil.rmtree(tmp_base)
    tmp_base.mkdir(parents=True, exist_ok=True)

    if serving_mode == "prod":
        port = _free_port()
        proc = _start_prod_server(port, tmp_base, runtime_mode=runtime_mode)
        try:
            yield f"http://127.0.0.1:{port}/"
        finally:
            _stop_proc(proc)
            shutil.rmtree(tmp_base, ignore_errors=True)
    else:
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
                "data_layer_config",
                "--dist",
                str(dist_dir),
                "--runtime-mode",
                runtime_mode,
            ],
            cwd=str(E2E_DIR),
            env=_e2e_env(),
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"SSG generate failed:\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        handler_class = partial(_QuietHandler, directory=str(dist_dir))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_class)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{port}/"
        finally:
            server.shutdown()
            server.server_close()
            shutil.rmtree(tmp_base, ignore_errors=True)


def test_data_layer_wcpb_sync_p2p_pinning_and_harness_resets(
    serving_mode: str,
    runtime_mode: str,
    data_layer_url: str,
    page: Page,
    console_messages,
    tmp_path: pathlib.Path,
) -> None:
    page_errors: list[str] = []
    rpc_content_types: list[str] = []

    def _on_page_error(err) -> None:
        page_errors.append(str(err))

    def _on_response(resp) -> None:
        if "/_webcompy-rpc" in resp.url:
            ct = resp.headers.get("content-type", "")
            rpc_content_types.append(ct)

    page.on("pageerror", _on_page_error)
    page.on("response", _on_response)
    try:
        if runtime_mode == "micropython-worker":
            page.add_init_script(
                """
                (() => {
                    window.__wcp_main_binary_relays = [];
                    const record = (msg) => {
                        if (!msg || typeof msg !== "object") return;
                        if (msg.type === "wc_rpc") {
                            const hasBuf = Array.isArray(msg.buffers) && msg.buffers.length > 0;
                            const p = String(msg.payload || "");
                            if (hasBuf || p.includes("ARROW")) {
                                window.__wcp_main_binary_relays.push({ type: msg.type, hasBuf, snippet: p.slice(0, 80) });
                            }
                        }
                    };
                    const origWorkerPost = Worker.prototype.postMessage;
                    Worker.prototype.postMessage = function(msg, transfer) {
                        record(msg);
                        return origWorkerPost.call(this, msg, transfer);
                    };
                    const origPortPost = MessagePort.prototype.postMessage;
                    MessagePort.prototype.postMessage = function(msg, transfer) {
                        record(msg);
                        return origPortPost.call(this, msg, transfer);
                    };
                })();
                """
            )

        if serving_mode == "prod":
            with urllib.request.urlopen(data_layer_url, timeout=15) as resp:
                ssr_html = resp.read().decode("utf-8")
            assert "ARROW" not in ssr_html
            assert "e2e_data.server.arrow_seed" not in ssr_html

        page.goto(data_layer_url)
        _wait_for_pyscript_init(page, console_messages)

        if serving_mode == "prod":
            page.click('[data-testid="sync-server-arrow"]')
            expect(page.locator('[data-testid="sync-status"]')).to_have_text("done:c1:c2", timeout=90_000)
            expect(page.locator('[data-testid="error-text"]')).to_have_text("")
            expect(page.locator('[data-testid="arrow-status"]')).to_have_text("9:2:b'ARROW'")
            expect(page.locator('[data-testid="row-count"]')).to_have_text("2")
            expect(page.locator('[data-testid="total-score"]')).to_have_text("70")
            assert any(ct.startswith(WCPB_FRAME_MEDIA_TYPE) for ct in rpc_content_types), (
                f"Expected WCPB binary response, got: {rpc_content_types}"
            )
            if runtime_mode == "micropython-worker":
                relays = page.evaluate("window.__wcp_main_binary_relays")
                assert relays == [], f"Unexpected binary relay through MicroPython main thread: {relays}"

        # Reset to known seed, then test WorkerPoolExecutor P2P writes + root Pinning + flush() across reload
        page.click('[data-testid="reset-seed"]')
        expect(page.locator('[data-testid="reset-status"]')).to_contain_text("reset_ok:", timeout=90_000)
        expect(page.locator('[data-testid="row-count"]')).to_have_text("2")
        expect(page.locator('[data-testid="total-score"]')).to_have_text("40")

        page.click('[data-testid="run-p2p-flush"]')
        expect(page.locator('[data-testid="p2p-status"]')).to_have_text("done:2:80:4", timeout=90_000)
        expect(page.locator('[data-testid="row-count"]')).to_have_text("4")
        expect(page.locator('[data-testid="total-score"]')).to_have_text("80")

        # Full page reload verifies IndexedDBPort persistence written by flush()
        page.reload()
        _wait_for_pyscript_init(page, console_messages)
        expect(page.locator('[data-testid="row-count"]')).to_have_text("4", timeout=90_000)
        expect(page.locator('[data-testid="total-score"]')).to_have_text("80")

        # Stateful workflow: reset -> create -> filter -> mutate -> re-aggregate -> dump .db -> reset
        page.click('[data-testid="reset-seed"]')
        expect(page.locator('[data-testid="reset-status"]')).to_contain_text("reset_ok:", timeout=90_000)
        expect(page.locator('[data-testid="row-count"]')).to_have_text("2")
        expect(page.locator('[data-testid="total-score"]')).to_have_text("40")

        page.click('[data-testid="create-row"]')
        expect(page.locator('[data-testid="row-count"]')).to_have_text("3", timeout=30_000)
        expect(page.locator('[data-testid="total-score"]')).to_have_text("90")

        page.click('[data-testid="filter-high"]')
        expect(page.locator('[data-testid="row-count"]')).to_have_text("2", timeout=30_000)
        expect(page.locator('[data-testid="total-score"]')).to_have_text("80")

        page.click('[data-testid="filter-all"]')
        expect(page.locator('[data-testid="row-count"]')).to_have_text("3", timeout=30_000)

        page.click('[data-testid="mutate-first"]')
        expect(page.locator('[data-testid="total-score"]')).to_have_text("110", timeout=30_000)

        with page.expect_download(timeout=30_000) as download_info:
            page.click('[data-testid="export-db"]')
        dump_path = tmp_path / "failed_dump.db"
        download_info.value.save_as(str(dump_path))
        assert dump_path.read_bytes()[:16] == b"SQLite format 3\x00"

        with sqlite3.connect(dump_path) as check_conn:
            dumped_rows = check_conn.execute("SELECT id, label, score FROM notes ORDER BY id").fetchall()
        assert dumped_rows == [(1, "seed-alpha", 30), (2, "seed-beta", 30), (3, "manual-item", 50)]

        page.click('[data-testid="reset-seed"]')
        expect(page.locator('[data-testid="reset-status"]')).to_contain_text("reset_ok:", timeout=30_000)
        expect(page.locator('[data-testid="row-count"]')).to_have_text("2")
        expect(page.locator('[data-testid="total-score"]')).to_have_text("40")

        expect(page.locator('[data-testid="error-text"]')).to_have_text("")
        console_errors = [m for m in console_messages if m.type == "error"]
        assert not console_errors, f"Unexpected browser console errors: {[m.format() for m in console_errors]}"
        assert not page_errors, f"Unexpected page errors: {page_errors}"
    finally:
        page.remove_listener("pageerror", _on_page_error)
        page.remove_listener("response", _on_response)
