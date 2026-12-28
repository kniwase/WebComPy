from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, cast
from unittest.mock import patch

import pytest

from webcompy.app import WebComPyApp
from webcompy.components._generator import define_component
from webcompy.css import css
from webcompy.elements import raw as html
from webcompy.exception import WebComPyException
from webcompy.router import Router
from webcompy_cli._argparser import get_params
from webcompy_cli._generate import generate_static_site
from webcompy_cli._server import _apply_cli_overrides, run_server
from webcompy_cli.config import WebComPyBuildConfig
from webcompy_server._html import (
    _escape_js_script,
    _escape_json_script,
    _escape_style_content,
)


@define_component()
def SimpleRoot(_ctx):
    return html.DIV({}, "hello")


@define_component(cls=css(color="rgb(220, 38, 38)"))
def StyledCard(_ctx):
    return html.DIV({"class": "card"}, "styled")


def _make_module(app: WebComPyApp | None = None) -> ModuleType:
    mod = ModuleType("_fake_single_file_cfg_mod")
    mod.__file__ = __file__
    cast("Any", mod).app = app
    return mod


def _extract_manifest(html_str: str) -> dict[str, Any]:
    match = re.search(r'<script type="application/json" id="wc-manifest">(.*?)</script>', html_str, re.DOTALL)
    assert match is not None
    return json.loads(match.group(1))


class TestSingleFileConfigValidation:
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
        cast("Any", mod).app = app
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
        assert "<style data-webcompy-css>" in html_content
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
        cast("Any", mod).app = app
        cfg = WebComPyBuildConfig(app_module=mod, dependencies=[], serve_all_deps=False, resources=[])

        dist_dir = tmp_path / "dist_clean"
        monkeypatch.setattr(sys, "argv", ["webcompy", "generate", "--single-file", "--dist", str(dist_dir)])
        with patch("webcompy_cli._generate.discover_config", return_value=cfg):
            asyncio.run(generate_static_site())

        err = capsys.readouterr().err
        assert "does not inline files under" not in err
        emitted = sorted(p.relative_to(dist_dir).as_posix() for p in dist_dir.rglob("*"))
        assert emitted == ["index.html"]


class TestEscapingHelpersPrivate:
    def test_escaping_helpers_direct(self) -> None:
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
