# browser-dualrun: skip
"""Invariant tests for flow package ownership and workspace topology."""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_FLOW_DIR = _REPO_ROOT / "packages" / "webcompy" / "src" / "webcompy" / "flow"
_EXPECTED_PACKAGES = frozenset({"webcompy", "webcompy-server", "webcompy-cli", "webcompy-testing"})


def _load_toml(path: Path) -> dict[str, object]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


@pytest.mark.spec("INV-FLOW-001")
def test_flow_package_contains_zero_stylesheets_and_zero_bespoke_widget_definitions() -> None:
    assert _FLOW_DIR.is_dir()
    css_files = sorted(path for path in _FLOW_DIR.rglob("*") if path.is_file() and path.suffix == ".css")
    assert css_files == []

    for source_path in sorted(_FLOW_DIR.rglob("*.py")):
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                called_name = (
                    func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None
                )
                if called_name in {"define_component", "define_flow_component"}:
                    for arg in node.args:
                        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                            raise AssertionError(
                                f"{source_path} defines a bespoke widget via {called_name} string literal"
                            )
                    for keyword in node.keywords:
                        if (
                            keyword.arg == "custom_element_name"
                            and isinstance(keyword.value, ast.Constant)
                            and isinstance(keyword.value.value, str)
                        ):
                            raise AssertionError(
                                f"{source_path} defines a bespoke widget via custom_element_name= literal"
                            )
                else:
                    for keyword in node.keywords:
                        if (
                            keyword.arg == "custom_element_name"
                            and isinstance(keyword.value, ast.Constant)
                            and isinstance(keyword.value.value, str)
                        ):
                            raise AssertionError(
                                f"{source_path} defines a bespoke widget via custom_element_name= literal"
                            )
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                for decorator in node.decorator_list:
                    target = decorator.func if isinstance(decorator, ast.Call) else decorator
                    decorator_name = (
                        target.id
                        if isinstance(target, ast.Name)
                        else target.attr
                        if isinstance(target, ast.Attribute)
                        else None
                    )
                    if decorator_name in {"define_component", "define_flow_component"}:
                        raise AssertionError(f"{source_path} defines a bespoke widget via @{decorator_name}")


@pytest.mark.spec("INV-FLOW-002")
def test_flow_lives_in_core_webcompy_without_fifth_package_or_replacement_app() -> None:
    package_dirs = {
        path.name
        for path in (_REPO_ROOT / "packages").iterdir()
        if path.is_dir() and (path / "pyproject.toml").is_file()
    }
    assert package_dirs == _EXPECTED_PACKAGES

    root_data = _load_toml(_REPO_ROOT / "pyproject.toml")
    tool = root_data.get("tool")
    assert isinstance(tool, dict)
    uv = tool.get("uv")
    assert isinstance(uv, dict)
    sources = uv.get("sources")
    assert isinstance(sources, dict)
    assert set(sources.keys()) == _EXPECTED_PACKAGES
    workspace = uv.get("workspace")
    assert isinstance(workspace, dict)
    assert workspace.get("members") == ["packages/*"]

    import webcompy
    import webcompy.flow as flow_module

    assert flow_module.__all__ == ["FlowUI", "define_flow_component"]
    for forbidden in ("WebComPyApp", "KitApp", "Router", "SubRouter", "App"):
        assert not hasattr(flow_module, forbidden)

    assert "flow" in webcompy.__dict__["_SUBMODULES"]
    assert "flow" in webcompy.__all__
