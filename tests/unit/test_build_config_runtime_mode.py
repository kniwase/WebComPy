from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.elements import raw as html
from webcompy_cli._argparser import get_params
from webcompy_cli._inspect import get_inspect_parser
from webcompy_cli.config import WebComPyBuildConfig


@define_component()
def DummyRootApp(_ctx: ComponentContext[None]):
    return html.DIV({})


def _make_dummy_app_module(tmp_path: Path) -> ModuleType:
    mod = ModuleType("dummy_runtime_mode_app")
    mod.__file__ = str(tmp_path / "app.py")
    mod.app = WebComPyApp(root_component=DummyRootApp)  # type: ignore[attr-defined]
    return mod


def test_build_config_rejects_retired_runtime_mode_kwarg(tmp_path: Path) -> None:
    mod = _make_dummy_app_module(tmp_path)
    cfg = WebComPyBuildConfig(app_module=mod)
    assert not hasattr(cfg, "runtime_mode")
    assert not hasattr(WebComPyAppConfig(), "runtime_mode")

    with pytest.raises(TypeError, match="runtime_mode"):
        WebComPyBuildConfig(app_module=mod, runtime_mode="micropython-worker")  # type: ignore[call-arg]


@pytest.mark.parametrize("subcommand", ["start", "generate", "prebuild"])
def test_argparser_rejects_retired_runtime_mode_flag(subcommand: str) -> None:
    with (
        patch.object(sys, "argv", ["webcompy", subcommand, "--runtime-mode", "micropython-worker"]),
        pytest.raises(SystemExit),
    ):
        get_params()


def test_inspect_serve_parser_rejects_retired_runtime_mode_flag() -> None:
    parser = get_inspect_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["serve", "--runtime-mode", "micropython-worker"])
