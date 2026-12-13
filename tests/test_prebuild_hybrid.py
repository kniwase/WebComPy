from __future__ import annotations

import asyncio
import importlib.util
import json
import types
from pathlib import Path
from typing import Any

import httpx
import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.elements import html
from webcompy.exception import WebComPyException
from webcompy.router import Router, RouterView
from webcompy_cli import prebuild_app
from webcompy_cli._prebuild import _emit_python_manifest
from webcompy_cli._pyodide_lock import get_pyodide_version
from webcompy_cli.config import WebComPyBuildConfig
from webcompy_server import (
    PREBUILD_SCHEMA_VERSION,
    PrebuildManifest,
    create_prebuilt_asgi_app,
    load_prebuild_manifest,
)
from webcompy_server._html import PYSCRIPT_VERSION
from webcompy_server._prebuild import validate_prebuild_manifest


def _base_manifest_dict(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "schema_version": PREBUILD_SCHEMA_VERSION,
        "webcompy_version": "0.0.17",
        "pyscript_version": PYSCRIPT_VERSION,
        "app_package_name": "hybrid_demo",
        "app_version": "0.1.0",
        "base_url": "/",
        "wheel_mode": "bundled",
        "wheel_filename": "hybrid_demo-0+sha.12345678.zip",
        "fw_wheel_filename": "",
        "extra_wheel_filenames": None,
        "pyodide_package_names": [],
        "wasm_serving": "cdn",
        "wasm_asset_files": {},
        "runtime_serving": "cdn",
        "runtime_asset_files": [],
        "lockfile_url": None,
        "resource_allow_list": [],
        "resource_version": None,
        "static_files": [],
        "static_routes": [],
        "asset_hashes": {"_webcompy-ui/index.css": "a1b2c3d4"},
        "pwa_enabled": False,
        "loading_template_html": None,
        "prerender_mode": "static",
        "prerendered_routes": {"": "index.html"},
        "has_404_html": True,
        "ssr_enabled": True,
    }
    data.update(overrides)
    return data


def _make_hybrid_router_app() -> WebComPyApp:
    @define_component()
    def HomePage(_ctx: Any):
        return html.BUTTON(
            {
                "id": "hybrid-home-btn",
                "data-wc-state": "active=false",
                "data-wc-local": "click:toggle:active",
                "data-wc-replay": "click",
            },
            "Home",
        )

    @define_component()
    def ItemPage(ctx: Any):
        item_id = ctx.props.path_params.get("item_id", "none")
        return html.DIV(
            {
                "id": "hybrid-item",
                "data-wc-state": "open=false",
                "data-wc-local": "click:toggle:open",
            },
            f"Item: {item_id}",
        )

    @define_component()
    def SiteShell(_ctx: Any):
        return html.DIV({}, RouterView())

    router = Router(
        {"path": "/", "component": HomePage},
        {"path": "/items/{item_id}", "component": ItemPage},
        mode="history",
        preload=False,
    )
    return WebComPyApp(
        root_component=SiteShell,
        router=router,
        config=WebComPyAppConfig(),
    )


def _create_temp_app_pkg(
    tmp_path: Path, app: WebComPyApp, pkg_name: str = "hybrid_demo"
) -> tuple[Path, types.ModuleType]:
    pkg_dir = tmp_path / pkg_name
    pkg_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "static").mkdir(exist_ok=True)
    lock_cache = (
        pkg_dir / ".webcompy_modules" / "pyodide-lock" / f"pyodide-lock-{get_pyodide_version(PYSCRIPT_VERSION)}.json"
    )
    lock_cache.parent.mkdir(parents=True, exist_ok=True)
    lock_cache.write_text(json.dumps({"packages": {}}), encoding="utf-8")

    mod_path = pkg_dir / "app.py"
    mod_path.write_text("# prebuild hybrid test app\n", encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"{pkg_name}_{tmp_path.name}", mod_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.app = app  # type: ignore[attr-defined]
    return pkg_dir, mod


class TestPrebuildManifestHybridSerialization:
    def test_default_pyodide_omits_hybrid_keys(self, tmp_path: Path):
        data = _base_manifest_dict()
        manifest = PrebuildManifest.from_dict(data, prebuilt_dir=tmp_path)
        assert manifest.runtime_mode == "pyodide"
        assert manifest.mpy_wheel_filename == ""
        assert manifest.app_worker_script == ""

        dumped = manifest.to_dict()
        assert "runtime_mode" not in dumped
        assert "mpy_wheel_filename" not in dumped
        assert "app_worker_script" not in dumped

        py_path = _emit_python_manifest(
            manifest,
            tmp_path / "emitted_pyodide.py",
            app_package_path=tmp_path,
            embed_resources=False,
        )
        source = py_path.read_text(encoding="utf-8")
        assert "runtime_mode=" not in source
        assert "mpy_wheel_filename=" not in source
        assert "app_worker_script=" not in source

    def test_hybrid_roundtrip_and_python_emit(self, tmp_path: Path):
        data = _base_manifest_dict(
            runtime_mode="micropython-worker",
            mpy_wheel_filename="webcompy_mpy-0+sha.12345678.zip",
            app_worker_script="_wc_app_worker-abcdef01.py",
        )
        manifest = PrebuildManifest.from_dict(data, prebuilt_dir=tmp_path)
        assert manifest.runtime_mode == "micropython-worker"
        assert manifest.mpy_wheel_filename == "webcompy_mpy-0+sha.12345678.zip"
        assert manifest.app_worker_script == "_wc_app_worker-abcdef01.py"
        assert manifest.to_dict() == data

        py_path = _emit_python_manifest(
            manifest,
            tmp_path / "emitted_hybrid.py",
            app_package_path=tmp_path,
            embed_resources=False,
        )
        source = py_path.read_text(encoding="utf-8")
        assert "runtime_mode='micropython-worker'" in source
        assert "mpy_wheel_filename='webcompy_mpy-0+sha.12345678.zip'" in source
        assert "app_worker_script='_wc_app_worker-abcdef01.py'" in source

        spec = importlib.util.spec_from_file_location("emitted_hybrid_test_mod", py_path)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        loaded: PrebuildManifest = mod.PREBUILD
        assert loaded.runtime_mode == "micropython-worker"
        assert loaded.mpy_wheel_filename == "webcompy_mpy-0+sha.12345678.zip"
        assert loaded.app_worker_script == "_wc_app_worker-abcdef01.py"


class TestPrebuildHybridValidation:
    @pytest.mark.parametrize(
        "overrides",
        [
            {"runtime_mode": "wasm-magic"},
            {"runtime_mode": None},
            {
                "runtime_mode": "micropython-worker",
                "mpy_wheel_filename": "",
                "app_worker_script": "_wc_app_worker-12345678.py",
            },
            {
                "runtime_mode": "micropython-worker",
                "mpy_wheel_filename": "webcompy_mpy-0+sha.12345678.zip",
                "app_worker_script": "",
            },
            {
                "runtime_mode": "micropython-worker",
                "mpy_wheel_filename": "../evil.zip",
                "app_worker_script": "_wc_app_worker-12345678.py",
            },
            {
                "runtime_mode": "micropython-worker",
                "mpy_wheel_filename": "webcompy_mpy-0+sha.12345678.zip",
                "app_worker_script": "sub/app.py",
            },
            {
                "runtime_mode": "micropython-worker",
                "mpy_wheel_filename": "bad.whl",
                "app_worker_script": "_wc_app_worker-12345678.py",
            },
            {
                "runtime_mode": "micropython-worker",
                "mpy_wheel_filename": "webcompy_mpy-0+sha.12345678.zip",
                "app_worker_script": "bad.txt",
            },
            {"mpy_wheel_filename": None},
            {"app_worker_script": 123},
        ],
    )
    def test_from_dict_rejects_invalid_hybrid_metadata(self, overrides: dict[str, object]):
        data = _base_manifest_dict(**overrides)
        with pytest.raises(WebComPyException, match="Invalid prebuild manifest"):
            PrebuildManifest.from_dict(data)

    def test_validate_prebuild_manifest_checks_files_in_o1(self, tmp_path: Path):
        app = _make_hybrid_router_app()
        public_dir = tmp_path / "public"
        (public_dir / "_webcompy-app-package").mkdir(parents=True)
        (public_dir / "_webcompy-worker").mkdir(parents=True)
        (public_dir / "_webcompy-app-package" / "hybrid_demo-0+sha.12345678.zip").write_bytes(b"app")

        manifest = PrebuildManifest.from_dict(
            _base_manifest_dict(
                runtime_mode="micropython-worker",
                mpy_wheel_filename="webcompy_mpy-0+sha.12345678.zip",
                app_worker_script="_wc_app_worker-abcdef01.py",
            ),
            prebuilt_dir=tmp_path,
        )

        with pytest.raises(WebComPyException, match="MicroPython renderer archive not found"):
            validate_prebuild_manifest(manifest, app, serve_assets=True)

        (public_dir / "_webcompy-app-package" / "webcompy_mpy-0+sha.12345678.zip").write_bytes(b"mpy")
        with pytest.raises(WebComPyException, match="App Worker script not found"):
            validate_prebuild_manifest(manifest, app, serve_assets=True)

        (public_dir / "_webcompy-worker" / "_wc_app_worker-abcdef01.py").write_text("pass\n", encoding="utf-8")
        validate_prebuild_manifest(manifest, app, serve_assets=True)


class TestPrebuildHybridEndToEnd:
    def test_prebuild_app_and_prebuilt_asgi_serve_hybrid_assets_and_dynamic_ssr(self, tmp_path: Path):
        app = _make_hybrid_router_app()
        _pkg_dir, mod = _create_temp_app_pkg(tmp_path, app)
        emit_path = tmp_path / "prebuilt_mod.py"
        prebuilt_dir = tmp_path / "build_out"

        build_config = WebComPyBuildConfig(
            mod,
            dependencies=[],
            serve_all_deps=False,
            runtime_serving="cdn",
            prerender="static",
            runtime_mode="micropython-worker",
        )
        out_dir = prebuild_app(
            app,
            build_config,
            output_dir=prebuilt_dir,
            emit_python_path=emit_path,
            embed_resources=False,
        )
        assert out_dir == prebuilt_dir.resolve()

        manifest = load_prebuild_manifest(out_dir)
        assert manifest.runtime_mode == "micropython-worker"
        assert manifest.mpy_wheel_filename.startswith("webcompy_mpy-0+sha.")
        assert manifest.mpy_wheel_filename.endswith(".zip")
        assert manifest.app_worker_script.startswith("_wc_app_worker-")
        assert manifest.app_worker_script.endswith(".py")

        mpy_file = out_dir / "public" / "_webcompy-app-package" / manifest.mpy_wheel_filename
        worker_file = out_dir / "public" / "_webcompy-worker" / manifest.app_worker_script
        assert mpy_file.is_file()
        assert worker_file.is_file()

        spec = importlib.util.spec_from_file_location("emitted_prebuilt_hybrid", emit_path)
        assert spec is not None and spec.loader is not None
        emitted_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(emitted_mod)
        assert emitted_mod.PREBUILD.runtime_mode == "micropython-worker"
        assert emitted_mod.PREBUILD.mpy_wheel_filename == manifest.mpy_wheel_filename
        assert emitted_mod.PREBUILD.app_worker_script == manifest.app_worker_script

        asgi = create_prebuilt_asgi_app(app, out_dir)

        async def _verify_http() -> None:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=asgi),
                base_url="http://testserver",
            ) as client:
                mpy_resp = await client.get(f"/_webcompy-app-package/{manifest.mpy_wheel_filename}")
                assert mpy_resp.status_code == 200
                assert mpy_resp.headers["cache-control"] == "public, max-age=31536000, immutable"

                worker_resp = await client.get(f"/_webcompy-worker/{manifest.app_worker_script}")
                assert worker_resp.status_code == 200
                assert worker_resp.headers["cache-control"] == "public, max-age=31536000, immutable"
                assert "run_app_worker" in worker_resp.text

                static_home = await client.get("/", headers={"Accept": "text/html"})
                assert static_home.status_code == 200
                assert '<script type="mpy"' in static_home.text
                assert 'id="wc-manifest"' in static_home.text
                assert '<script type="py"' not in static_home.text

                dynamic_ssr = await client.get("/items/42", headers={"Accept": "text/html"})
                assert dynamic_ssr.status_code == 200
                assert "Item: 42" in dynamic_ssr.text
                assert '<script type="mpy"' in dynamic_ssr.text
                assert 'id="wc-manifest"' in dynamic_ssr.text
                assert '<script type="py"' not in dynamic_ssr.text
                assert '"open":false' in dynamic_ssr.text

        asyncio.run(_verify_http())
