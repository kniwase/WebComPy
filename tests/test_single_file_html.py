from __future__ import annotations

import asyncio
import base64
import json
import logging as std_logging
import re
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest

import webcompy.ports._browser._storage as browser_storage_mod
import webcompy.storage._composable as storage_composable_mod
from webcompy import use_local_storage, use_session_storage
from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.app._config import PluginScript
from webcompy.app.styles import PrePaintStyle, pre_paint_vars, use_pre_paint_style
from webcompy.components._generator import define_component
from webcompy.di._scope import DIScope
from webcompy.elements import html
from webcompy.exception import WebComPyException
from webcompy.ports import STORAGE_PORT_KEY
from webcompy.ports._browser._storage import BrowserStoragePort
from webcompy.router import Router
from webcompy.ui._styles import get_styles_files
from webcompy_cli._argparser import get_params
from webcompy_cli._generate import generate_static_site
from webcompy_cli._prebuild import prebuild_app
from webcompy_cli._server import _apply_cli_overrides, create_asgi_app, run_server
from webcompy_cli.config import PWAConfig, WebComPyBuildConfig
from webcompy_server._html import (
    PYODIDE_CDN_BASE_URL,
    _escape_js_script,
    _escape_json_script,
    _escape_style_content,
    _inline_framework_index_css,
)
from webcompy_server._runtime_assets import load_runtime_manifest, read_runtime_file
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
    mod.app = app  # type: ignore[attr-defined]
    return mod


def _extract_manifest(html_str: str) -> dict[str, Any]:
    match = re.search(r'<script type="application/json" id="wc-manifest">(.*?)</script>', html_str, re.DOTALL)
    assert match is not None
    return json.loads(match.group(1))


class TestSingleFileConfigValidation:
    def test_default_single_file_is_false(self) -> None:
        cfg = WebComPyBuildConfig(app_module=_make_module())
        assert cfg.single_file is False

    def test_non_bool_single_file_rejected(self) -> None:
        with pytest.raises(WebComPyException, match="single_file"):
            WebComPyBuildConfig(app_module=_make_module(), single_file="yes")  # type: ignore[arg-type]

    def test_rejects_standalone_true(self) -> None:
        with pytest.raises(WebComPyException, match="standalone=True"):
            WebComPyBuildConfig(app_module=_make_module(), single_file=True, standalone=True)

    def test_rejects_local_wasm_serving(self) -> None:
        with pytest.raises(WebComPyException, match="wasm_serving='local'"):
            WebComPyBuildConfig(app_module=_make_module(), single_file=True, wasm_serving="local")

    def test_rejects_local_runtime_serving(self) -> None:
        with pytest.raises(WebComPyException, match="runtime_serving='local'"):
            WebComPyBuildConfig(app_module=_make_module(), single_file=True, runtime_serving="local")

    def test_rejects_pwa_enabled(self) -> None:
        with pytest.raises(WebComPyException, match=r"pwa\.enabled=True"):
            WebComPyBuildConfig(
                app_module=_make_module(),
                single_file=True,
                pwa=PWAConfig(enabled=True),
            )

    def test_rejects_configured_history_router(self) -> None:
        router = Router({"path": "/", "component": SimpleRoot}, mode="history")
        app = WebComPyApp(root_component=SimpleRoot, router=router)
        with pytest.raises(WebComPyException, match="router_mode='history'"):
            WebComPyBuildConfig(app_module=_make_module(app), single_file=True)

    def test_accepts_routerless_app(self) -> None:
        app = WebComPyApp(root_component=SimpleRoot, router=None)
        assert app.router_mode == "history"
        cfg = WebComPyBuildConfig(app_module=_make_module(app), single_file=True)
        assert cfg.single_file is True

    def test_accepts_hash_router_app(self) -> None:
        router = Router({"path": "/", "component": SimpleRoot}, mode="hash")
        app = WebComPyApp(root_component=SimpleRoot, router=router)
        cfg = WebComPyBuildConfig(app_module=_make_module(app), single_file=True)
        assert cfg.single_file is True

    def test_cli_single_file_flag_overrides_and_validates(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(sys, "argv", ["webcompy", "generate", "--single-file"])
        cmd, args = get_params()
        assert cmd == "generate"
        assert args["single_file"] is True

        router = Router({"path": "/", "component": SimpleRoot}, mode="hash")
        app = WebComPyApp(root_component=SimpleRoot, router=router)
        cfg = WebComPyBuildConfig(app_module=_make_module(app))
        assert cfg.single_file is False
        _apply_cli_overrides(cfg, args)
        assert cfg.single_file is True

        bad_cfg = WebComPyBuildConfig(app_module=_make_module(app), wasm_serving="local")
        with pytest.raises(WebComPyException, match="wasm_serving='local'"):
            _apply_cli_overrides(bad_cfg, args)

    def test_start_warns_and_ignores_single_file(
        self, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        router = Router({"path": "/", "component": SimpleRoot}, mode="hash")
        app = WebComPyApp(root_component=SimpleRoot, router=router)
        cfg = WebComPyBuildConfig(app_module=_make_module(app), single_file=True)
        fake_serving = SimpleNamespace(
            asgi=object(),
            html_generator=lambda _ctx: "",
            hash_cache=[],
            needs_hash_prerender=False,
        )
        captured_single_file_arg: list[bool] = []

        def _fake_create_asgi_app(_app, _cfg, *, mode="prod", prebuilt_dir=None, serve_assets=True, single_file=False):
            captured_single_file_arg.append(single_file)
            return fake_serving

        monkeypatch.setattr(sys, "argv", ["webcompy", "start"])
        with (
            patch("webcompy_cli._server.discover_config", return_value=cfg),
            patch("webcompy_cli._server.create_asgi_app", side_effect=_fake_create_asgi_app),
            patch("webcompy_cli._server.uvicorn.run"),
        ):
            run_server()

        err = capsys.readouterr().err
        assert "single_file=True" in err
        assert "webcompy generate" in err
        assert captured_single_file_arg == [False]

    def test_prebuild_warns_and_ignores_single_file(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        pkg = tmp_path / "pb_app"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "static").mkdir()
        lock_cache = pkg / ".webcompy_modules" / "pyodide-lock" / "pyodide-lock-314.0.3.json"
        lock_cache.parent.mkdir(parents=True, exist_ok=True)
        lock_cache.write_text('{"packages": {}}', encoding="utf-8")
        router = Router({"path": "/", "component": SimpleRoot}, mode="hash")
        app = WebComPyApp(root_component=SimpleRoot, router=router)
        mod = ModuleType("_fake_pb_app")
        mod.__file__ = str(pkg / "app.py")
        mod.app = app  # type: ignore[attr-defined]
        cfg = WebComPyBuildConfig(app_module=mod, dependencies=[], serve_all_deps=False, single_file=True)

        out_dir = tmp_path / "prebuild_out"
        prebuild_app(app, cfg, output_dir=out_dir)
        err = capsys.readouterr().err
        assert "single_file=True" in err
        assert "webcompy generate" in err
        assert (out_dir / "public" / "_webcompy-runtime").is_dir()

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

        manifest_rt = load_runtime_manifest()
        assert (
            "applyPrePaintManifest" in html_str
            or read_runtime_file(manifest_rt["pre-paint.js"]).decode("utf-8") in html_str
        )
        assert read_runtime_file(manifest_rt["main.js"]).decode("utf-8") in html_str

        manifest = _extract_manifest(html_str)
        assert manifest["pyodide"]["index_url"] == f"{PYODIDE_CDN_BASE_URL}/"
        files = manifest["pyodide"]["files"]
        assert files[f"inline:demo_pkg-0.1.0.zip;base64,{base64.b64encode(app_bytes).decode('ascii')}"] == "./_wc_app"
        assert files[f"inline:webcompy-0.1.0.zip;base64,{base64.b64encode(fw_bytes).decode('ascii')}"] == "./_wc_fw"
        assert "default_entry_url" not in manifest["workers"]
        assert manifest["workers"]["inline_entry_code"] == read_runtime_file(manifest_rt["worker-entry.js"]).decode(
            "utf-8"
        )
        calc_entry = manifest["workers"]["entries"]["calc"]
        assert calc_entry["script_url"] == f"inline:calc-abc.py;base64,{base64.b64encode(worker_bytes).decode('ascii')}"
        assert calc_entry["config"]["files"] == {
            f"inline:calc-deps.zip;base64,{base64.b64encode(worker_dep_bytes).decode('ascii')}": "./_wc_worker_deps"
        }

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

    def test_index_css_inlines_all_imported_stylesheets(self) -> None:
        css = _inline_framework_index_css()
        assert "@import" not in css
        assert "@layer reset, tokens, components, prose, webcompy-scope;" in css
        for name, content in get_styles_files().items():
            if name in ("index.css", "prose.css"):
                continue
            assert content.decode("utf-8").strip()[:40] in css

    def test_escaping_helpers_and_rendered_blocks(self) -> None:
        assert _escape_json_script('{"a":"</script><!--"}') == '{"a":"<\\/script>\\u003c!--"}'

        js_src = 'const re = a </regex/; const s = "</script></SCRIPT>";'
        escaped_js = _escape_js_script(js_src)
        assert "a </regex/" in escaped_js
        assert "</script>" not in escaped_js
        assert "</SCRIPT>" not in escaped_js
        assert "<\\/script>" in escaped_js
        assert "<\\/SCRIPT>" in escaped_js

        css_src = '.a::before { content: "</style></STYLE>"; }'
        escaped_css = _escape_style_content(css_src)
        assert "</style>" not in escaped_css
        assert "</STYLE>" not in escaped_css
        assert "<\\/style>" in escaped_css
        assert "<\\/STYLE>" in escaped_css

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

    def test_browser_storage_port_null_origin_marks_storage_unavailable(self, monkeypatch, caplog) -> None:
        class _ThrowingStorage:
            def getItem(self, _k: str) -> str | None:
                raise AssertionError("Should not access localStorage when origin is null")

            def setItem(self, _k: str, _v: str) -> None:
                raise AssertionError("Should not access localStorage when origin is null")

            def removeItem(self, _k: str) -> None:
                raise AssertionError("Should not access localStorage when origin is null")

        win = SimpleNamespace(
            origin="null",
            localStorage=_ThrowingStorage(),
            sessionStorage=_ThrowingStorage(),
            addEventListener=lambda *_a: None,
            removeEventListener=lambda *_a: None,
        )
        monkeypatch.setattr(browser_storage_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(browser_storage_mod, "_raw_browser", SimpleNamespace(window=win))
        monkeypatch.setattr(browser_storage_mod, "is_js_none", lambda v: v is None)
        monkeypatch.setattr(
            browser_storage_mod, "import_module", lambda _name: SimpleNamespace(create_proxy=lambda fn: fn)
        )

        with caplog.at_level(std_logging.WARNING):
            port = BrowserStoragePort()
            assert port.storage_unavailable is True
            assert port.get_item("local", "k") is None
            port.set_item("local", "k", "v")
            port.remove_item("session", "k")
            unsub = port.subscribe_storage("k", lambda _v: None)
            unsub()

        assert any("storage_unavailable" in r.message for r in caplog.records)

    def test_browser_storage_port_security_error_marks_storage_unavailable(self, monkeypatch, caplog) -> None:
        class _SecurityErrorWindow:
            origin = "https://example.com"

            @property
            def localStorage(self):
                raise RuntimeError("SecurityError: storage disabled")

            @property
            def sessionStorage(self):
                raise RuntimeError("SecurityError: storage disabled")

            def addEventListener(self, *_a: Any) -> None:
                pass

            def removeEventListener(self, *_a: Any) -> None:
                pass

        monkeypatch.setattr(browser_storage_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(browser_storage_mod, "_raw_browser", SimpleNamespace(window=_SecurityErrorWindow()))
        monkeypatch.setattr(browser_storage_mod, "is_js_none", lambda v: v is None)
        monkeypatch.setattr(
            browser_storage_mod, "import_module", lambda _name: SimpleNamespace(create_proxy=lambda fn: fn)
        )

        with caplog.at_level(std_logging.WARNING):
            port = BrowserStoragePort()
            assert port.storage_unavailable is False
            assert port.get_item("local", "k") is None
            assert port.storage_unavailable is True
            port.set_item("local", "k", "v")
            port.remove_item("session", "k")

        assert any("storage_unavailable" in r.message for r in caplog.records)

    def test_browser_storage_port_destroys_proxy_when_add_event_listener_fails(self, monkeypatch, caplog) -> None:
        destroyed = []

        class _FakeProxy:
            def __init__(self, fn: Any) -> None:
                self.fn = fn

            def destroy(self) -> None:
                destroyed.append(True)

        class _FailingListenerWindow:
            origin = "https://example.com"

            def addEventListener(self, *_a: Any) -> None:
                raise RuntimeError("SecurityError: storage listener blocked")

            def removeEventListener(self, *_a: Any) -> None:
                pass

        monkeypatch.setattr(browser_storage_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(browser_storage_mod, "_raw_browser", SimpleNamespace(window=_FailingListenerWindow()))
        monkeypatch.setattr(browser_storage_mod, "is_js_none", lambda v: v is None)
        monkeypatch.setattr(
            browser_storage_mod, "import_module", lambda _name: SimpleNamespace(create_proxy=_FakeProxy)
        )

        with caplog.at_level(std_logging.WARNING):
            port = BrowserStoragePort()
            unsub = port.subscribe_storage("k", lambda _v: None)
            assert port.storage_unavailable is True
            assert port._attached is False
            assert port._proxy is None
            assert destroyed == [True]
            unsub()

        assert any("storage_unavailable" in r.message for r in caplog.records)

    def test_composable_direct_browser_null_origin_falls_back_gracefully(self, monkeypatch, caplog) -> None:
        monkeypatch.setattr(storage_composable_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(storage_composable_mod, "_browser_window", lambda: SimpleNamespace(origin="null"))

        with caplog.at_level(std_logging.WARNING):
            sig = use_local_storage("theme", "light")
            assert sig.value == "light"
            sig.value = "dark"
            assert sig.value == "dark"

        assert any("storage_unavailable" in r.message for r in caplog.records)

    def test_composable_direct_browser_deduplicates_warnings_per_di_scope(self, monkeypatch, caplog) -> None:
        win = SimpleNamespace(origin="null")
        monkeypatch.setattr(storage_composable_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(storage_composable_mod, "_browser_window", lambda: win)

        with caplog.at_level(std_logging.WARNING):
            root1 = DIScope()
            with root1:
                use_local_storage("a", 1)
                use_session_storage("b", 2)
                child = root1.create_child()
                with child:
                    use_local_storage("c", 3)

            warnings_after_first_scope = [r for r in caplog.records if "storage_unavailable" in r.message]
            assert len(warnings_after_first_scope) == 1

            root2 = DIScope()
            with root2:
                use_local_storage("d", 4)

            warnings_after_second_scope = [r for r in caplog.records if "storage_unavailable" in r.message]
            assert len(warnings_after_second_scope) == 2

    def test_composable_direct_browser_deduplicates_warnings_on_shared_window_without_scope(
        self, monkeypatch, caplog
    ) -> None:
        win = SimpleNamespace(origin="null")
        monkeypatch.setattr(storage_composable_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(storage_composable_mod, "_browser_window", lambda: win)
        monkeypatch.setattr(storage_composable_mod, "_get_app_di_scope", lambda: None)

        with caplog.at_level(std_logging.WARNING):
            s1 = use_local_storage("a", "one")
            s2 = use_session_storage("b", "two")
            s1.value = "updated"
            assert s1.value == "updated"
            assert s2.value == "two"

        warnings = [r for r in caplog.records if "storage_unavailable" in r.message]
        assert len(warnings) == 1

    def test_composable_raw_storage_security_error_latches_and_warns_once(self, monkeypatch, caplog) -> None:
        class _SecErrStorage:
            def __init__(self, *, fail_get: bool) -> None:
                self.fail_get = fail_get
                self.set_attempts = 0

            def getItem(self, _k: str) -> str | None:
                if self.fail_get:
                    raise RuntimeError("SecurityError: read denied")
                return None

            def setItem(self, _k: str, _v: str) -> None:
                self.set_attempts += 1
                raise RuntimeError("SecurityError: write denied")

        win = SimpleNamespace(origin="https://example.com")
        monkeypatch.setattr(storage_composable_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(storage_composable_mod, "_browser_window", lambda: win)
        monkeypatch.setattr(storage_composable_mod, "_js_ffi_is_none", lambda v: v is None)

        with DIScope():
            read_denied = _SecErrStorage(fail_get=True)
            monkeypatch.setattr(storage_composable_mod, "_local_storage", lambda: read_denied)
            with caplog.at_level(std_logging.WARNING):
                sig1 = use_local_storage("k1", "default")
                sig1.value = "next1"
                sig1.value = "next2"
                assert sig1.value == "next2"
                assert read_denied.set_attempts == 0

                write_denied = _SecErrStorage(fail_get=False)
                monkeypatch.setattr(storage_composable_mod, "_session_storage", lambda: write_denied)
                sig2 = use_session_storage("k2", "init")
                sig2.value = "v1"
                sig2.value = "v2"
                assert sig2.value == "v2"
                assert write_denied.set_attempts == 1

        warnings = [r for r in caplog.records if "storage_unavailable" in r.message]
        assert len(warnings) == 1

    def test_storage_sync_registry_destroys_proxy_when_add_event_listener_fails(self, monkeypatch, caplog) -> None:
        destroyed: list[bool] = []

        class _FakeProxy:
            def __init__(self, fn: Any) -> None:
                self.fn = fn

            def destroy(self) -> None:
                destroyed.append(True)

        class _FailingListenerWindow:
            origin = "https://example.com"

            def addEventListener(self, *_a: Any) -> None:
                raise RuntimeError("SecurityError: storage listener blocked")

        monkeypatch.setattr(storage_composable_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(storage_composable_mod, "_browser_window", lambda: _FailingListenerWindow())
        monkeypatch.setattr(storage_composable_mod, "_create_event_proxy", _FakeProxy)

        registry = storage_composable_mod._StorageSyncRegistry()
        with DIScope(), caplog.at_level(std_logging.WARNING):
            registry.subscribe("k", lambda _v: None)

        assert registry._attached is False
        assert registry._proxy is None
        assert destroyed == [True]
        assert any("storage_unavailable" in r.message for r in caplog.records)


class TestSingleFileGenerateCliWarningsAndOutput:
    def test_generate_single_file_emits_only_index_html_and_warns_on_static_and_resources(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        pkg = tmp_path / "sf_app"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        lock_cache = pkg / ".webcompy_modules" / "pyodide-lock" / "pyodide-lock-314.0.3.json"
        lock_cache.parent.mkdir(parents=True, exist_ok=True)
        lock_cache.write_text('{"packages": {}}', encoding="utf-8")

        (pkg / "static").mkdir()
        (pkg / "static" / "logo.txt").write_text("logo", encoding="utf-8")
        (pkg / "data").mkdir()
        (pkg / "data" / "note.txt").write_text("resource-note", encoding="utf-8")

        router = Router({"path": "/", "component": StyledCard}, mode="hash")
        app = WebComPyApp(root_component=StyledCard, router=router)
        mod = ModuleType("_fake_sf_gen_app")
        mod.__file__ = str(pkg / "app.py")
        mod.app = app  # type: ignore[attr-defined]
        cfg = WebComPyBuildConfig(app_module=mod, dependencies=[], serve_all_deps=False)

        dist_dir = tmp_path / "dist"
        monkeypatch.setattr(sys, "argv", ["webcompy", "generate", "--single-file", "--dist", str(dist_dir)])
        with patch("webcompy_cli._generate.discover_config", return_value=cfg):
            asyncio.run(generate_static_site())

        err = capsys.readouterr().err
        assert "single_file=True" in err
        assert "static/" in err
        assert "resources" in err

        emitted = sorted(p.relative_to(dist_dir).as_posix() for p in dist_dir.rglob("*"))
        assert emitted == ["index.html"]
        html_content = (dist_dir / "index.html").read_text(encoding="utf-8")
        assert "<style data-webcompy-index-css>" in html_content
        assert "inline:sf_app-" in html_content

    def test_generate_single_file_without_static_or_resources_emits_no_static_warning(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        pkg = tmp_path / "clean_sf_app"
        pkg.mkdir()
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        (pkg / "static").mkdir()
        lock_cache = pkg / ".webcompy_modules" / "pyodide-lock" / "pyodide-lock-314.0.3.json"
        lock_cache.parent.mkdir(parents=True, exist_ok=True)
        lock_cache.write_text('{"packages": {}}', encoding="utf-8")

        router = Router({"path": "/", "component": SimpleRoot}, mode="hash")
        app = WebComPyApp(root_component=SimpleRoot, router=router)
        mod = ModuleType("_fake_clean_sf_gen_app")
        mod.__file__ = str(pkg / "app.py")
        mod.app = app  # type: ignore[attr-defined]
        cfg = WebComPyBuildConfig(app_module=mod, dependencies=[], serve_all_deps=False, resources=[])

        dist_dir = tmp_path / "dist_clean"
        monkeypatch.setattr(sys, "argv", ["webcompy", "generate", "--single-file", "--dist", str(dist_dir)])
        with patch("webcompy_cli._generate.discover_config", return_value=cfg):
            asyncio.run(generate_static_site())

        err = capsys.readouterr().err
        assert "does not inline files under" not in err
        emitted = sorted(p.relative_to(dist_dir).as_posix() for p in dist_dir.rglob("*"))
        assert emitted == ["index.html"]
