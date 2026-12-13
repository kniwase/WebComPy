from __future__ import annotations

import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any
from unittest.mock import patch

import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.elements import html
from webcompy.exception import WebComPyException
from webcompy_cli._argparser import get_params
from webcompy_cli._exception import WebComPyCliException
from webcompy_cli._inspect import get_inspect_parser
from webcompy_cli._server import _DEV_SERVER_ARGS_ENV, _apply_cli_overrides, _create_dev_asgi_app, run_server
from webcompy_cli.config import WebComPyBuildConfig


@define_component()
def DummyRootApp(_ctx: ComponentContext[None]):
    return html.DIV({})


def _make_dummy_app_module(tmp_path: Path) -> ModuleType:
    mod = ModuleType("dummy_runtime_mode_app")
    mod.__file__ = str(tmp_path / "app.py")
    mod.app = WebComPyApp(root_component=DummyRootApp)  # type: ignore[attr-defined]
    return mod


def test_build_config_runtime_mode_default_and_valid_values(tmp_path: Path) -> None:
    mod = _make_dummy_app_module(tmp_path)
    default_cfg = WebComPyBuildConfig(app_module=mod)
    assert default_cfg.runtime_mode == "pyodide"

    hybrid_cfg = WebComPyBuildConfig(app_module=mod, runtime_mode="micropython-worker")
    assert hybrid_cfg.runtime_mode == "micropython-worker"

    assert not hasattr(WebComPyAppConfig(), "runtime_mode")


def test_build_config_runtime_mode_rejects_invalid_value(tmp_path: Path) -> None:
    mod = _make_dummy_app_module(tmp_path)
    with pytest.raises(WebComPyException, match=r"Invalid runtime_mode.*pyodide.*micropython-worker"):
        WebComPyBuildConfig(app_module=mod, runtime_mode="invalid")  # type: ignore[arg-type]


@pytest.mark.parametrize("subcommand", ["start", "generate", "prebuild"])
def test_argparser_accepts_runtime_mode_flag(subcommand: str) -> None:
    with patch.object(sys, "argv", ["webcompy", subcommand, "--runtime-mode", "micropython-worker"]):
        cmd, args = get_params()
    assert cmd == subcommand
    assert args["runtime_mode"] == "micropython-worker"


def test_argparser_rejects_prebuilt_with_runtime_mode() -> None:
    with (
        patch.object(sys, "argv", ["webcompy", "start", "--prebuilt", "--runtime-mode", "micropython-worker"]),
        pytest.raises(SystemExit),
    ):
        get_params()


def test_run_server_rejects_prebuilt_with_runtime_mode(tmp_path: Path) -> None:
    mod = _make_dummy_app_module(tmp_path)
    app = mod.app  # type: ignore[attr-defined]
    with (
        patch(
            "webcompy_cli._server.get_params",
            return_value=("start", {"prebuilt": "", "runtime_mode": "micropython-worker"}),
        ),
        pytest.raises(WebComPyCliException, match="--runtime-mode"),
    ):
        run_server(app)


def test_inspect_serve_parser_accepts_runtime_mode() -> None:
    parser = get_inspect_parser()
    ns = parser.parse_args(["serve", "--runtime-mode", "micropython-worker"])
    assert ns.runtime_mode == "micropython-worker"


def test_apply_cli_overrides_and_dev_env_round_trip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pkg_dir = tmp_path / "sample_rt_pkg"
    pkg_dir.mkdir()
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "app.py").write_text(
        "from webcompy.app import WebComPyApp\n"
        "from webcompy.components import define_component\n"
        "from webcompy.elements import html\n"
        "@define_component()\n"
        "def SampleRootApp(_ctx):\n"
        "    return html.DIV({})\n"
        "app = WebComPyApp(root_component=SampleRootApp)\n",
        encoding="utf-8",
    )
    (pkg_dir / "webcompy_config.py").write_text(
        "from webcompy_cli.config import WebComPyBuildConfig\n"
        "from sample_rt_pkg import app as app_mod\n"
        "config = WebComPyBuildConfig(app_mod, dependencies=[])\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))

    cfg = WebComPyBuildConfig(app_module=_make_dummy_app_module(tmp_path))
    _apply_cli_overrides(cfg, {"runtime_mode": "micropython-worker"})
    assert cfg.runtime_mode == "micropython-worker"

    with pytest.raises(WebComPyException, match=r"pyodide.*micropython-worker"):
        _apply_cli_overrides(cfg, {"runtime_mode": "bogus"})

    captured: dict[str, Any] = {}

    def _fake_create_asgi_app(app: WebComPyApp, build_config: WebComPyBuildConfig, *, mode: str = "prod") -> Any:
        captured["runtime_mode"] = build_config.runtime_mode
        captured["mode"] = mode

        class _DummyServing:
            asgi = object()
            html_generator = object()

            def __init__(self) -> None:
                self.hash_cache: list[str] = []

        return _DummyServing()

    monkeypatch.setenv(
        _DEV_SERVER_ARGS_ENV,
        json.dumps({"config": "sample_rt_pkg.webcompy_config", "runtime_mode": "micropython-worker"}),
    )
    with (
        patch("webcompy_cli._server.create_asgi_app", side_effect=_fake_create_asgi_app),
        patch("webcompy_cli._server._pre_render_hash_mode_html"),
    ):
        _create_dev_asgi_app()

    assert captured["runtime_mode"] == "micropython-worker"
    assert captured["mode"] == "dev"
