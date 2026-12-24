"""Unit tests for reactive_view source loader, code cache, and closure reconstruction."""

from __future__ import annotations

import ast
import types

import pytest

from webcompy.components import WebComPyComponentException
from webcompy.html import div
from webcompy.reactive_view import reactive_view
from webcompy.reactive_view._transform import (
    _COMPILED_VIEW_CACHE,
    _compile_transformed_code,
    _rebuild_function,
    maybe_transform_component_def,
    transform_function_ast,
)


def test_maybe_transform_skips_when_reactive_view_absent() -> None:
    def plain(ctx):
        return div["hello"]

    assert maybe_transform_component_def(plain) is plain


def test_maybe_transform_checks_co_varnames_and_nested_code(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []
    real_parse = ast.parse

    def spy_parse(src, *args, **kwargs):
        seen.append(str(src))
        return real_parse(src, *args, **kwargs)

    monkeypatch.setattr(ast, "parse", spy_parse)

    def outer(ctx):
        def inner():
            return reactive_view

        return div[str(inner())]

    def local_var(ctx):
        reactive_view = "shadow"
        return div[reactive_view]

    assert "reactive_view" in local_var.__code__.co_varnames
    maybe_transform_component_def(local_var)
    maybe_transform_component_def(outer)
    assert len(seen) == 2


def test_blockless_reactive_view_bypasses_name_skip(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []
    real_parse = ast.parse

    def spy_parse(src, *args, **kwargs):
        seen.append(str(src))
        return real_parse(src, *args, **kwargs)

    monkeypatch.setattr(ast, "parse", spy_parse)

    def helper(label: str):
        return div[label]

    transformed = transform_function_ast(helper, allow_blockless=True)
    assert transformed is not helper
    assert len(seen) == 1
    assert helper.__code__ in _COMPILED_VIEW_CACHE


def test_rebuild_function_preserves_globals_and_original_closure_cells() -> None:
    captured = ["a"]

    def target(x=1, *, y=2):
        return (captured, x, y)

    tree = ast.parse("def target(x=1, *, y=2):\n    return (captured, x, _wc_dummy(y))\n")
    fn_node = tree.body[0]
    assert isinstance(fn_node, ast.FunctionDef)
    helpers = {"_wc_dummy": lambda v: v + 10}
    code = _compile_transformed_code(target, fn_node, tuple(helpers.keys()))
    rebuilt = _rebuild_function(target, code, helpers)
    assert rebuilt.__globals__ is target.__globals__
    assert rebuilt.__defaults__ == (1,)
    assert rebuilt.__kwdefaults__ == {"y": 2}
    assert "_wc_dummy" not in target.__globals__
    assert rebuilt() == (["a"], 1, 12)
    captured.append("b")
    assert rebuilt() == (["a", "b"], 1, 12)
    orig_cells = {
        name: cell for name, cell in zip(target.__code__.co_freevars, target.__closure__ or (), strict=True)
    }
    new_cells = {
        name: cell for name, cell in zip(rebuilt.__code__.co_freevars, rebuilt.__closure__ or (), strict=True)
    }
    assert new_cells["captured"] is orig_cells["captured"]
    assert isinstance(new_cells["_wc_dummy"], types.CellType)


def test_transform_exec_function_raises_missing_source() -> None:
    ns = {"reactive_view": reactive_view, "div": div}
    exec("def no_src(ctx):\n    with reactive_view:\n        return div['x']\n", ns)
    with pytest.raises(WebComPyComponentException, match=r"no_src.*\.py"):
        maybe_transform_component_def(ns["no_src"])
