from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import zipfile
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import httpx
import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from webcompy.app import WebComPyApp
from webcompy.components import define_component
from webcompy.elements import raw as html
from webcompy.exception import WebComPyException
from webcompy.router import Router, RouterView
from webcompy.ui._styles import load_ui_styles_manifest
from webcompy_cli._build import _build_output_exclude_prefixes, _detect_resources, get_webcompy_packge_dir
from webcompy_cli._server import create_asgi_app
from webcompy_cli._wheel_builder import make_webcompy_app_package
from webcompy_cli.config import StaticRoute as CliStaticRoute
from webcompy_cli.config import WebComPyBuildConfig
from webcompy_server import PREBUILD_MANIFEST_FILENAME, PREBUILD_SCHEMA_VERSION
from webcompy_server import StaticRoute as ServerStaticRoute
from webcompy_server._html import PYODIDE_VERSION

_UI_CSS_FILES: dict[str, str] = dict(load_ui_styles_manifest())
_STATIC_CSS_FILES: dict[str, str] = {"site.css": "_webcompy-static/site.1234abcd.css"}


def _write_hashed_css_files(public_dir: Path) -> None:
    for hashed_name in _UI_CSS_FILES.values():
        target = public_dir / "_webcompy-ui" / hashed_name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"body{}")
    for hashed_rel in _STATIC_CSS_FILES.values():
        target = public_dir / hashed_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"body{margin:0;}")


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
    cast("Any", mod).app = app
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
            WebComPyBuildConfig(mod, prerender=cast("Any", bad_prerender))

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
        _write_hashed_css_files(public_dir)
        (public_dir / "robots.txt").write_text("User-agent: *\n", encoding="utf-8")
        if not ssr_enabled:
            (public_dir / "index.html").write_text("<html><body>STATIC</body></html>", encoding="utf-8")
        manifest = {
            "schema_version": PREBUILD_SCHEMA_VERSION,
            "webcompy_version": importlib.metadata.version("webcompy"),
            "pyodide_version": PYODIDE_VERSION,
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
            "ui_css_files": dict(_UI_CSS_FILES),
            "static_css_files": dict(_STATIC_CSS_FILES),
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

    @pytest.mark.asyncio
    async def test_prebuilt_serves_worker_scripts_and_injects_html_meta_threadlessly(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        import asyncio

        from bs4 import BeautifulSoup

        import webcompy.utils._environment as env_mod
        import webcompy_server._asgi as asgi_mod
        from webcompy_server import create_prebuilt_asgi_app

        pkg_dir, mod, _ = _make_package_module(tmp_path / "pkg")
        prebuilt_dir = tmp_path / "prebuilt"
        public_dir = prebuilt_dir / "public"
        (public_dir / "_webcompy-app-package").mkdir(parents=True)
        (public_dir / "_webcompy-ui").mkdir(parents=True)
        (public_dir / "_webcompy-worker").mkdir(parents=True)
        (public_dir / "_webcompy-app-package" / "demo_pkg-0.1.0-py3-none-any.whl").write_bytes(b"whl")
        _write_hashed_css_files(public_dir)
        (public_dir / "_webcompy-worker" / "math-1234abcd.py").write_bytes(b"run_worker(worker)\n")
        manifest = {
            "schema_version": PREBUILD_SCHEMA_VERSION,
            "webcompy_version": importlib.metadata.version("webcompy"),
            "pyodide_version": PYODIDE_VERSION,
            "app_package_name": "demo_pkg",
            "app_version": "0.1.0",
            "base_url": "/sub/",
            "wheel_mode": "bundled",
            "wheel_filename": "demo_pkg-0.1.0-py3-none-any.whl",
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
            "ui_css_files": dict(_UI_CSS_FILES),
            "static_css_files": dict(_STATIC_CSS_FILES),
            "pwa_enabled": False,
            "loading_template_html": None,
            "prerender_mode": "none",
            "prerendered_routes": {},
            "has_404_html": False,
            "ssr_enabled": True,
            "worker_scripts": {"math": "math-1234abcd.py"},
        }
        (prebuilt_dir / PREBUILD_MANIFEST_FILENAME).write_text(json.dumps(manifest), encoding="utf-8")

        @define_component()
        def SubHome(_ctx: Any):
            return html.DIV({}, "subhome")

        @define_component()
        def SubShell(_ctx: Any):
            return html.DIV({}, RouterView())

        from webcompy.app import WebComPyAppConfig

        sub_app = WebComPyApp(
            root_component=SubShell,
            router=Router({"path": "/", "component": SubHome}, mode="history", preload=False),
            config=WebComPyAppConfig(base_url="/sub/"),
        )
        asgi = create_prebuilt_asgi_app(sub_app, prebuilt_dir)

        def _forbid_file_response(*_a: Any, **_kw: Any) -> Any:
            raise AssertionError("FileResponse must not be constructed when IS_EMSCRIPTEN=True")

        async def _forbid_to_thread(*_a: Any, **_kw: Any) -> Any:
            raise AssertionError("asyncio.to_thread must not be called when IS_EMSCRIPTEN=True")

        monkeypatch.setattr(env_mod, "IS_EMSCRIPTEN", True)
        monkeypatch.setattr(asgi_mod, "FileResponse", _forbid_file_response)
        monkeypatch.setattr(asyncio, "to_thread", _forbid_to_thread)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi),
            base_url="http://testserver",
        ) as client:
            r_html = await client.get("/sub/")
            r_worker_prefixed = await client.get("/sub/_webcompy-worker/math-1234abcd.py")
            r_worker_root = await client.get("/_webcompy-worker/math-1234abcd.py")
            r_worker_404 = await client.get("/sub/_webcompy-worker/unknown.py")

        assert r_html.status_code == 200
        soup = BeautifulSoup(r_html.text, "html.parser")
        manifest_el = soup.find("script", attrs={"id": "wc-manifest", "type": "application/json"})
        assert manifest_el is not None
        manifest_data = json.loads(manifest_el.string or "")
        assert manifest_data["workers"]["entries"]["math"] == {
            "role": "compute",
            "script_url": "/sub/_webcompy-worker/math-1234abcd.py",
        }

        for resp in (r_worker_prefixed, r_worker_root):
            assert resp.status_code == 200
            assert resp.headers["content-type"].lower() == "text/x-python; charset=utf-8"
            assert resp.headers["cache-control"] == "public, max-age=31536000, immutable"
            assert resp.content == b"run_worker(worker)\n"

        assert r_worker_404.status_code == 404
        _ = (pkg_dir, mod)

    @pytest.mark.asyncio
    async def test_create_prebuilt_asgi_app_serves_worker_deps_and_emits_configs(self, tmp_path: Path) -> None:
        from bs4 import BeautifulSoup

        from webcompy.app import WebComPyAppConfig
        from webcompy_server import create_prebuilt_asgi_app
        from webcompy_server._prebuild import PREBUILD_MANIFEST_FILENAME, PREBUILD_SCHEMA_VERSION

        prebuilt_dir = tmp_path / ".webcompy-build"
        public_dir = prebuilt_dir / "public"
        app_pkg_dir = public_dir / "_webcompy-app-package"
        worker_dir = public_dir / "_webcompy-worker"
        wasm_dir = public_dir / "_webcompy-assets" / "packages"
        app_pkg_dir.mkdir(parents=True)
        worker_dir.mkdir(parents=True)
        wasm_dir.mkdir(parents=True)
        (public_dir / "_webcompy-ui").mkdir(parents=True)
        _write_hashed_css_files(public_dir)

        app_zip = "sub_app-0+sha.12345678.zip"
        worker_zip = "worker_math_deps-0+sha.deadbeef.zip"
        numpy_whl = "numpy-2.0.0.whl"
        (app_pkg_dir / app_zip).write_bytes(b"mainzip")
        (app_pkg_dir / worker_zip).write_bytes(b"workerzip")
        (worker_dir / "math-1234abcd.py").write_text("run_worker(worker)\n", encoding="utf-8")
        (wasm_dir / numpy_whl).write_bytes(b"numpywhl")

        manifest = {
            "schema_version": PREBUILD_SCHEMA_VERSION,
            "webcompy_version": importlib.metadata.version("webcompy"),
            "pyodide_version": PYODIDE_VERSION,
            "app_package_name": "sub_app",
            "app_version": "0.0.1",
            "base_url": "/sub/",
            "wheel_mode": "bundled",
            "wheel_filename": app_zip,
            "fw_wheel_filename": "",
            "extra_wheel_filenames": None,
            "pyodide_package_names": [],
            "wasm_serving": "local",
            "wasm_asset_files": {"numpy": numpy_whl},
            "runtime_serving": "cdn",
            "runtime_asset_files": [],
            "lockfile_url": "https://cdn.example/pyodide-lock.json",
            "resource_allow_list": [],
            "resource_version": None,
            "static_files": [],
            "static_routes": [],
            "ui_css_files": dict(_UI_CSS_FILES),
            "static_css_files": dict(_STATIC_CSS_FILES),
            "pwa_enabled": False,
            "loading_template_html": None,
            "prerender_mode": "none",
            "prerendered_routes": {},
            "has_404_html": False,
            "ssr_enabled": True,
            "worker_scripts": {"math": "math-1234abcd.py"},
            "worker_packages": {"math": ["numpy"]},
            "worker_dep_archives": {"math": worker_zip},
        }
        (prebuilt_dir / PREBUILD_MANIFEST_FILENAME).write_text(json.dumps(manifest), encoding="utf-8")

        @define_component()
        def WorkerPrebuiltHome(_ctx: Any):
            return html.DIV({}, "home")

        @define_component()
        def WorkerPrebuiltShell(_ctx: Any):
            return html.DIV({}, RouterView())

        sub_app = WebComPyApp(
            root_component=WorkerPrebuiltShell,
            router=Router({"path": "/", "component": WorkerPrebuiltHome}, mode="history", preload=False),
            config=WebComPyAppConfig(base_url="/sub/"),
        )
        asgi = create_prebuilt_asgi_app(sub_app, prebuilt_dir)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi),
            base_url="http://testserver",
        ) as client:
            r_html = await client.get("/sub/")
            r_worker_zip = await client.get(f"/sub/_webcompy-app-package/{worker_zip}")
            r_wasm = await client.get(f"/sub/_webcompy-assets/packages/{numpy_whl}")

        assert r_html.status_code == 200
        assert r_worker_zip.status_code == 200
        assert r_worker_zip.content == b"workerzip"
        assert r_wasm.status_code == 200

        soup = BeautifulSoup(r_html.text, "html.parser")
        manifest_el = soup.find("script", attrs={"id": "wc-manifest", "type": "application/json"})
        assert manifest_el is not None
        manifest_data = json.loads(manifest_el.string or "")
        py_cfg = manifest_data["pyodide"]
        assert "packages" not in py_cfg
        assert "lockfile_url" not in py_cfg
        preload_hrefs = [str(el.get("href", "")) for el in soup.find_all("link", attrs={"rel": "preload"})]
        assert not any(worker_zip in href for href in preload_hrefs)

        assert soup.find("meta", attrs={"name": "webcompy-worker-configs"}) is None
        assert manifest_data["workers"]["entries"]["math"] == {
            "role": "compute",
            "script_url": "/sub/_webcompy-worker/math-1234abcd.py",
            "config": {
                "packages": [f"/sub/_webcompy-assets/packages/{numpy_whl}"],
                "lockfile_url": "https://cdn.example/pyodide-lock.json",
                "files": {f"/sub/_webcompy-app-package/{worker_zip}": "./_wc_worker_deps"},
            },
        }

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("main_pkgs", "worker_pkgs", "expect_main_lockfile", "expect_worker_lockfile"),
        [
            (["six"], {"math": ["numpy"]}, False, True),
            (["numpy"], {"math": ["six"]}, True, False),
        ],
    )
    async def test_create_prebuilt_asgi_app_lockfile_url_parity(
        self,
        tmp_path: Path,
        main_pkgs: list[str],
        worker_pkgs: dict[str, list[str]],
        expect_main_lockfile: bool,
        expect_worker_lockfile: bool,
    ) -> None:
        from bs4 import BeautifulSoup

        from webcompy.app import WebComPyAppConfig
        from webcompy_server import create_prebuilt_asgi_app
        from webcompy_server._prebuild import PREBUILD_MANIFEST_FILENAME, PREBUILD_SCHEMA_VERSION

        prebuilt_dir = tmp_path / ".webcompy-build"
        public_dir = prebuilt_dir / "public"
        app_pkg_dir = public_dir / "_webcompy-app-package"
        worker_dir = public_dir / "_webcompy-worker"
        wasm_dir = public_dir / "_webcompy-assets" / "packages"
        app_pkg_dir.mkdir(parents=True)
        worker_dir.mkdir(parents=True)
        wasm_dir.mkdir(parents=True)
        (public_dir / "_webcompy-ui").mkdir(parents=True)
        _write_hashed_css_files(public_dir)

        app_whl = "parity_app-0.0.1-py3-none-any.whl"
        numpy_whl = "numpy-2.0.0.whl"
        (app_pkg_dir / app_whl).write_bytes(b"appwhl")
        (worker_dir / "math-1234abcd.py").write_text("run_worker(worker)\n", encoding="utf-8")
        (wasm_dir / numpy_whl).write_bytes(b"numpywhl")

        lock_url = "https://cdn.example/pyodide-lock.json"
        manifest = {
            "schema_version": PREBUILD_SCHEMA_VERSION,
            "webcompy_version": importlib.metadata.version("webcompy"),
            "pyodide_version": PYODIDE_VERSION,
            "app_package_name": "parity_app",
            "app_version": "0.0.1",
            "base_url": "/",
            "wheel_mode": "bundled",
            "wheel_filename": app_whl,
            "fw_wheel_filename": "",
            "extra_wheel_filenames": None,
            "pyodide_package_names": main_pkgs,
            "wasm_serving": "local",
            "wasm_asset_files": {"numpy": numpy_whl},
            "runtime_serving": "cdn",
            "runtime_asset_files": [],
            "lockfile_url": lock_url,
            "resource_allow_list": [],
            "resource_version": None,
            "static_files": [],
            "static_routes": [],
            "ui_css_files": dict(_UI_CSS_FILES),
            "static_css_files": dict(_STATIC_CSS_FILES),
            "pwa_enabled": False,
            "loading_template_html": None,
            "prerender_mode": "none",
            "prerendered_routes": {},
            "has_404_html": False,
            "ssr_enabled": True,
            "worker_scripts": {"math": "math-1234abcd.py"},
            "worker_packages": worker_pkgs,
            "worker_dep_archives": {},
        }
        (prebuilt_dir / PREBUILD_MANIFEST_FILENAME).write_text(json.dumps(manifest), encoding="utf-8")

        @define_component()
        def ParityHome(_ctx: Any):
            return html.DIV({}, "home")

        @define_component()
        def ParityShell(_ctx: Any):
            return html.DIV({}, RouterView())

        app = WebComPyApp(
            root_component=ParityShell,
            router=Router({"path": "/", "component": ParityHome}, mode="history", preload=False),
            config=WebComPyAppConfig(base_url="/"),
        )
        asgi = create_prebuilt_asgi_app(app, prebuilt_dir)

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi),
            base_url="http://testserver",
        ) as client:
            r_html = await client.get("/")

        assert r_html.status_code == 200
        soup = BeautifulSoup(r_html.text, "html.parser")
        manifest_el = soup.find("script", attrs={"id": "wc-manifest", "type": "application/json"})
        assert manifest_el is not None
        manifest_data = json.loads(manifest_el.string or "")
        py_cfg = manifest_data["pyodide"]
        assert ("lockfile_url" in py_cfg) is expect_main_lockfile

        math_cfg = manifest_data["workers"]["entries"]["math"]["config"]
        assert ("lockfile_url" in math_cfg) is expect_worker_lockfile
