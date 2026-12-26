"""Unit tests for reactive_view per-mode allow-list grammar and path completeness."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

from webcompy.components import WebComPyComponentException


def _load_source(tmp_path: Path, name: str, source: str) -> Any:
    path = tmp_path / f"{name}.py"
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.modules.pop(name, None)


_DISALLOWED_RETURN_STMTS = [
    ("for_loop", "for x in [1]:\n            return div[str(x)]", "for", "8"),
    ("while_loop", "while True:\n            return div['x']", "while", "8"),
    (
        "try_stmt",
        "try:\n            return div['x']\n        except Exception:\n            return div['y']",
        "try",
        "8",
    ),
    ("nested_with", "with open('x'):\n            return div['x']", "with", "8"),
    ("nested_rview", "with reactive_view:\n            return div['x']", "with", "8"),
    ("nested_def", "def inner():\n            return 1\n        return div['x']", "def", "8"),
    ("nested_async_def", "async def inner():\n            return 1\n        return div['x']", "def", "8"),
    ("nested_class", "class Inner:\n            pass\n        return div['x']", "class", "8"),
    ("import_stmt", "import os\n        return div['x']", "import", "8"),
    ("import_from", "from os import path\n        return div['x']", "import", "8"),
    ("del_stmt", "x = 1\n        del x\n        return div['x']", "del", "9"),
    ("global_stmt", "global G\n        return div['x']", "global", "8"),
    ("raise_stmt", "raise ValueError('bad')", "raise", "8"),
    ("assert_stmt", "assert True\n        return div['x']", "assert", "8"),
    ("match_stmt", "match 1:\n            case 1:\n                return div['x']", "match", "8"),
    ("aug_assign", "x = 1\n        x += 1\n        return div[str(x)]", "augmented assignment", "9"),
    ("attr_assign", "state.value = 1\n        return div['x']", "attribute", "8"),
    ("subscript_assign", "data[0] = 1\n        return div['x']", "subscript", "8"),
    ("multi_target", "a = b = 1\n        return div[str(a)]", "assignment", "8"),
    ("tuple_unpack", "a, b = 1, 2\n        return div[str(a)]", "assignment", "8"),
    ("bare_expr", "do_side_effect()\n        return div['x']", "expression", "8"),
    ("ann_attr_assign", "state.value: int = 1\n        return div['x']", "attribute", "8"),
    ("ann_subscript_assign", "data[0]: int = 1\n        return div['x']", "subscript", "8"),
    ("ann_no_value", "label: str\n        return div['x']", "assignment", "8"),
]


@pytest.mark.parametrize(("case_id", "body", "expected_keyword", "expected_line"), _DISALLOWED_RETURN_STMTS)
def test_disallowed_statements_in_return_mode_raise_with_location(
    tmp_path: Path,
    case_id: str,
    body: str,
    expected_keyword: str,
    expected_line: str,
) -> None:
    src = (
        "from webcompy.components import define_component\n"
        "from webcompy.elements import div\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        "@define_component('bad-stmt-comp')\n"
        "def BadStmt(context):\n"
        "    with reactive_view:\n"
        f"        {body}\n"
    )
    mod_name = f"rview_bad_ret_{case_id}"
    with pytest.raises(WebComPyComponentException) as exc_info:
        _load_source(tmp_path, mod_name, src)
    msg = str(exc_info.value)
    assert f"{mod_name}.py" in msg
    assert f":{expected_line}" in msg
    assert expected_keyword.lower() in msg.lower()


def test_disallowed_async_for_and_nonlocal_with_valid_syntax(tmp_path: Path) -> None:
    async_for_src = (
        "from webcompy.components import define_component\n"
        "from webcompy.elements import div\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        "@define_component('bad-async-for')\n"
        "async def BadAsyncFor(context):\n"
        "    with reactive_view:\n"
        "        async for x in items:\n"
        "            return div[str(x)]\n"
    )
    with pytest.raises(WebComPyComponentException) as exc_af:
        _load_source(tmp_path, "rview_bad_async_for", async_for_src)
    assert "rview_bad_async_for.py:8" in str(exc_af.value)
    assert "async for" in str(exc_af.value).lower()

    nonlocal_src = (
        "from webcompy.components import define_component\n"
        "from webcompy.elements import div\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        "def make():\n"
        "    N = 1\n"
        "    @define_component('bad-nonlocal')\n"
        "    def BadNonlocal(context):\n"
        "        with reactive_view:\n"
        "            nonlocal N\n"
        "            return div['x']\n"
        "    return BadNonlocal\n"
    )
    mod = _load_source(tmp_path, "rview_bad_nonlocal", nonlocal_src)
    with pytest.raises(WebComPyComponentException) as exc_nl:
        mod.make()
    assert "rview_bad_nonlocal.py:10" in str(exc_nl.value)
    assert "nonlocal" in str(exc_nl.value).lower()


_DISALLOWED_EXPRS = [
    ("walrus", "async def", "return div[str(n := 1)]", ":="),
    ("await_expr", "async def", "return div[await fetch()]", "await"),
    ("yield_expr", "def", "return div[(yield 1)]", "yield"),
    ("yield_from", "def", "return div[(yield from [])]", "yield"),
    ("async_comp", "async def", "return div[[x async for x in items]]", "async"),
]


@pytest.mark.parametrize(("case_id", "fn_kw", "ret_line", "expected_keyword"), _DISALLOWED_EXPRS)
def test_disallowed_expressions_outside_lambda_raise_with_location(
    tmp_path: Path,
    case_id: str,
    fn_kw: str,
    ret_line: str,
    expected_keyword: str,
) -> None:
    src = (
        "from webcompy.components import define_component\n"
        "from webcompy.elements import div\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        "@define_component('bad-expr-comp')\n"
        f"{fn_kw} BadExpr(context):\n"
        "    with reactive_view:\n"
        f"        {ret_line}\n"
    )
    mod_name = f"rview_bad_expr_{case_id}"
    with pytest.raises(WebComPyComponentException) as exc_info:
        _load_source(tmp_path, mod_name, src)
    msg = str(exc_info.value)
    assert f"{mod_name}.py" in msg
    assert "8" in msg
    assert expected_keyword.lower() in msg.lower()


def test_disallowed_handle_mode_constructs_and_completeness(tmp_path: Path) -> None:
    cases = [
        (
            "return_in_handle",
            "    with reactive_view() as box:\n        return div['x']\n    return box\n",
            "return",
        ),
        (
            "missing_set",
            "    with reactive_view() as box:\n        if flag:\n            box.set(div['a'])\n    return box\n",
            "set",
        ),
        (
            "dup_set",
            "    with reactive_view() as box:\n        box.set(div['a'])\n        box.set(div['b'])\n    return box\n",
            "set",
        ),
        (
            "handle_reassign",
            "    with reactive_view() as box:\n        box = div['a']\n        box.set(div['b'])\n    return box\n",
            "box",
        ),
        (
            "non_handle_call",
            "    with reactive_view() as box:\n        other()\n        box.set(div['a'])\n    return box\n",
            "expression",
        ),
        (
            "bad_set_arity",
            "    with reactive_view() as box:\n        box.set(div['a'], div['b'])\n    return box\n",
            "set",
        ),
        (
            "return_mode_as_alias",
            "    with reactive_view as box:\n        return div['a']\n",
            "reactive_view",
        ),
        (
            "handle_mode_no_as",
            "    with reactive_view():\n        return div['a']\n",
            "as",
        ),
        (
            "handle_mode_tuple_as",
            "    with reactive_view() as (a, b):\n        return div['a']\n",
            "handle",
        ),
        (
            "nested_handle_block",
            "    with reactive_view() as outer:\n"
            "        with reactive_view() as inner:\n"
            "            inner.set(div['x'])\n"
            "        outer.set(inner)\n"
            "    return outer\n",
            "nested",
        ),
    ]
    for case_id, body, keyword in cases:
        src = (
            "from webcompy.components import define_component\n"
            "from webcompy.elements import div\n"
            "from webcompy.reactive_view import reactive_view\n"
            "\n"
            f"@define_component('bad-handle-{case_id}')\n"
            "def BadHandle(context):\n"
            "    flag = True\n"
            f"{body}"
        )
        mod_name = f"rview_bad_handle_{case_id}"
        with pytest.raises(WebComPyComponentException) as exc_info:
            _load_source(tmp_path, mod_name, src)
        msg = str(exc_info.value)
        assert f"{mod_name}.py" in msg, f"Case {case_id}: missing filename in {msg}"
        assert keyword.lower() in msg.lower(), f"Case {case_id}: missing '{keyword}' in {msg}"


def test_return_mode_placement_and_fallthrough_violations(tmp_path: Path) -> None:
    cases = [
        (
            "fallthrough",
            "    with reactive_view:\n        if flag:\n            return div['a']\n",
        ),
        (
            "post_return",
            "    with reactive_view:\n        return div['a']\n        pass\n",
        ),
        (
            "non_final",
            "    with reactive_view:\n        return div['a']\n    x = 1\n",
        ),
        (
            "inside_outer_if",
            "    if flag:\n        with reactive_view:\n            return div['a']\n    return div['b']\n",
        ),
        (
            "async_with",
            "    async with reactive_view:\n        return div['a']\n",
        ),
        (
            "multi_item_with",
            "    with reactive_view, open('x'):\n        return div['a']\n",
        ),
    ]
    for case_id, body in cases:
        src = (
            "from webcompy.components import define_component\n"
            "from webcompy.elements import div\n"
            "from webcompy.reactive_view import reactive_view\n"
            "\n"
            f"@define_component('bad-ret-cf-{case_id}')\n"
            "async def BadCf(context):\n"
            "    flag = True\n"
            f"{body}"
        )
        mod_name = f"rview_bad_cf_{case_id}"
        with pytest.raises(WebComPyComponentException) as exc_info:
            _load_source(tmp_path, mod_name, src)
        assert f"{mod_name}.py" in str(exc_info.value)


def test_blockless_helper_enforces_return_mode_grammar_and_completeness(tmp_path: Path) -> None:
    bad_stmt_src = (
        "from webcompy.elements import div\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        "@reactive_view\n"
        "def bad_helper(items):\n"
        "    for x in items:\n"
        "        return div[x]\n"
    )
    with pytest.raises(WebComPyComponentException) as exc_stmt:
        _load_source(tmp_path, "rview_bad_helper_stmt", bad_stmt_src)
    assert "rview_bad_helper_stmt.py" in str(exc_stmt.value)
    assert "for" in str(exc_stmt.value).lower()

    bad_cf_src = (
        "from webcompy.elements import div\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        "@reactive_view\n"
        "def bad_helper_cf(flag):\n"
        "    if flag:\n"
        "        return div['yes']\n"
    )
    with pytest.raises(WebComPyComponentException) as exc_cf:
        _load_source(tmp_path, "rview_bad_helper_cf", bad_cf_src)
    assert "rview_bad_helper_cf.py" in str(exc_cf.value)
    assert "return" in str(exc_cf.value).lower()


def test_allowed_assign_pass_lambda_early_return_and_async_setup(tmp_path: Path) -> None:
    src = (
        "from webcompy.components import define_component\n"
        "from webcompy.elements import button, div\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        "async def load_flag():\n"
        "    return False\n"
        "\n"
        "@define_component('valid-grammar-comp')\n"
        "async def ValidComp(context):\n"
        "    items = []\n"
        "    flag = await load_flag()\n"
        "    with reactive_view:\n"
        "        pass\n"
        "        label: str = 'Add'\n"
        "        if flag:\n"
        "            return div['loading']\n"
        "        return button(on_click=lambda ev: items.append(1))[label]\n"
    )
    mod = _load_source(tmp_path, "rview_valid_grammar", src)
    assert mod.ValidComp is not None
