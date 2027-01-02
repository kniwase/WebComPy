# browser-dualrun: skip
"""Acceptance tests for standard view DSL adoption in `webcompy init` templates."""

from __future__ import annotations

import ast
import importlib
import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

from webcompy_server import configure_server_context
from webcompy_testing import TestRenderer, VirtualDOMEvent, render_app_html

if TYPE_CHECKING:
    from pathlib import Path

_COMPONENT_FILES = (
    "root.py",
    "navigation.py",
    "home.py",
    "input.py",
    "fizzbuzz.py",
    "not_found.py",
)


def _scaffold_project(tmp_path: Path, *, style: str = "reactive-view", boilerplate: str = "showcase") -> Path:
    project_dir = tmp_path / f"scaffolded_{style}_{boilerplate}"
    project_dir.mkdir()
    result = subprocess.run(
        [sys.executable, "-m", "webcompy", "init", "--style", style, "--boilerplate", boilerplate, "--yes"],
        cwd=str(project_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"webcompy init failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    return project_dir


def _load_scaffolded_modules(project_dir: Path, monkeypatch: pytest.MonkeyPatch):
    for mod_name in [name for name in sys.modules if name == "app" or name.startswith("app.")]:
        monkeypatch.delitem(sys.modules, mod_name, raising=False)
    monkeypatch.syspath_prepend(str(project_dir))
    importlib.invalidate_caches()
    app_mod = importlib.import_module("app.app")
    root_mod = importlib.import_module("app.components.root")
    return app_mod.app, root_mod.AppRoot


def _has_import_from(tree: ast.AST, module: str, name: str | None = None) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == module:
            if name is None:
                return True
            if any(alias.name == name for alias in node.names):
                return True
    return False


def _uppercase_ns_attr_calls(tree: ast.AST) -> list[str]:
    hits: list[str] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id in {"html", "raw"}
            and node.attr.isupper()
        ):
            hits.append(f"{node.value.id}.{node.attr}:{node.lineno}")
    return hits


def _has_lowercase_element_import(tree: ast.AST) -> bool:
    return any(
        isinstance(node, ast.ImportFrom)
        and node.module == "webcompy.elements"
        and any(alias.name.islower() and alias.name not in {"html", "raw"} for alias in node.names)
        for node in ast.walk(tree)
    )


@pytest.mark.spec("TEST-CLI-052")
def test_init_starter_components_ast_uses_standard_dsl_only(tmp_path: Path) -> None:
    project_dir = _scaffold_project(tmp_path)
    components_dir = project_dir / "app" / "components"

    for filename in _COMPONENT_FILES:
        source_path = components_dir / filename
        assert source_path.is_file(), f"Missing scaffolded component: {filename}"
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))

        assert not _uppercase_ns_attr_calls(tree), (
            f"{filename} contains uppercase html.*/raw.* calls: {_uppercase_ns_attr_calls(tree)}"
        )
        assert not _has_import_from(tree, "webcompy.html"), f"{filename} imports removed webcompy.html"
        assert not _has_import_from(tree, "webcompy.elements.html"), (
            f"{filename} imports removed webcompy.elements.html"
        )
        assert not _has_import_from(tree, "webcompy.elements.raw"), f"{filename} imports webcompy.elements.raw"
        assert not _has_import_from(tree, "webcompy.elements", "html"), (
            f"{filename} imports removed html from webcompy.elements"
        )
        assert not _has_import_from(tree, "webcompy.elements", "raw"), f"{filename} imports raw from webcompy.elements"
        assert _has_lowercase_element_import(tree), (
            f"{filename} must import lowercase tag factories from webcompy.elements"
        )

        if filename == "root.py":
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id in {"SiteNavigation", "RouterView"}
                    and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and node.args[0].value is None
                ):
                    raise AssertionError(f"root.py must use zero-arg {node.func.id}() instead of {node.func.id}(None)")

        if filename == "navigation.py":
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "RouterLink":
                    kw_names = {kw.arg for kw in node.keywords if kw.arg is not None}
                    assert "text" not in kw_names, (
                        "navigation.py RouterLink must use subscript children instead of text="
                    )

        if filename == "fizzbuzz.py":
            assert _has_import_from(tree, "webcompy.reactive_view", "reactive_view"), (
                "fizzbuzz.py must import reactive_view from webcompy.reactive_view"
            )
            has_with_reactive_view = any(
                isinstance(node, ast.With)
                and any(
                    isinstance(item.context_expr, ast.Name) and item.context_expr.id == "reactive_view"
                    for item in node.items
                )
                for node in ast.walk(tree)
            )
            assert has_with_reactive_view, "fizzbuzz.py must use `with reactive_view:`"
            legacy_ctrl = [
                f"{node.func.id}:{node.lineno}"
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in {"switch", "repeat"}
            ]
            assert not legacy_ctrl, f"fizzbuzz.py must not call legacy switch/repeat: {legacy_ctrl}"


@pytest.mark.spec("TEST-CLI-052")
def test_init_starter_routes_render_expected_html(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project_dir = _scaffold_project(tmp_path)
    app, _ = _load_scaffolded_modules(project_dir, monkeypatch)
    render_kwargs = {
        "app_package_name": "app",
        "dev_mode": False,
        "prerender": True,
        "wheel_filename": "app-0+sha.00000000.zip",
    }

    home_html = render_app_html(app, "/", **render_kwargs)
    assert "WebCompy Template" in home_html
    assert "FizzBuzz" in home_html
    assert "Text Input Sample" in home_html

    input_html = render_app_html(app, "/input", **render_kwargs)
    assert "Text Input Sample" in input_html
    assert "Output:" in input_html

    fizzbuzz_html = render_app_html(app, "/fizzbuzz", **render_kwargs)
    assert "Count: 10" in fizzbuzz_html
    assert "FizzBuzz" in fizzbuzz_html
    assert "Hide" in fizzbuzz_html

    not_found_html = render_app_html(app, "/nonexistent-route", **render_kwargs)
    assert "NotFound" in not_found_html
    assert "/nonexistent-route" in not_found_html


@pytest.mark.spec("TEST-CLI-052")
def test_init_starter_interactive_routes_update_reactively(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project_dir = _scaffold_project(tmp_path)
    app, root_comp = _load_scaffolded_modules(project_dir, monkeypatch)
    configure_server_context(app)

    input_ctx = app.create_render_context("/input")
    try:
        with TestRenderer.render(root_comp, parent_scope=input_ctx.di_scope) as result:
            text_input = result.query_selector("input")
            assert text_input is not None
            text_input.value = "hello dsl"
            text_input.dispatchEvent(VirtualDOMEvent("input"))
            assert "Output: hello dsl" in result.to_html()
    finally:
        input_ctx.dispose()

    fb_ctx = app.create_render_context("/fizzbuzz")
    try:
        with TestRenderer.render(root_comp, parent_scope=fb_ctx.di_scope) as result:
            assert "Count: 10" in result.to_html()
            assert len(result.query_selector_all("li")) == 13

            add_btn = result.find_by_text("Add")
            assert add_btn is not None
            add_btn.dispatchEvent(VirtualDOMEvent("click"))
            assert "Count: 11" in result.to_html()
            assert len(result.query_selector_all("li")) == 14

            pop_btn = result.find_by_text("Pop")
            assert pop_btn is not None
            pop_btn.dispatchEvent(VirtualDOMEvent("click"))
            assert "Count: 10" in result.to_html()
            assert len(result.query_selector_all("li")) == 13

            toggle_btn = result.find_by_text("Hide")
            assert toggle_btn is not None
            toggle_btn.dispatchEvent(VirtualDOMEvent("click"))
            assert "FizzBuzz Hidden" in result.to_html()
            assert "Open" in result.to_html()
            assert len(result.query_selector_all("li")) == 3

            open_btn = result.find_by_text("Open")
            assert open_btn is not None
            open_btn.dispatchEvent(VirtualDOMEvent("click"))
            assert "FizzBuzz Hidden" not in result.to_html()
            assert "Hide" in result.to_html()
            assert len(result.query_selector_all("li")) == 13
    finally:
        fb_ctx.dispose()


@pytest.mark.spec("TEST-CLI-052")
@pytest.mark.parametrize("style", ["elements", "flow"])
def test_init_elements_and_flow_showcase_obey_style_boundaries(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    style: str,
) -> None:
    project_dir = _scaffold_project(tmp_path, style=style, boilerplate="showcase")
    py_files = sorted((project_dir / "app" / "components").rglob("*.py"))
    assert py_files

    saw_flow_decorator = False
    for py_file in py_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        assert not _uppercase_ns_attr_calls(tree), f"{py_file} contains raw uppercase calls"
        assert not _has_import_from(tree, "webcompy.elements.raw"), f"{py_file} imports elements.raw"
        if style == "elements":
            assert not _has_import_from(tree, "webcompy.reactive_view"), f"{py_file} imports reactive_view"
        if style == "flow" and _has_import_from(tree, "webcompy.flow", "define_flow_component"):
            saw_flow_decorator = True

    if style == "flow":
        assert saw_flow_decorator, "flow showcase must use define_flow_component"

    app, _ = _load_scaffolded_modules(project_dir, monkeypatch)
    html = render_app_html(
        app,
        "/",
        app_package_name="app",
        dev_mode=False,
        prerender=True,
        wheel_filename="app-0+sha.00000000.zip",
    )
    assert 'id="webcompy-app"' in html
