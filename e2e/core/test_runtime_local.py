from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import threading
import time
import urllib.request
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler

import pytest

from webcompy_server._html import PYODIDE_VERSION

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(os.environ.get("CI") == "true", reason="Requires external CDN access"),
]

PROJECT_ROOT = pathlib.Path(__file__).parent.parent.parent
E2E_DIR = pathlib.Path(__file__).parent
PORT = int(os.environ.get("RUNTIME_LOCAL_PORT", "8089"))
TMP_DIR = pathlib.Path(os.environ.get("RUNTIME_LOCAL_TMP_DIR", str(PROJECT_ROOT / ".tmp" / "e2e-runtime-local")))


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        resolved = self.translate_path(self.path.split("?")[0])
        if pathlib.Path(resolved).is_file():
            super().do_GET()
        elif (pathlib.Path(resolved) / "index.html").is_file():
            self.path = self.path.rstrip("/") + "/index.html"
            super().do_GET()
        else:
            fallback = pathlib.Path(self.directory) / "404.html"
            if fallback.is_file():
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(fallback.read_bytes())
            else:
                self.send_response(404)
                self.end_headers()


@pytest.fixture(scope="module")
def runtime_local_server():
    env = os.environ.copy()
    env["PYTHONPATH"] = str(E2E_DIR) + os.pathsep + env.get("PYTHONPATH", "")

    log_path = TMP_DIR / "server.log"
    TMP_DIR.mkdir(parents=True, exist_ok=True)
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
            "--port",
            str(PORT),
            "--runtime-serving",
            "local",
        ],
        cwd=str(E2E_DIR),
        stdout=log_file,
        stderr=subprocess.STDOUT,
        env=env,
    )

    base_url = f"http://localhost:{PORT}/"
    for _ in range(120):
        try:
            urllib.request.urlopen(base_url, timeout=5)
            break
        except Exception:
            if proc.poll() is not None:
                log_file.close()
                log_content = log_path.read_text()
                pytest.fail(f"Runtime-local server exited prematurely (code {proc.returncode}):\n{log_content}")
            time.sleep(1)
    else:
        log_file.close()
        log_content = log_path.read_text()
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        pytest.fail(f"Runtime-local server did not start within 120 seconds:\n{log_content}")

    yield base_url

    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)
    finally:
        log_file.close()


@pytest.fixture(scope="module")
def runtime_local_static_site():
    if TMP_DIR.exists():
        shutil.rmtree(TMP_DIR)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["PYTHONPATH"] = str(E2E_DIR) + os.pathsep + env.get("PYTHONPATH", "")

    dist_dir = TMP_DIR / "dist"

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
            "--dist",
            str(dist_dir),
            "--runtime-serving",
            "local",
        ],
        cwd=str(E2E_DIR),
        env=env,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, f"Generate failed:\nstdout: {result.stdout}\nstderr: {result.stderr}"
    yield dist_dir

    if TMP_DIR.exists():
        shutil.rmtree(TMP_DIR)


@pytest.fixture(scope="module")
def runtime_local_static_server(runtime_local_static_site):
    dist_dir = runtime_local_static_site

    handler_class = partial(_QuietHandler, directory=str(dist_dir))
    server = HTTPServer(("127.0.0.1", 0), handler_class)
    port = server.server_address[1]

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}/"
    for _ in range(30):
        try:
            urllib.request.urlopen(base_url, timeout=2)
            break
        except Exception:
            time.sleep(0.5)

    yield base_url

    server.shutdown()


def test_runtime_local_html_uses_local_assets(runtime_local_server, page):
    page.goto(runtime_local_server)
    page.wait_for_selector("#webcompy-loading", state="hidden", timeout=120_000)
    page.wait_for_selector("#webcompy-app:not([hidden])", timeout=120_000)

    index_url = page.evaluate("""() => {
        const el = document.getElementById('wc-manifest');
        return el ? JSON.parse(el.textContent).pyodide.index_url : null;
    }""")
    assert index_url is not None
    assert f"/_webcompy-assets/{PYODIDE_VERSION}/pyodide/" in index_url


def test_runtime_local_no_cdn_requests(runtime_local_server, page):
    cdn_requests: list[str] = []

    def on_request(request):
        url = request.url
        if "pyscript.net" in url or "cdn.jsdelivr.net/pyodide" in url:
            cdn_requests.append(url)

    page.on("request", on_request)
    page.goto(runtime_local_server)
    page.wait_for_selector("#webcompy-loading", state="hidden", timeout=120_000)
    page.wait_for_selector("#webcompy-app:not([hidden])", timeout=120_000)

    assert cdn_requests == [], f"CDN requests detected: {cdn_requests}"


def test_runtime_local_static_no_cdn_urls(runtime_local_static_site):
    dist_dir = runtime_local_static_site
    html_content = (dist_dir / "index.html").read_text(encoding="utf-8")
    assert "pyscript.net" not in html_content
    assert "cdn.jsdelivr.net/pyodide" not in html_content


def test_runtime_local_static_assets_exist(runtime_local_static_site):
    dist_dir = runtime_local_static_site
    version_dir = dist_dir / "_webcompy-assets" / PYODIDE_VERSION
    assert not (version_dir / "core.js").exists()
    assert not (version_dir / "core.css").exists()
    assert (version_dir / "pyodide" / "pyodide.mjs").exists()
    assert (version_dir / "pyodide" / "pyodide.asm.mjs").exists()
    assert (version_dir / "pyodide" / "pyodide.asm.wasm").exists()
    assert (version_dir / "pyodide" / "python_stdlib.zip").exists()
    assert (version_dir / "pyodide" / "pyodide-lock.json").exists()


class _StrictCspHandler(_QuietHandler):
    def end_headers(self):
        self.send_header(
            "Content-Security-Policy",
            "script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'",
        )
        super().end_headers()


@pytest.fixture(scope="module")
def strict_csp_static_server(runtime_local_static_site):
    dist_dir = runtime_local_static_site
    handler_class = partial(_StrictCspHandler, directory=str(dist_dir))
    server = HTTPServer(("127.0.0.1", 0), handler_class)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{port}/"
    for _ in range(30):
        try:
            urllib.request.urlopen(base_url, timeout=2)
            break
        except Exception:
            time.sleep(0.5)
    yield base_url
    server.shutdown()


def test_strict_csp_static_site_mounts_without_violations(runtime_local_static_site, strict_csp_static_server, page):
    import re

    dist_dir = runtime_local_static_site
    raw_html = (dist_dir / "index.html").read_text(encoding="utf-8")
    # Remove the test app's user-authored inline eruda debug PluginScript, asserting no other inline executable script exists.
    inline_matches = [
        m
        for m in re.finditer(r"<script([^>]*)>(.*?)</script>", raw_html, re.DOTALL)
        if "src=" not in m.group(1)
        and (
            not (t := re.search(r'type="([^"]*)"', m.group(1)))
            or t.group(1).strip().lower() in ("", "text/javascript", "application/javascript", "module")
        )
    ]
    for m in inline_matches:
        assert "new URLSearchParams(location.search).get('debug')" in m.group(2), (
            f"Unexpected framework inline script: {m.group(0)[:200]}"
        )
    clean_html = raw_html
    for m in reversed(inline_matches):
        clean_html = clean_html[: m.start()] + clean_html[m.end() :]
    clean_path = dist_dir / "_strict_csp.html"
    clean_path.write_text(clean_html, encoding="utf-8")

    console_errors: list[str] = []
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: console_errors.append(str(err)))
    page.add_init_script("""
        window.__csp_violations = [];
        document.addEventListener('securitypolicyviolation', (e) => {
            window.__csp_violations.push({
                violatedDirective: e.violatedDirective,
                blockedURI: e.blockedURI,
                sourceFile: e.sourceFile,
            });
        });
    """)

    try:
        page.goto(f"{strict_csp_static_server}_strict_csp.html")
        page.wait_for_selector("#webcompy-loading", state="hidden", timeout=120_000)
        page.wait_for_selector("#webcompy-app:not([hidden])", timeout=120_000)

        violations = page.evaluate("() => window.__csp_violations")
        assert violations == [], f"CSP violations detected: {violations}"
        assert console_errors == [], f"Console errors under Strict CSP: {console_errors}"

        script_audit = page.evaluate("""() => {
            const scripts = Array.from(document.querySelectorAll('script'));
            return {
                pyScripts: scripts.filter(s => s.getAttribute('type') === 'py').length,
                inlineExecutable: scripts.filter(s => {
                    if (s.src) return false;
                    const t = (s.getAttribute('type') || '').trim().toLowerCase();
                    return t === '' || t === 'text/javascript' || t === 'application/javascript' || t === 'module';
                }).length,
            };
        }""")
        assert script_audit == {"pyScripts": 0, "inlineExecutable": 0}
    finally:
        clean_path.unlink(missing_ok=True)


def test_plain_pyscript_script_type_py_smoke(runtime_local_static_site, runtime_local_static_server, page):
    import html
    import json
    import re

    dist_dir = runtime_local_static_site
    index_html = (dist_dir / "index.html").read_text(encoding="utf-8")
    match = re.search(r'<script[^>]*id="wc-manifest"[^>]*>(.*?)</script>', index_html, re.DOTALL)
    assert match is not None, "#wc-manifest missing in generated static index.html"
    manifest = json.loads(html.unescape(match.group(1)))
    pyodide_cfg = manifest.get("pyodide", {})

    raw_packages = pyodide_cfg.get("packages", [])
    raw_files = pyodide_cfg.get("files", {})
    smoke_cfg: dict[str, object] = {}
    fw_packages = [p for p in raw_packages if isinstance(p, str) and "webcompy" in p]
    if fw_packages:
        smoke_cfg["packages"] = fw_packages
    fw_files = {
        src: (f"{dst}/*" if isinstance(dst, str) and not dst.endswith("/*") else dst)
        for src, dst in raw_files.items()
        if isinstance(src, str) and "webcompy" in src and isinstance(dst, str)
    }
    if fw_files:
        smoke_cfg["files"] = fw_files

    smoke_html = f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>Plain PyScript Smoke</title>
  <script type="module" src="https://pyscript.net/releases/2026.7.3/core.js"></script>
</head>
<body>
  <div id="smoke-app"></div>
  <script type="py" config='{json.dumps(smoke_cfg)}'>
import sys
for _p in ("./_wc_fw", "_wc_fw"):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import webcompy
from webcompy.app import WebComPyApp
from webcompy.components import define_component
from webcompy.elements import html
from webcompy.utils import ENVIRONMENT

@define_component()
def SmokeRoot(_):
    return html.DIV({{"id": "smoke-ok"}}, f"env={{ENVIRONMENT}}")

app = WebComPyApp(root_component=SmokeRoot)
app.run("#smoke-app")
  </script>
</body>
</html>
"""
    smoke_path = dist_dir / "_pyscript_smoke.html"
    smoke_path.write_text(smoke_html, encoding="utf-8")
    console_errors: list[str] = []
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("pageerror", lambda err: console_errors.append(str(err)))
    try:
        page.goto(f"{runtime_local_static_server}_pyscript_smoke.html")
        page.wait_for_selector("#smoke-ok", timeout=120_000)
        assert page.text_content("#smoke-ok") == "env=browser-main"
        assert console_errors == [], f"Plain PyScript smoke console errors: {console_errors}"
    finally:
        smoke_path.unlink(missing_ok=True)
