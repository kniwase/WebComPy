from __future__ import annotations

import os
import pathlib
import shutil
import socket
import subprocess
import threading
import urllib.request
from dataclasses import dataclass
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from conftest import _QuietHandler, _wait_for_pyscript_init
from playwright.sync_api import Page, expect

from webcompy_cli._console_types import ConsoleMessage

pytestmark = pytest.mark.e2e

PROJECT_ROOT = pathlib.Path(__file__).parent.parent.parent


def _resolve_tmp_dir() -> pathlib.Path:
    env_dir = os.environ.get("E2E_TMP_DIR")
    if env_dir:
        return pathlib.Path(env_dir) / f"single-file-{os.getpid()}"
    return PROJECT_ROOT / ".tmp" / f"e2e-single-file-{os.getpid()}"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@dataclass(frozen=True)
class _BuiltDirs:
    root: pathlib.Path
    single_file_dist: pathlib.Path
    standard_dist: pathlib.Path


def _write_test_project(project_dir: pathlib.Path) -> tuple[pathlib.Path, str]:
    pkg = project_dir / "sf_app"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "static").mkdir(exist_ok=True)

    (pkg / "contracts.py").write_text(
        "from __future__ import annotations\n"
        "from dataclasses import dataclass\n"
        "from webcompy.rpc import Procedure\n\n"
        "@dataclass\n"
        "class MulParams:\n"
        "    a: int\n"
        "    b: int\n\n"
        "mul_proc = Procedure('sf.mul', MulParams, int)\n",
        encoding="utf-8",
    )

    (pkg / "workers.py").write_text(
        "from __future__ import annotations\n"
        "from webcompy.worker import WebWorker\n"
        "from sf_app.contracts import MulParams, mul_proc\n\n"
        "worker = WebWorker('sf_math', entrypoint='sf_app.workers:worker')\n\n"
        "@worker.bind(mul_proc)\n"
        "def _mul(params: MulParams) -> int:\n"
        "    return params.a * params.b\n",
        encoding="utf-8",
    )

    (pkg / "app.py").write_text(
        "from __future__ import annotations\n"
        "from webcompy import use_local_storage\n"
        "from webcompy.app import WebComPyApp, WebComPyAppConfig\n"
        "from webcompy.components import ComponentContext, define_component\n"
        "from webcompy.elements import html\n"
        "from webcompy.router import Router, RouterLink, RouterView\n"
        "from webcompy.signal import use_state\n"
        "from webcompy.worker import use_worker\n"
        "from sf_app.contracts import MulParams, mul_proc\n"
        "from sf_app.workers import worker\n\n"
        "@define_component()\n"
        "def HomeView(context: ComponentContext[None]):\n"
        "    stored = use_local_storage('sf_count', 7)\n"
        "    client = use_worker(worker)\n"
        "    worker_out = use_state(lambda: 'idle')\n"
        "    async def run_worker(_ev):\n"
        "        res = await mul_proc(client, MulParams(a=6, b=7))\n"
        "        worker_out.value = f'worker:{res}'\n"
        "    return html.DIV(\n"
        "        {'data-testid': 'sf-home'},\n"
        "        html.P({'class': 'scoped-card', 'data-testid': 'scoped-text'}, 'Scoped single-file text'),\n"
        "        html.SPAN({'data-testid': 'storage-val'}, str(stored.value)),\n"
        "        html.BUTTON({'data-testid': 'run-worker', '@click': run_worker}, 'Run Worker'),\n"
        "        html.SPAN({'data-testid': 'worker-result'}, worker_out),\n"
        "        RouterLink(to='/about', text=['Go About'], attrs={'data-testid': 'go-about'}),\n"
        "    )\n\n"
        "HomeView.scoped_style = {'.scoped-card': {'color': 'rgb(220, 38, 38)'}}\n\n"
        "@define_component()\n"
        "def AboutView(_context: ComponentContext[None]):\n"
        "    return html.DIV({'data-testid': 'sf-about'}, 'About Single-File Page')\n\n"
        "@define_component()\n"
        "def SingleFileShell(_context: ComponentContext[None]):\n"
        "    return html.DIV({'data-testid': 'sf-shell'}, RouterView())\n\n"
        "router = Router(\n"
        "    {'path': '/', 'component': HomeView},\n"
        "    {'path': '/about', 'component': AboutView},\n"
        "    mode='hash',\n"
        "    preload=False,\n"
        ")\n"
        "app = WebComPyApp(root_component=SingleFileShell, router=router, config=WebComPyAppConfig())\n"
        "app.workers.register(worker)\n",
        encoding="utf-8",
    )

    (project_dir / "sf_config.py").write_text(
        "from __future__ import annotations\n"
        "import sf_app.app as app_module\n"
        "from webcompy_cli.config import WebComPyBuildConfig\n\n"
        "config = WebComPyBuildConfig(\n"
        "    app_module,\n"
        "    dependencies=[],\n"
        "    serve_all_deps=False,\n"
        "    resources=[],\n"
        ")\n",
        encoding="utf-8",
    )
    return project_dir, "sf_config"


@pytest.fixture(scope="module")
def built_single_file_projects(pytestconfig) -> _BuiltDirs:
    if pytestconfig.getoption("--serving-mode") == "prod":
        pytest.skip("Single-file HTML output is generated via `webcompy generate` (static mode only)")

    root = _resolve_tmp_dir()
    if root.exists():
        shutil.rmtree(root)
    root.mkdir(parents=True, exist_ok=True)
    proj_dir, cfg_mod = _write_test_project(root / "proj")
    sf_dist = root / "dist_single"
    std_dist = root / "dist_standard"

    env = os.environ.copy()
    env["PYTHONPATH"] = str(proj_dir) + os.pathsep + env.get("PYTHONPATH", "")

    for extra_args, out_dir in (
        (["--single-file"], sf_dist),
        ([], std_dist),
    ):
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
                cfg_mod,
                "--dist",
                str(out_dir),
                *extra_args,
            ],
            cwd=str(proj_dir),
            env=env,
            capture_output=True,
            text=True,
        )
        assert res.returncode == 0, f"generate failed:\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"

    yield _BuiltDirs(root=root, single_file_dist=sf_dist, standard_dist=std_dist)

    if root.exists():
        shutil.rmtree(root, ignore_errors=True)


class _StrictCspHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def end_headers(self):
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self' 'wasm-unsafe-eval' https://cdn.jsdelivr.net; "
            "worker-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "connect-src 'self' https://cdn.jsdelivr.net",
        )
        super().end_headers()


def _serve_dir(directory: pathlib.Path, handler_cls=None):
    port = _free_port()
    cls = handler_cls or _QuietHandler
    handler = partial(cls, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{port}/index.html"
    for _ in range(30):
        try:
            urllib.request.urlopen(url, timeout=2)
            break
        except Exception:
            pass
    return server, port


def test_single_file_dist_contains_only_index_html(built_single_file_projects: _BuiltDirs) -> None:
    emitted = sorted(
        p.relative_to(built_single_file_projects.single_file_dist).as_posix()
        for p in built_single_file_projects.single_file_dist.rglob("*")
    )
    assert emitted == ["index.html"]


def test_single_file_http_boots_with_scoped_css_blob_worker_and_zero_relative_fetches(
    page: Page, built_single_file_projects: _BuiltDirs
) -> None:
    server, port = _serve_dir(built_single_file_projects.single_file_dist)
    console_messages: list[ConsoleMessage] = []
    page_errors: list[str] = []
    requested_urls: list[str] = []

    def _on_console(msg) -> None:
        loc = msg.location if isinstance(msg.location, dict) else {}
        console_messages.append(
            ConsoleMessage(
                type=msg.type,
                text=msg.text,
                location=f"{loc.get('url', '')}:{loc.get('lineNumber', '')}:{loc.get('columnNumber', '')}",
            )
        )

    page.on("console", _on_console)
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on("request", lambda req: requested_urls.append(req.url))

    try:
        base = f"http://127.0.0.1:{port}"
        page.goto(f"{base}/index.html", wait_until="domcontentloaded")
        _wait_for_pyscript_init(page, console_messages)

        expect(page.locator("[data-testid='sf-home']")).to_be_visible()
        expect(page.locator("[data-testid='storage-val']")).to_have_text("7")

        color = page.locator("[data-testid='scoped-text']").evaluate("el => getComputedStyle(el).color")
        assert color == "rgb(220, 38, 38)", f"Expected scoped CSS red color, got {color}"

        page.locator("[data-testid='run-worker']").click()
        expect(page.locator("[data-testid='worker-result']")).to_have_text("worker:42", timeout=60_000)

        page.locator("[data-testid='go-about']").click()
        expect(page.locator("[data-testid='sf-about']")).to_be_visible()

        same_origin_non_doc = [
            u
            for u in requested_urls
            if u.startswith(base) and u != f"{base}/index.html" and not u.startswith(f"{base}/index.html#")
        ]
        assert same_origin_non_doc == [], f"Unexpected relative/same-origin requests: {same_origin_non_doc}"
        assert page_errors == [], f"Uncaught page errors: {page_errors}"
        errors = [m.text for m in console_messages if m.type == "error"]
        assert errors == [], f"Console errors: {errors}"
    finally:
        server.shutdown()
        server.server_close()


def test_single_file_file_origin_falls_back_gracefully(page: Page, built_single_file_projects: _BuiltDirs) -> None:
    index_path = built_single_file_projects.single_file_dist / "index.html"
    page_errors: list[str] = []
    console_messages: list[ConsoleMessage] = []
    requested_urls: list[str] = []

    def _on_console(msg) -> None:
        loc = msg.location if isinstance(msg.location, dict) else {}
        console_messages.append(
            ConsoleMessage(
                type=msg.type,
                text=msg.text,
                location=f"{loc.get('url', '')}:{loc.get('lineNumber', '')}:{loc.get('columnNumber', '')}",
            )
        )

    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on("console", _on_console)
    page.on("request", lambda req: requested_urls.append(req.url))

    page.goto(index_path.as_uri(), wait_until="domcontentloaded")
    _wait_for_pyscript_init(page, console_messages)

    expect(page.locator("[data-testid='sf-home']")).to_be_visible()
    assert page.evaluate("() => window.origin") == "null"

    color = page.locator("[data-testid='scoped-text']").evaluate("el => getComputedStyle(el).color")
    assert color == "rgb(220, 38, 38)", f"Expected scoped CSS red under file://, got {color}"

    page.locator("[data-testid='go-about']").click()
    expect(page.locator("[data-testid='sf-about']")).to_be_visible()

    non_cdn_non_file_doc = [
        u
        for u in requested_urls
        if not u.startswith("https://cdn.jsdelivr.net/")
        and not u.startswith("blob:")
        and u != index_path.as_uri()
        and not u.startswith(f"{index_path.as_uri()}#")
    ]
    assert non_cdn_non_file_doc == [], f"Unexpected non-CDN requests under file://: {non_cdn_non_file_doc}"
    assert page_errors == [], f"Uncaught page errors under file://: {page_errors}"
    errors = [m.text for m in console_messages if m.type == "error"]
    assert errors == [], f"Console errors under file://: {errors}"
    warnings = [m.text for m in console_messages if m.type == "warning"]
    assert any("storage_unavailable" in w for w in warnings), (
        f"Expected storage_unavailable warning under file://, got: {warnings}"
    )


def test_standard_build_remains_strict_csp_compatible_without_blob_workers(
    page: Page, built_single_file_projects: _BuiltDirs
) -> None:
    server, port = _serve_dir(built_single_file_projects.standard_dist, handler_cls=_StrictCspHandler)
    page_errors: list[str] = []
    console_messages: list[ConsoleMessage] = []
    requested_urls: list[str] = []

    def _on_console(msg) -> None:
        loc = msg.location if isinstance(msg.location, dict) else {}
        console_messages.append(
            ConsoleMessage(
                type=msg.type,
                text=msg.text,
                location=f"{loc.get('url', '')}:{loc.get('lineNumber', '')}:{loc.get('columnNumber', '')}",
            )
        )

    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on("console", _on_console)
    page.on("request", lambda req: requested_urls.append(req.url))

    try:
        page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="domcontentloaded")
        _wait_for_pyscript_init(page, console_messages)

        expect(page.locator("[data-testid='sf-home']")).to_be_visible()
        page.locator("[data-testid='run-worker']").click()
        expect(page.locator("[data-testid='worker-result']")).to_have_text("worker:42", timeout=60_000)

        blob_requests = [u for u in requested_urls if u.startswith("blob:")]
        assert blob_requests == [], f"Standard Strict CSP build must not create Blob URLs: {blob_requests}"
        assert page_errors == [], f"Uncaught page errors under Strict CSP: {page_errors}"
        errors = [m.text for m in console_messages if m.type == "error"]
        assert errors == [], f"Console/CSP errors: {errors}"
    finally:
        server.shutdown()
        server.server_close()
