from __future__ import annotations

import importlib.util
import json
import types
import zipfile
from pathlib import Path
from typing import Any, cast

import httpx
import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.di._keys import ERROR_POLICY_KEY
from webcompy.elements import ErrorBoundary
from webcompy.elements import raw as html
from webcompy.router import Router, RouterContext, RouterView
from webcompy.ui._styles import load_ui_styles_manifest
from webcompy_cli import prebuild_app
from webcompy_cli._exception import WebComPyCliException
from webcompy_cli.config import ManifestConfig, PWAConfig, StaticRoute, WebComPyBuildConfig
from webcompy_server import create_prebuilt_asgi_app, load_prebuild_manifest
from webcompy_server._html import PYODIDE_VERSION


def _make_project(
    tmp_path: Path,
    app: WebComPyApp,
    *,
    pkg_name: str = "demo_site",
    with_static: bool = True,
    with_resource: bool = True,
    with_loading: bool = False,
) -> tuple[Path, types.ModuleType]:
    pkg_dir = tmp_path / pkg_name
    pkg_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    lock_cache = pkg_dir / ".webcompy_modules" / "pyodide-lock" / f"pyodide-lock-{PYODIDE_VERSION}.json"
    lock_cache.parent.mkdir(parents=True, exist_ok=True)
    lock_cache.write_text(json.dumps({"packages": {}}), encoding="utf-8")

    (pkg_dir / "static").mkdir(exist_ok=True)
    if with_static:
        (pkg_dir / "static" / "site.css").write_text("body { margin: 0; }", encoding="utf-8")

    if with_resource:
        (pkg_dir / "assets").mkdir(exist_ok=True)
        (pkg_dir / "assets" / "data.txt").write_text("resource-content", encoding="utf-8")

    if with_loading:
        (pkg_dir / "loading.html").write_text(
            '<div id="webcompy-loading"><span data-wc-status="">Boot</span></div>',
            encoding="utf-8",
        )

    mod_path = pkg_dir / "app.py"
    mod_path.write_text("# test app module\n", encoding="utf-8")
    spec = importlib.util.spec_from_file_location(f"{pkg_name}_{tmp_path.name}", mod_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    cast("Any", mod).app = app
    return pkg_dir, mod


def _make_basic_app(*, loading: dict[str, Any] | None = None, base_url: str = "/") -> WebComPyApp:
    @define_component()
    def HomePage(_ctx: Any):
        return html.DIV({"id": "home"}, "Home")

    @define_component()
    def AboutPage(_ctx: Any):
        return html.DIV({"id": "about"}, "About")

    @define_component()
    def SiteShell(_ctx: Any):
        return html.DIV({}, RouterView())

    router = Router(
        {"path": "/", "component": HomePage},
        {"path": "/about", "component": AboutPage},
        mode="history",
        preload=False,
    )
    return WebComPyApp(
        root_component=SiteShell,
        router=router,
        config=WebComPyAppConfig(base_url=base_url, loading=loading),
    )


class TestPrebuildAppLayoutsAndModes:
    @pytest.mark.asyncio
    async def test_prerender_none_with_explicit_route_and_loading_template(self, tmp_path: Path) -> None:
        @define_component()
        def HomePage(_ctx: Any):
            return html.DIV({}, "Home")

        @define_component()
        def OptInPage(_ctx: Any):
            return html.DIV({}, "OptIn")

        @define_component()
        def AppShell(_ctx: Any):
            return html.DIV({}, RouterView())

        router = Router(
            {"path": "/", "component": HomePage},
            {"path": "/opt-in", "component": OptInPage, "prerender": True},
            mode="history",
            preload=False,
        )
        app = WebComPyApp(
            root_component=AppShell,
            router=router,
            config=WebComPyAppConfig(loading={"template": "loading.html"}),
        )
        pkg_dir, mod = _make_project(tmp_path, app, with_loading=True)
        cfg = WebComPyBuildConfig(
            mod,
            dependencies=[],
            serve_all_deps=False,
            prerender="none",
            static_routes=lambda: [StaticRoute("/llms.txt", lambda: "# LLMs\n")],
        )

        prebuilt = prebuild_app(app, cfg)
        assert prebuilt == (pkg_dir / ".webcompy-build").resolve()
        assert (prebuilt / ".gitignore").read_text(encoding="utf-8") == "*\n"
        assert (prebuilt / "prebuild.json").is_file()

        public = prebuilt / "public"
        assert (public / "_webcompy-app-package").is_dir()
        assert (public / "_webcompy-ui" / load_ui_styles_manifest()["index.css"]).is_file()
        assert not (public / "_webcompy-ui" / "index.css").exists()
        assert (public / "_webcompy-resource" / "assets" / "data.txt").is_file()
        assert (public / "llms.txt").read_text(encoding="utf-8") == "# LLMs\n"
        assert not (public / "index.html").exists()
        assert (public / "opt-in" / "index.html").is_file()
        assert not (public / "404.html").exists()

        manifest = load_prebuild_manifest(prebuilt)
        assert manifest.schema_version == 3
        assert dict(manifest.ui_css_files) == dict(load_ui_styles_manifest())
        assert (public / manifest.static_css_files["site.css"]).read_text(encoding="utf-8") == "body { margin: 0; }"
        assert not (public / "site.css").exists()
        assert manifest.ssr_enabled is True
        assert manifest.has_404_html is False
        assert dict(manifest.prerendered_routes) == {"opt-in": "opt-in/index.html"}
        assert manifest.loading_template_html is not None
        assert "Boot" in manifest.loading_template_html

        (pkg_dir / "loading.html").unlink()
        asgi = create_prebuilt_asgi_app(app, prebuilt)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=asgi), base_url="http://test") as client:
            r_home = await client.get("/")
            r_opt = await client.get("/opt-in")
            r_llms = await client.get("/llms.txt")
        assert r_home.status_code == 200
        assert "Boot" in r_home.text
        assert r_opt.status_code == 200
        assert "OptIn" in r_opt.text
        assert r_llms.status_code == 200
        assert r_llms.text == "# LLMs\n"

    def test_prerender_static_hybrid_with_nested_overrides_and_path_params(self, tmp_path: Path) -> None:
        @define_component()
        def HomePage(_ctx: Any):
            return html.DIV({}, "Home")

        @define_component()
        def DocsLayout(_ctx: Any):
            return html.DIV({}, RouterView())

        @define_component()
        def DocsIndex(_ctx: Any):
            return html.DIV({}, "DocsIndex")

        @define_component()
        def DocsGuide(_ctx: Any):
            return html.DIV({}, "DocsGuide")

        @define_component()
        def ItemPage(ctx: ComponentContext[RouterContext]):
            return html.DIV({}, f"Item:{ctx.props.path_params.get('id', '')}")

        @define_component()
        def UserPage(ctx: ComponentContext[RouterContext]):
            return html.DIV({}, f"User:{ctx.props.path_params.get('id', '')}")

        @define_component()
        def DashPage(_ctx: Any):
            return html.DIV({}, "Dash")

        @define_component()
        def AppShell(_ctx: Any):
            return html.DIV({}, RouterView())

        router = Router(
            {"path": "/", "component": HomePage},
            {
                "path": "/docs",
                "component": DocsLayout,
                "prerender": False,
                "children": [
                    {"path": "/", "component": DocsIndex},
                    {"path": "/guide", "component": DocsGuide, "prerender": True},
                ],
            },
            {"path": "/items/{id}", "component": ItemPage, "path_params": [{"id": "a"}, {"id": "b"}]},
            {"path": "/users/{id}", "component": UserPage},
            {"path": "/dashboard", "component": DashPage, "prerender": False},
            mode="history",
            preload=False,
        )
        app = WebComPyApp(root_component=AppShell, router=router)
        _pkg_dir, mod = _make_project(tmp_path, app, with_static=False, with_resource=False)
        cfg = WebComPyBuildConfig(mod, dependencies=[], serve_all_deps=False, prerender="static")

        prebuilt = prebuild_app(app, cfg)
        public = prebuilt / "public"
        manifest = load_prebuild_manifest(prebuilt)

        assert manifest.ssr_enabled is True
        assert manifest.has_404_html is True
        assert (public / "404.html").is_file()
        assert dict(manifest.prerendered_routes) == {
            "": "index.html",
            "docs/guide": "docs/guide/index.html",
            "items/a": "items/a/index.html",
            "items/b": "items/b/index.html",
        }
        assert not (public / "docs" / "index.html").exists()
        assert not (public / "dashboard" / "index.html").exists()
        assert "Item:a" in (public / "items" / "a" / "index.html").read_text(encoding="utf-8")

    def test_prerender_static_disables_ssr_when_all_routes_enumerated(self, tmp_path: Path) -> None:
        app = _make_basic_app()
        _, mod = _make_project(tmp_path, app, with_static=False, with_resource=False)
        cfg = WebComPyBuildConfig(mod, dependencies=[], serve_all_deps=False, prerender="static")

        prebuilt = prebuild_app(app, cfg)
        manifest = load_prebuild_manifest(prebuilt)
        assert manifest.ssr_enabled is False
        assert manifest.has_404_html is True

    def test_prerender_all_history_and_errors(self, tmp_path: Path) -> None:
        app = _make_basic_app()
        _, mod = _make_project(tmp_path, app, with_static=False, with_resource=False)
        cfg = WebComPyBuildConfig(mod, dependencies=[], serve_all_deps=False, prerender="all")

        prebuilt = prebuild_app(app, cfg)
        manifest = load_prebuild_manifest(prebuilt)
        assert manifest.ssr_enabled is False
        assert manifest.has_404_html is True
        assert set(manifest.prerendered_routes.keys()) == {"", "about"}

    def test_prerender_all_rejects_unenumerated_and_prerender_false(self, tmp_path: Path) -> None:
        @define_component()
        def DynPage(_ctx: Any):
            return html.DIV({}, "dyn")

        @define_component()
        def AppShell(_ctx: Any):
            return html.DIV({}, RouterView())

        app_dyn = WebComPyApp(
            root_component=AppShell,
            router=Router({"path": "/users/{id}", "component": DynPage}, mode="history", preload=False),
        )
        _, mod_dyn = _make_project(tmp_path / "dyn", app_dyn, with_static=False, with_resource=False)
        with pytest.raises(WebComPyCliException, match="/users/\\{id\\}"):
            prebuild_app(app_dyn, WebComPyBuildConfig(mod_dyn, dependencies=[], prerender="all"))

        app_false = WebComPyApp(
            root_component=AppShell,
            router=Router({"path": "/priv", "component": DynPage, "prerender": False}, mode="history", preload=False),
        )
        _, mod_false = _make_project(tmp_path / "false", app_false, with_static=False, with_resource=False)
        with pytest.raises(WebComPyCliException, match="/priv"):
            prebuild_app(app_false, WebComPyBuildConfig(mod_false, dependencies=[], prerender="all"))

    @pytest.mark.parametrize("mode", ["none", "static", "all"])
    def test_hash_mode_matrix(self, tmp_path: Path, mode: str) -> None:
        @define_component()
        def HashShell(_ctx: Any):
            return html.DIV({}, "HASH_SHELL")

        app = WebComPyApp(
            root_component=HashShell,
            router=Router({"path": "/", "component": HashShell}, mode="hash", preload=False),
        )
        _, mod = _make_project(tmp_path, app, with_static=False, with_resource=False)
        cfg = WebComPyBuildConfig(mod, dependencies=[], serve_all_deps=False, prerender=cast("Any", mode))

        prebuilt = prebuild_app(app, cfg)
        manifest = load_prebuild_manifest(prebuilt)
        if mode == "none":
            assert manifest.ssr_enabled is True
            assert dict(manifest.prerendered_routes) == {}
            assert not (prebuilt / "public" / "index.html").exists()
        else:
            assert manifest.ssr_enabled is False
            assert dict(manifest.prerendered_routes) == {"": "index.html"}
            assert "HASH_SHELL" in (prebuilt / "public" / "index.html").read_text(encoding="utf-8")


class TestPrebuildErrorPolicySafetyAndRollback:
    def test_error_boundary_fails_fast_and_does_not_mutate_app(self, tmp_path: Path) -> None:
        @define_component()
        def BrokenPage(_ctx: Any):
            raise RuntimeError("component-ssg-boom")

        @define_component()
        def AppShell(_ctx: Any):
            return ErrorBoundary(
                children=lambda: RouterView(),
                fallback=lambda _err, _reset: html.DIV({}, "FALLBACK_HTML"),
            )

        app = WebComPyApp(
            root_component=AppShell,
            router=Router({"path": "/", "component": BrokenPage}, mode="history", preload=False),
        )
        app.provide(ERROR_POLICY_KEY, "fallback")
        ops_before = list(app._deferred_ops)
        _, mod = _make_project(tmp_path, app, with_static=False, with_resource=False)
        cfg = WebComPyBuildConfig(mod, dependencies=[], serve_all_deps=False, prerender="all")

        with pytest.raises(RuntimeError, match="component-ssg-boom"):
            prebuild_app(app, cfg)

        assert app._deferred_ops == ops_before
        assert not (cfg.app_package_path / cfg.prebuild_dir).exists()
        assert not (tmp_path / "demo_site" / ".webcompy-build").exists()

    def test_atomic_rollback_preserves_existing_prebuilt_dir_on_failure(self, tmp_path: Path) -> None:
        should_fail = False

        @define_component()
        def MaybeFailPage(_ctx: Any):
            if should_fail:
                raise RuntimeError("mid-render-failure")
            return html.DIV({}, "VALID_BUILD_V1")

        @define_component()
        def AppShell(_ctx: Any):
            return html.DIV({}, RouterView())

        app = WebComPyApp(
            root_component=AppShell,
            router=Router({"path": "/", "component": MaybeFailPage}, mode="history", preload=False),
        )
        pkg_dir, mod = _make_project(tmp_path, app, with_static=False, with_resource=False)
        cfg = WebComPyBuildConfig(mod, dependencies=[], serve_all_deps=False, prerender="all")

        prebuilt = prebuild_app(app, cfg)
        v1_html = (prebuilt / "public" / "index.html").read_text(encoding="utf-8")
        assert "VALID_BUILD_V1" in v1_html

        should_fail = True
        with pytest.raises(RuntimeError, match="mid-render-failure"):
            prebuild_app(app, cfg)

        assert (prebuilt / "public" / "index.html").read_text(encoding="utf-8") == v1_html
        assert list(pkg_dir.glob("*.staging-*")) == []
        assert not any(p.name.startswith("..webcompy-build.staging-") for p in pkg_dir.iterdir())

    def test_dangerous_output_paths_rejected_without_touching_files(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        app = _make_basic_app()
        workspace = tmp_path / "workspace"
        workspace.mkdir()
        pkg_dir, mod = _make_project(workspace / "repo", app, with_static=False, with_resource=False)
        sentinel = workspace / "keep.txt"
        sentinel.write_text("keep", encoding="utf-8")
        monkeypatch.chdir(pkg_dir.parent)
        cfg = WebComPyBuildConfig(mod, dependencies=[], serve_all_deps=False)

        for bad_target in ("/", str(pkg_dir), str(pkg_dir.parent), str(workspace)):
            with pytest.raises(WebComPyCliException, match="Refusing dangerous"):
                prebuild_app(app, cfg, output_dir=bad_target)

        assert sentinel.read_text(encoding="utf-8") == "keep"


class TestPrebuildPwaAndIdempotency:
    def test_pwa_sw_captures_prerendered_html_and_static_routes(self, tmp_path: Path) -> None:
        app = _make_basic_app()
        _, mod = _make_project(tmp_path, app, with_static=True, with_resource=False)
        cfg = WebComPyBuildConfig(
            mod,
            dependencies=[],
            serve_all_deps=False,
            prerender="static",
            pwa=PWAConfig(enabled=True, manifest=ManifestConfig(name="PrebuildPWA", short_name="PrebuildPWA")),
            static_routes=lambda: [StaticRoute("/llms.txt", lambda: "# LLMs\n")],
        )

        prebuilt = prebuild_app(app, cfg)
        public = prebuilt / "public"
        assert (public / "manifest.webmanifest").is_file()
        sw_text = (public / "sw.js").read_text(encoding="utf-8")
        assert '"index.html"' in sw_text
        assert '"about/index.html"' in sw_text
        assert '"about/"' in sw_text
        assert '"llms.txt"' in sw_text
        assert '"manifest.webmanifest"' not in sw_text
        assert '"sw.js"' not in sw_text

    def test_two_consecutive_prebuild_runs_do_not_ingest_prebuild_dir(self, tmp_path: Path) -> None:
        app = _make_basic_app()
        _, mod = _make_project(tmp_path, app, with_static=True, with_resource=True)
        cfg = WebComPyBuildConfig(mod, dependencies=[], serve_all_deps=False, prerender="all")

        first = prebuild_app(app, cfg)
        second = prebuild_app(app, cfg)
        assert first == second

        manifest_data = json.loads((second / "prebuild.json").read_text(encoding="utf-8"))
        allow_list = manifest_data["resource_allow_list"]
        assert "assets/data.txt" in allow_list
        assert not any(".webcompy-build" in p or ".staging-" in p for p in allow_list)

        wheel_path = second / "public" / "_webcompy-app-package" / manifest_data["wheel_filename"]
        with zipfile.ZipFile(wheel_path) as zf:
            names = zf.namelist()
        assert not any(".webcompy-build" in n or ".staging-" in n for n in names)


class TestPrebuildWorkers:
    def test_prebuild_app_materializes_workers_and_emits_python_manifest(self, tmp_path: Path) -> None:
        from webcompy.worker import WebWorker

        app = _make_basic_app()
        app.workers.register(WebWorker("math", entrypoint="demo_site.workers:worker"))
        pkg_dir, mod = _make_project(tmp_path / "repo", app, with_static=False, with_resource=False)
        (pkg_dir / "workers.py").write_text("# browser-only worker\n", encoding="utf-8")

        cfg = WebComPyBuildConfig(mod, dependencies=[], serve_all_deps=False, prerender="none")
        emit_path = tmp_path / "generated_prebuilt.py"
        prebuilt = prebuild_app(app, cfg, emit_python_path=emit_path)

        manifest = load_prebuild_manifest(prebuilt)
        assert set(manifest.worker_scripts.keys()) == {"math"}
        filename = manifest.worker_scripts["math"]
        script_file = prebuilt / "public" / "_webcompy-worker" / filename
        assert script_file.is_file()
        assert "demo_site.workers" in script_file.read_text(encoding="utf-8")

        spec = importlib.util.spec_from_file_location("emitted_worker_prebuilt", emit_path)
        assert spec is not None and spec.loader is not None
        emitted_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(emitted_mod)
        assert dict(emitted_mod.PREBUILD.worker_scripts) == dict(manifest.worker_scripts)
        assert dict(emitted_mod.PREBUILD.worker_packages) == {}
        assert dict(emitted_mod.PREBUILD.worker_dep_archives) == {}
        emitted_text = emit_path.read_text(encoding="utf-8")
        assert "worker_packages=" not in emitted_text
        assert "worker_dep_archives=" not in emitted_text

    def test_prebuild_app_persists_worker_deps_and_isolates_main_manifest(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from unittest.mock import patch

        from webcompy.worker import WebWorker
        from webcompy_cli._lockfile import (
            LOCKFILE_NAME,
            Lockfile,
            PurePythonPackageEntry,
            WasmPackageEntry,
            WorkerLockEntry,
        )
        from webcompy_cli._pyodide_lock import PYODIDE_LOCK_URL_TEMPLATE
        from webcompy_cli.config import WorkerBuildConfig

        site_dir = tmp_path / "site_packages"
        site_dir.mkdir(parents=True)
        helper_dir = site_dir / "worker_helper"
        helper_dir.mkdir()
        (helper_dir / "__init__.py").write_text("VAL = 1\n", encoding="utf-8")
        dist_info = site_dir / "worker_helper-1.0.0.dist-info"
        dist_info.mkdir()
        (dist_info / "METADATA").write_text("Metadata-Version: 2.1\nName: worker_helper\nVersion: 1.0.0\n")
        monkeypatch.syspath_prepend(str(site_dir))

        app = _make_basic_app()
        app.workers.register(WebWorker("chart", entrypoint="demo_site.workers:worker"))
        pkg_dir, mod = _make_project(tmp_path / "repo", app, with_static=False, with_resource=False)
        (pkg_dir / "workers.py").write_text("# browser-only worker\n", encoding="utf-8")

        pyodide_ver = PYODIDE_VERSION
        numpy_whl_name = "numpy-2.0.0-cp314-cp314-pyodide_2026_0_wasm32.whl"
        fake_numpy = tmp_path / numpy_whl_name
        fake_numpy.write_bytes(b"numpy-wheel")
        lockfile = Lockfile(
            pyodide_version=pyodide_ver,
            workers={
                "chart": WorkerLockEntry(
                    wasm_packages={
                        "numpy": WasmPackageEntry(
                            version="2.0.0",
                            file_name=numpy_whl_name,
                            sha256="a" * 64,
                            source="explicit",
                        ),
                    },
                    pure_python_packages={
                        "worker_helper": PurePythonPackageEntry(
                            version="1.0.0",
                            source="explicit",
                            in_pyodide_cdn=False,
                        ),
                    },
                ),
            },
        )
        (pkg_dir / LOCKFILE_NAME).write_text(json.dumps(lockfile.to_dict()), encoding="utf-8")

        cfg = WebComPyBuildConfig(
            mod,
            dependencies=[],
            serve_all_deps=False,
            wasm_serving="local",
            prerender="none",
            workers={"chart": WorkerBuildConfig(dependencies=["numpy", "worker_helper"])},
        )
        emit_path = tmp_path / "generated_worker_deps_prebuilt.py"
        with patch("webcompy_cli._build.download_wasm_wheels", return_value={"numpy": fake_numpy}):
            prebuilt = prebuild_app(app, cfg, emit_python_path=emit_path)

        manifest = load_prebuild_manifest(prebuilt)
        assert manifest.pyodide_package_names == ()
        assert manifest.lockfile_url == PYODIDE_LOCK_URL_TEMPLATE.format(version=pyodide_ver)
        assert dict(manifest.worker_packages) == {"chart": ("numpy",)}
        assert "chart" in manifest.worker_dep_archives
        archive_name = manifest.worker_dep_archives["chart"]
        assert archive_name.startswith("worker_chart_deps-0+sha.")
        assert (prebuilt / "public" / "_webcompy-app-package" / archive_name).is_file()
        if manifest.extra_wheel_filenames:
            assert archive_name not in manifest.extra_wheel_filenames

        spec = importlib.util.spec_from_file_location("emitted_worker_deps_prebuilt", emit_path)
        assert spec is not None and spec.loader is not None
        emitted_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(emitted_mod)
        assert dict(emitted_mod.PREBUILD.worker_packages) == {"chart": ("numpy",)}
        assert dict(emitted_mod.PREBUILD.worker_dep_archives) == {"chart": archive_name}

    def test_prebuild_external_worker_package_preserves_zero_micropip_and_manifest_v1(
        self,
        tmp_path: Path,
    ) -> None:
        from starlette.testclient import TestClient

        from webcompy.worker import WebWorker
        from webcompy_cli._server import create_asgi_app
        from webcompy_cli.config import WorkerBuildConfig

        ext_root = tmp_path / "ext_calc_proj"
        (ext_root / "src" / "ext_calc").mkdir(parents=True)
        (ext_root / "src" / "ext_calc" / "__init__.py").write_text("", encoding="utf-8")
        (ext_root / "src" / "ext_calc" / "entry.py").write_text(
            "import nonexistent_wasm_pkg\nworker = object()\n",
            encoding="utf-8",
        )
        (ext_root / "pyproject.toml").write_text(
            '[project]\nname = "ext-calc"\nversion = "0.1.0"\ndependencies = ["webcompy"]\n',
            encoding="utf-8",
        )

        app = _make_basic_app()
        app.workers.register(WebWorker("calc", entrypoint="ext_calc.entry:worker"))
        pkg_dir, mod = _make_project(tmp_path / "repo", app, with_static=False, with_resource=False)
        (pkg_dir / "webcompy_config.py").write_text("", encoding="utf-8")

        cfg = WebComPyBuildConfig(
            mod,
            dependencies=[],
            serve_all_deps=False,
            prerender="none",
            workers={"calc": WorkerBuildConfig(package_path=ext_root)},
        )
        prebuilt = prebuild_app(app, cfg)
        manifest = load_prebuild_manifest(prebuilt)
        assert manifest.schema_version == 3
        assert manifest.pyodide_package_names == ()
        assert "calc" in manifest.worker_dep_archives
        archive_name = manifest.worker_dep_archives["calc"]
        assert archive_name.startswith("worker_calc_deps-0+sha.")
        assert (prebuilt / "public" / "_webcompy-app-package" / archive_name).is_file()

        serving = create_asgi_app(app, cfg, mode="prod", prebuilt_dir=prebuilt)
        client = TestClient(serving.asgi)
        res = client.get("/")
        assert res.status_code == 200
        assert '<meta name="webcompy-worker-configs"' not in res.text
        assert 'id="wc-manifest"' in res.text
        assert '"workers"' in res.text
        assert archive_name in res.text
        assert client.get(f"/_webcompy-app-package/{archive_name}").status_code == 200
