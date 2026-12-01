from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import zipfile
from pathlib import Path
from typing import Any
from unittest.mock import patch

import httpx
import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from webcompy.app import WebComPyApp
from webcompy.components import define_component
from webcompy.elements import html
from webcompy.exception import WebComPyException
from webcompy.router import Router, RouterView
from webcompy_cli._build import _build_output_exclude_prefixes, _detect_resources, get_webcompy_packge_dir
from webcompy_cli._server import create_asgi_app
from webcompy_cli._wheel_builder import make_webcompy_app_package
from webcompy_cli.config import StaticRoute as CliStaticRoute
from webcompy_cli.config import WebComPyBuildConfig
from webcompy_server import PREBUILD_MANIFEST_FILENAME, PREBUILD_SCHEMA_VERSION
from webcompy_server import StaticRoute as ServerStaticRoute
from webcompy_server._html import PYSCRIPT_VERSION


def _make_package_module(root: Path, pkg_name: str = "demo_pkg") -> tuple[Path, Any, WebComPyApp]:
    pkg_dir = root / pkg_name
    pkg_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")

    @define_component()
    def HomeView(_ctx: Any):
        return html.DIV({}, "home")

    @define_component()
    def AppShell(_ctx: Any):
        return html.DIV({}, RouterView())

    app = WebComPyApp(
        root_component=AppShell,
        router=Router({"path": "/", "component": HomeView}, mode="history", preload=False),
    )

    mod_path = pkg_dir / "app.py"
    mod_path.write_text("# stub\n", encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"{pkg_name}_test_mod", mod_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.app = app  # type: ignore[attr-defined]
    return pkg_dir, mod, app


class TestBuildConfigPrebuildFieldsAndStaticRouteIdentity:
    def test_defaults_and_static_route_reexport_identity(self, tmp_path: Path) -> None:
        _, mod, _ = _make_package_module(tmp_path)
        cfg = WebComPyBuildConfig(mod)
        assert cfg.prebuild_dir == ".webcompy-build"
        assert cfg.prerender == "none"
        assert CliStaticRoute is ServerStaticRoute

    @pytest.mark.parametrize("bad_prerender", ["partial", "", "SSG"])
    def test_invalid_prerender_raises(self, tmp_path: Path, bad_prerender: str) -> None:
        _, mod, _ = _make_package_module(tmp_path)
        with pytest.raises(WebComPyException, match="Invalid prerender"):
            WebComPyBuildConfig(mod, prerender=bad_prerender)  # type: ignore[arg-type]

    @pytest.mark.parametrize("bad_dir", ["", "   "])
    def test_empty_prebuild_dir_raises(self, tmp_path: Path, bad_dir: str) -> None:
        _, mod, _ = _make_package_module(tmp_path)
        with pytest.raises(WebComPyException, match="Invalid prebuild_dir"):
            WebComPyBuildConfig(mod, prebuild_dir=bad_dir)


class TestSelfIngestionExclusions:
    def test_detect_resources_and_wheel_builder_exclude_prebuild_and_staging_dirs(self, tmp_path: Path) -> None:
        pkg_dir, mod, _ = _make_package_module(tmp_path, pkg_name="sample_app")
        (pkg_dir / "assets").mkdir()
        (pkg_dir / "assets" / "note.txt").write_text("real resource", encoding="utf-8")

        for leaked_rel in (
            ".webcompy-build/prebuild.json",
            ".webcompy-build/public/_webcompy-ui/index.css",
            ".webcompy-build/public/fake_pkg/__init__.py",
            ".webcompy-build/public/fake_mod.py",
            "..webcompy-build.staging-123/public/style.css",
            "..webcompy-build.staging-123/public/mod.py",
            "custom_out/prebuild.json",
            "custom_out/public/style.css",
            "custom_dist/dist_file.txt",
            "custom_dist/sub/__init__.py",
        ):
            target = pkg_dir / leaked_rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("leaked", encoding="utf-8")

        cfg = WebComPyBuildConfig(mod, prebuild_dir="custom_out", dist="custom_dist")
        prefixes = _build_output_exclude_prefixes(cfg)

        resources = _detect_resources(pkg_dir, None, None, extra_excluded_prefixes=prefixes)
        assert resources == frozenset({"assets/note.txt"})

        wheel_out = tmp_path / "wheel_out"
        wheel_out.mkdir()
        whl_path = make_webcompy_app_package(
            wheel_out,
            get_webcompy_packge_dir(),
            pkg_dir,
            "0.1.0",
            skip_webcompy=True,
            exclude_rel_prefixes=prefixes,
        )
        with zipfile.ZipFile(whl_path) as zf:
            names = zf.namelist()

        assert "sample_app/__init__.py" in names
        assert "sample_app/app.py" in names
        assert not any(
            bad in name for name in names for bad in (".webcompy-build", ".staging-", "custom_out", "custom_dist")
        )


class TestCreateAsgiAppPrebuiltDelegation:
    def _write_prebuilt(self, target: Path, pkg_name: str, *, ssr_enabled: bool = True) -> None:
        public_dir = target / "public"
        (public_dir / "_webcompy-app-package").mkdir(parents=True)
        (public_dir / "_webcompy-ui").mkdir(parents=True)
        (public_dir / "_webcompy-app-package" / f"{pkg_name}-0.1.0-py3-none-any.whl").write_bytes(b"whl")
        (public_dir / "_webcompy-ui" / "index.css").write_bytes(b"body{}")
        (public_dir / "robots.txt").write_text("User-agent: *\n", encoding="utf-8")
        if not ssr_enabled:
            (public_dir / "index.html").write_text("<html><body>STATIC</body></html>", encoding="utf-8")
        manifest = {
            "schema_version": PREBUILD_SCHEMA_VERSION,
            "webcompy_version": importlib.metadata.version("webcompy"),
            "pyscript_version": PYSCRIPT_VERSION,
            "app_package_name": pkg_name,
            "app_version": "0.1.0",
            "base_url": "/",
            "wheel_mode": "bundled",
            "wheel_filename": f"{pkg_name}-0.1.0-py3-none-any.whl",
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
            "static_files": ["robots.txt"],
            "static_routes": [],
            "asset_hashes": {"_webcompy-ui/index.css": "12345678"},
            "pwa_enabled": False,
            "loading_template_html": None,
            "prerender_mode": "all" if not ssr_enabled else "none",
            "prerendered_routes": {"": "index.html"} if not ssr_enabled else {},
            "has_404_html": False,
            "ssr_enabled": ssr_enabled,
        }
        (target / PREBUILD_MANIFEST_FILENAME).write_text(json.dumps(manifest), encoding="utf-8")

    def test_prebuilt_dir_rejects_dev_mode(self, tmp_path: Path) -> None:
        _, mod, app = _make_package_module(tmp_path)
        prebuilt_dir = tmp_path / "prebuilt"
        self._write_prebuilt(prebuilt_dir, "demo_pkg")
        cfg = WebComPyBuildConfig(mod)

        with pytest.raises(WebComPyException, match="mode='dev'"):
            create_asgi_app(app, cfg, mode="dev", prebuilt_dir=prebuilt_dir)

    @pytest.mark.asyncio
    async def test_prebuilt_dir_skips_resolve_build_artifacts_and_honors_serve_assets(self, tmp_path: Path) -> None:
        _, mod, app = _make_package_module(tmp_path)
        prebuilt_dir = tmp_path / "prebuilt"
        self._write_prebuilt(prebuilt_dir, "demo_pkg", ssr_enabled=False)

        static_factory_calls = 0

        def _failing_factory() -> list[CliStaticRoute]:
            nonlocal static_factory_calls
            static_factory_calls += 1
            return []

        api_app = Starlette(routes=[Route("/ping", lambda _req: JSONResponse({"ok": True}))])
        cfg = WebComPyBuildConfig(mod, static_routes=_failing_factory)
        cfg.server.mounts = lambda: {"/api": api_app}

        with (
            patch("webcompy_cli._server.resolve_build_artifacts") as mock_resolve,
            patch("webcompy_cli._server.get_static_files") as mock_static,
        ):
            serving_assets = create_asgi_app(app, cfg, mode="prod", prebuilt_dir=prebuilt_dir, serve_assets=True)
            serving_no_assets = create_asgi_app(app, cfg, mode="prod", prebuilt_dir=prebuilt_dir, serve_assets=False)

        mock_resolve.assert_not_called()
        mock_static.assert_not_called()
        assert static_factory_calls == 0
        assert serving_assets.artifacts is None
        assert serving_assets.needs_hash_prerender is False
        assert serving_no_assets.needs_hash_prerender is False

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=serving_assets.asgi),
            base_url="http://testserver",
        ) as client:
            assert (await client.get("/")).text == "<html><body>STATIC</body></html>"
            assert (await client.get("/robots.txt")).status_code == 200
            assert (await client.get("/api/ping")).json() == {"ok": True}

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=serving_no_assets.asgi),
            base_url="http://testserver",
        ) as client:
            assert (await client.get("/")).status_code == 404
            assert (await client.get("/robots.txt")).status_code == 404
            assert (await client.get("/api/ping")).json() == {"ok": True}
