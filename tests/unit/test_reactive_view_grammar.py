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
    ("for_loop", "for x in [1]:\n            return div[str(x)]", "for"),
    ("async_for", "async for x in items:\n            return div[str(x)]", "async for"),
    ("while_loop", "while True:\n            return div['x']", "while"),
    ("try_stmt", "try:\n            return div['x']\n        except Exception:\n            return div['y']", "try"),
    ("nested_with", "with open('x'):\n            return div['x']", "with"),
    ("nested_rview", "with reactive_view:\n            return div['x']", "with"),
    ("nested_def", "def inner():\n            return 1\n        return div['x']", "def"),
    ("nested_async_def", "async def inner():\n            return 1\n        return div['x']", "def"),
    ("nested_class", "class Inner:\n            pass\n        return div['x']", "class"),
    ("import_stmt", "import os\n        return div['x']", "import"),
    ("import_from", "from os import path\n        return div['x']", "import"),
    ("del_stmt", "x = 1\n        del x\n        return div['x']", "del"),
    ("global_stmt", "global G\n        return div['x']", "global"),
    ("nonlocal_stmt", "nonlocal N\n        return div['x']", "nonlocal"),
    ("raise_stmt", "raise ValueError('bad')", "raise"),
    ("assert_stmt", "assert True\n        return div['x']", "assert"),
    ("match_stmt", "match 1:\n            case 1:\n                return div['x']", "match"),
    ("aug_assign", "x = 1\n        x += 1\n        return div[str(x)]", "augmented assignment"),
    ("attr_assign", "state.value = 1\n        return div['x']", "attribute"),
    ("subscript_assign", "data[0] = 1\n        return div['x']", "subscript"),
    ("multi_target", "a = b = 1\n        return div[str(a)]", "assignment"),
    ("tuple_unpack", "a, b = 1, 2\n        return div[str(a)]", "assignment"),
    ("bare_expr", "do_side_effect()\n        return div['x']", "expression"),
]


@pytest.mark.parametrize(("case_id", "body", "expected_keyword"), _DISALLOWED_RETURN_STMTS)
def test_disallowed_statements_in_return_mode_raise_with_location(
    tmp_path: Path,
    case_id: str,
    body: str,
    expected_keyword: str,
) -> None:
    src = (
        "from webcompy.components import define_component\n"
        "from webcompy.html import div\n"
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
    assert ":8" in msg or "line 8" in msg.lower()
    assert expected_keyword.lower() in msg.lower()


_DISALLOWED_EXPRS = [
    ("walrus", "return div[str(n := 1)]", ":="),
    ("await_expr", "return div[await fetch()]", "await"),
    ("yield_expr", "return div[(yield 1)]", "yield"),
    ("yield_from", "return div[(yield from [])]", "yield"),
    ("async_comp", "return div[[x async for x in items]]", "async"),
]


@pytest.mark.parametrize(("case_id", "ret_line", "expected_keyword"), _DISALLOWED_EXPRS)
def test_disallowed_expressions_outside_lambda_raise_with_location(
    tmp_path: Path,
    case_id: str,
    ret_line: str,
    expected_keyword: str,
) -> None:
    src = (
        "from webcompy.components import define_component\n"
        "from webcompy.html import div\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        "@define_component('bad-expr-comp')\n"
        "async def BadExpr(context):\n"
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
            "    with reactive_view() as box:\n"
            "        box.set(div['a'])\n"
            "        box.set(div['b'])\n"
            "    return box\n",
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
            "from webcompy.html import div\n"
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
            "from webcompy.html import div\n"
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
        "from webcompy.html import div\n"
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
        "from webcompy.html import div\n"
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
        "from webcompy.html import button, div\n"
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
