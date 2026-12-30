from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import MagicMock

from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.elements.types._dynamic import _is_patchable
from webcompy.elements.types._element import Element
from webcompy.elements.types._static import _StaticChildrenSpec, next_static_spec_id
from webcompy.ports._dom import DOMEvent, DOMNode, DOMPort
from webcompy.ports._keys import DOM_PORT_KEY
from webcompy_server.ports._dom import ServerDOMPort
from webcompy_server.ports._virtual_dom import VirtualDOMNode
from webcompy_testing import FakeBrowserDOMPort, TestRenderer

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


def test_magicmock_parent_terminates_namespace_resolution(fake_browser_full) -> None:
    svg = Element("svg", {"id": "magic-svg"})
    svg._parent = cast("Any", MagicMock())
    node = svg._create_node()
    assert node.namespaceURI == SVG_NS
    assert node.nodeName == "svg"
    assert svg._get_node_identity() == "svg"
    assert _is_patchable(svg, Element("svg", {"id": "magic-svg-2"})) is True


def test_static_children_bypass_bulk_hook_inside_svg_and_math_materialize_descendants() -> None:
    calls: list[str] = []
    circle_spec = _StaticChildrenSpec(
        spec_id=next_static_spec_id(),
        html_unscoped='<path id="static-path"></path>',
        html_scoped_factory=None,
        single_text=None,
        plain_text="",
        subtree_tags=frozenset({"path"}),
        materialize_children=lambda: [Element("path", {"id": "static-path"})],
    )
    mrow_spec = _StaticChildrenSpec(
        spec_id=next_static_spec_id(),
        html_unscoped='<mi id="static-mi"></mi>',
        html_scoped_factory=None,
        single_text=None,
        plain_text="",
        subtree_tags=frozenset({"mi"}),
        materialize_children=lambda: [Element("mi", {"id": "static-mi"})],
    )

    @define_component()
    def StaticNsRoot(context: ComponentContext[None]):
        port = inject(DOM_PORT_KEY)
        original = port._create_static_element

        def recording(
            tag: str,
            attrs: dict[str, str | None],
            *,
            static_spec: Any,
            belonging_component: str = "",
        ) -> Any:
            calls.append(tag)
            return original(tag, attrs, static_spec=static_spec, belonging_component=belonging_component)

        port._create_static_element = recording
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "chart"},
                    children=[Element._with_static_children("circle", {"id": "static-circle"}, {}, None, circle_spec)],
                ),
                Element(
                    "math",
                    {"id": "formula"},
                    children=[Element._with_static_children("mrow", {"id": "static-mrow"}, {}, None, mrow_spec)],
                ),
            ],
        )

    with TestRenderer.render(StaticNsRoot) as result:
        assert "circle" not in calls
        assert "mrow" not in calls
        circle = result.find_by_attribute("id", "static-circle")
        assert circle is not None
        assert circle.namespaceURI == SVG_NS
        assert circle.nodeName == "circle"
        path = result.find_by_attribute("id", "static-path")
        assert path is not None
        assert path.namespaceURI == SVG_NS
        assert path.nodeName == "path"
        mrow = result.find_by_attribute("id", "static-mrow")
        assert mrow is not None
        assert mrow.namespaceURI == MATHML_NS
        assert mrow.nodeName == "mrow"
        mi = result.find_by_attribute("id", "static-mi")
        assert mi is not None
        assert mi.namespaceURI == MATHML_NS
        assert mi.nodeName == "mi"


def test_hydration_canonical_node_identity() -> None:
    svg = Element("svg")
    foreign = Element("FOREIGNOBJECT")
    foreign._parent = svg
    gradient = Element("linearGradient")
    gradient._parent = svg
    assert Element("SVG")._get_node_identity() == "svg"
    assert foreign._get_node_identity() == "foreignObject"
    assert Element("MATH")._get_node_identity() == "math"
    assert gradient._get_node_identity() == "linearGradient"
    assert Element("FOREIGNOBJECT")._get_node_identity() == "foreignobject"
    assert Element("linearGradient")._get_node_identity() == "lineargradient"
    assert Element("DIV")._get_node_identity() == "div"


def test_is_patchable_unparented_mixed_case_html_is_patchable() -> None:
    assert _is_patchable(Element("DIV"), Element("div")) is True


def test_is_patchable_exact_case_inside_svg_rejects_cross_case_and_cross_namespace() -> None:
    svg = Element("svg")
    div = Element("div")
    old_gradient = Element("linearGradient", {"id": "grad"})
    old_gradient._parent = svg
    new_gradient = Element("lineargradient", {"id": "grad"})
    new_gradient._parent = svg
    assert _is_patchable(old_gradient, new_gradient) is False
    exact_gradient = Element("linearGradient", {"id": "grad"})
    exact_gradient._parent = svg
    assert _is_patchable(old_gradient, exact_gradient) is True
    old_a = Element("a", {"id": "shared"})
    old_a._parent = svg
    new_a = Element("a", {"id": "shared"})
    new_a._parent = div
    assert _is_patchable(old_a, new_a) is False
