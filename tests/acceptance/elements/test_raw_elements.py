"""Acceptance tests for lazy webcompy.elements.raw low-level dict-based APIs."""

from __future__ import annotations

import json
import subprocess
import sys
from typing import get_args

import pytest

from webcompy import elements
from webcompy.elements import raw
from webcompy.elements.typealias import HtmlTags


def _run_python(code: str) -> str:
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return proc.stdout.strip()


@pytest.mark.spec("TEST-ELEM-048")
def test_raw_module_loads_lazily_and_keeps_identity_across_import_orders() -> None:
    before_script = "\n".join(
        [
            "import json, sys, webcompy.elements",
            "loaded_before = 'webcompy.elements.raw' in sys.modules",
            "from webcompy.elements import raw as a",
            "import webcompy.elements.raw as b",
            "same_attr = webcompy.elements.raw is a",
            "print(json.dumps({'loaded_before': loaded_before, 'same': a is b, 'same_attr': same_attr}))",
        ]
    )
    after_script = "\n".join(
        [
            "import json, sys",
            "import webcompy.elements.raw as a",
            "from webcompy.elements import raw as b",
            "import webcompy.elements as el",
            "print(json.dumps({'same': a is b, 'same_attr': el.raw is a}))",
        ]
    )
    res_before = json.loads(_run_python(before_script))
    res_after = json.loads(_run_python(after_script))

    assert res_before == {"loaded_before": False, "same": True, "same_attr": True}
    assert res_after == {"same": True, "same_attr": True}


@pytest.mark.spec("TEST-ELEM-048")
def test_raw_exposes_uppercase_catalog_and_dict_helpers_excluded_from_elements() -> None:
    expected_upper = {tag.upper() for tag in get_args(HtmlTags)} | {"BR"}
    raw_all = set(raw.__all__)
    elements_all = set(elements.__all__)

    assert expected_upper.issubset(raw_all)
    for helper in (
        "TEXT",
        "create_element",
        "event",
        "noderef",
        "break_line",
        "EventKey",
        "DomNodeRefKey",
        "PreserveChildrenKey",
        "preserve_children_key",
    ):
        assert helper in raw_all
        assert hasattr(raw, helper)
        assert helper not in elements_all
        assert helper not in elements.__dict__

    assert "raw" not in elements_all
    assert "html" not in elements_all
    assert not hasattr(elements, "html")
    for tag in expected_upper:
        assert tag not in elements_all
        assert tag not in elements.__dict__


@pytest.mark.spec("TEST-ELEM-048")
def test_raw_dict_helpers_bind_custom_hyphenated_dom_events() -> None:
    from webcompy.components import ComponentContext, define_component
    from webcompy_testing import TestRenderer, VirtualDOMEvent

    fired: list[str] = []

    @define_component()
    def FromTagComp(context: ComponentContext[None]):
        return raw.DIV({raw.event("sl-change"): lambda _ev: fired.append("tag")}, "value")

    @define_component()
    def FromFnComp(context: ComponentContext[None]):
        return raw.create_element("div", {raw.event("sl-change"): lambda _ev: fired.append("fn")}, "value")

    with TestRenderer.render(FromTagComp) as result:
        node = result.query_selector("div")
        assert node is not None
        node.dispatchEvent(VirtualDOMEvent("sl-change"))

    with TestRenderer.render(FromFnComp) as result:
        node = result.query_selector("div")
        assert node is not None
        node.dispatchEvent(VirtualDOMEvent("sl-change"))

    assert fired == ["tag", "fn"]
