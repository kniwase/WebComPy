from __future__ import annotations

import pathlib
from unittest.mock import MagicMock, patch

from webcompy.app._app import WebComPyApp
from webcompy.components._generator import define_component
from webcompy_cli._build import BuildArtifacts
from webcompy_cli._utils import generate_app_version
from webcompy_cli.config._build_config import WebComPyBuildConfig
from webcompy_cli.config._pwa_config import PWAConfig
from webcompy_cli.config._server_config import WebComPyServerConfig
from webcompy_server import configure_server_context


class TestBuildArtifactsDataclass:
    def test_minimal_instantiation(self):
        artifacts = BuildArtifacts(
            app_version="25.100.1",
            wheel_filename="my_app-1.0-py3-none-any.whl",
        )
        assert artifacts.app_version == "25.100.1"
        assert artifacts.wheel_filename == "my_app-1.0-py3-none-any.whl"
        assert artifacts.extra_wheel_filenames is None
        assert artifacts.pyodide_package_names == []
        assert artifacts.wasm_local_urls is None
        assert artifacts.lockfile_url is None
        assert artifacts.runtime_serving == "cdn"
        assert artifacts.app_package_files is None
        assert artifacts.wasm_asset_files is None
        assert artifacts.runtime_asset_files is None
        assert artifacts.dist_dir is None
        assert artifacts.dev_mode is False

    def test_full_instantiation(self):
        artifacts = BuildArtifacts(
            app_version="25.100.1",
            wheel_filename="app-1.0.whl",
            fw_wheel_filename="webcompy-1.0.whl",
            extra_wheel_filenames=["dep-1.0.whl"],
            pyodide_package_names=["numpy"],
            wasm_local_urls={"numpy": "/_webcompy-assets/packages/numpy.whl"},
            lockfile_url="https://cdn/pyodide-lock.json",
            runtime_serving="local",
            app_package_files={"app.whl": (b"content", "application/zip")},
            wasm_asset_files={"numpy.whl": "/tmp/numpy.whl"},
            runtime_asset_files={"core.js": "/tmp/core.js"},
            dist_dir="/dist",
            dev_mode=True,
        )
        assert artifacts.app_version == "25.100.1"
        assert artifacts.fw_wheel_filename == "webcompy-1.0.whl"
        assert artifacts.extra_wheel_filenames == ["dep-1.0.whl"]
        assert artifacts.pyodide_package_names == ["numpy"]
        assert artifacts.wasm_local_urls == {"numpy": "/_webcompy-assets/packages/numpy.whl"}
        assert artifacts.app_package_files == {"app.whl": (b"content", "application/zip")}
        assert artifacts.dev_mode is True


class TestCreateAsgiAppMode:
    def _make_minimal_app(self) -> WebComPyApp:
        @define_component()
        def BuildArtifactsRoot(context):
            from webcompy.elements import html

            return html.DIV({}, "hello")

        app = WebComPyApp(root_component=BuildArtifactsRoot)
        configure_server_context(app)
        return app

    def _make_fake_build_config(self) -> MagicMock:
        server_config = WebComPyServerConfig(dev=True)
        build_config = MagicMock(spec=WebComPyBuildConfig)
        build_config.server = server_config
        build_config.pwa = PWAConfig()
        build_config.wasm_serving = None
        build_config.runtime_serving = None
        build_config.standalone = False
        build_config.serve_all_deps = False
        build_config.wheel_mode = "bundled"
        build_config.app_package_path = pathlib.Path("/tmp/test_app")
        build_config.static_files_dir = "static"
        build_config.static_routes = None
        return build_config

    def test_prod_mode_excludes_sse_route(self):
        app = self._make_minimal_app()
        build_config = self._make_fake_build_config()
        artifacts = BuildArtifacts(
            app_version="test-version",
            wheel_filename="test.whl",
            app_package_files={"test.whl": (b"content", "application/zip")},
        )

        with (
            patch("webcompy_cli._server.resolve_build_artifacts", return_value=artifacts),
            patch("webcompy_cli._server.get_static_files", return_value=()),
        ):
            from webcompy_cli._server import create_asgi_app

            serving = create_asgi_app(app, build_config, mode="prod")

        route_paths = [r.path for r in serving.asgi.routes]
        assert "/_webcompy_reload" not in route_paths, "SSE route should be excluded in prod mode"

    def test_prod_mode_sets_dev_false(self):
        app = self._make_minimal_app()
        build_config = self._make_fake_build_config()
        artifacts = BuildArtifacts(
            app_version="test-version",
            wheel_filename="test.whl",
            app_package_files={"test.whl": (b"content", "application/zip")},
        )

        with (
            patch("webcompy_cli._server.resolve_build_artifacts", return_value=artifacts),
            patch("webcompy_cli._server.get_static_files", return_value=()),
        ):
            from webcompy_cli._server import create_asgi_app

            create_asgi_app(app, build_config, mode="prod")

        assert build_config.server.dev is False, "prod mode should set server.dev=False"

    def test_dev_mode_includes_sse_route(self):
        app = self._make_minimal_app()
        build_config = self._make_fake_build_config()
        artifacts = BuildArtifacts(
            app_version="test-version",
            wheel_filename="test.whl",
            app_package_files={"test.whl": (b"content", "application/zip")},
        )

        with (
            patch("webcompy_cli._server.resolve_build_artifacts", return_value=artifacts),
            patch("webcompy_cli._server.get_static_files", return_value=()),
        ):
            from webcompy_cli._server import create_asgi_app

            serving = create_asgi_app(app, build_config, mode="dev")

        route_paths = [r.path for r in serving.asgi.routes]
        assert "/_webcompy_reload" in route_paths, "SSE route should be included in dev mode"

    def test_dev_mode_sets_dev_true(self):
        app = self._make_minimal_app()
        build_config = self._make_fake_build_config()
        build_config.server.dev = False  # start with False
        artifacts = BuildArtifacts(
            app_version="test-version",
            wheel_filename="test.whl",
            app_package_files={"test.whl": (b"content", "application/zip")},
        )

        with (
            patch("webcompy_cli._server.resolve_build_artifacts", return_value=artifacts),
            patch("webcompy_cli._server.get_static_files", return_value=()),
        ):
            from webcompy_cli._server import create_asgi_app

            create_asgi_app(app, build_config, mode="dev")

        assert build_config.server.dev is True, "dev mode should set server.dev=True"

    def test_default_mode_is_prod(self):
        app = self._make_minimal_app()
        build_config = self._make_fake_build_config()
        artifacts = BuildArtifacts(
            app_version="test-version",
            wheel_filename="test.whl",
            app_package_files={"test.whl": (b"content", "application/zip")},
        )

        with (
            patch("webcompy_cli._server.resolve_build_artifacts", return_value=artifacts),
            patch("webcompy_cli._server.get_static_files", return_value=()),
        ):
            from webcompy_cli._server import create_asgi_app

            serving = create_asgi_app(app, build_config)

        route_paths = [r.path for r in serving.asgi.routes]
        assert "/_webcompy_reload" not in route_paths, "default mode should exclude SSE (prod)"


class TestGenerateAppVersion:
    def test_returns_zero_version_when_none(self):
        assert generate_app_version() == "0.0.0"
        assert generate_app_version(None) == "0.0.0"

    def test_returns_explicit_version(self):
        assert generate_app_version("1.2.3") == "1.2.3"
        assert generate_app_version("25.100.1") == "25.100.1"


class TestResourceVersionMetadata:
    def test_compute_resource_version_empty_returns_none(self, tmp_path: pathlib.Path) -> None:
        from webcompy_cli._build import _compute_resource_version

        assert _compute_resource_version(tmp_path, None) is None
        assert _compute_resource_version(tmp_path, frozenset()) is None

    def test_compute_resource_version_is_deterministic_and_invalidates_on_change(self, tmp_path: pathlib.Path) -> None:
        import re

        from webcompy_cli._build import _compute_resource_version

        docs_dir = tmp_path / "documents"
        docs_dir.mkdir()
        guide = docs_dir / "guide.md"
        guide.write_text("# Guide v1\n", encoding="utf-8")

        allow_list = frozenset({"documents/guide.md"})
        v1 = _compute_resource_version(tmp_path, allow_list)
        v1_again = _compute_resource_version(tmp_path, allow_list)
        assert v1 is not None and re.fullmatch(r"[0-9a-f]{8}", v1)
        assert v1 == v1_again

        guide.write_text("# Guide v2\n", encoding="utf-8")
        v2 = _compute_resource_version(tmp_path, allow_list)
        assert v2 is not None and re.fullmatch(r"[0-9a-f]{8}", v2)
        assert v2 != v1

        extra = docs_dir / "extra.md"
        extra.write_text("# Extra\n", encoding="utf-8")
        v3 = _compute_resource_version(tmp_path, frozenset({"documents/guide.md", "documents/extra.md"}))
        assert v3 is not None and v3 != v2

    def test_resolve_build_artifacts_populates_resource_version_only_in_prod(self, tmp_path: pathlib.Path) -> None:
        import importlib.util
        import re
        import sys

        from webcompy_cli._build import resolve_build_artifacts

        pkg = tmp_path / "res_ver_app"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "docs").mkdir()
        (pkg / "docs" / "intro.md").write_text("# Intro\n", encoding="utf-8")
        app_file = pkg / "app.py"
        app_file.write_text(
            "from webcompy.app import WebComPyApp\n"
            "from webcompy.components import define_component\n"
            "from webcompy.elements import html\n"
            "@define_component()\n"
            "def ResRoot(ctx):\n"
            "    return html.DIV({}, 'ok')\n"
            "app = WebComPyApp(root_component=ResRoot)\n",
            encoding="utf-8",
        )
        spec = importlib.util.spec_from_file_location("_tmp_res_ver_app_mod", app_file)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        sys.modules["_tmp_res_ver_app_mod"] = mod
        try:
            spec.loader.exec_module(mod)
            build_config = WebComPyBuildConfig(app_module=mod, dependencies=[])
            with (
                patch("webcompy_cli._build.resolve_dependencies"),
                patch("webcompy_cli._build.resolve_lockfile", return_value=(None, [], [])),
                patch("webcompy_cli._build.get_bundled_deps", return_value=[]),
                patch("webcompy_cli._build.get_wasm_package_names", return_value=[]),
                patch("webcompy_cli._build.get_cdn_pure_python_package_names", return_value=[]),
            ):
                prod_artifacts = resolve_build_artifacts(mod.app, build_config, dev_mode=False)
                dev_artifacts = resolve_build_artifacts(mod.app, build_config, dev_mode=True)

            assert prod_artifacts.resource_version is not None
            assert re.fullmatch(r"[0-9a-f]{8}", prod_artifacts.resource_version)
            assert dev_artifacts.resource_version is None
        finally:
            sys.modules.pop("_tmp_res_ver_app_mod", None)

    def test_generate_html_emits_resource_version_meta_for_prod_and_csr_only(self) -> None:
        from webcompy_testing import create_test_app, render_app_html

        @define_component()
        def MetaRoot(_ctx):
            from webcompy.elements import html

            return html.DIV({}, "ok")

        app = create_test_app(root_component=MetaRoot)
        for prerender in (True, False):
            prod_html = render_app_html(
                app,
                app_package_name="meta_app",
                dev_mode=False,
                prerender=prerender,
                wheel_filename="meta_app-0.0.0-py3-none-any.whl",
                runtime_serving="cdn",
                resource_version="a1b2c3d4",
            )
            assert '<meta content="a1b2c3d4" name="webcompy-resource-version">' in prod_html or (
                '<meta name="webcompy-resource-version" content="a1b2c3d4">' in prod_html
            )

        dev_html = render_app_html(
            app,
            app_package_name="meta_app",
            dev_mode=True,
            prerender=True,
            wheel_filename="meta_app-0.0.0-py3-none-any.whl",
            runtime_serving="cdn",
            resource_version="a1b2c3d4",
        )
        assert "webcompy-resource-version" not in dev_html

        no_ver_html = render_app_html(
            app,
            app_package_name="meta_app",
            dev_mode=False,
            prerender=True,
            wheel_filename="meta_app-0.0.0-py3-none-any.whl",
            runtime_serving="cdn",
            resource_version=None,
        )
        assert "webcompy-resource-version" not in no_ver_html
