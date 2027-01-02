# browser-dualrun: skip
"""Unit tests for the ``webcompy`` console script and ``init`` CLI arguments."""

from __future__ import annotations

import importlib.metadata
import shutil
import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

from webcompy_cli._argparser import get_params
from webcompy_cli._inspect import get_inspect_parser

if TYPE_CHECKING:
    from pathlib import Path


def _parse_cli(monkeypatch: pytest.MonkeyPatch, argv: list[str]):
    monkeypatch.setattr(sys, "argv", ["webcompy", *argv])
    return get_params()


def test_console_script_entrypoint_registered() -> None:
    eps = importlib.metadata.entry_points(group="console_scripts")
    matches = [ep for ep in eps if ep.name == "webcompy"]
    assert len(matches) == 1
    assert matches[0].value == "webcompy.__main__:main"


def test_help_prog_names_aligned() -> None:
    webcompy_bin = shutil.which("webcompy")
    assert webcompy_bin is not None, "webcompy console script must be installed on PATH"

    top_script = subprocess.run([webcompy_bin, "--help"], capture_output=True, text=True, check=False)
    assert top_script.returncode == 0
    assert "usage: webcompy " in top_script.stdout

    top_module = subprocess.run(
        [sys.executable, "-m", "webcompy", "--help"], capture_output=True, text=True, check=False
    )
    assert top_module.returncode == 0
    assert "usage: webcompy " in top_module.stdout

    inspect_parser = get_inspect_parser()
    assert inspect_parser.prog == "webcompy inspect"

    inspect_help = subprocess.run([webcompy_bin, "inspect", "--help"], capture_output=True, text=True, check=False)
    assert inspect_help.returncode == 0
    assert "usage: webcompy inspect" in inspect_help.stdout


def test_init_defaults_are_unset_for_hybrid_wizard(monkeypatch: pytest.MonkeyPatch) -> None:
    command, args = _parse_cli(monkeypatch, ["init"])
    assert command == "init"
    assert args["directory"] is None
    assert args["style"] is None
    assert args["boilerplate"] is None
    assert args["mode"] is None
    assert args["pyodide_serving"] is None
    assert args["router"] is None
    assert args["pwa"] is None
    assert args["worker"] is None
    assert args["pyproject"] is None
    assert args["port"] is None
    assert args["yes"] is False
    assert args["force"] is False


def test_init_parses_all_orthogonal_flags(monkeypatch: pytest.MonkeyPatch) -> None:
    command, args = _parse_cli(
        monkeypatch,
        [
            "init",
            "my-app",
            "--style",
            "flow",
            "--boilerplate",
            "showcase",
            "--mode",
            "ssr",
            "--pyodide-serving",
            "cdn",
            "--router",
            "hash",
            "--pwa",
            "--worker",
            "--no-pyproject",
            "--port",
            "9000",
            "-y",
            "--force",
        ],
    )
    assert command == "init"
    assert args["directory"] == "my-app"
    assert args["style"] == "flow"
    assert args["boilerplate"] == "showcase"
    assert args["mode"] == "ssr"
    assert args["pyodide_serving"] == "cdn"
    assert args["router"] == "hash"
    assert args["pwa"] is True
    assert args["worker"] is True
    assert args["pyproject"] is False
    assert args["port"] == 9000
    assert args["yes"] is True
    assert args["force"] is True


@pytest.mark.parametrize("style", ["elements", "reactive-view", "flow"])
def test_init_accepts_valid_styles(monkeypatch: pytest.MonkeyPatch, style: str) -> None:
    command, args = _parse_cli(monkeypatch, ["init", "--style", style])
    assert command == "init"
    assert args["style"] == style


def test_init_rejects_legacy_dsl_style_and_template_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit) as exc_dsl:
        _parse_cli(monkeypatch, ["init", "--style", "dsl"])
    assert exc_dsl.value.code == 2

    with pytest.raises(SystemExit) as exc_tpl:
        _parse_cli(monkeypatch, ["init", "--template", "flow"])
    assert exc_tpl.value.code == 2


@pytest.mark.parametrize(
    ("flag_a", "flag_b"),
    [
        ("--pwa", "--no-pwa"),
        ("--worker", "--no-worker"),
        ("--pyproject", "--no-pyproject"),
    ],
)
def test_init_boolean_flag_pairs_are_mutually_exclusive(
    monkeypatch: pytest.MonkeyPatch, flag_a: str, flag_b: str
) -> None:
    with pytest.raises(SystemExit) as exc:
        _parse_cli(monkeypatch, ["init", flag_a, flag_b])
    assert exc.value.code == 2


def test_init_help_does_not_mark_any_style_recommended(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    proc = subprocess.run(
        [sys.executable, "-m", "webcompy", "init", "--help"], capture_output=True, text=True, check=False
    )
    assert proc.returncode == 0
    options_text = proc.stdout.split("options:", 1)[1]
    style_section = options_text.split("--style", 1)[1].split("--boilerplate", 1)[0]
    assert "elements" in style_section
    assert "reactive-view" in style_section
    assert "flow" in style_section
    assert "recommended" not in style_section.lower()
    before_pyodide, after_pyodide = options_text.split("--pyodide-serving", 1)
    without_pyodide = before_pyodide + after_pyodide.split("--router", 1)[1]
    assert "recommended" not in without_pyodide.lower()
