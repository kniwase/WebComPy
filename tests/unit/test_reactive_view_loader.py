"""Unit tests for reactive_view source loader, code cache, and closure reconstruction."""

from __future__ import annotations

import ast
import types

import pytest

from webcompy.components import WebComPyComponentException
from webcompy.elements import div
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
    orig_cells = {name: cell for name, cell in zip(target.__code__.co_freevars, target.__closure__ or (), strict=True)}
    new_cells = {name: cell for name, cell in zip(rebuilt.__code__.co_freevars, rebuilt.__closure__ or (), strict=True)}
    assert new_cells["captured"] is orig_cells["captured"]
    assert isinstance(new_cells["_wc_dummy"], types.CellType)


def test_transform_exec_function_raises_missing_source() -> None:
    ns = {"reactive_view": reactive_view, "div": div}
    exec("def no_src(ctx):\n    with reactive_view:\n        return div['x']\n", ns)
    with pytest.raises(WebComPyComponentException, match=r"no_src.*\.py"):
        maybe_transform_component_def(ns["no_src"])


def test_seeded_computed_distinguishes_int_and_bool_and_cleans_up_on_exception() -> None:
    from webcompy.reactive_view._runtime import (
        _probe_eval,
        _wc_call,
        _wc_repeat_dict,
        _wc_repeat_list,
        _wc_sub,
        _wc_switch,
    )
    from webcompy.signal import Signal
    from webcompy.signal._graph import consumer_destroy

    def _active_edges(target_sig: Signal[object]) -> int:
        count = 0
        edge = target_sig.consumers
        while edge is not None:
            if edge.active:
                count += 1
            edge = edge.next_consumer
        return count

    mode = Signal("zero")

    def _to_attr(m: str) -> int | bool:
        if m == "zero":
            return 0
        if m == "false":
            return False
        if m == "one":
            return 1
        return True

    val, node = _probe_eval(lambda: _to_attr(mode.value))
    assert node is not None
    assert val == 0
    assert type(val) is int
    v0 = node.version

    mode.value = "false"
    assert node.value is False
    assert type(node.value) is bool
    assert node.version == v0 + 1

    mode.value = "one"
    assert node.value == 1
    assert type(node.value) is int
    assert node.version == v0 + 2

    mode.value = "true"
    assert node.value is True
    assert type(node.value) is bool
    assert node.version == v0 + 3

    consumer_destroy(node)
    assert _active_edges(mode) == 0

    sig = Signal(1)
    calls = [0]

    def _flaky() -> int:
        _ = sig.value
        calls[0] += 1
        if calls[0] > 1:
            raise RuntimeError("boom")
        return 1

    _, flaky_node = _probe_eval(_flaky)
    assert flaky_node is not None
    assert _active_edges(sig) == 1
    with pytest.raises(RuntimeError, match="boom"):
        flaky_node._clone()
    assert _active_edges(sig) == 1
    consumer_destroy(flaky_node)
    assert _active_edges(sig) == 0

    def _boom() -> int:
        _ = sig.value
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        _probe_eval(_boom)
    assert _active_edges(sig) == 0

    with pytest.raises(RuntimeError, match="boom"):
        _wc_call(lambda: _boom, lambda: (), lambda: {}, lambda: {})
    assert _active_edges(sig) == 0

    with pytest.raises(RuntimeError, match="boom"):
        _wc_sub(lambda: (_boom(), {})[1], lambda: "k", lambda: "k")
    assert _active_edges(sig) == 0

    with pytest.raises(RuntimeError, match="boom"):
        _wc_switch([(lambda: _boom(), lambda: None)], lambda: None)
    assert _active_edges(sig) == 0

    with pytest.raises(RuntimeError, match="boom"):
        _wc_repeat_list(lambda: _boom(), lambda x: x, None)
    assert _active_edges(sig) == 0

    with pytest.raises(RuntimeError, match="boom"):
        _wc_repeat_dict(lambda: _boom(), lambda k, v: v)
    assert _active_edges(sig) == 0
