from __future__ import annotations

from typing import Any, cast

import pytest

from webcompy_server.ports import VirtualDOMNode
from webcompy_server.ports._dom import ServerDOMPort


class TestServerDOMPortRenderHtml:
    def _make_port(self):
        return ServerDOMPort()

    def _render(self, node: VirtualDOMNode) -> str:
        return self._make_port().render_html(node)

    def test_simple_element(self):
        node = VirtualDOMNode("div")
        assert self._render(node) == "<div></div>"

    def test_element_with_text_child(self):
        parent = VirtualDOMNode("p")
        text = VirtualDOMNode("#text", node_type=3, text_content="hello")
        parent.appendChild(text)
        assert self._render(parent) == "<p>hello</p>"

    def test_element_with_attribute(self):
        node = VirtualDOMNode("div")
        node.setAttribute("id", "main")
        assert self._render(node) == '<div id="main"></div>'

    def test_element_with_multiple_attributes(self):
        node = VirtualDOMNode("input")
        node.setAttribute("type", "text")
        node.setAttribute("name", "q")
        result = self._render(node)
        assert 'type="text"' in result
        assert 'name="q"' in result

    def test_void_element(self):
        for tag in ("br", "hr", "img", "input", "meta", "link"):
            node = VirtualDOMNode(tag)
            result = self._render(node)
            assert result == f"<{tag}>"
            assert f"</{tag}>" not in result

    def test_void_element_with_attribute(self):
        node = VirtualDOMNode("img")
        node.setAttribute("src", "photo.png")
        node.setAttribute("alt", "photo")
        result = self._render(node)
        assert result.startswith("<img")
        assert ">" in result
        assert "</img>" not in result

    def test_none_valued_attribute(self):
        node = VirtualDOMNode("input")
        node._attributes["disabled"] = None
        result = self._render(node)
        assert "disabled" in result
        assert 'disabled="' not in result

    def test_text_escaping(self):
        parent = VirtualDOMNode("p")
        text = VirtualDOMNode("#text", node_type=3, text_content="<script>alert('xss')</script>")
        parent.appendChild(text)
        result = self._render(parent)
        assert "<script>" not in result
        assert "&lt;script&gt;" in result

    def test_attribute_value_escaping(self):
        node = VirtualDOMNode("div")
        node.setAttribute("title", 'a"b')
        result = self._render(node)
        assert "&quot;" in result

    def test_nested_tree(self):
        root = VirtualDOMNode("div")
        child = VirtualDOMNode("span")
        text = VirtualDOMNode("#text", node_type=3, text_content="hi")
        child.appendChild(text)
        root.appendChild(child)
        assert self._render(root) == "<div><span>hi</span></div>"

    def test_siblings(self):
        root = VirtualDOMNode("ul")
        for text in ("a", "b"):
            li = VirtualDOMNode("li")
            t = VirtualDOMNode("#text", node_type=3, text_content=text)
            li.appendChild(t)
            root.appendChild(li)
        result = self._render(root)
        assert result == "<ul><li>a</li><li>b</li></ul>"

    def test_raw_content_element(self):
        node = VirtualDOMNode("script")
        text = VirtualDOMNode("#text", node_type=3, text_content="if (x < 1) { }")
        node.appendChild(text)
        result = self._render(node)
        assert result == "<script>if (x < 1) { }</script>"

    def test_style_element_not_escaped(self):
        node = VirtualDOMNode("style")
        text = VirtualDOMNode("#text", node_type=3, text_content="a > b { color: red; }")
        node.appendChild(text)
        result = self._render(node)
        assert "a > b" in result

    def test_empty_element(self):
        node = VirtualDOMNode("div")
        assert self._render(node) == "<div></div>"

    def test_text_node_only(self):
        node = VirtualDOMNode("#text", node_type=3, text_content="hello")
        assert self._render(node) == "hello"

    def test_comment_node_only(self):
        node = VirtualDOMNode("#comment", node_type=8, text_content="webcompy-teleport-anchor")
        assert self._render(node) == "<!--webcompy-teleport-anchor-->"

    def test_comment_with_double_hyphen_raises(self):
        node = VirtualDOMNode("#comment", node_type=8, text_content="a--b")
        with pytest.raises(ValueError):
            self._render(node)

    def test_comment_ending_with_hyphen_raises(self):
        node = VirtualDOMNode("#comment", node_type=8, text_content="trailing-")
        with pytest.raises(ValueError):
            self._render(node)

    def test_comment_child_between_elements(self):
        root = VirtualDOMNode("div")
        p1 = VirtualDOMNode("p")
        p1.appendChild(VirtualDOMNode("#text", node_type=3, text_content="before"))
        comment = VirtualDOMNode("#comment", node_type=8, text_content="webcompy-teleport-anchor")
        p2 = VirtualDOMNode("p")
        p2.appendChild(VirtualDOMNode("#text", node_type=3, text_content="after"))
        root.appendChild(p1)
        root.appendChild(comment)
        root.appendChild(p2)
        assert self._render(root) == "<div><p>before</p><!--webcompy-teleport-anchor--><p>after</p></div>"

    def test_comment_child_between_text_runs(self):
        root = VirtualDOMNode("div")
        root.appendChild(VirtualDOMNode("#text", node_type=3, text_content="before"))
        root.appendChild(VirtualDOMNode("#comment", node_type=8, text_content="webcompy-teleport-anchor"))
        root.appendChild(VirtualDOMNode("#text", node_type=3, text_content="after"))
        assert self._render(root) == "<div>before<!--webcompy-teleport-anchor-->after</div>"

    def test_deeply_nested(self):
        root = VirtualDOMNode("div")
        mid = VirtualDOMNode("section")
        inner = VirtualDOMNode("p")
        text = VirtualDOMNode("#text", node_type=3, text_content="deep")
        inner.appendChild(text)
        mid.appendChild(inner)
        root.appendChild(mid)
        assert self._render(root) == "<div><section><p>deep</p></section></div>"


class TestServerDOMPortCreateElement:
    def test_creates_element_node(self):
        port = ServerDOMPort()
        node = port.create_element("div")
        assert node.nodeName == "DIV"
        assert node.nodeType == 1

    def test_creates_text_node(self):
        port = ServerDOMPort()
        node = port.create_text_node("hello")
        assert node.nodeType == 3
        assert node.textContent == "hello"

    def test_creates_comment_node(self):
        port = ServerDOMPort()
        node = port.create_comment("webcompy-teleport-anchor")
        assert node.nodeType == 8
        assert node.nodeName == "#comment"
        assert node.textContent == "webcompy-teleport-anchor"
        assert port.render_html(node) == "<!--webcompy-teleport-anchor-->"

    def test_create_event(self):
        port = ServerDOMPort()
        event = port.create_event("click", bubbles=True, cancelable=False)
        assert event.type == "click"
        assert event.bubbles is True
        assert event.cancelable is False

    def test_query_selector_returns_none(self):
        port = ServerDOMPort()
        assert port.query_selector("div") is None

    def test_get_element_by_id_returns_none(self):
        port = ServerDOMPort()
        assert port.get_element_by_id("main") is None

    def test_set_title_noop(self):
        port = ServerDOMPort()
        port.set_title("test")

    def test_add_document_event_listener(self):
        port = ServerDOMPort()
        cleanup = port.add_document_event_listener("click", lambda e: None)
        cleanup()


class TestVirtualDOMNodeDomProperties:
    def test_set_and_get_value(self):
        node = VirtualDOMNode("input")
        node.value = "hello"
        assert node.value == "hello"

    def test_set_and_get_checked(self):
        node = VirtualDOMNode("input")
        node.checked = True
        assert node.checked is True

    def test_access_unset_property_raises_attribute_error(self):
        node = VirtualDOMNode("div")
        with pytest.raises(AttributeError):
            _ = node.nonexistent_property

    def test_dom_properties_not_serialized_to_html(self):
        from webcompy_server.ports._dom import ServerDOMPort

        node = VirtualDOMNode("input")
        node.setAttribute("type", "text")
        node.value = "testvalue"
        port = ServerDOMPort()
        html = port.render_html(node)
        assert 'value="testvalue"' not in html
        assert 'type="text"' in html

    def test_dom_properties_isolated_between_instances(self):
        node_a = VirtualDOMNode("input")
        node_b = VirtualDOMNode("input")
        node_a.value = "foo"
        node_b.value = "bar"
        assert node_a.value == "foo"
        assert node_b.value == "bar"


class TestServerDOMPortQuerySelector:
    def _build_document(self, port: ServerDOMPort) -> VirtualDOMNode:
        html_node = port.create_element("html")
        body = port.create_element("body")
        container = port.create_element("div")
        container.setAttribute("id", "footer-root")
        link = port.create_element("a")
        link.setAttribute("class", "footer-link")
        container.appendChild(link)
        body.appendChild(container)
        html_node.appendChild(body)
        return cast("Any", html_node)

    def test_returns_none_before_attachment(self):
        port = ServerDOMPort()
        assert port.query_selector("body") is None

    def test_resolves_after_attachment(self):
        port = ServerDOMPort()
        document = self._build_document(port)
        port._attach_document_root(document)
        found = port.query_selector("#footer-root")
        assert found is not None
        assert found.nodeName.lower() == "div"

    def test_body_selector_returns_attached_document_body(self):
        port = ServerDOMPort()
        document = self._build_document(port)
        port._attach_document_root(document)
        body = document.childNodes[0]
        assert port.query_selector("body") is body

    def test_unmatched_selector_returns_none_after_attachment(self):
        port = ServerDOMPort()
        document = self._build_document(port)
        port._attach_document_root(document)
        assert port.query_selector(".missing") is None

    def test_unsupported_syntax_raises_even_unattached(self):
        port = ServerDOMPort()
        with pytest.raises(ValueError):
            port.query_selector("input[type=text]")

    def test_get_element_by_id_stays_none(self):
        port = ServerDOMPort()
        document = self._build_document(port)
        port._attach_document_root(document)
        assert port.get_element_by_id("footer-root") is None

    def test_query_does_not_mutate_tree(self):
        port = ServerDOMPort()
        document = self._build_document(port)
        port._attach_document_root(document)
        before = port.render_html(document)
        port.query_selector("body .footer-link")
        assert port.render_html(document) == before


class TestDOMPortStaticElementHook:
    def test_custom_dom_port_without_override_returns_none(self):
        from webcompy.elements.types._static import _StaticChildrenSpec, next_static_spec_id
        from webcompy.ports._dom import DOMPort

        class _MinimalCustomPort(DOMPort):
            def create_element(self, tag):
                return VirtualDOMNode(tag)

            def create_text_node(self, text):
                return VirtualDOMNode("#text", node_type=3, text_content=text)

            def create_comment(self, data):
                return VirtualDOMNode("#comment", node_type=8, text_content=data)

            def query_selector(self, selector):
                return None

            def query_selector_all(self, selector, *, root=None):
                return []

            def get_element_by_id(self, element_id):
                return None

            def set_title(self, title):
                pass

            def add_document_event_listener(self, event_type, handler, *, capture=False):
                return lambda: None

            def create_event(self, event_type, *, bubbles=False, cancelable=False):
                raise NotImplementedError

        port = _MinimalCustomPort()
        spec = _StaticChildrenSpec(
            spec_id=next_static_spec_id(),
            html_unscoped="<span>hi</span>",
            html_scoped_factory=None,
            single_text=None,
            plain_text="hi",
            subtree_tags=frozenset({"span"}),
            materialize_children=lambda: [],
        )
        assert port._create_static_element("div", {}, static_spec=spec) is None

    def test_browser_dom_port_single_text_and_lru_template_caching(self, monkeypatch: pytest.MonkeyPatch):
        from types import SimpleNamespace

        import webcompy.ports._browser._dom as browser_dom_mod
        from webcompy.elements.types._static import _StaticChildrenSpec, next_static_spec_id

        monkeypatch.setattr(browser_dom_mod, "IS_BROWSER_MAIN", True)

        created_elements: list[str] = []
        cloned_count = {"n": 0}

        class _FakeTpl:
            def __init__(self):
                self._innerHTML = ""
                self._first = None

            @property
            def innerHTML(self):
                return self._innerHTML

            @innerHTML.setter
            def innerHTML(self, value: str):
                self._innerHTML = value
                root = VirtualDOMNode("div")
                root._lazy_inner_html = value
                self._first = root

            @property
            def content(self):
                first = self._first

                class _Cloneable:
                    def cloneNode(self, deep: bool):
                        cloned_count["n"] += 1
                        cloned = VirtualDOMNode("div")
                        cast("Any", cloned)._lazy_inner_html = cast("Any", first)._lazy_inner_html
                        return cloned

                return SimpleNamespace(firstChild=_Cloneable())

        class _FakeDoc:
            def createElement(self, tag: str):
                created_elements.append(tag)
                if tag == "template":
                    return _FakeTpl()
                return VirtualDOMNode(tag)

        fake_browser = SimpleNamespace(document=_FakeDoc())
        monkeypatch.setattr(browser_dom_mod, "_raw_browser", fake_browser)

        port1 = browser_dom_mod.BrowserDOMPort()
        port2 = browser_dom_mod.BrowserDOMPort()

        single_spec = _StaticChildrenSpec(
            spec_id=next_static_spec_id(),
            html_unscoped="hello",
            html_scoped_factory=None,
            single_text="hello",
            plain_text="hello",
            subtree_tags=frozenset(),
            materialize_children=lambda: [],
        )
        n_single = port1._create_static_element("p", {"class": "lead"}, static_spec=single_spec)
        assert n_single is not None
        assert n_single.getAttribute("class") == "lead"
        assert n_single.textContent == "hello"
        assert "template" not in created_elements

        multi_spec = _StaticChildrenSpec(
            spec_id=next_static_spec_id(),
            html_unscoped="<span>a</span>",
            html_scoped_factory=None,
            single_text=None,
            plain_text="a",
            subtree_tags=frozenset({"span"}),
            materialize_children=lambda: [],
        )
        n1 = port1._create_static_element("div", {"class": "box"}, static_spec=multi_spec, belonging_component="1")
        n2 = port1._create_static_element("div", {"class": "box"}, static_spec=multi_spec, belonging_component="1")
        assert created_elements.count("template") == 1
        assert cloned_count["n"] == 2
        assert n1 is not n2
        assert n1 is not None and n1.getAttribute("class") == "box"
        assert "<span>a</span>" in (n1._lazy_inner_html or "")
        assert "webcompy-cid" not in (n1._lazy_inner_html or "")

        port2._create_static_element("div", {}, static_spec=multi_spec, belonging_component="1")
        assert created_elements.count("template") == 2

        monkeypatch.setattr(browser_dom_mod, "_STATIC_TEMPLATE_CACHE_MAX_SIZE", 1)
        other_spec = _StaticChildrenSpec(
            spec_id=next_static_spec_id(),
            html_unscoped="<b>b</b>",
            html_scoped_factory=None,
            single_text=None,
            plain_text="b",
            subtree_tags=frozenset({"b"}),
            materialize_children=lambda: [],
        )
        port1._create_static_element("div", {}, static_spec=other_spec)
        assert len(port1._static_template_cache) == 1

        monkeypatch.setattr(browser_dom_mod, "_STATIC_TEMPLATE_MAX_HTML_CHARS", 5)
        port1._create_static_element("div", {}, static_spec=multi_spec, belonging_component="2")
        assert (multi_spec.spec_id, "2") not in port1._static_template_cache
