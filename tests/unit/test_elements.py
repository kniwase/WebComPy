from typing import Protocol
from unittest.mock import MagicMock

import pytest

from webcompy.di._scope import DIScope, _active_di_scope
from webcompy.elements._dom_objs import DOMEvent, DOMNode
from webcompy.elements.generators import (
    repeat,
    switch,
    text,
)
from webcompy.elements.raw import (
    break_line,
    create_element,
    event,
    noderef,
)
from webcompy.elements.types._refference import DomNodeRef
from webcompy.elements.types._text import TextElement
from webcompy.exception import WebComPyException
from webcompy.ports._keys import DOM_PORT_KEY
from webcompy.signal import ReactiveList, Signal
from webcompy_server.ports._dom import ServerDOMPort


class TestTypeAliases:
    def test_dom_node_is_protocol(self):
        assert issubclass(DOMNode, Protocol)

    def test_dom_event_is_protocol(self):
        assert issubclass(DOMEvent, Protocol)


class TestDomNodeRef:
    def test_initial_node_is_none(self):
        ref = DomNodeRef()
        assert ref._node is None

    def test_element_raises_when_not_initialized(self):
        ref = DomNodeRef()
        try:
            _ = ref.element
            raise AssertionError("Should have raised")
        except WebComPyException:
            pass

    def test_init_node_sets_node(self):
        ref = DomNodeRef()

        class FakeNode:
            pass

        node = FakeNode()
        ref.__init_node__(node)
        assert ref._node is node

    def test_reset_node_clears(self):
        ref = DomNodeRef()

        class FakeNode:
            pass

        ref.__init_node__(FakeNode())
        ref.__reset_node__()
        assert ref._node is None


def _make_parent():
    parent = MagicMock()
    parent._get_belonging_component.return_value = ""
    return parent


class TestGenerators:
    def test_event_wraps_with_at_prefix(self):
        ev = event("click")
        assert ev == "@click"

    def test_noderef_is_ref_key(self):
        assert noderef == ":ref"

    def test_create_element_separates_attrs(self):
        ref = DomNodeRef()
        el = create_element(
            "div",
            {"class": "test", "id": "x", "@click": lambda: None, ":ref": ref},
        )
        assert el._attrs == {"class": "test", "id": "x"}
        assert "click" in el._event_handlers
        assert el._ref is ref

    def test_create_element_no_events(self):
        el = create_element("div", {"class": "test"})
        assert el._attrs == {"class": "test"}
        assert el._event_handlers == {}

    def test_text_creates_multiline_text_element(self):
        t = text("hello")
        assert hasattr(t, "_sequence")

    def test_text_creates_plain_text_element(self):
        t = text("hello", enable_multiline=False)
        assert isinstance(t, TextElement)
        assert t._get_text() == "hello"

    def test_text_with_reactive(self):
        r = Signal("world")
        t = text(r, enable_multiline=False)
        assert isinstance(t, TextElement)
        assert t._text is r

    def test_break_line_creates_newline(self):
        from webcompy.elements.types._text import NewLine

        br = break_line()
        assert isinstance(br, NewLine)

    def test_switch_creates_switch_element(self):
        r = Signal(True)
        gen = switch({"case": r, "generator": lambda: text("yes")}, default=lambda: text("no"))
        cases = gen._cases
        assert len(cases) == 1
        assert cases[0][0] is r
        assert gen._default is not None

    def test_repeat_creates_repeat_element(self):
        rl = ReactiveList([1, 2, 3])
        rep = repeat(rl, lambda x: text(str(x)))
        assert rep._sequence is rl


class TestElementRenderHtml:
    async def _render_element_html(self, el):
        port = ServerDOMPort()
        root_node = port.create_element("div")
        root_node.__webcompy_node__ = False
        root_node.__webcompy_prerendered_node__ = True

        class _DummyParent:
            def __init__(self, node):
                self._node = node

            def _get_node(self):
                return self._node

            def _get_belonging_component(self):
                return ""

            def _get_belonging_components(self):
                return ()

            def _re_index_children(self, recursive):
                pass

        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        token = _active_di_scope.set(scope)
        try:
            el._parent = _DummyParent(root_node)
            el._node_idx = 0
            await el._render()
            root_child = root_node.childNodes[0] if root_node.childNodes.length > 0 else None
            if root_child is None:
                return ""
            return port.render_html(root_child)
        finally:
            _active_di_scope.reset(token)

    @pytest.mark.asyncio
    async def test_render_simple_element(self):
        el = create_element("div", {"class": "container"})
        html = await self._render_element_html(el)
        assert "div" in html
        assert "container" in html

    @pytest.mark.asyncio
    async def test_render_with_children(self):
        el = create_element("p", {}, TextElement("hello"))
        html = await self._render_element_html(el)
        assert "hello" in html

    @pytest.mark.asyncio
    async def test_render_boolean_attr(self):
        el = create_element("input", {"disabled": True})
        html = await self._render_element_html(el)
        assert "disabled" in html

    @pytest.mark.asyncio
    async def test_render_false_attr_omitted(self):
        el = create_element("input", {"disabled": False})
        html = await self._render_element_html(el)
        assert "disabled" not in html


class TestElementBookkeepingAndComponentMemoization:
    def test_append_2000_siblings_scales_linearly_without_children_length(self, monkeypatch):
        from webcompy.elements.types._fragment import FragmentElement

        container = create_element("div", {})
        original_prop = type(container)._children_length

        def _forbid_children_length(_self):
            raise AssertionError("_children_length must not be evaluated during _append_child")

        monkeypatch.setattr(type(container), "_children_length", property(_forbid_children_length))
        try:
            expected_idx = 0
            for i in range(2000):
                if i % 50 == 0:
                    child = FragmentElement([])
                    count = 0
                elif i % 37 == 0:
                    child = FragmentElement([TextElement("a"), TextElement("b")])
                    count = 2
                else:
                    child = TextElement(f"item-{i}")
                    count = 1
                container._append_child(child)
                assert child._node_idx == expected_idx
                expected_idx += count
            assert len(container._children) == 2000
        finally:
            monkeypatch.setattr(type(container), "_children_length", original_prop)

    def test_init_children_clears_zero_and_multi_node_dynamic_children(self):
        from webcompy.elements.types._fragment import FragmentElement

        parent = create_element(
            "div",
            {},
            FragmentElement([]),
            FragmentElement([TextElement("a"), TextElement("b"), TextElement("c")]),
            TextElement("tail"),
        )
        assert parent._children_length == 4
        assert len(parent._children) == 3

        parent._init_children([TextElement("replaced")])
        assert len(parent._children) == 1
        assert isinstance(parent._children[0], TextElement)
        assert parent._children[0]._get_text() == "replaced"
        assert parent._children[0]._node_idx == 0

    def test_belonging_component_memoizes_and_invalidates_on_reparent(self):
        from webcompy.elements.types._error_boundary import ErrorBoundaryElement
        from webcompy.elements.types._fragment import FragmentElement

        class _CountingParent:
            def __init__(self, cid: str) -> None:
                self.cid = cid
                self.calls = 0

            def _get_belonging_component(self) -> str:
                self.calls += 1
                return self.cid

        parent_a = _CountingParent("cid-a")
        parent_b = _CountingParent("cid-b")

        leaf = TextElement("leaf")
        assert leaf._get_belonging_component() == ""

        inner = create_element("span", {}, leaf)
        inner._parent = parent_a  # type: ignore[assignment]
        assert leaf._get_belonging_component() == "cid-a"
        assert leaf._get_belonging_component() == "cid-a"
        assert inner._get_processed_attrs()["webcompy-cid-cid-a"] == ""
        assert parent_a.calls == 1

        inner._parent = parent_b  # type: ignore[assignment]
        assert leaf._get_belonging_component() == "cid-b"
        assert inner._get_belonging_component() == "cid-b"
        assert parent_b.calls == 1

        frag_child = create_element("em", {}, "x")
        frag = FragmentElement([frag_child])
        frag._parent = parent_a  # type: ignore[assignment]
        assert frag_child._get_belonging_component() == "cid-a"
        assert frag_child._get_belonging_component() == "cid-a"
        frag._parent = parent_b  # type: ignore[assignment]
        assert frag_child._get_belonging_component() == "cid-b"

        boundary = ErrorBoundaryElement(children=lambda: create_element("p", {}, "ok"), fallback=lambda e, r: None)
        boundary._parent = parent_a  # type: ignore[assignment]
        boundary_child = boundary._generate_boundary_children(boundary._children_generator)[0]
        boundary._children = [boundary_child]
        assert boundary_child._get_belonging_component() == "cid-a"
        boundary._parent = parent_b  # type: ignore[assignment]
        assert boundary_child._get_belonging_component() == "cid-b"


class TestHybridStaticSubtreeElement:
    def _make_multi_spec(self):
        from webcompy.elements.types._static import _StaticChildrenSpec, next_static_spec_id

        return _StaticChildrenSpec(
            spec_id=next_static_spec_id(),
            html_unscoped="<strong>bold</strong><br>tail",
            html_scoped_factory=lambda cid: f'<strong webcompy-cid-{cid}="">bold</strong><br>tail',
            single_text=None,
            plain_text="boldtail",
            subtree_tags=frozenset({"strong"}),
            materialize_children=lambda: [
                create_element("strong", {}, "bold"),
                break_line(),
                "tail",
            ],
        )

    @pytest.mark.asyncio
    async def test_renders_via_dom_port_without_child_allocation_or_trimming(self):
        from webcompy.elements.types._element import Element
        from webcompy_testing import FakeBrowserDOMPort

        spec = self._make_multi_spec()
        port = FakeBrowserDOMPort()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        token = _active_di_scope.set(scope)
        try:
            root_dom = port.create_element("div")
            parent = _make_parent()
            parent._get_node.return_value = root_dom
            parent._get_belonging_component.return_value = "42"

            el = Element._with_static_children("p", {"class": "lead"}, {}, None, spec)
            el._parent = parent
            el._node_idx = 0
            await el._render()

            assert el._static_children is spec
            assert el._children_list == []
            html_out = port.render_html(root_dom)
            assert (
                html_out == '<div><p class="lead" webcompy-cid-42="">'
                '<strong webcompy-cid-42="">bold</strong><br>tail</p></div>'
            )

            children = el._children
            assert len(children) == 3
            assert el._static_children is None
            assert children[0]._mounted is True
            assert children[0]._node_cache is not None
            assert children[0]._node_cache.nodeName == "STRONG"
            assert children[1]._mounted is True
            assert children[2]._mounted is True
        finally:
            _active_di_scope.reset(token)
            scope.dispose()

    @pytest.mark.asyncio
    async def test_fallback_to_materialized_children_when_port_returns_none(self):
        from webcompy.elements.types._element import Element
        from webcompy.ports._dom import DOMPort
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent, VirtualDOMNode

        class _NoBatchPort(DOMPort):
            def __init__(self) -> None:
                self.inner = ServerDOMPort()

            def create_element(self, tag: str):
                return self.inner.create_element(tag)

            def create_text_node(self, text: str):
                return self.inner.create_text_node(text)

            def create_comment(self, data: str):
                return self.inner.create_comment(data)

            def query_selector(self, selector: str):
                return self.inner.query_selector(selector)

            def query_selector_all(self, selector: str, *, root=None):
                return self.inner.query_selector_all(selector, root=root)

            def get_element_by_id(self, element_id: str):
                return None

            def set_title(self, title: str):
                pass

            def add_document_event_listener(self, event_type: str, handler, *, capture: bool = False):
                return lambda: None

            def create_event(self, event_type: str, *, bubbles: bool = False, cancelable: bool = False):
                return VirtualDOMEvent(event_type, bubbles=bubbles, cancelable=cancelable)

        spec = self._make_multi_spec()
        port = _NoBatchPort()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        token = _active_di_scope.set(scope)
        try:
            root_dom = port.create_element("div")
            assert isinstance(root_dom, VirtualDOMNode)
            parent = _make_parent()
            parent._get_node.return_value = root_dom
            parent._get_belonging_component.return_value = "7"

            el = Element._with_static_children("p", {"class": "lead"}, {}, None, spec)
            el._parent = parent
            el._node_idx = 0
            await el._render()

            assert el._static_children is None
            assert len(el._children) == 3
            assert (
                port.inner.render_html(root_dom)
                == '<div><p class="lead" webcompy-cid-7=""><strong webcompy-cid-7="">bold</strong><br>tail</p></div>'
            )
        finally:
            _active_di_scope.reset(token)
            scope.dispose()

    def test_collect_walkers_do_not_materialize_static_subtrees(self):
        from webcompy.elements.types._element import Element
        from webcompy.elements.types._suspense import SuspenseElement
        from webcompy.hydration._collect import _walk_component_async_results, _walk_components

        called = {"n": 0}

        def _fail_if_called():
            called["n"] += 1
            return []

        from webcompy.elements.types._static import _StaticChildrenSpec, next_static_spec_id

        spec = _StaticChildrenSpec(
            spec_id=next_static_spec_id(),
            html_unscoped="<span>hi</span>",
            html_scoped_factory=None,
            single_text=None,
            plain_text="hi",
            subtree_tags=frozenset({"span"}),
            materialize_children=_fail_if_called,
        )
        el = Element._with_static_children("div", {}, {}, None, spec)
        assert list(_walk_components(el)) == []
        assert list(_walk_component_async_results(el)) == []
        s = SuspenseElement(fallback=lambda: create_element("p", {}, "wait"), children=lambda: el)
        assert s._collect_pending_coroutines([el]) == []
        assert called["n"] == 0
        assert el._children_list == []
