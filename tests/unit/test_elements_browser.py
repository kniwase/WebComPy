from __future__ import annotations

from typing import Any, cast

from tests.unit.conftest import FakeDOMNode
from webcompy.elements.types._element import Element, _generate_event_handler
from webcompy.elements.types._refference import DomNodeRef
from webcompy.elements.types._text import NewLine, TextElement


class FakeRootElement(Element):
    _get_belonging_component = lambda self: ""
    _get_belonging_components = lambda self: ()


def _setup_element(tag="div", attrs=None, events=None, ref=None, children=None):
    root = FakeRootElement("div", {}, {}, None, None)
    root._node_cache = FakeDOMNode("div")
    root._mounted = True
    parent = FakeRootElement("div", {}, {}, None, None)
    parent._parent = root
    parent._node_idx = 0
    parent._node_cache = FakeDOMNode("div")
    parent._mounted = True
    el = Element(tag, attrs or {}, events or {}, ref, children)
    el._parent = parent
    el._node_idx = 0
    return el


class TestElementInitNode:
    def test_init_node_creates_element(self, fake_browser_full):
        el = _setup_element("span", {"class": "test"})
        node = el._init_node()
        assert node is not None
        assert node.__webcompy_node__ is True

    def test_init_node_sets_attributes(self, fake_browser_full):
        el = _setup_element("div", {"class": "container", "id": "main"})
        node = el._init_node()
        assert node.getAttribute("class") == "container"
        assert node.getAttribute("id") == "main"

    def test_init_node_registers_event_handler(self, fake_browser_full):
        handler = lambda ev: None
        el = _setup_element("div", {}, {"click": handler})
        node = el._init_node()
        assert any(et == "click" for et, _ in node._event_listeners)

    def test_init_node_sets_ref(self, fake_browser_full):
        ref = DomNodeRef()
        el = _setup_element("div", {}, {}, ref)
        node = el._init_node()
        assert ref._node is node

    def test_init_node_boolean_true_attr(self, fake_browser_full):
        el = _setup_element("input", {"disabled": True})
        node = el._init_node()
        assert node.getAttribute("disabled") == ""

    def test_init_node_boolean_false_attr(self, fake_browser_full):
        el = _setup_element("input", {"disabled": False})
        node = el._init_node()
        assert node.getAttribute("disabled") is None

    def test_generate_event_handler_returns_callable(self, fake_browser_full):
        handler = lambda ev: None
        el = _setup_element("button")
        result = _generate_event_handler(handler, el)
        assert callable(result)

    def test_generate_event_handler_proxy_has_destroy(self, fake_browser_full):
        handler = lambda ev: None
        el = _setup_element("button")
        result = _generate_event_handler(handler, el)
        assert hasattr(result, "destroy")
        cast("Any", result).destroy()


class TestElementUpdateAttr:
    def test_attr_updater_removes_attribute_on_bool_false(self, fake_browser_full):
        from webcompy.signal import Signal

        value = Signal(True)
        el = _setup_element("input", {"disabled": value})
        el._init_node()
        node = el._get_node()
        assert "disabled" in node.getAttributeNames()
        value.value = False
        assert "disabled" not in node.getAttributeNames()

    def test_attr_updater_sets_attribute(self, fake_browser_full):
        el = _setup_element("div", {"class": "old"})
        el._init_node()
        updater = el._generate_attr_updater("class")
        updater("new")
        assert el._get_node().getAttribute("class") == "new"


class TestElementRemoveElement:
    def test_remove_element_resets_ref(self, fake_browser_full):
        ref = DomNodeRef()
        el = _setup_element("div", {}, {}, ref)
        el._init_node()
        el._remove_element(remove_node=False)
        assert ref._node is None

    def test_remove_element_on_never_rendered_creates_no_node(self, fake_browser_full, monkeypatch):
        el = Element("div", {}, {"click": lambda ev: None}, None, None)
        dom_port = fake_browser_full[0]
        created = []

        def _spy_create(tag):
            created.append(tag)
            return FakeDOMNode(tag)

        monkeypatch.setattr(dom_port, "create_element", _spy_create)
        el._remove_element()
        assert created == []
        assert el._node_cache is None


class TestElementNoBrowser:
    def test_init_node_works_with_server_dom_port(self):
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_server.ports._dom import ServerDOMPort

        port = ServerDOMPort()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        token = _active_di_scope.set(scope)
        try:
            root = FakeRootElement("div", {}, {}, None, None)
            root._node_cache = port.create_element("div")
            root._mounted = True
            parent = FakeRootElement("div", {}, {}, None, None)
            parent._parent = root
            parent._node_idx = 0
            parent._node_cache = port.create_element("div")
            parent._mounted = True
            el = Element("div", {}, {}, None, None)
            el._parent = parent
            el._node_idx = 0
            node = el._init_node()
            assert node is not None
            assert node.nodeName == "DIV"
        finally:
            _active_di_scope.reset(token)

    def test_text_init_node_works_with_server_dom_port(self):
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_server.ports._dom import ServerDOMPort

        port = ServerDOMPort()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        token = _active_di_scope.set(scope)
        try:
            root = FakeRootElement("div", {}, {}, None, None)
            root._node_cache = port.create_element("div")
            root._mounted = True
            parent = FakeRootElement("div", {}, {}, None, None)
            parent._parent = root
            parent._node_idx = 0
            parent._node_cache = port.create_element("div")
            parent._mounted = True
            text_el = TextElement("hello")
            text_el._parent = parent
            text_el._node_idx = 0
            node = text_el._init_node()
            assert node is not None
            assert node.textContent == "hello"
        finally:
            _active_di_scope.reset(token)

    def test_newline_init_node_works_with_server_dom_port(self):
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_server.ports._dom import ServerDOMPort

        port = ServerDOMPort()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        token = _active_di_scope.set(scope)
        try:
            root = FakeRootElement("div", {}, {}, None, None)
            root._node_cache = port.create_element("div")
            root._mounted = True
            parent = FakeRootElement("div", {}, {}, None, None)
            parent._parent = root
            parent._node_idx = 0
            parent._node_cache = port.create_element("div")
            parent._mounted = True
            br = NewLine()
            br._parent = parent
            br._node_idx = 0
            node = br._init_node()
            assert node is not None
            assert node.nodeName == "BR"
        finally:
            _active_di_scope.reset(token)


class TestComputedDiamondTextElement:
    def test_text_updates_on_every_mutation(self, fake_browser_full):
        from webcompy.signal import Computed, Signal

        a = Signal(1)
        left = Computed(lambda: a.value + 1)
        right = Computed(lambda: a.value * 2)
        inner = Computed(lambda: right.value + left.value)
        outer = Computed(lambda: inner.value * 10)

        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        text_el = TextElement(outer)
        text_el._parent = parent
        text_el._node_idx = 0
        text_el._init_node()

        assert text_el._get_node().textContent == "40"
        a.value = 2
        assert text_el._get_node().textContent == "70"
        a.value = 3
        assert text_el._get_node().textContent == "100"


class TestTextElementWithBrowser:
    def test_init_node_creates_text_node(self, fake_browser_full):
        parent = Element("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        text_el = TextElement("hello")
        text_el._parent = parent
        text_el._node_idx = 0
        node = text_el._init_node()
        assert node is not None
        assert node.textContent == "hello"

    def test_update_text_node_content(self, fake_browser_full):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        text_el = TextElement("hello")
        text_el._parent = parent
        text_el._node_idx = 0
        text_el._init_node()
        text_el._update_text("changed")
        assert text_el._get_node().textContent == "changed"

    def test_text_update_without_browser(self):
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_server.ports._dom import ServerDOMPort

        port = ServerDOMPort()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        token = _active_di_scope.set(scope)
        try:
            parent = FakeRootElement("div", {}, {}, None, None)
            parent._node_cache = port.create_element("div")
            parent._mounted = True
            text_el = TextElement("hello")
            text_el._parent = parent
            text_el._node_idx = 0
            text_el._init_node()
            text_el._update_text("world")
            assert text_el._get_node().textContent == "world"
        finally:
            _active_di_scope.reset(token)

    def test_hydrate_prerendered_text_node_reuses_node(self, fake_browser_full):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        text_el = TextElement("hello")
        text_el._parent = parent
        text_el._node_idx = 0
        existing_node = FakeDOMNode("#text", text_content="stale")
        existing_node.__webcompy_prerendered_node__ = True
        parent_node.appendChild(existing_node)
        node = text_el._init_node()
        assert node is existing_node
        assert text_el._mounted is True
        assert node.textContent == "hello"
        assert parent_node.childNodes.length == 1

    def test_hydrate_prerendered_text_node_with_signal(self, fake_browser_full):
        from webcompy.signal import Signal

        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        sig = Signal("hello")
        text_el = TextElement(sig)
        text_el._parent = parent
        text_el._node_idx = 0
        existing_node = FakeDOMNode("#text", text_content="stale_from_ssr")
        existing_node.__webcompy_prerendered_node__ = True
        parent_node.appendChild(existing_node)
        node = text_el._init_node()
        assert node is existing_node
        assert text_el._mounted is True
        assert node.textContent == "hello"
        sig.value = "world"
        assert text_el._get_node().textContent == "world"

    def test_non_prerendered_text_node_removed_and_recreated(self, fake_browser_full):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        text_el = TextElement("hello")
        text_el._parent = parent
        text_el._node_idx = 0
        existing_node = FakeDOMNode("#text", text_content="stale")
        existing_node.__webcompy_node__ = False
        parent_node.appendChild(existing_node)
        node = text_el._init_node()
        assert node is not existing_node
        assert node.textContent == "hello"
        assert node.__webcompy_node__ is True


class TestNewLineWithBrowser:
    def test_init_node_creates_br(self, fake_browser_full):
        parent = Element("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        br = NewLine()
        br._parent = parent
        br._node_idx = 0
        node = br._init_node()
        assert node is not None
        assert node.nodeName == "BR"


class TestElementAbstractWithBrowser:
    def test_mount_node_appends_to_parent(self, fake_browser_full):
        root = FakeRootElement("div", {}, {}, None, None)
        root._node_cache = FakeDOMNode("div")
        root._mounted = True
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._parent = root
        parent._node_idx = 0
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        el = FakeRootElement("span", {}, {}, None, None)
        el._parent = parent
        el._node_idx = 0
        el._mounted = None
        el._get_node()
        parent_node = parent._get_node()
        assert len(parent_node.childNodes._nodes) == 0
        el._mount_node()
        assert el._mounted is True
        assert len(parent_node.childNodes._nodes) == 1

    def test_detach_node_creates_placeholder(self, fake_browser_full):
        root = FakeRootElement("div", {}, {}, None, None)
        root._node_cache = FakeDOMNode("div")
        root._mounted = True
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._parent = root
        parent._node_idx = 0
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        el = FakeRootElement("span", {}, {}, None, None)
        el._parent = parent
        el._node_idx = 0
        el._mounted = None
        el._get_node()
        el._mount_node()
        assert el._mounted is True
        el._detach_node()
        assert el._mounted is False
        assert el._remount_to is not None


class TestReactiveAttrUpdate:
    def test_reactive_attr_registers_callback(self, fake_browser_full):
        from webcompy.signal import Signal

        value = Signal("initial")
        el = _setup_element("div", {"class": value})
        el._init_node()
        node = el._get_node()
        assert node.getAttribute("class") == "initial"
        value.value = "updated"
        assert node.getAttribute("class") == "updated"


class TestPartialHydrationTextElement:
    def test_hydrate_skips_text_write_when_content_matches(self, fake_browser_full):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        existing_node = FakeDOMNode("#text", text_content="hello")
        existing_node.__webcompy_prerendered_node__ = True
        parent_node.appendChild(existing_node)
        text_el = TextElement("hello")
        text_el._parent = parent
        text_el._node_idx = 0
        text_el._init_node()
        assert existing_node.textContent == "hello"
        assert existing_node.textContent_write_count == 0

    def test_hydrate_writes_text_when_content_differs(self, fake_browser_full):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        existing_node = FakeDOMNode("#text", text_content="stale")
        existing_node.__webcompy_prerendered_node__ = True
        parent_node.appendChild(existing_node)
        text_el = TextElement("hello")
        text_el._parent = parent
        text_el._node_idx = 0
        text_el._init_node()
        assert existing_node.textContent == "hello"
        assert existing_node.textContent_write_count == 1

    def test_hydrate_with_signal_same_value_skips_write(self, fake_browser_full):
        from webcompy.signal import Signal

        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        sig = Signal("hello")
        existing_node = FakeDOMNode("#text", text_content="hello")
        existing_node.__webcompy_prerendered_node__ = True
        parent_node.appendChild(existing_node)
        text_el = TextElement(sig)
        text_el._parent = parent
        text_el._node_idx = 0
        text_el._init_node()
        assert existing_node.textContent == "hello"
        assert existing_node.textContent_write_count == 0


class TestPartialHydrationElement:
    def _setup_prerendered_element(self, tag, attrs, existing_attrs=None):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        existing_node = FakeDOMNode(tag)
        existing_node.__webcompy_prerendered_node__ = True
        for name, value in (existing_attrs or {}).items():
            existing_node.setAttribute(name, value)
        parent_node.appendChild(existing_node)
        el = Element(tag, attrs, {}, None, None)
        el._parent = parent
        el._node_idx = 0
        return el, existing_node

    def test_hydrate_skips_setAttribute_when_attrs_match(self, fake_browser_full):
        el, existing_node = self._setup_prerendered_element("span", {"class": "test"}, {"class": "test"})
        count_before = existing_node.setAttribute_count
        el._init_node()
        assert existing_node.getAttribute("class") == "test"
        assert existing_node.setAttribute_count == count_before

    def test_hydrate_writes_setAttribute_when_attrs_differ(self, fake_browser_full):
        el, existing_node = self._setup_prerendered_element("span", {"class": "new"}, {"class": "old"})
        count_before = existing_node.setAttribute_count
        el._init_node()
        assert existing_node.getAttribute("class") == "new"
        assert existing_node.setAttribute_count == count_before + 1

    def test_hydrate_removes_stale_attribute_when_value_is_false(self, fake_browser_full):
        el, existing_node = self._setup_prerendered_element("span", {"class": False}, {"class": "stale"})
        el._init_node()
        assert existing_node.getAttribute("class") is None

    def test_hydrate_removes_extra_attributes_not_in_component(self, fake_browser_full):
        el, existing_node = self._setup_prerendered_element("span", {}, {"data-extra": "value"})
        el._init_node()
        assert existing_node.getAttribute("data-extra") is None

    def test_hydrate_replaces_prerendered_tag_mismatch(self, fake_browser_full):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        existing_node = FakeDOMNode("p")
        existing_node.__webcompy_prerendered_node__ = True
        parent_node.appendChild(existing_node)
        el = Element("span", {}, {}, None, None)
        el._parent = parent
        el._node_idx = 0
        node = el._init_node()
        assert node is not existing_node
        assert node.nodeName == "SPAN"
        assert existing_node.parentNode is None
        assert parent_node.childNodes.length == 0

    def test_hydrate_removes_prerendered_tag_mismatch_via_hydrate_node(self, fake_browser_full):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        existing_node = FakeDOMNode("p")
        existing_node.__webcompy_prerendered_node__ = True
        parent_node.appendChild(existing_node)
        el = Element("span", {}, {}, None, None)
        el._parent = parent
        el._node_idx = 0
        el._hydrate_node()
        assert existing_node.parentNode is None
        assert parent_node.childNodes.length == 0

    def test_hydrate_preserves_framework_managed_node(self, fake_browser_full):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        existing_node = FakeDOMNode("p")
        existing_node.__webcompy_node__ = True
        parent_node.appendChild(existing_node)
        el = Element("span", {}, {}, None, None)
        el._parent = parent
        el._node_idx = 0
        el._hydrate_node()
        assert existing_node.parentNode is parent_node
        assert parent_node.childNodes.length == 1
        assert el._node_cache is not existing_node

    def test_new_element_unconditionally_sets_attributes(self, fake_browser_full):
        el = _setup_element("div", {"class": "test"})
        node = el._init_node()
        assert node.getAttribute("class") == "test"
        assert node.setAttribute_count >= 1
