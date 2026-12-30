from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock

from webcompy.ports._dom import DOMEvent, DOMNode, DOMPort
from webcompy_server.ports._dom import ServerDOMPort
from webcompy_server.ports._virtual_dom import VirtualDOMNode
from webcompy_testing import FakeBrowserDOMPort

if TYPE_CHECKING:
    import pytest

SVG_NS = "http://www.w3.org/2000/svg"
MATHML_NS = "http://www.w3.org/1998/Math/MathML"
XHTML_NS = "http://www.w3.org/1999/xhtml"


class MinimalDOMPort(DOMPort):
    def __init__(self) -> None:
        self.inner = ServerDOMPort()
        self.create_element_calls: list[str] = []

    def create_element(self, tag: str) -> DOMNode:
        self.create_element_calls.append(tag)
        return self.inner.create_element(tag)

    def create_text_node(self, text: str) -> DOMNode:
        return self.inner.create_text_node(text)

    def create_comment(self, data: str) -> DOMNode:
        return self.inner.create_comment(data)

    def query_selector(self, selector: str) -> DOMNode | None:
        return self.inner.query_selector(selector)

    def query_selector_all(self, selector: str, *, root: DOMNode | None = None) -> list[DOMNode]:
        return self.inner.query_selector_all(selector, root=root)

    def get_element_by_id(self, element_id: str) -> DOMNode | None:
        return self.inner.get_element_by_id(element_id)

    def set_title(self, title: str) -> None:
        self.inner.set_title(title)

    def add_document_event_listener(
        self, event_type: str, handler: Any, *, capture: bool = False
    ) -> Callable[[], None]:
        return self.inner.add_document_event_listener(event_type, handler, capture=capture)

    def create_event(
        self,
        event_type: str,
        *,
        bubbles: bool = False,
        cancelable: bool = False,
    ) -> DOMEvent:
        return self.inner.create_event(event_type, bubbles=bubbles, cancelable=cancelable)


def test_custom_domport_subclass_falls_back_to_create_element() -> None:
    port = MinimalDOMPort()
    node = port.create_element_ns(SVG_NS, "linearGradient")
    assert port.create_element_calls == ["linearGradient"]
    assert node.nodeName.upper() == "LINEARGRADIENT"
    empty_node = port.create_element_ns("", "customTag")
    assert port.create_element_calls == ["linearGradient", "customTag"]
    assert empty_node.nodeName.upper() == "CUSTOMTAG"


def test_browser_domport_create_element_ns_invokes_create_element_ns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import webcompy.ports._browser._dom as browser_dom_mod

    monkeypatch.setattr(browser_dom_mod, "IS_BROWSER_MAIN", True)
    document = MagicMock()
    monkeypatch.setattr(browser_dom_mod, "_raw_browser", SimpleNamespace(document=document))
    port = browser_dom_mod.BrowserDOMPort()
    node = port.create_element_ns(SVG_NS, "linearGradient")
    document.createElementNS.assert_called_once_with(SVG_NS, "linearGradient")
    assert node is document.createElementNS.return_value
    document.createElementNS.reset_mock()
    port.create_element_ns(MATHML_NS, "mrow")
    document.createElementNS.assert_called_once_with(MATHML_NS, "mrow")


def test_text_and_comment_nodes_have_namespace_uri_none() -> None:
    ports: tuple[ServerDOMPort, ...] = (ServerDOMPort(), FakeBrowserDOMPort())
    for port in ports:
        assert port.create_text_node("hello").namespaceURI is None
        assert port.create_comment("note").namespaceURI is None
    assert VirtualDOMNode("#text", node_type=3, text_content="hello").namespaceURI is None
    assert VirtualDOMNode("#comment", node_type=8, text_content="note").namespaceURI is None


def test_virtual_dom_node_default_namespace_uri_and_explicit_empty_namespace() -> None:
    assert VirtualDOMNode("div").namespaceURI == XHTML_NS
    ports: tuple[ServerDOMPort, ...] = (ServerDOMPort(), FakeBrowserDOMPort())
    for port in ports:
        empty_node = port.create_element_ns("", "customTag")
        assert empty_node.namespaceURI is None
        assert empty_node.nodeName == "customTag"


def test_non_html_elements_preserve_exact_case_in_node_name_and_render_html() -> None:
    ports: tuple[ServerDOMPort, ...] = (ServerDOMPort(), FakeBrowserDOMPort())
    for port in ports:
        svg_node = port.create_element_ns(SVG_NS, "linearGradient")
        assert svg_node.namespaceURI == SVG_NS
        assert svg_node.nodeName == "linearGradient"
        assert port.render_html(svg_node) == "<linearGradient></linearGradient>"
        mathml_node = port.create_element_ns(MATHML_NS, "mrow")
        assert mathml_node.namespaceURI == MATHML_NS
        assert mathml_node.nodeName == "mrow"
        assert port.render_html(mathml_node) == "<mrow></mrow>"
        empty_node = port.create_element_ns("", "customTag")
        assert empty_node.namespaceURI is None
        assert empty_node.nodeName == "customTag"
        assert port.render_html(empty_node) == "<customTag></customTag>"
        html_node = port.create_element("div")
        assert html_node.namespaceURI == XHTML_NS
        assert html_node.nodeName == "DIV"
        assert port.render_html(html_node) == "<div></div>"
        xhtml_node = port.create_element_ns(XHTML_NS, "div")
        assert xhtml_node.namespaceURI == XHTML_NS
        assert xhtml_node.nodeName == "DIV"
        assert port.render_html(xhtml_node) == "<div></div>"


def test_html_gated_void_and_raw_content_serialization() -> None:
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
