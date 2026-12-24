"""Acceptance tests for HTML DSL catalog parity, module identity, and child flattening."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from typing import Any, get_args

import pytest

from webcompy import html as top_html
from webcompy.components import ComponentContext, define_component
from webcompy.elements import html as elem_html
from webcompy.elements.html import ElementFactory
from webcompy.elements.typealias import HtmlTags
from webcompy.html import del_, div, input_, li, map_, object_, ul
from webcompy_testing import TestRenderer


def _render_node(factory_fn: Any) -> str:
    @define_component()
    def WrapperComp(context: ComponentContext[None]):
        return factory_fn()

    with TestRenderer.render(WrapperComp) as result:
        rendered = result.to_html()
    return re.sub(r'\s*webcompy-(?:component|cid-[a-f0-9]+)(?:="[^"]*")?', "", rendered)


def _strip_component_wrapper(rendered: str, tag: str = "wrapper-comp") -> str:
    inner = re.sub(rf"^<{tag}[^>]*>", "", rendered)
    return re.sub(rf"</{tag}>$", "", inner)


def _render_inner(factory_fn: Any) -> str:
    return _strip_component_wrapper(_render_node(factory_fn))


def _run_python(code: str) -> str:
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    return proc.stdout.strip()


@pytest.mark.spec("TEST-HTMLDSL-001")
def test_direct_import_and_namespace_access_produce_equal_html() -> None:
    direct_html = _render_inner(lambda: div(id="main")["Hello"])
    namespace_html = _render_inner(lambda: top_html.div(id="main")["Hello"])
    legacy_html = _render_inner(lambda: top_html.DIV({"id": "main"}, "Hello"))

    assert direct_html == '<div id="main">Hello</div>'
    assert namespace_html == direct_html
    assert legacy_html == direct_html


@pytest.mark.spec("TEST-HTMLDSL-001")
def test_lowercase_and_uppercase_catalog_parity() -> None:
    expected_tags = set(get_args(HtmlTags)) | {"br"}
    lowercase_names = {name for name in top_html.__all__ if isinstance(getattr(top_html, name), ElementFactory)}
    uppercase_names = {name for name in top_html.__all__ if name.isupper() and name != "TEXT"}

    lowercase_tags = {getattr(top_html, name).tag_name for name in lowercase_names}
    uppercase_tags = {name.lower() for name in uppercase_names}

    assert len(lowercase_names) == len(expected_tags)
    assert lowercase_tags == expected_tags
    assert uppercase_tags == expected_tags

    for out_of_catalog in ("base", "link", "meta", "title", "script", "style", "template", "search"):
        assert not hasattr(top_html, out_of_catalog)
        assert not hasattr(elem_html, out_of_catalog)

    for name in lowercase_names:
        assert getattr(top_html, name) is getattr(elem_html, name)


@pytest.mark.spec("TEST-HTMLDSL-001")
def test_module_identity_and_lazy_loading_across_import_orders() -> None:
    before_script = "\n".join(
        [
            "import json, sys, webcompy",
            "loaded_before = 'webcompy.html' in sys.modules",
            "from webcompy import html as a",
            "import webcompy.html as b",
            "print(json.dumps({'loaded_before': loaded_before, 'same': a is b, 'same_div': a.div is b.div}))",
        ]
    )
    after_script = "\n".join(
        [
            "import json, sys",
            "import webcompy.html as a",
            "from webcompy import html as b",
            "print(json.dumps({'same': a is b, 'same_div': a.div is b.div}))",
        ]
    )
    res_before = json.loads(_run_python(before_script))
    res_after = json.loads(_run_python(after_script))

    assert res_before == {"loaded_before": False, "same": True, "same_div": True}
    assert res_after == {"same": True, "same_div": True}


@pytest.mark.spec("TEST-HTMLDSL-001")
def test_collision_safe_aliases_and_all_membership() -> None:
    for required_alias in ("del_", "input_", "map_", "object_"):
        assert required_alias in top_html.__all__
        assert required_alias in elem_html.__all__

    for builtin_name in ("input", "map", "object"):
        assert builtin_name not in top_html.__all__
        assert builtin_name not in elem_html.__all__
        assert hasattr(top_html, builtin_name)
        assert hasattr(elem_html, builtin_name)

    assert top_html.input is input_
    assert top_html.map is map_
    assert top_html.object is object_

    assert _render_inner(lambda: del_["old"]) == "<del>old</del>"
    assert _render_inner(lambda: input_(type="text")) == '<input type="text">'
    assert _render_inner(lambda: top_html.input(type="text")) == '<input type="text">'
    assert _render_inner(lambda: map_(name="nav")) == '<map name="nav"></map>'
    assert _render_inner(lambda: object_(data="x")) == '<object data="x"></object>'


@pytest.mark.spec("TEST-HTMLDSL-008")
def test_child_flattening_and_falsy_sentinel_filtering() -> None:
    def _gen():
        yield "g1"
        yield ("g2", [None, False, 0, 0.0, ""])

    show_hidden = False
    rendered = _render_inner(
        lambda: ul[
            [li[i] for i in range(2)],
            show_hidden and li["hidden"],
            None,
            _gen(),
        ]
    )
    assert rendered == "<ul><li>0</li><li>1</li>g1g200.0</ul>"


@pytest.mark.spec("TEST-HTMLDSL-008")
def test_single_child_and_invalid_children_rejected() -> None:
    assert _render_inner(lambda: div["only"]) == "<div>only</div>"
    assert _render_inner(lambda: div[0]) == "<div>0</div>"
    assert _render_inner(lambda: div[""]) == "<div></div>"

    with pytest.raises(TypeError):
        _ = div[True]
    with pytest.raises(TypeError):
        _ = div[object()]
