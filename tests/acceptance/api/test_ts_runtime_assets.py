"""Public-API acceptance checks for hashed TypeScript runtime bundles."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from types import ModuleType
from typing import Literal

import httpx
import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.elements import raw as html
from webcompy_cli import create_asgi_app, prebuild_app
from webcompy_cli.config import WebComPyBuildConfig
from webcompy_testing import render_app_html

RUNTIME_DIR = (
    Path(__file__).resolve().parents[3] / "packages" / "webcompy-server" / "src" / "webcompy_server" / "_runtime"
)
RUNTIME_URL_PREFIX = "_webcompy-runtime"
IMMUTABLE_CACHE_CONTROL = "public, max-age=31536000, immutable"


def _pyodide_lock_filename(app: WebComPyApp) -> str:
    rendered = render_app_html(
        app,
        app_package_name="probe",
        dev_mode=False,
        prerender=False,
        wheel_filename="probe.whl",
    )
    match = re.search(r"/pyodide/v([^/]+)/", rendered)
    assert match is not None, "Could not derive Pyodide version from render_app_html() output"
    return f"pyodide-lock-{match.group(1)}.json"


@define_component()
def RuntimeProbeRoot(_ctx):
    return html.DIV({}, "runtime")


def _make_app_module(tmp_path: Path, pkg_name: str, *, base_url: str = "/") -> tuple[WebComPyApp, ModuleType]:
    pkg = tmp_path / pkg_name
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "static").mkdir(exist_ok=True)
    app = WebComPyApp(
        root_component=RuntimeProbeRoot,
        config=WebComPyAppConfig(base_url=base_url),
    )
    lock_cache = pkg / ".webcompy_modules" / "pyodide-lock" / _pyodide_lock_filename(app)
    lock_cache.parent.mkdir(parents=True, exist_ok=True)
    lock_cache.write_text('{"packages": {}}', encoding="utf-8")
    mod = ModuleType(f"_runtime_probe_{pkg_name}")
    mod.__file__ = str(pkg / "app.py")
    mod.__dict__["app"] = app
    return app, mod


def _runtime_manifest() -> dict[str, str]:
    return json.loads((RUNTIME_DIR / "manifest.json").read_text(encoding="utf-8"))


@pytest.mark.spec("TEST-TSRT-001")
def test_runtime_build_outputs_three_bundles_and_hash8_manifest_only() -> None:
    manifest = _runtime_manifest()
    assert set(manifest) == {"main.js", "pre-paint.js", "worker-entry.js"}
    assert {path.name for path in RUNTIME_DIR.iterdir()} == {
        "main.js",
        "pre-paint.js",
        "worker-entry.js",
        "manifest.json",
    }
    for logical, hashed in manifest.items():
        stem = logical.removesuffix(".js")
        assert re.fullmatch(rf"{re.escape(stem)}\.[0-9a-f]{{8}}\.js", hashed)
        data = (RUNTIME_DIR / logical).read_bytes()
        assert data
        assert hashlib.sha256(data).hexdigest()[:8] == hashed.split(".")[1]
    assert not list(RUNTIME_DIR.rglob("*.map"))


@pytest.mark.spec("TEST-TSRT-002")
@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["dev", "prod"])
async def test_create_asgi_app_serves_hashed_runtime_bundles_immutable(
    tmp_path: Path, mode: Literal["dev", "prod"]
) -> None:
    app, mod = _make_app_module(tmp_path, f"rt_acc_{mode}", base_url="/sub/")
    cfg = WebComPyBuildConfig(app_module=mod, dependencies=[], serve_all_deps=False)
    serving = create_asgi_app(app, cfg, mode=mode)
    manifest = _runtime_manifest()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=serving.asgi),
        base_url="http://testserver",
    ) as client:
        for logical, hashed in manifest.items():
            resp = await client.get(f"/sub/{RUNTIME_URL_PREFIX}/{hashed}")
            assert resp.status_code == 200
            assert resp.content == (RUNTIME_DIR / logical).read_bytes()
            assert resp.headers["cache-control"] == IMMUTABLE_CACHE_CONTROL


@pytest.mark.spec("TEST-TSRT-002")
@pytest.mark.asyncio
async def test_prebuilt_serving_serves_hashed_runtime_bundles_immutable(tmp_path: Path) -> None:
    app, mod = _make_app_module(tmp_path, "rt_acc_prebuilt")
    cfg = WebComPyBuildConfig(app_module=mod, dependencies=[], serve_all_deps=False)
    out_dir = tmp_path / "prebuilt"
    prebuild_app(app, cfg, output_dir=out_dir)
    manifest = _runtime_manifest()
    for logical, hashed in manifest.items():
        emitted = out_dir / "public" / RUNTIME_URL_PREFIX / hashed
        assert emitted.read_bytes() == (RUNTIME_DIR / logical).read_bytes()
    serving = create_asgi_app(app, cfg, mode="prod", prebuilt_dir=out_dir)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=serving.asgi),
        base_url="http://testserver",
    ) as client:
        for logical, hashed in manifest.items():
            resp = await client.get(f"/{RUNTIME_URL_PREFIX}/{hashed}")
            assert resp.status_code == 200
            assert resp.content == (RUNTIME_DIR / logical).read_bytes()
            assert resp.headers["cache-control"] == IMMUTABLE_CACHE_CONTROL
