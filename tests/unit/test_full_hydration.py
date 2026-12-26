from __future__ import annotations

from tests.unit.conftest import FakeDOMNode
from webcompy.app._config import WebComPyAppConfig
from webcompy.elements.types._element import Element
from webcompy.elements.types._refference import DomNodeRef
from webcompy.elements.types._text import TextElement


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


class TestElementAdoptNode:
    def test_adopt_prerendered_node_sets_cache_and_mounted(self, fake_browser_full):
        el = _setup_element("div", {"class": "test"})
        node = FakeDOMNode("div")
        node.__webcompy_prerendered_node__ = True
        el._adopt_node(node)
        assert el._node_cache is node
        assert el._mounted is True

    def test_adopt_node_sets_webcompy_flag(self, fake_browser_full):
        el = _setup_element("div", {})
        node = FakeDOMNode("div")
        el._adopt_node(node)
        assert node.__webcompy_node__ is True

    def test_adopt_node_syncs_attributes(self, fake_browser_full):
        el = _setup_element("span", {"class": "new"})
        node = FakeDOMNode("span")
        node.setAttribute("class", "old")
        el._adopt_node(node)
        assert node.getAttribute("class") == "new"

    def test_adopt_node_removes_stale_attrs(self, fake_browser_full):
        el = _setup_element("span", {"class": "test"})
        node = FakeDOMNode("span")
        node.__webcompy_prerendered_node__ = True
        node.setAttribute("data-extra", "value")
        el._adopt_node(node)
        assert node.getAttribute("data-extra") is None

    def test_adopt_node_skips_setAttribute_when_matching(self, fake_browser_full):
        el = _setup_element("span", {"class": "test"})
        node = FakeDOMNode("span")
        node.setAttribute("class", "test")
        count_before = node.setAttribute_count
        el._adopt_node(node)
        assert node.setAttribute_count == count_before

    def test_adopt_node_registers_event_handler(self, fake_browser_full):
        handler = lambda ev: None
        el = _setup_element("div", {}, {"click": handler})
        node = FakeDOMNode("div")
        el._adopt_node(node)
        assert any(et == "click" for et, _ in node._event_listeners)

    def test_adopt_node_initializes_ref(self, fake_browser_full):
        ref = DomNodeRef()
        el = _setup_element("div", {}, {}, ref)
        node = FakeDOMNode("div")
        el._adopt_node(node)
        assert ref._node is node

    def test_adopt_node_does_not_call_mount_node(self, fake_browser_full):
        el = _setup_element("div", {})
        node = FakeDOMNode("div")
        parent_node = el._parent._get_node()
        parent_node.appendChild(node)
        el._adopt_node(node)
        assert el._mounted is True
        assert parent_node.childNodes.length == 1

    def test_adopt_node_registers_signal_callback(self, fake_browser_full):
        from webcompy.signal import Signal

        value = Signal("initial")
        el = _setup_element("div", {"class": value})
        node = FakeDOMNode("div")
        el._adopt_node(node)
        assert node.getAttribute("class") == "initial"
        value.value = "updated"
        assert node.getAttribute("class") == "updated"


class TestTextElementAdoptNode:
    def test_adopt_prerendered_text_node(self, fake_browser_full):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        text_el = TextElement("hello")
        text_el._parent = parent
        text_el._node_idx = 0
        node = FakeDOMNode("#text", text_content="stale")
        text_el._adopt_node(node)
        assert text_el._node_cache is node
        assert text_el._mounted is True
        assert node.textContent == "hello"

    def test_adopt_text_node_skips_write_when_matching(self, fake_browser_full):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        node = FakeDOMNode("#text", text_content="hello")
        text_el = TextElement("hello")
        text_el._parent = parent
        text_el._node_idx = 0
        text_el._adopt_node(node)
        assert node.textContent_write_count == 0

    def test_adopt_text_node_writes_when_differing(self, fake_browser_full):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        node = FakeDOMNode("#text", text_content="stale")
        text_el = TextElement("hello")
        text_el._parent = parent
        text_el._node_idx = 0
        text_el._adopt_node(node)
        assert node.textContent_write_count == 1


class TestHydrateNode:
    def test_hydrate_node_adopts_prerendered_matching(self, fake_browser_full):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        existing_node = FakeDOMNode("span")
        existing_node.__webcompy_prerendered_node__ = True
        parent_node.appendChild(existing_node)
        el = Element("span", {"class": "test"}, {}, None, None)
        el._parent = parent
        el._node_idx = 0
        result = el._hydrate_node()
        assert result is existing_node
        assert el._mounted is True
        assert el._node_cache is existing_node

    def test_hydrate_node_falls_back_to_init_when_no_existing(self, fake_browser_full):
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        el = Element("span", {"class": "test"}, {}, None, None)
        el._parent = parent
        el._node_idx = 0
        result = el._hydrate_node()
        assert result is not None
        assert result.__webcompy_node__ is True

    def test_hydrate_node_falls_back_when_tag_mismatch(self, fake_browser_full):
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
        result = el._hydrate_node()
        assert result is not existing_node
        assert result.__webcompy_node__ is True

    def test_hydrate_node_text_element_adopts(self, fake_browser_full):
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
        result = text_el._hydrate_node()
        assert result is existing_node
        assert text_el._mounted is True


class TestHydrateNodeIdx:
    def test_element_with_children_hydrate_sets_node_idx(self, fake_browser_full):
        from webcompy.signal import Signal

        text_value = Signal("hello")
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        child_prerendered = FakeDOMNode("#text", text_content="hello")
        child_prerendered.__webcompy_prerendered_node__ = True
        parent_node.appendChild(child_prerendered)

        el = Element("div", {}, {}, None, [text_value])
        el._parent = parent
        el._node_idx = 0
        for child in el._children:
            if hasattr(child, "_node_idx"):
                del child._node_idx
        el._hydrate_node()

        assert hasattr(el._children[0], "_node_idx")

    def test_element_with_children_hydrate_re_indexes_correctly(self, fake_browser_full):
        from webcompy.signal import Signal

        text_a = Signal("aaa")
        text_b = Signal("bbb")
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        for text in ("aaa", "bbb"):
            node = FakeDOMNode("#text", text_content=text)
            node.__webcompy_prerendered_node__ = True
            parent_node.appendChild(node)

        el = Element("div", {}, {}, None, [text_a, text_b])
        el._parent = parent
        el._node_idx = 0
        for child in el._children:
            if hasattr(child, "_node_idx"):
                del child._node_idx
        el._hydrate_node()

        assert el._children[0]._node_idx == 0
        assert el._children[1]._node_idx == 1

    def test_dynamic_element_hydrate_sets_node_idx_before_render(self, fake_browser_full):
        from webcompy.elements.types._switch import SwitchElement
        from webcompy.signal import Signal

        cond = Signal(True)
        parent = FakeRootElement("div", {}, {}, None, None)
        parent._node_cache = FakeDOMNode("div")
        parent._mounted = True
        parent_node = parent._get_node()
        inner_node = FakeDOMNode("span")
        inner_node.__webcompy_prerendered_node__ = True
        parent_node.appendChild(inner_node)

        sw = SwitchElement([(cond, lambda: Element("span", {}, {}, None, None))], None)
        sw._parent = parent
        sw._node_idx = 0
        sw._on_set_parent()

        for child in sw._children:
            if hasattr(child, "_node_idx"):
                del child._node_idx

        sw._hydrate_node()

        for child in sw._children:
            assert hasattr(child, "_node_idx"), f"child {child} missing _node_idx after _hydrate_node"


class TestAppConfigHydrate:
    def test_app_config_hydrate_default_true(self):
        config = WebComPyAppConfig()
        assert config.hydrate is True

    def test_app_config_hydrate_false(self):
        config = WebComPyAppConfig(hydrate=False)
        assert config.hydrate is False

    def test_app_config_hydrate_true(self):
        config = WebComPyAppConfig(hydrate=True)
        assert config.hydrate is True


class TestWebComPyAppHydrate:
    def test_app_hydrate_forced_false_in_non_browser_main_with_default_config(self):
        from webcompy.app._app import WebComPyApp
        from webcompy.components._generator import define_component
        from webcompy.elements import raw as html

        @define_component()
        def HydrateRoot1(context):
            return html.DIV({}, "hello")

        app = WebComPyApp(root_component=HydrateRoot1)
        assert app._hydrate is False

    def test_app_hydrate_forced_false_in_non_browser_main_with_explicit_true(self):
        from webcompy.app._app import WebComPyApp
        from webcompy.components._generator import define_component
        from webcompy.elements import raw as html

        @define_component()
        def HydrateRoot2(context):
            return html.DIV({}, "hello")

        config = WebComPyAppConfig(hydrate=True)
        app = WebComPyApp(root_component=HydrateRoot2, config=config)
        assert app._hydrate is False

    def test_app_hydrate_from_config(self):
        from webcompy.app._app import WebComPyApp
        from webcompy.components._generator import define_component
        from webcompy.elements import raw as html

        @define_component()
        def HydrateRoot3(context):
            return html.DIV({}, "hello")

        config = WebComPyAppConfig(hydrate=False)
        app = WebComPyApp(root_component=HydrateRoot3, config=config)
        assert app._hydrate is False

    def test_app_hydrate_evaluates_dynamically_per_render_context(self):
        from typing import ClassVar

        from webcompy.app._app import WebComPyApp
        from webcompy.components._generator import define_component
        from webcompy.elements import raw as html
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_server._context import ServerRenderContext
        from webcompy_testing import FakeBrowserDOMPort

        class _LiveCtx(ServerRenderContext):
            _is_live_client: ClassVar[bool] = True

            def _register_ports(self) -> None:
                super()._register_ports()
                assert self._di_scope is not None
                self._di_scope.provide(DOM_PORT_KEY, FakeBrowserDOMPort())

        @define_component()
        def HydrateRootDynamic(context):
            return html.DIV({}, "hello")

        app_default = WebComPyApp(root_component=HydrateRootDynamic, config=WebComPyAppConfig(hydrate=True))
        assert app_default._hydrate is False

        live_ctx = _LiveCtx(app_default, "/")
        try:
            assert app_default._hydrate is True
            server_ctx = ServerRenderContext(app_default, "/")
            try:
                assert app_default._hydrate is False
            finally:
                server_ctx.dispose()
            assert app_default._hydrate is True
        finally:
            live_ctx.dispose()

        assert app_default._hydrate is False

        app_disabled = WebComPyApp(root_component=HydrateRootDynamic, config=WebComPyAppConfig(hydrate=False))
        live_ctx2 = _LiveCtx(app_disabled, "/")
        try:
            assert app_disabled._hydrate is False
            app_disabled._hydrate = True
            assert app_disabled._hydrate is True
        finally:
            live_ctx2.dispose()
