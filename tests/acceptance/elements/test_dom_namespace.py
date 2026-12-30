from __future__ import annotations

from collections.abc import Callable
from typing import Any, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.elements.raw import create_element
from webcompy.elements.types import Element
from webcompy.ports import DOM_PORT_KEY, DOMNode, DOMPort
from webcompy_server.ports import ServerDOMPort
from webcompy_testing import FakeBrowserDOMPort, TestRenderer

SVG_NS = "http://www.w3.org/2000/svg"
MATHML_NS = "http://www.w3.org/1998/Math/MathML"
XHTML_NS = "http://www.w3.org/1999/xhtml"


class RecordingDOMPort(DOMPort):
    def __init__(self) -> None:
        self.inner_port = ServerDOMPort()
        self.create_element_calls: list[str] = []

    def create_element(self, tag: str) -> DOMNode:
        self.create_element_calls.append(tag)
        return self.inner_port.create_element(tag)

    def create_text_node(self, text: str) -> DOMNode:
        return self.inner_port.create_text_node(text)

    def create_comment(self, data: str) -> DOMNode:
        return self.inner_port.create_comment(data)

    def query_selector(self, selector: str) -> DOMNode | None:
        return self.inner_port.query_selector(selector)

    def query_selector_all(self, selector: str, *, root: DOMNode | None = None) -> list[DOMNode]:
        return self.inner_port.query_selector_all(selector, root=root)

    def get_element_by_id(self, element_id: str) -> DOMNode | None:
        return self.inner_port.get_element_by_id(element_id)

    def set_title(self, title: str) -> None:
        self.inner_port.set_title(title)

    def add_document_event_listener(
        self, event_type: str, handler: Any, *, capture: bool = False
    ) -> Callable[[], None]:
        return self.inner_port.add_document_event_listener(event_type, handler, capture=capture)

    def create_event(
        self,
        event_type: str,
        *,
        bubbles: bool = False,
        cancelable: bool = False,
    ) -> Any:
        return self.inner_port.create_event(event_type, bubbles=bubbles, cancelable=cancelable)


@pytest.mark.spec("TEST-PORT-041")
def test_custom_domport_subclass_falls_back_to_create_element() -> None:
    port = RecordingDOMPort()
    node = port.create_element_ns(SVG_NS, "linearGradient")
    assert port.create_element_calls == ["linearGradient"]
    assert node.nodeName.upper() == "LINEARGRADIENT"
    empty_node = port.create_element_ns("", "customTag")
    assert port.create_element_calls == ["linearGradient", "customTag"]
    assert empty_node.nodeName.upper() == "CUSTOMTAG"


@pytest.mark.spec("TEST-PORT-041")
def test_domnode_namespace_uri_text_comment_defaults_and_exact_values() -> None:
    ports: tuple[ServerDOMPort, ...] = (ServerDOMPort(), FakeBrowserDOMPort())
    for port in ports:
        assert port.create_text_node("hello").namespaceURI is None
        assert port.create_comment("note").namespaceURI is None
        html_node = port.create_element("div")
        assert html_node.namespaceURI == XHTML_NS
        assert html_node.nodeName == "DIV"
        svg_node = port.create_element_ns(SVG_NS, "linearGradient")
        assert svg_node.namespaceURI == SVG_NS
        mathml_node = port.create_element_ns(MATHML_NS, "mrow")
        assert mathml_node.namespaceURI == MATHML_NS
        empty_node = port.create_element_ns("", "customTag")
        assert empty_node.namespaceURI is None
        assert empty_node.nodeName == "customTag"


@pytest.mark.spec("TEST-PORT-041")
def test_server_and_fake_preserve_non_html_case_and_render_html() -> None:
    ports: tuple[ServerDOMPort, ...] = (ServerDOMPort(), FakeBrowserDOMPort())
    for port in ports:
        svg_node = port.create_element_ns(SVG_NS, "linearGradient")
        assert svg_node.nodeName == "linearGradient"
        assert port.render_html(svg_node) == "<linearGradient></linearGradient>"
        mathml_node = port.create_element_ns(MATHML_NS, "mrow")
        assert mathml_node.nodeName == "mrow"
        assert port.render_html(mathml_node) == "<mrow></mrow>"
        empty_node = port.create_element_ns("", "customTag")
        assert empty_node.nodeName == "customTag"
        assert port.render_html(empty_node) == "<customTag></customTag>"
        html_node = port.create_element("div")
        assert html_node.nodeName == "DIV"
        assert port.render_html(html_node) == "<div></div>"
        xhtml_node = port.create_element_ns(XHTML_NS, "div")
        assert xhtml_node.namespaceURI == XHTML_NS
        assert xhtml_node.nodeName == "DIV"
        assert port.render_html(xhtml_node) == "<div></div>"


@pytest.mark.spec("TEST-PORT-041")
def test_html_gated_void_and_raw_serialization_on_server_and_fake() -> None:
    ports: tuple[ServerDOMPort, ...] = (ServerDOMPort(), FakeBrowserDOMPort())
    for port in ports:
        assert port.render_html(port.create_element("br")) == "<br>"
        svg_br = port.create_element_ns(SVG_NS, "br")
        assert svg_br.nodeName == "br"
        assert port.render_html(svg_br) == "<br></br>"
        empty_br = port.create_element_ns("", "br")
        assert port.render_html(empty_br) == "<br></br>"
        html_style = port.create_element("style")
        html_style.appendChild(port.create_text_node("a < b & c"))
        assert port.render_html(html_style) == "<style>a < b & c</style>"
        svg_style = port.create_element_ns(SVG_NS, "style")
        svg_style.appendChild(port.create_text_node("a < b & c"))
        assert port.render_html(svg_style) == "<style>a &lt; b &amp; c</style>"
        empty_style = port.create_element_ns("", "style")
        empty_style.appendChild(port.create_text_node("a < b & c"))
        assert port.render_html(empty_style) == "<style>a &lt; b &amp; c</style>"


@pytest.mark.spec("TEST-PORT-041")
def test_testrenderer_query_matching_case_preserving_svg_and_mathml_tags() -> None:
    holder: dict[str, Any] = {}

    @define_component()
    def HostComp(context: ComponentContext[None]):
        holder["dom_port"] = inject(DOM_PORT_KEY)
        return Element("div", {"id": "host"})

    @define_component()
    def SpanComp(context: ComponentContext[None]):
        return create_element("span", {"id": "label"}, "hi")

    with TestRenderer.render(SpanComp) as span_result:
        span = span_result.query_selector("span")
        assert span is not None
        assert span.namespaceURI == XHTML_NS
        assert span.nodeName == "SPAN"

    with TestRenderer.render(HostComp) as result:
        host = result.query_selector("div")
        assert host is not None
        assert host.namespaceURI == XHTML_NS
        dom_port = cast("DOMPort", holder["dom_port"])
        host.appendChild(dom_port.create_element_ns(SVG_NS, "linearGradient"))
        host.appendChild(dom_port.create_element_ns(SVG_NS, "circle"))
        host.appendChild(dom_port.create_element_ns(MATHML_NS, "mrow"))
        linear_gradient = result.query_selector("linearGradient")
        assert linear_gradient is not None
        assert linear_gradient.nodeName == "linearGradient"
        assert linear_gradient.namespaceURI == SVG_NS
        circle = result.query_selector("circle")
        assert circle is not None
        assert circle.nodeName == "circle"
        assert circle.namespaceURI == SVG_NS
        mrow = result.query_selector("mrow")
        assert mrow is not None
        assert mrow.nodeName == "mrow"
        assert mrow.namespaceURI == MATHML_NS
        assert len(result.query_selector_all("circle")) == 1
        result.assert_element_count("linearGradient", 1)
        result.assert_element_count("circle", 1)
        result.assert_element_count("mrow", 1)
        result.assert_element_count("div", 1)
