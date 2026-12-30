from __future__ import annotations

import re
from collections.abc import Callable
from html.parser import HTMLParser
from typing import Any, ClassVar, cast

import pytest

from webcompy.app import RenderContext, WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.elements import Teleport, Transition, switch
from webcompy.elements.raw import create_element
from webcompy.elements.types import Element
from webcompy.ports import (
    ASYNC_SCHEDULER_PORT_KEY,
    CUSTOM_ELEMENT_PORT_KEY,
    DOM_PORT_KEY,
    FFI_PORT_KEY,
    HISTORY_PORT_KEY,
    HOST_PORT_KEY,
    MEDIA_QUERY_PORT_KEY,
    STORAGE_PORT_KEY,
    TRANSITION_PORT_KEY,
    DOMNode,
    DOMPort,
)
from webcompy.signal import Signal
from webcompy_server.ports import ServerDOMPort
from webcompy_testing import (
    FakeAsyncSchedulerPort,
    FakeBrowserDOMPort,
    FakeBrowserFFIPort,
    FakeBrowserHostPort,
    FakeCustomElementPort,
    FakeHistoryPort,
    FakeMediaQueryPort,
    FakeStoragePort,
    FakeTransitionPort,
    TestRenderer,
    create_test_app,
    render_app_html,
    run_sync,
)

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


_VOID_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
)


class _LiveHydrationContext(RenderContext):
    _is_live_client: ClassVar[bool] = True

    def _register_ports(self) -> None:
        self.dom_port = FakeBrowserDOMPort()
        self.scheduler = FakeAsyncSchedulerPort()
        self.di_scope.provide(DOM_PORT_KEY, self.dom_port)
        self.di_scope.provide(ASYNC_SCHEDULER_PORT_KEY, self.scheduler)
        self.di_scope.provide(HOST_PORT_KEY, FakeBrowserHostPort(self.dom_port))
        self.di_scope.provide(FFI_PORT_KEY, FakeBrowserFFIPort())
        self.di_scope.provide(CUSTOM_ELEMENT_PORT_KEY, FakeCustomElementPort())
        self.di_scope.provide(HISTORY_PORT_KEY, FakeHistoryPort())
        self.di_scope.provide(MEDIA_QUERY_PORT_KEY, FakeMediaQueryPort())
        self.di_scope.provide(STORAGE_PORT_KEY, FakeStoragePort())
        self.di_scope.provide(TRANSITION_PORT_KEY, FakeTransitionPort())

    async def hydrate(self) -> None:
        assert self._root is not None
        await self._root.render()
        await self.scheduler.await_pending()


class _NamespaceBodyParser(HTMLParser):
    def __init__(self, dom_port: FakeBrowserDOMPort) -> None:
        super().__init__(convert_charrefs=True)
        self._dom_port = dom_port
        self._in_body = False
        self._skip_depth = 0
        self._stack: list[tuple[DOMNode, str]] = [(dom_port.body, XHTML_NS)]

    def _raw_tag(self, fallback: str) -> str:
        text = self.get_starttag_text()
        if text:
            match = re.match(r"<([^\s/>]+)", text)
            if match:
                return match.group(1)
        return fallback

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        raw_tag = self._raw_tag(tag)
        lower = raw_tag.lower()
        if lower == "body":
            self._in_body = True
            return
        if not self._in_body:
            return
        attr_map = dict(attrs)
        if self._skip_depth > 0 or lower in {"script", "style"} or attr_map.get("id") == "webcompy-loading":
            if lower not in _VOID_TAGS:
                self._skip_depth += 1
            return
        parent_ns = self._stack[-1][1]
        node_ns = parent_ns
        child_ns = parent_ns
        node_tag = raw_tag
        if parent_ns == XHTML_NS and lower == "svg":
            node_ns = SVG_NS
            child_ns = SVG_NS
            node_tag = "svg"
        elif parent_ns == XHTML_NS and lower == "math":
            node_ns = MATHML_NS
            child_ns = MATHML_NS
            node_tag = "math"
        elif parent_ns == SVG_NS and lower == "foreignobject":
            node_ns = SVG_NS
            child_ns = XHTML_NS
            node_tag = "foreignObject"
        node = self._dom_port.create_element_ns(node_ns, node_tag)
        for name, value in attrs:
            node.setAttribute(name, "" if value is None else value)
        self._stack[-1][0].appendChild(node)
        if lower not in _VOID_TAGS:
            self._stack.append((node, child_ns))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if not self._in_body:
            return
        attr_map = dict(attrs)
        if self._skip_depth > 0 or tag.lower() in {"script", "style"} or attr_map.get("id") == "webcompy-loading":
            return
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower == "body":
            self._in_body = False
            return
        if not self._in_body:
            return
        if self._skip_depth > 0:
            if lower not in _VOID_TAGS:
                self._skip_depth -= 1
            return
        if lower in _VOID_TAGS or len(self._stack) <= 1:
            return
        self._stack.pop()

    def handle_data(self, data: str) -> None:
        if not self._in_body or self._skip_depth > 0 or not data:
            return
        self._stack[-1][0].appendChild(self._dom_port.create_text_node(data))

    def handle_comment(self, data: str) -> None:
        if not self._in_body or self._skip_depth > 0:
            return
        self._stack[-1][0].appendChild(self._dom_port.create_comment(data))


def _populate_body_from_ssr_html(dom_port: FakeBrowserDOMPort, html_str: str) -> None:
    parser = _NamespaceBodyParser(dom_port)
    parser.feed(html_str)
    parser.close()


def _find_by_id(root: DOMNode, element_id: str) -> DOMNode | None:
    if root.nodeType == 1 and root.getAttribute("id") == element_id:
        return root
    children = root.childNodes
    for i in range(children.length):
        found = _find_by_id(children[i], element_id)
        if found is not None:
            return found
    return None


def _assert_element(node: DOMNode | None, node_name: str, namespace: str) -> DOMNode:
    assert node is not None
    assert node.nodeName == node_name
    assert node.namespaceURI == namespace
    return node


def _swap_node(dom_port: FakeBrowserDOMPort, old: DOMNode, namespace: str, tag: str) -> DOMNode:
    replacement = dom_port.create_element_ns(namespace, tag)
    for name in old.getAttributeNames():
        replacement.setAttribute(name, old.getAttribute(name) or "")
    parent = old.parentNode
    assert parent is not None
    parent.replaceChild(replacement, old)
    return replacement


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


@pytest.mark.spec("TEST-ELEM-049")
def test_html_origin_svg_and_math_enter_xml_namespaces() -> None:
    @define_component()
    def NsOriginRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element("svg", {"id": "chart"}, children=[Element("circle", {"id": "dot"})]),
                Element("math", {"id": "formula"}, children=[Element("mrow", {"id": "row"})]),
            ],
        )

    with TestRenderer.render(NsOriginRoot) as result:
        _assert_element(result.find_by_attribute("id", "chart"), "svg", SVG_NS)
        _assert_element(result.find_by_attribute("id", "dot"), "circle", SVG_NS)
        _assert_element(result.find_by_attribute("id", "formula"), "math", MATHML_NS)
        _assert_element(result.find_by_attribute("id", "row"), "mrow", MATHML_NS)


@pytest.mark.spec("TEST-ELEM-049")
def test_foreignobject_inside_svg_is_svg_and_descendants_reset_to_html() -> None:
    @define_component()
    def NsForeignRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "chart"},
                    children=[
                        Element(
                            "foreignObject",
                            {"id": "fo"},
                            children=[
                                Element("div", {"id": "fo-child"}, children=[Element("span", {"id": "fo-span"})])
                            ],
                        )
                    ],
                )
            ],
        )

    with TestRenderer.render(NsForeignRoot) as result:
        _assert_element(result.find_by_attribute("id", "fo"), "foreignObject", SVG_NS)
        _assert_element(result.find_by_attribute("id", "fo-child"), "DIV", XHTML_NS)
        _assert_element(result.find_by_attribute("id", "fo-span"), "SPAN", XHTML_NS)


@pytest.mark.spec("TEST-ELEM-049")
def test_standalone_foreignobject_outside_svg_stays_html_not_canonicalized() -> None:
    @define_component()
    def NsStandaloneRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element("foreignObject", {"id": "standalone-fo"}),
                Element("FOREIGNOBJECT", {"id": "standalone-fo-upper"}),
            ],
        )

    with TestRenderer.render(NsStandaloneRoot) as result:
        lower = _assert_element(result.find_by_attribute("id", "standalone-fo"), "FOREIGNOBJECT", XHTML_NS)
        upper = _assert_element(result.find_by_attribute("id", "standalone-fo-upper"), "FOREIGNOBJECT", XHTML_NS)
        assert lower.nodeName != "foreignObject"
        assert upper.nodeName != "foreignObject"


@pytest.mark.spec("TEST-ELEM-049")
def test_foreignobject_reset_and_nested_svg_reentry() -> None:
    @define_component()
    def NsReentryRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "chart"},
                    children=[
                        Element(
                            "foreignObject",
                            {"id": "fo"},
                            children=[
                                Element(
                                    "div",
                                    {"id": "fo-div"},
                                    children=[
                                        Element(
                                            "svg",
                                            {"id": "nested-svg"},
                                            children=[Element("path", {"id": "nested-path"})],
                                        )
                                    ],
                                )
                            ],
                        )
                    ],
                )
            ],
        )

    with TestRenderer.render(NsReentryRoot) as result:
        _assert_element(result.find_by_attribute("id", "fo"), "foreignObject", SVG_NS)
        _assert_element(result.find_by_attribute("id", "fo-div"), "DIV", XHTML_NS)
        _assert_element(result.find_by_attribute("id", "nested-svg"), "svg", SVG_NS)
        _assert_element(result.find_by_attribute("id", "nested-path"), "path", SVG_NS)


@pytest.mark.spec("TEST-ELEM-049")
def test_uppercase_svg_math_and_foreignobject_canonicalize() -> None:
    @define_component()
    def NsUpperRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "SVG",
                    {"id": "upper-svg"},
                    children=[
                        Element("circle", {"id": "upper-dot"}),
                        Element("FOREIGNOBJECT", {"id": "upper-fo"}),
                    ],
                ),
                Element("MATH", {"id": "upper-math"}, children=[Element("mrow", {"id": "upper-row"})]),
            ],
        )

    with TestRenderer.render(NsUpperRoot) as result:
        _assert_element(result.find_by_attribute("id", "upper-svg"), "svg", SVG_NS)
        _assert_element(result.find_by_attribute("id", "upper-dot"), "circle", SVG_NS)
        _assert_element(result.find_by_attribute("id", "upper-fo"), "foreignObject", SVG_NS)
        _assert_element(result.find_by_attribute("id", "upper-math"), "math", MATHML_NS)
        _assert_element(result.find_by_attribute("id", "upper-row"), "mrow", MATHML_NS)


@pytest.mark.spec("TEST-ELEM-049")
def test_direct_svg_math_stays_svg_and_math_svg_stays_mathml_with_raw_case() -> None:
    @define_component()
    def NsDirectRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "outer-svg"},
                    children=[
                        Element("MATH", {"id": "math-in-svg-upper"}),
                        Element("math", {"id": "math-in-svg-lower"}),
                    ],
                ),
                Element(
                    "math",
                    {"id": "outer-math"},
                    children=[
                        Element("SVG", {"id": "svg-in-math-upper"}),
                        Element("svg", {"id": "svg-in-math-lower"}),
                        Element("mrow", {"id": "math-row"}, children=[Element("svg", {"id": "svg-in-mrow"})]),
                    ],
                ),
            ],
        )

    with TestRenderer.render(NsDirectRoot) as result:
        _assert_element(result.find_by_attribute("id", "math-in-svg-upper"), "MATH", SVG_NS)
        _assert_element(result.find_by_attribute("id", "math-in-svg-lower"), "math", SVG_NS)
        _assert_element(result.find_by_attribute("id", "svg-in-math-upper"), "SVG", MATHML_NS)
        _assert_element(result.find_by_attribute("id", "svg-in-math-lower"), "svg", MATHML_NS)
        _assert_element(result.find_by_attribute("id", "svg-in-mrow"), "svg", MATHML_NS)


@pytest.mark.spec("TEST-ELEM-049")
def test_exact_case_non_html_tag_preserved_inside_svg() -> None:
    @define_component()
    def NsExactRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "chart"},
                    children=[
                        Element(
                            "linearGradient",
                            {"id": "grad"},
                            children=[Element("stop", {"id": "grad-stop"})],
                        )
                    ],
                )
            ],
        )

    with TestRenderer.render(NsExactRoot) as result:
        _assert_element(result.find_by_attribute("id", "grad"), "linearGradient", SVG_NS)
        _assert_element(result.find_by_attribute("id", "grad-stop"), "stop", SVG_NS)


@pytest.mark.spec("TEST-ELEM-049")
def test_cross_case_patch_rejected_inside_svg() -> None:
    flag = Signal(True)

    @define_component()
    def NsCrossCaseRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "chart"},
                    children=[
                        switch(
                            {
                                "case": flag,
                                "generator": lambda: Element("linearGradient", {"id": "grad", "data-v": "upper"}),
                            },
                            default=lambda: Element("lineargradient", {"id": "grad", "data-v": "lower"}),
                        )
                    ],
                )
            ],
        )

    with TestRenderer.render(NsCrossCaseRoot) as result:
        old = _assert_element(result.find_by_attribute("id", "grad"), "linearGradient", SVG_NS)
        flag.value = False
        new = _assert_element(result.find_by_attribute("id", "grad"), "lineargradient", SVG_NS)
        assert new is not old
        assert new.getAttribute("data-v") == "lower"


@pytest.mark.spec("TEST-ELEM-049")
def test_dynamic_svg_child_same_tag_patch_preserves_node() -> None:
    flag = Signal(True)

    @define_component()
    def NsDynamicRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "chart"},
                    children=[
                        switch(
                            {
                                "case": flag,
                                "generator": lambda: Element("circle", {"id": "dot", "fill": "red"}),
                            },
                            default=lambda: Element("circle", {"id": "dot", "fill": "blue"}),
                        )
                    ],
                )
            ],
        )

    with TestRenderer.render(NsDynamicRoot) as result:
        old = _assert_element(result.find_by_attribute("id", "dot"), "circle", SVG_NS)
        assert old.getAttribute("fill") == "red"
        flag.value = False
        new = _assert_element(result.find_by_attribute("id", "dot"), "circle", SVG_NS)
        assert new is old
        assert new.getAttribute("fill") == "blue"


@pytest.mark.spec("TEST-ELEM-049")
def test_dynamic_cross_namespace_patch_refused_for_shared_a_tag() -> None:
    flag = Signal(True)

    @define_component(custom_element_name="svg-a-host")
    def NsLinkHost(context: ComponentContext[None]):
        return Element("a", {"id": "shared-link", "data-scope": "html"})

    @define_component()
    def NsCrossNsRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                switch(
                    {
                        "case": flag,
                        "generator": lambda: Element(
                            "svg",
                            {"id": "chart"},
                            children=[Element("a", {"id": "shared-link", "data-scope": "svg"})],
                        ),
                    },
                    default=lambda: Element(
                        "svg",
                        {"id": "chart"},
                        children=[NsLinkHost()],
                    ),
                )
            ],
        )

    with TestRenderer.render(NsCrossNsRoot) as result:
        old = _assert_element(result.find_by_attribute("id", "shared-link"), "a", SVG_NS)
        assert old.getAttribute("data-scope") == "svg"
        flag.value = False
        new = _assert_element(result.find_by_attribute("id", "shared-link"), "A", XHTML_NS)
        assert new is not old
        assert new.getAttribute("data-scope") == "html"


@pytest.mark.spec("TEST-ELEM-049")
def test_uppercase_html_bind_regression() -> None:
    sig = Signal("hello")

    @define_component()
    def NsBindRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[Element("INPUT", {"id": "name-input", ":bind": sig})],
        )

    with TestRenderer.render(NsBindRoot) as result:
        node = _assert_element(result.find_by_attribute("id", "name-input"), "INPUT", XHTML_NS)
        assert node.getAttribute("value") == "hello"
        assert node.getAttribute(":bind") is None
        sig.value = "next"
        assert node.getAttribute("value") == "next"


@pytest.mark.spec("TEST-ELEM-049")
def test_transition_wrapped_svg_child_patch_preserves_node() -> None:
    color = Signal("red")

    @define_component()
    def NsTransitionRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "chart"},
                    children=[
                        Transition(
                            {"name": "fade", "duration": 100},
                            lambda: Element("circle", {"id": "dot", "fill": color.value}),
                        )
                    ],
                )
            ],
        )

    with TestRenderer.render(NsTransitionRoot) as result:
        old = _assert_element(result.find_by_attribute("id", "dot"), "circle", SVG_NS)
        assert old.getAttribute("fill") == "red"
        color.value = "blue"
        transition_port = result.transition_port
        assert transition_port is not None
        transition_port.flush_frame()
        transition_port.advance_time(1000)
        new = _assert_element(result.find_by_attribute("id", "dot"), "circle", SVG_NS)
        assert new is old
        assert new.getAttribute("fill") == "blue"


@pytest.mark.spec("TEST-ELEM-049")
def test_component_host_boundary_stops_namespace_inheritance() -> None:
    @define_component(custom_element_name="svg-inner-host")
    def NsInnerHost(context: ComponentContext[None]):
        return Element("circle", {"id": "inner-circle"})

    @define_component()
    def NsHostRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "chart"},
                    children=[
                        Element("circle", {"id": "direct-circle"}),
                        NsInnerHost(),
                    ],
                )
            ],
        )

    with TestRenderer.render(NsHostRoot) as result:
        _assert_element(result.find_by_attribute("id", "direct-circle"), "circle", SVG_NS)
        host = result.query_selector("svg-inner-host")
        assert host is not None
        assert host.namespaceURI == XHTML_NS
        _assert_element(result.find_by_attribute("id", "inner-circle"), "CIRCLE", XHTML_NS)


@pytest.mark.spec("TEST-ELEM-049")
def test_remote_teleport_stops_inheritance_while_inline_teleport_inherits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

    @define_component()
    def NsTeleportRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "chart"},
                    children=[
                        Teleport({"to": "body"}, Element("circle", {"id": "remote-circle"})),
                        Teleport({"to": "#missing-ns-target"}, Element("circle", {"id": "inline-circle"})),
                    ],
                )
            ],
        )

    with TestRenderer.render(NsTeleportRoot) as result:
        body = result.body_node
        assert body is not None
        _assert_element(_find_by_id(body, "remote-circle"), "CIRCLE", XHTML_NS)
        _assert_element(result.find_by_attribute("id", "inline-circle"), "circle", SVG_NS)


@pytest.mark.spec("TEST-ELEM-049")
def test_mixed_case_html_div_patches_to_lowercase_div() -> None:
    flag = Signal(True)

    @define_component()
    def NsMixedRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                switch(
                    {
                        "case": flag,
                        "generator": lambda: Element("DIV", {"id": "mixed", "data-v": "upper"}),
                    },
                    default=lambda: Element("div", {"id": "mixed", "data-v": "lower"}),
                )
            ],
        )

    with TestRenderer.render(NsMixedRoot) as result:
        old = _assert_element(result.find_by_attribute("id", "mixed"), "DIV", XHTML_NS)
        assert old.getAttribute("data-v") == "upper"
        flag.value = False
        new = _assert_element(result.find_by_attribute("id", "mixed"), "DIV", XHTML_NS)
        assert new is old
        assert new.getAttribute("data-v") == "lower"


@pytest.mark.spec("TEST-ELEM-049")
def test_hydration_adopts_svg_and_mathml_nodes_with_exact_case() -> None:
    @define_component()
    def NsHydraRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "chart"},
                    children=[
                        Element("linearGradient", {"id": "grad"}),
                        Element("circle", {"id": "dot"}),
                        Element(
                            "foreignObject",
                            {"id": "fo"},
                            children=[Element("div", {"id": "fo-div"})],
                        ),
                    ],
                ),
                Element("math", {"id": "formula"}, children=[Element("mrow", {"id": "row"})]),
            ],
        )

    ssr_app = create_test_app(root_component=NsHydraRoot)
    html_str = render_app_html(
        ssr_app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0-py3-none-any.whl",
    )
    client_app = WebComPyApp(root_component=NsHydraRoot, _render_context_class=_LiveHydrationContext)
    ctx = client_app.create_render_context()
    assert isinstance(ctx, _LiveHydrationContext)
    try:
        _populate_body_from_ssr_html(ctx.dom_port, html_str)
        svg_before = _find_by_id(ctx.dom_port.body, "chart")
        grad_before = _find_by_id(ctx.dom_port.body, "grad")
        fo_before = _find_by_id(ctx.dom_port.body, "fo")
        row_before = _find_by_id(ctx.dom_port.body, "row")
        assert svg_before is not None and grad_before is not None and fo_before is not None and row_before is not None

        run_sync(ctx.hydrate())

        assert ctx.hydration_report == ()
        assert _find_by_id(ctx.dom_port.body, "chart") is svg_before
        _assert_element(_find_by_id(ctx.dom_port.body, "grad"), "linearGradient", SVG_NS)
        assert _find_by_id(ctx.dom_port.body, "grad") is grad_before
        _assert_element(_find_by_id(ctx.dom_port.body, "fo"), "foreignObject", SVG_NS)
        assert _find_by_id(ctx.dom_port.body, "fo") is fo_before
        _assert_element(_find_by_id(ctx.dom_port.body, "row"), "mrow", MATHML_NS)
        assert _find_by_id(ctx.dom_port.body, "row") is row_before
    finally:
        ctx.dispose()


@pytest.mark.spec("TEST-ELEM-049")
def test_hydration_refuses_cross_namespace_adoption_for_shared_a_tag() -> None:
    @define_component()
    def NsHydraLinkRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "chart"},
                    children=[Element("a", {"id": "shared-link"})],
                )
            ],
        )

    ssr_app = create_test_app(root_component=NsHydraLinkRoot)
    html_str = render_app_html(
        ssr_app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0-py3-none-any.whl",
    )
    client_app = WebComPyApp(root_component=NsHydraLinkRoot, _render_context_class=_LiveHydrationContext)
    ctx = client_app.create_render_context()
    assert isinstance(ctx, _LiveHydrationContext)
    try:
        _populate_body_from_ssr_html(ctx.dom_port, html_str)
        svg_a = _find_by_id(ctx.dom_port.body, "shared-link")
        assert svg_a is not None
        html_a = _swap_node(ctx.dom_port, svg_a, XHTML_NS, "a")

        run_sync(ctx.hydrate())

        adopted = _assert_element(_find_by_id(ctx.dom_port.body, "shared-link"), "a", SVG_NS)
        assert adopted is not html_a
        assert any(
            record.kind == "tag" and record.expected == "a" and record.actual == "A" for record in ctx.hydration_report
        )
    finally:
        ctx.dispose()


@pytest.mark.spec("TEST-ELEM-049")
def test_hydration_tag_mismatch_reports_canonical_foreignobject() -> None:
    @define_component()
    def NsHydraFoRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "chart"},
                    children=[Element("FOREIGNOBJECT", {"id": "fo"})],
                )
            ],
        )

    ssr_app = create_test_app(root_component=NsHydraFoRoot)
    html_str = render_app_html(
        ssr_app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0-py3-none-any.whl",
    )
    client_app = WebComPyApp(root_component=NsHydraFoRoot, _render_context_class=_LiveHydrationContext)
    ctx = client_app.create_render_context()
    assert isinstance(ctx, _LiveHydrationContext)
    try:
        _populate_body_from_ssr_html(ctx.dom_port, html_str)
        fo = _find_by_id(ctx.dom_port.body, "fo")
        assert fo is not None
        replacement = _swap_node(ctx.dom_port, fo, SVG_NS, "g")

        run_sync(ctx.hydrate())

        fresh = _assert_element(_find_by_id(ctx.dom_port.body, "fo"), "foreignObject", SVG_NS)
        assert fresh is not replacement
        assert any(
            record.kind == "tag" and record.expected == "foreignObject" and record.actual == "g"
            for record in ctx.hydration_report
        )
    finally:
        ctx.dispose()


@pytest.mark.spec("TEST-ELEM-049")
def test_ssr_output_preserves_svg_and_mathml_exact_case() -> None:
    @define_component()
    def NsSsrRoot(context: ComponentContext[None]):
        return Element(
            "div",
            {"id": "root"},
            children=[
                Element(
                    "svg",
                    {"id": "chart"},
                    children=[
                        Element("linearGradient", {"id": "grad"}),
                        Element("foreignObject", {"id": "fo"}),
                    ],
                ),
                Element("math", {"id": "formula"}, children=[Element("mrow", {"id": "row"})]),
            ],
        )

    ssr_app = create_test_app(root_component=NsSsrRoot)
    html_str = render_app_html(
        ssr_app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0-py3-none-any.whl",
    )
    assert "<svg" in html_str
    assert "<linearGradient" in html_str
    assert "</linearGradient>" in html_str
    assert "<foreignObject" in html_str
    assert "<math" in html_str
    assert '<mrow id="row">' in html_str
    assert "<lineargradient" not in html_str
    assert "<foreignobject" not in html_str


@pytest.mark.spec("TEST-ELEM-050")
def test_non_html_tags_pass_static_typing_in_element_and_create_element() -> None:
    svg = Element("svg", {"id": "typed-svg"})
    gradient = Element("linearGradient", {"id": "typed-gradient"})
    mrow = Element("mrow", {"id": "typed-mrow"})
    raw_svg = create_element("svg", {})
    raw_gradient = create_element("linearGradient", {})
    raw_mrow = create_element("mrow", {})
    assert svg is not None
    assert gradient is not None
    assert mrow is not None
    assert raw_svg is not None
    assert raw_gradient is not None
    assert raw_mrow is not None
