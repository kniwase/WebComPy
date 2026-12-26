"""Acceptance tests for reactive_view grammar validation and control-flow completeness."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

from webcompy.components import WebComPyComponentException
from webcompy_testing import TestRenderer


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


@pytest.mark.spec("TEST-RVIEW-009")
@pytest.mark.parametrize(
    ("case_id", "stmt", "construct"),
    [
        ("for", "for x in [1]:\n            return div[str(x)]", "for"),
        ("attr_assign", "state.value = 1\n        return div['x']", "attribute"),
        ("nested_def", "def inner():\n            return 1\n        return div['x']", "def"),
        ("walrus", "return div[str(n := 1)]", ":="),
    ],
)
def test_disallowed_constructs_fail_at_decoration_with_source_location(
    tmp_path: Path,
    case_id: str,
    stmt: str,
    construct: str,
) -> None:
    src = (
        "from webcompy.components import define_component\n"
        "from webcompy.elements import div\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        f"@define_component('acc-bad-{case_id}')\n"
        "def BadComp(context):\n"
        "    with reactive_view:\n"
        f"        {stmt}\n"
    )
    mod_name = f"rview_acc_grammar_{case_id}"
    with pytest.raises(WebComPyComponentException) as exc_info:
        _load_source(tmp_path, mod_name, src)
    msg = str(exc_info.value)
    assert f"{mod_name}.py" in msg
    assert "8" in msg
    assert construct.lower() in msg.lower()


@pytest.mark.spec("TEST-RVIEW-009")
def test_handler_lambda_side_effect_is_accepted_and_executes(tmp_path: Path) -> None:
    src = (
        "from webcompy.components import define_component\n"
        "from webcompy.elements import button, div\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        "recorded = []\n"
        "\n"
        "@define_component('acc-lambda-ok')\n"
        "def LambdaOk(context):\n"
        "    with reactive_view:\n"
        "        pass\n"
        "        label = 'Add'\n"
        "        return div[button(id='add-btn', on_click=lambda ev: recorded.append('clicked'))[label]]\n"
    )
    mod = _load_source(tmp_path, "rview_acc_lambda_ok", src)
    with TestRenderer.render(mod.LambdaOk) as result:
        btn = result.find_by_attribute("id", "add-btn")
        assert btn is not None
        btn.click()
    assert mod.recorded == ["clicked"]


@pytest.mark.spec("TEST-RVIEW-014")
@pytest.mark.parametrize(
    ("case_id", "body"),
    [
        ("fallthrough", "    with reactive_view:\n        if flag:\n            return div['a']\n"),
        ("post_return", "    with reactive_view:\n        return div['a']\n        pass\n"),
        ("non_final", "    with reactive_view:\n        return div['a']\n    return div['b']\n"),
        (
            "missing_set",
            "    with reactive_view() as banner:\n        if flag:\n            banner.set(div['a'])\n    return banner\n",
        ),
        (
            "duplicate_set",
            "    with reactive_view() as banner:\n"
            "        banner.set(div['a'])\n"
            "        banner.set(div['b'])\n"
            "    return banner\n",
        ),
        (
            "handle_reassign",
            "    with reactive_view() as banner:\n"
            "        banner = div['x']\n"
            "        banner.set(div['a'])\n"
            "    return banner\n",
        ),
        (
            "nested_block",
            "    with reactive_view() as outer:\n"
            "        with reactive_view() as inner:\n"
            "            inner.set(div['a'])\n"
            "        outer.set(inner)\n"
            "    return outer\n",
        ),
    ],
)
def test_completeness_violations_fail_at_decoration_time(
    tmp_path: Path,
    case_id: str,
    body: str,
) -> None:
    src = (
        "from webcompy.components import define_component\n"
        "from webcompy.elements import div\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        f"@define_component('acc-cf-{case_id}')\n"
        "def CfBad(context):\n"
        "    flag = True\n"
        f"{body}"
    )
    mod_name = f"rview_acc_cf_{case_id}"
    with pytest.raises(WebComPyComponentException) as exc_info:
        _load_source(tmp_path, mod_name, src)
    assert f"{mod_name}.py" in str(exc_info.value)


@pytest.mark.spec("TEST-RVIEW-014")
def test_early_return_and_async_setup_before_block_render(tmp_path: Path) -> None:
    src = (
        "from webcompy.components import define_component\n"
        "from webcompy.elements import p, ul\n"
        "from webcompy.reactive_view import reactive_view\n"
        "\n"
        "async def load_initial():\n"
        "    return False\n"
        "\n"
        "@define_component('acc-early-async')\n"
        "async def EarlyAsync(context):\n"
        "    loading = await load_initial()\n"
        "    with reactive_view:\n"
        "        if loading:\n"
        "            return p['Loading']\n"
        "        return ul['Ready']\n"
    )
    mod = _load_source(tmp_path, "rview_acc_early_async", src)
    with TestRenderer.render(mod.EarlyAsync) as result:
        assert "Ready" in result.to_html()
