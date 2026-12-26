from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from types import ModuleType
from typing import Any, cast

import pytest

from webcompy import use_local_storage, use_session_storage
from webcompy.app import PluginScript, WebComPyApp, WebComPyAppConfig
from webcompy.app.styles import PrePaintStyle, pre_paint_vars, use_pre_paint_style
from webcompy.components import define_component
from webcompy.di import DIScope
from webcompy.elements import raw as html
from webcompy.exception import WebComPyException
from webcompy.ports import STORAGE_PORT_KEY
from webcompy.router import Router
from webcompy_cli import create_asgi_app, prebuild_app
from webcompy_cli.config import PWAConfig, WebComPyBuildConfig
from webcompy_testing import FakeStoragePort, create_test_app, render_app_html


@define_component()
def SimpleRoot(_ctx):
    return html.DIV({}, "hello")


@define_component()
def StyledCard(_ctx):
    return html.DIV({"class": "card"}, "styled")


StyledCard.scoped_style = {".card": {"color": "rgb(220, 38, 38)"}}


def _make_module(app: WebComPyApp | None = None) -> ModuleType:
    mod = ModuleType("_fake_single_file_cfg_mod")
    mod.__file__ = __file__
    mod.__dict__["app"] = app
    return mod


def _extract_manifest(html_str: str) -> dict[str, Any]:
    match = re.search(r'<script type="application/json" id="wc-manifest">(.*?)</script>', html_str, re.DOTALL)
    assert match is not None
    return json.loads(match.group(1))


class TestSingleFileConfigValidation:
    @pytest.mark.spec("TEST-SINGLEHTML-005")
    def test_default_single_file_is_false(self) -> None:
        cfg = WebComPyBuildConfig(app_module=_make_module())
        assert cfg.single_file is False

    @pytest.mark.spec("TEST-SINGLEHTML-005")
    def test_non_bool_single_file_rejected(self) -> None:
        with pytest.raises(WebComPyException, match="single_file"):
            cast("Any", WebComPyBuildConfig)(app_module=_make_module(), single_file="yes")

    @pytest.mark.spec("TEST-SINGLEHTML-005")
    def test_rejects_standalone_true(self) -> None:
        with pytest.raises(WebComPyException, match="standalone=True"):
            WebComPyBuildConfig(app_module=_make_module(), single_file=True, standalone=True)

    @pytest.mark.spec("TEST-SINGLEHTML-005")
    def test_rejects_local_wasm_serving(self) -> None:
        with pytest.raises(WebComPyException, match="wasm_serving='local'"):
            WebComPyBuildConfig(app_module=_make_module(), single_file=True, wasm_serving="local")

    @pytest.mark.spec("TEST-SINGLEHTML-005")
    def test_rejects_local_runtime_serving(self) -> None:
        with pytest.raises(WebComPyException, match="runtime_serving='local'"):
            WebComPyBuildConfig(app_module=_make_module(), single_file=True, runtime_serving="local")

    @pytest.mark.spec("TEST-SINGLEHTML-005")
    def test_rejects_pwa_enabled(self) -> None:
        with pytest.raises(WebComPyException, match=r"pwa\.enabled=True"):
            WebComPyBuildConfig(
                app_module=_make_module(),
                single_file=True,
                pwa=PWAConfig(enabled=True),
            )

    @pytest.mark.spec("TEST-SINGLEHTML-005")
    def test_rejects_configured_history_router(self) -> None:
        router = Router({"path": "/", "component": SimpleRoot}, mode="history")
        app = WebComPyApp(root_component=SimpleRoot, router=router)
        with pytest.raises(WebComPyException, match="router_mode='history'"):
            WebComPyBuildConfig(app_module=_make_module(app), single_file=True)

    @pytest.mark.spec("TEST-SINGLEHTML-005")
    def test_accepts_routerless_app(self) -> None:
        app = WebComPyApp(root_component=SimpleRoot, router=None)
        assert app.router_mode == "history"
        cfg = WebComPyBuildConfig(app_module=_make_module(app), single_file=True)
        assert cfg.single_file is True

    @pytest.mark.spec("TEST-SINGLEHTML-005")
    def test_accepts_hash_router_app(self) -> None:
        router = Router({"path": "/", "component": SimpleRoot}, mode="hash")
        app = WebComPyApp(root_component=SimpleRoot, router=router)
        cfg = WebComPyBuildConfig(app_module=_make_module(app), single_file=True)
        assert cfg.single_file is True

    @pytest.mark.spec("TEST-SINGLEHTML-004")
    def test_prebuild_warns_and_ignores_single_file(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        pkg = tmp_path / "pb_app"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "static").mkdir()
        router = Router({"path": "/", "component": SimpleRoot}, mode="hash")
        app = WebComPyApp(root_component=SimpleRoot, router=router)
        rendered_html = render_app_html(
            app,
            app_package_name="probe",
            dev_mode=False,
            prerender=False,
            wheel_filename="probe.whl",
        )
        version_match = re.search(r"/pyodide/v([^/]+)/", rendered_html)
        assert version_match is not None, "Could not derive Pyodide version from rendered HTML"
        lock_cache = pkg / ".webcompy_modules" / "pyodide-lock" / f"pyodide-lock-{version_match.group(1)}.json"
        lock_cache.parent.mkdir(parents=True, exist_ok=True)
        lock_cache.write_text('{"packages": {}}', encoding="utf-8")
        mod = ModuleType("_fake_pb_app")
        mod.__file__ = str(pkg / "app.py")
        mod.__dict__["app"] = app
        cfg = WebComPyBuildConfig(app_module=mod, dependencies=[], serve_all_deps=False, single_file=True)

        out_dir = tmp_path / "prebuild_out"
        prebuild_app(app, cfg, output_dir=out_dir)
        err = capsys.readouterr().err
        assert "single_file=True" in err
        assert "webcompy generate" in err
        assert (out_dir / "public" / "_webcompy-runtime").is_dir()

    @pytest.mark.spec("TEST-SINGLEHTML-005")
    def test_create_asgi_app_rejects_invalid_single_file_combinations(self, tmp_path: Path) -> None:
        router = Router({"path": "/", "component": SimpleRoot}, mode="hash")
        app = WebComPyApp(root_component=SimpleRoot, router=router)
        cfg = WebComPyBuildConfig(app_module=_make_module(app))
        with pytest.raises(WebComPyException, match="single_file=True with prebuilt_dir"):
            create_asgi_app(app, cfg, prebuilt_dir=tmp_path, single_file=True)
        with pytest.raises(WebComPyException, match="single_file=True with mode='dev'"):
            create_asgi_app(app, cfg, mode="dev", single_file=True)

        local_cfg = WebComPyBuildConfig(app_module=_make_module(app), wasm_serving="local")
        with pytest.raises(WebComPyException, match="wasm_serving='local'"):
            create_asgi_app(app, local_cfg, single_file=True)

        history_app = WebComPyApp(
            root_component=SimpleRoot,
            router=Router({"path": "/", "component": SimpleRoot}, mode="history"),
        )
        history_cfg = WebComPyBuildConfig(app_module=_make_module(None))
        with pytest.raises(WebComPyException, match="router_mode='history'"):
            create_asgi_app(history_app, history_cfg, single_file=True)


class TestSingleFileHtmlEmissionAndEscaping:
    @pytest.mark.spec("TEST-SINGLEHTML-002")
    def test_inlines_runtime_css_manifest_and_archives_without_relative_urls(self) -> None:
        theme_spec = pre_paint_vars(
            "sf-theme",
            {"light": {"--bg": "#fff"}, "dark": {"--bg": "#111"}},
            "light",
            storage="local_storage",
        )

        @define_component()
        def StyledCard(_ctx):
            return html.DIV({"class": "card"}, "styled")

        StyledCard.scoped_style = {".card": {"color": "rgb(220, 38, 38)"}}

        @define_component()
        def ThemedRoot(_ctx):
            _ = use_pre_paint_style(theme_spec)
            return html.DIV({}, StyledCard(None))

        app = create_test_app(
            root_component=ThemedRoot,
            config=WebComPyAppConfig(),
        )
        app.append_style(theme_spec)
        app_bytes = b"PK\x03\x04app-zip-content"
        fw_bytes = b"PK\x03\x04fw-zip-content"
        worker_bytes = b"print('worker')\n"
        worker_dep_bytes = b"PK\x03\x04worker-dep"

        html_str = render_app_html(
            app,
            app_package_name="demo_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="demo_pkg-0.1.0.zip",
            extra_wheel_filenames=["webcompy-0.1.0.zip"],
            worker_scripts={"calc": "calc-abc.py"},
            worker_dep_archives={"calc": "calc-deps.zip"},
            single_file=True,
            app_package_files={
                "demo_pkg-0.1.0.zip": (app_bytes, "application/zip"),
                "webcompy-0.1.0.zip": (fw_bytes, "application/zip"),
                "calc-deps.zip": (worker_dep_bytes, "application/zip"),
            },
            worker_script_files={
                "calc-abc.py": (worker_bytes, "text/x-python"),
            },
        )

        assert "<base " not in html_str
        assert '<link rel="stylesheet"' not in html_str
        assert '<link rel="modulepreload"' not in html_str
        assert '<link rel="preload"' not in html_str
        assert "/_webcompy-runtime/" not in html_str
        assert "/_webcompy-ui/" not in html_str
        assert "/_webcompy-app-package/" not in html_str
        assert "/_webcompy-worker/" not in html_str
        assert '<script src="' not in html_str
        assert '<script type="module" src="' not in html_str

        assert "<style data-webcompy-index-css>" in html_str
        assert "@import url(" not in html_str
        index_pos = html_str.index("<style data-webcompy-index-css>")
        index_end = html_str.index("</style>", index_pos) + len("</style>")
        scoped_pos = html_str.index('<style id="webcompy-component-defaults">')
        cid_pos = html_str.index("data-webcompy-cid")
        assert index_pos < index_end < scoped_pos < cid_pos
        index_css_block = html_str[index_pos:index_end]
        assert "@layer reset, tokens, components, prose, webcompy-scope;" in index_css_block
        assert "@layer webcompy-scope" in html_str[scoped_pos:]

        assert 'getElementById("wc-pre-paint")' in html_str
        assert "webcompyDefinitionKey" in html_str

        manifest = _extract_manifest(html_str)
        assert re.fullmatch(r"https://cdn\.jsdelivr\.net/pyodide/v[^/]+/full/", manifest["pyodide"]["index_url"])
        files = manifest["pyodide"]["files"]
        assert files[f"inline:demo_pkg-0.1.0.zip;base64,{base64.b64encode(app_bytes).decode('ascii')}"] == "./_wc_app"
        assert files[f"inline:webcompy-0.1.0.zip;base64,{base64.b64encode(fw_bytes).decode('ascii')}"] == "./_wc_fw"
        assert "default_entry_url" not in manifest["workers"]
        inline_entry_code = manifest["workers"]["inline_entry_code"]
        assert isinstance(inline_entry_code, str)
        assert len(inline_entry_code) > 1000
        assert "loadPyodide" in inline_entry_code
        calc_entry = manifest["workers"]["entries"]["calc"]
        assert calc_entry["script_url"] == f"inline:calc-abc.py;base64,{base64.b64encode(worker_bytes).decode('ascii')}"
        assert calc_entry["config"]["files"] == {
            f"inline:calc-deps.zip;base64,{base64.b64encode(worker_dep_bytes).decode('ascii')}": "./_wc_worker_deps"
        }

    @pytest.mark.spec("TEST-SINGLEHTML-001")
    def test_single_file_keeps_cdn_pyodide_packages_and_inlines_wheels(self) -> None:
        app = create_test_app(root_component=SimpleRoot)
        whl_bytes = b"PK\x03\x04wheel-bytes"
        html_str = render_app_html(
            app,
            app_package_name="demo_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="demo_pkg-0.1.0-py3-none-any.whl",
            pyodide_package_names=["numpy"],
            single_file=True,
            app_package_files={"demo_pkg-0.1.0-py3-none-any.whl": (whl_bytes, "application/zip")},
        )
        manifest = _extract_manifest(html_str)
        assert manifest["pyodide"]["packages"] == ["numpy"]
        assert manifest["pyodide"]["files"] == {
            f"inline:demo_pkg-0.1.0-py3-none-any.whl;base64,{base64.b64encode(whl_bytes).decode('ascii')}": "./"
        }

    @pytest.mark.spec("TEST-SINGLEHTML-003")
    def test_escaping_helpers_and_rendered_blocks(self) -> None:
        @define_component()
        def ClosingStyleComp(_ctx):
            return html.DIV({"class": "closing"}, "css-escape")

        ClosingStyleComp.scoped_style = {".closing::before": {"content": "'</STYLE></style>'"}}

        bad_spec = PrePaintStyle(
            key="k",
            variants={"a": ".x::before { content: '</STYLE>'; }"},
            default="a",
            storage="local_storage",
        )
        app = create_test_app(
            root_component=ClosingStyleComp,
            scripts=[
                PluginScript(
                    attrs={},
                    script="console.log('ok');",
                    condition="window.x && '</script>'",
                )
            ],
        )
        app.append_style(bad_spec)
        app.append_script({}, 'const x = a </regex/; const tag = "</SCRIPT>";')
        html_str = render_app_html(
            app,
            app_package_name="demo_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="demo_pkg.zip",
            single_file=True,
            app_package_files={"demo_pkg.zip": b"PK\x03\x04"},
        )
        assert "a </regex/" in html_str
        assert "<\\/SCRIPT>" in html_str
        assert "window.x && '<\\/script>'" in html_str
        assert "<\\/STYLE>" in html_str
        assert "<\\/style>" in html_str

    @pytest.mark.spec("TEST-SINGLEHTML-001")
    def test_single_file_raises_when_inline_archive_or_worker_bytes_missing(self) -> None:
        app = create_test_app(root_component=SimpleRoot)
        with pytest.raises(WebComPyException, match="Missing inline asset bytes"):
            render_app_html(
                app,
                app_package_name="demo_pkg",
                dev_mode=False,
                prerender=False,
                wheel_filename="demo_pkg.zip",
                single_file=True,
                app_package_files=None,
            )

        with pytest.raises(WebComPyException, match="Missing inline asset bytes"):
            render_app_html(
                app,
                app_package_name="demo_pkg",
                dev_mode=False,
                prerender=False,
                wheel_filename="demo_pkg.zip",
                single_file=True,
                app_package_files={"other.zip": b"PK\x03\x04"},
            )

        with pytest.raises(WebComPyException, match="Missing inline asset bytes"):
            render_app_html(
                app,
                app_package_name="demo_pkg",
                dev_mode=False,
                prerender=False,
                wheel_filename="demo_pkg.zip",
                worker_scripts={"calc": "calc-abc.py"},
                single_file=True,
                app_package_files={"demo_pkg.zip": b"PK\x03\x04"},
                worker_script_files=None,
            )


class TestStorageUnavailableFallback:
    @pytest.mark.spec("TEST-SINGLEHTML-006")
    def test_fake_storage_port_storage_unavailable(self) -> None:
        port = FakeStoragePort(
            local_initial={"k": '"stored"'},
            storage_unavailable=True,
        )
        assert port.noop is False
        assert port.storage_unavailable is True
        scope = DIScope()
        scope.provide(STORAGE_PORT_KEY, port)
        with scope:
            local_sig = use_local_storage("k", "fallback")
            session_sig = use_session_storage("s", 42)
            assert local_sig.value == "fallback"
            assert session_sig.value == 42
            local_sig.value = "updated"
            session_sig.value = 99
            assert local_sig.value == "updated"
            assert session_sig.value == 99
        assert port.set_calls == []
        assert port.local == {"k": '"stored"'}
