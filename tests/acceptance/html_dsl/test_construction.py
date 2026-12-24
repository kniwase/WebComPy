"""Acceptance tests for immutable subscripting, void tags, and attribute normalization."""

from __future__ import annotations

import re
from typing import Any, get_args

import pytest

from webcompy import html
from webcompy.components import ComponentContext, define_component
from webcompy.elements.html import ElementFactory
from webcompy.elements.typealias import HtmlTags
from webcompy.exception import WebComPyException
from webcompy.html import (
    area,
    br,
    col,
    div,
    embed,
    hr,
    img,
    input_,
    label,
    param,
    source,
    span,
    track,
    wbr,
)
from webcompy_testing import TestRenderer


def _render_inner(factory_fn: Any) -> str:
    @define_component()
    def WrapperComp(context: ComponentContext[None]):
        return factory_fn()

    with TestRenderer.render(WrapperComp) as result:
        rendered = result.to_html()
    inner = re.sub(r"^<wrapper-comp[^>]*>", "", rendered)
    inner = re.sub(r"</wrapper-comp>$", "", inner)
    return re.sub(r'\s*webcompy-cid-[a-f0-9]+(?:="[^"]*")?', "", inner)


@pytest.mark.spec("TEST-HTMLDSL-002")
def test_reusing_configured_base_element_across_multiple_subscripts() -> None:
    pill = span(cls="pill")
    first = pill["Alpha"]
    second = pill["Beta"]

    assert _render_inner(lambda: first) == '<span class="pill">Alpha</span>'
    assert _render_inner(lambda: second) == '<span class="pill">Beta</span>'
    assert _render_inner(lambda: pill) == '<span class="pill"></span>'


@pytest.mark.spec("TEST-HTMLDSL-002")
def test_double_subscripting_and_legacy_element_subscript_rejected() -> None:
    with pytest.raises(WebComPyException):
        _ = div["First"]["Second"]
    legacy_el: Any = html.DIV({})
    with pytest.raises(WebComPyException):
        _ = legacy_el["Child"]


@pytest.mark.spec("TEST-HTMLDSL-003")
def test_void_factory_set_matches_serializer_void_set() -> None:
    expected_void = {"area", "br", "col", "embed", "hr", "img", "input", "param", "source", "track", "wbr"}
    catalog_factories = {
        getattr(html, name) for name in html.__all__ if isinstance(getattr(html, name), ElementFactory)
    }
    void_factories = {factory.tag_name for factory in catalog_factories if factory.is_void}
    assert void_factories == expected_void

    serialized_void: set[str] = set()
    for tag_name in set(get_args(HtmlTags)) | {"br"}:
        alias = f"{tag_name}_" if tag_name in {"del", "input", "map", "object"} else tag_name
        factory = getattr(html, alias)
        rendered = _render_inner(lambda f=factory: f())
        if f"</{tag_name}>" not in rendered:
            serialized_void.add(tag_name)
    assert serialized_void == void_factories


@pytest.mark.spec("TEST-HTMLDSL-003")
def test_bare_void_factories_and_called_void_factories_render_void_tags() -> None:
    rendered = _render_inner(
        lambda: div[
            "start",
            area,
            br,
            col,
            embed,
            hr,
            img,
            input_,
            param,
            source,
            track,
            wbr,
            "end",
        ]
    )
    assert rendered == ("<div>start<area><br><col><embed><hr><img><input><param><source><track><wbr>end</div>")
    assert _render_inner(lambda: img(src="/logo.png")) == '<img src="/logo.png">'
    assert _render_inner(lambda: input_(type="text")) == '<input type="text">'
    assert _render_inner(lambda: param(name="autoplay")) == '<param name="autoplay">'


@pytest.mark.spec("TEST-HTMLDSL-003")
def test_subscripting_void_factories_and_elements_rejected() -> None:
    with pytest.raises(WebComPyException):
        _ = img(src="/logo.png")["caption"]
    with pytest.raises(WebComPyException):
        _ = param["x"]
    with pytest.raises(WebComPyException):
        _ = br["text"]
    with pytest.raises(WebComPyException):
        _ = br()["text"]


@pytest.mark.spec("TEST-HTMLDSL-004")
def test_keyword_attribute_normalization_and_attrs_passthrough() -> None:
    rendered = _render_inner(
        lambda: label(
            cls="field",
            for_="email",
            aria_label="Email",
            data_test_id="lbl",
            async_=True,
            attrs={"hx-get": "/items", "xml:lang": "ja"},
        )["Email"]
    )
    assert 'class="field"' in rendered
    assert 'for="email"' in rendered
    assert 'aria-label="Email"' in rendered
    assert 'data-test-id="lbl"' in rendered
    assert "async" in rendered
    assert 'hx-get="/items"' in rendered
    assert 'xml:lang="ja"' in rendered
    assert rendered.endswith(">Email</label>")

    rendered_class_ = _render_inner(lambda: div(class_="box")["x"])
    assert rendered_class_ == '<div class="box">x</div>'


@pytest.mark.spec("TEST-HTMLDSL-004")
def test_conflicting_class_and_duplicate_attrs_raise_type_error() -> None:
    with pytest.raises(TypeError):
        _ = div(cls="a", class_="b")
    with pytest.raises(TypeError):
        _ = div(cls="a", attrs={"class": "b"})
    with pytest.raises(TypeError):
        _ = div(aria_label="a", attrs={"aria-label": "b"})
    bad_attrs: Any = "not-a-mapping"
    with pytest.raises(TypeError):
        _ = div(attrs=bad_attrs)
