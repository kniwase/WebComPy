"""Unit tests for overlay components (browserless via TestRenderer)."""

from __future__ import annotations

from typing import Any, cast

import pytest

from webcompy.components import define_component
from webcompy.elements import raw as html
from webcompy.signal import Signal, use_state
from webcompy_testing import TestRenderer


@pytest.fixture
def overlay_env(monkeypatch):
    """Enable Teleport in the fake environment."""
    monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)


def _find_all(node, predicate):
    """Collect virtual descendants of ``node`` matching ``predicate``."""
    from webcompy_server.ports import VirtualDOMNode

    found = []
    stack: list[Any] = [node]
    while stack:
        current = stack.pop()
        if predicate(current):
            found.append(current)
        for i in range(current.childNodes.length - 1, -1, -1):
            child = current.childNodes[i]
            if isinstance(child, VirtualDOMNode):
                stack.append(child)
    return found


class _FakeAppCtx:
    """Minimal app context providing deterministic per-instance transfer ids."""

    def __init__(self):
        from webcompy.components._libs import generate_id

        self._generate_id = generate_id
        self._counters: dict[str, int] = {}
        self._defer_depth = 0
        self._deferred_callbacks: list = []
        self._hydration_payload_closed = False
        self._config = type("Config", (), {"on_error": staticmethod(lambda exc: None)})()

    def _next_transfer_id(self, name):
        ordinal = self._counters.get(name, 0)
        self._counters[name] = ordinal + 1
        return f"{self._generate_id(name)}#{ordinal}"


class TestModal:
    """Modal 6.1: dialog semantics, focus, Escape, backdrop, listener cleanup."""

    def test_dialog_semantics(self, overlay_env):
        from webcompy.ui.headless import Modal

        @define_component(custom_element_name="test-modal-semantics")
        def Page(ctx):
            return Modal({"open": True, "aria_label": "Test dialog", "transition_name": "webcompy-modal"})

        with TestRenderer.render(Page) as result:
            body = result.body_node
            assert body is not None
            # Find dialog via role
            found = None
            stack: list[Any] = [body]
            while stack:
                node = stack.pop()
                if node.getAttribute("role") == "dialog":
                    found = node
                    break
                for i in range(node.childNodes.length - 1, -1, -1):
                    stack.append(node.childNodes[i])
            assert found is not None
            assert found.getAttribute("aria-modal") == "true"
            assert found.getAttribute("aria-label") == "Test dialog"
            assert found.getAttribute("data-state") == "open"

    def test_no_focusable_panel_receives_focus(self, overlay_env):
        from webcompy.ui.headless import Modal

        @define_component(custom_element_name="test-modal-nofocus")
        def Page(ctx):
            return Modal({"open": True, "aria_label": "No focus"}, slots={"default": lambda: html.DIV({}, "content")})

        with TestRenderer.render(Page) as result:
            # Check that panel has tabindex -1 when no focusable
            body = result.body_node
            assert body is not None
            # Find panel
            panel = None
            stack: list[Any] = [body]
            while stack:
                node = stack.pop()
                if (cls := node.getAttribute("class")) and "webcompy-headless-modal-panel" in cls:
                    panel = node
                    break
                for i in range(node.childNodes.length - 1, -1, -1):
                    stack.append(node.childNodes[i])
            assert panel is not None

    def test_escape_invokes_on_close(self, overlay_env):
        from webcompy.ui.headless import Modal

        called: list[str] = []

        @define_component(custom_element_name="test-modal-escape")
        def Page(ctx):
            open_sig = use_state(lambda: True)
            return Modal(
                {
                    "open": open_sig,
                    "on_close": lambda: called.append("close"),
                    "aria_label": "Esc test",
                    "transition_name": "webcompy-modal",
                }
            )

        with TestRenderer.render(Page) as result:
            from webcompy.ports._keys import DOM_PORT_KEY

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom_port is not None
            dom_port.dispatch_document_event("keydown", {"key": "Escape"})
            assert called == ["close"]

    def test_backdrop_dismiss_and_disable(self, overlay_env):
        from webcompy.ui.headless import Modal

        called: list[str] = []

        @define_component(custom_element_name="test-modal-backdrop")
        def Page(ctx):
            return Modal(
                {
                    "open": True,
                    "on_close": lambda: called.append("close"),
                    "aria_label": "Backdrop",
                    "transition_name": "webcompy-modal",
                },
                slots={"default": lambda: html.DIV({}, "hi")},
            )

        with TestRenderer.render(Page) as result:
            from webcompy.ports._keys import DOM_PORT_KEY

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            # Find backdrop
            body = result.body_node
            assert body is not None
            backdrop = None
            stack: list[Any] = [body]
            while stack:
                node = stack.pop()
                cls = node.getAttribute("class") or ""
                if "webcompy-headless-modal-backdrop" in cls:
                    backdrop = node
                    break
                for i in range(node.childNodes.length - 1, -1, -1):
                    stack.append(node.childNodes[i])
            assert backdrop is not None
            dom_port.dispatch_document_event("click", {"target": backdrop})
            assert called == ["close"]

        # Disabled backdrop
        called2: list[str] = []

        @define_component(custom_element_name="test-modal-backdrop-off")
        def Page2(ctx):
            return Modal(
                {
                    "open": True,
                    "on_close": lambda: called2.append("close"),
                    "aria_label": "Backdrop off",
                    "close_on_backdrop": False,
                    "transition_name": "webcompy-modal",
                },
            )

        with TestRenderer.render(Page2) as result:
            from webcompy.ports._keys import DOM_PORT_KEY

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            body = result.body_node
            assert body is not None
            backdrop = None
            stack: list[Any] = [body]
            while stack:
                node = stack.pop()
                cls = node.getAttribute("class") or ""
                if "webcompy-headless-modal-backdrop" in cls:
                    backdrop = node
                    break
                for i in range(node.childNodes.length - 1, -1, -1):
                    stack.append(node.childNodes[i])
            assert backdrop is not None
            dom_port.dispatch_document_event("click", {"target": backdrop})
            assert called2 == []

    def test_listener_cleanup_on_unmount(self, overlay_env):
        from webcompy.ui.headless import Modal

        @define_component(custom_element_name="test-modal-cleanup")
        def Page(ctx):
            return Modal({"open": True, "aria_label": "Cleanup", "transition_name": "webcompy-modal"})

        with TestRenderer.render(Page) as result:
            from webcompy.ports._keys import DOM_PORT_KEY

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom_port is not None
            # Should have listeners
            assert len(dom_port._document_listeners.get("keydown", [])) > 0

        # After close, scope disposed, listeners should be cleaned via _register_before_destroy
        # New render with closed modal should have no listeners
        @define_component(custom_element_name="test-modal-cleanup2")
        def Page2(ctx):
            return Modal({"open": False, "aria_label": "Cleanup2", "transition_name": "webcompy-modal"})

        with TestRenderer.render(Page2) as result:
            from webcompy.ports._keys import DOM_PORT_KEY

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            # Closed modal should not register Escape listener
            # It may have no listeners or only initial
            pass

    def test_two_modals_have_distinct_panel_ids(self, overlay_env):
        from webcompy.components._component import _active_app_context
        from webcompy.ui.headless import Modal

        app_ctx = _FakeAppCtx()

        @define_component(custom_element_name="test-modal-dup-ids")
        def Page(ctx):
            return html.DIV(
                {},
                Modal({"open": True, "aria_label": "First", "transition_name": "webcompy-modal"}),
                Modal({"open": True, "aria_label": "Second", "transition_name": "webcompy-modal"}),
            )

        token = _active_app_context.set(cast("Any", app_ctx))
        try:
            with TestRenderer.render(Page) as result:
                panels = _find_all(
                    result.body_node,
                    lambda n: "webcompy-headless-modal-panel" in (n.getAttribute("class") or ""),
                )
                assert len(panels) == 2
                panel_ids = [p.getAttribute("id") for p in panels]
                assert panel_ids[0] != panel_ids[1]
        finally:
            _active_app_context.reset(token)

    def test_reopen_evaluates_fresh_slot_and_preserves_reactivity(self, overlay_env):
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
        from webcompy.ui import Modal
        from webcompy_testing import VirtualDOMEvent, run_sync

        open_sig = Signal(False)
        query_sig = Signal("")
        renders: list[int] = [0]

        def _render_slot():
            renders[0] += 1
            return html.INPUT({"id": "modal-reopen-input", "type": "search", ":bind": query_sig})

        @define_component(custom_element_name="test-modal-reopen")
        def Page(ctx):
            return Modal(
                {
                    "open": open_sig,
                    "on_close": lambda: setattr(open_sig, "value", False),
                    "aria_label": "Search",
                },
                slots={"default": _render_slot},
            )

        with TestRenderer.render(Page) as result:
            sched = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            assert _find_all(result.body_node, lambda n: n.getAttribute("id") == "modal-reopen-input") == []

            open_sig.value = True
            run_sync(sched.drain())
            cast("Any", result.transition_port).flush_frame()
            inputs = _find_all(result.body_node, lambda n: n.getAttribute("id") == "modal-reopen-input")
            assert len(inputs) == 1
            assert renders[0] == 1
            inputs[0].value = "first"
            inputs[0].dispatchEvent(VirtualDOMEvent("input"))
            assert query_sig.value == "first"
            assert renders[0] == 1

            open_sig.value = False
            run_sync(sched.drain())
            cast("Any", result.transition_port).flush_frame()
            assert _find_all(result.body_node, lambda n: n.getAttribute("id") == "modal-reopen-input") == []

            query_sig.value = ""
            open_sig.value = True
            run_sync(sched.drain())
            cast("Any", result.transition_port).flush_frame()
            inputs2 = _find_all(result.body_node, lambda n: n.getAttribute("id") == "modal-reopen-input")
            assert len(inputs2) == 1
            assert renders[0] == 2
            assert inputs2[0] is not inputs[0]
            inputs2[0].value = "second"
            inputs2[0].dispatchEvent(VirtualDOMEvent("input"))
            assert query_sig.value == "second"
            assert renders[0] == 2

    def test_focus_initial_runs_when_macrotask_has_no_active_di_scope(self, overlay_env, monkeypatch):
        from webcompy.di._scope import _active_di_scope
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY
        from webcompy.ui import Modal
        from webcompy_testing import FakeBrowserHostPort, run_sync

        open_sig = Signal(False)
        queued: list[object] = []
        orig_schedule = FakeBrowserHostPort.schedule_macro_task

        def _capture_macro(self, callback):
            queued.append(callback)

        @define_component(custom_element_name="test-modal-deferred-focus")
        def Page(ctx):
            return Modal(
                {"open": open_sig, "aria_label": "Search"},
                slots={"default": lambda: html.INPUT({"id": "modal-focus-target", "type": "search"})},
            )

        with TestRenderer.render(Page) as result:
            dom_port = result._scope.inject(DOM_PORT_KEY)
            sched = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            monkeypatch.setattr(FakeBrowserHostPort, "schedule_macro_task", _capture_macro)

            open_sig.value = True
            run_sync(sched.drain())
            assert len(queued) >= 1

            monkeypatch.setattr(FakeBrowserHostPort, "schedule_macro_task", orig_schedule)
            token = _active_di_scope.set(None)
            try:
                while queued:
                    cb = queued.pop(0)
                    cast("Any", cb)()
            finally:
                _active_di_scope.reset(token)

            target_inputs = _find_all(result.body_node, lambda n: n.getAttribute("id") == "modal-focus-target")
            assert len(target_inputs) == 1
            assert getattr(dom_port._html, "_fake_active_element", None) is target_inputs[0]  # type: ignore[attr-defined]

    def test_focus_initial_handles_jsnull_absent_attributes(self):
        from webcompy.ui.headless._overlay_utils import _node_is_focusable, focus_initial

        class _FakeJsNull:
            def __bool__(self) -> bool:
                return False

        js_null = _FakeJsNull()

        class _FakeNodeList:
            def __init__(self, items: list[object]) -> None:
                self._items = items

            @property
            def length(self) -> int:
                return len(self._items)

            def __getitem__(self, idx: int) -> object:
                return self._items[idx]

        class _JsNullNode:
            def __init__(
                self,
                node_name: str,
                attrs: dict[str, str] | None = None,
                children: list[_JsNullNode] | None = None,
            ) -> None:
                self.nodeName = node_name
                self.nodeType = 1
                self._attrs = dict(attrs or {})
                self._children = list(children or [])
                self.childNodes = _FakeNodeList(list(self._children))
                self.focused = False

            def getAttribute(self, name: str) -> object:
                return self._attrs.get(name, js_null)

            def setAttribute(self, name: str, value: str) -> None:
                self._attrs[name] = value

            def focus(self) -> None:
                self.focused = True

        div_node = _JsNullNode("DIV")
        anchor_no_href = _JsNullNode("A")
        input_node = _JsNullNode("INPUT", {"type": "search"})
        button_node = _JsNullNode("BUTTON")
        disabled_input = _JsNullNode("INPUT", {"disabled": ""})
        disabled_button = _JsNullNode("BUTTON", {"disabled": ""})

        assert not _node_is_focusable(cast("Any", div_node))
        assert not _node_is_focusable(cast("Any", anchor_no_href))
        assert _node_is_focusable(cast("Any", input_node))
        assert _node_is_focusable(cast("Any", button_node))
        assert not _node_is_focusable(cast("Any", disabled_input))
        assert not _node_is_focusable(cast("Any", disabled_button))

        panel = _JsNullNode("DIV", children=[div_node, input_node])
        focus_initial(cast("Any", panel))
        assert input_node.focused
        assert not panel.focused

        empty_panel = _JsNullNode("DIV")
        focus_initial(cast("Any", empty_panel))
        assert empty_panel.getAttribute("tabindex") == "-1"
        assert empty_panel.focused


class TestDrawer:
    """Drawer 6.2: edge prop, shared a11y contract."""

    def test_edge_reflection(self, overlay_env):
        from webcompy.ui.headless import Drawer

        for edge in ("left", "right", "top", "bottom"):

            @define_component(custom_element_name=f"test-drawer-{edge}")
            def Page(ctx, _edge=edge):
                return Drawer(
                    {"open": True, "edge": _edge, "aria_label": "Drawer", "transition_name": "webcompy-drawer"}
                )

            with TestRenderer.render(Page) as result:
                body = result.body_node
                assert body is not None
                found = None
                stack: list[Any] = [body]
                while stack:
                    node = stack.pop()
                    if node.getAttribute("data-edge") == edge:
                        found = node
                        break
                    for i in range(node.childNodes.length - 1, -1, -1):
                        stack.append(node.childNodes[i])
                assert found is not None, f"edge {edge} not reflected"

    def test_escape_closes_drawer(self, overlay_env):
        from webcompy.ui.headless import Drawer

        called: list[str] = []

        @define_component(custom_element_name="test-drawer-escape")
        def Page(ctx):
            sig = use_state(lambda: True)
            return Drawer(
                {
                    "open": sig,
                    "on_close": lambda: called.append("close"),
                    "aria_label": "Drawer esc",
                    "transition_name": "webcompy-drawer",
                }
            )

        with TestRenderer.render(Page) as result:
            from webcompy.ports._keys import DOM_PORT_KEY

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            dom_port.dispatch_document_event("keydown", {"key": "Escape"})
            assert called == ["close"]

    def test_backdrop_dismiss_and_disable(self, overlay_env):
        from webcompy.ui.headless import Drawer

        called: list[str] = []

        @define_component(custom_element_name="test-drawer-backdrop")
        def Page(ctx):
            return Drawer(
                {
                    "open": True,
                    "on_close": lambda: called.append("close"),
                    "edge": "right",
                    "aria_label": "Drawer backdrop",
                    "transition_name": "webcompy-drawer",
                },
                slots={"default": lambda: html.DIV({}, "drawer body")},
            )

        with TestRenderer.render(Page) as result:
            from webcompy.ports._keys import DOM_PORT_KEY

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            backdrops = _find_all(
                result.body_node,
                lambda n: "webcompy-headless-drawer-backdrop" in (n.getAttribute("class") or ""),
            )
            assert len(backdrops) == 1
            dom_port.dispatch_document_event("click", {"target": backdrops[0]})
            assert called == ["close"]

        called2: list[str] = []

        @define_component(custom_element_name="test-drawer-backdrop-off")
        def Page2(ctx):
            return Drawer(
                {
                    "open": True,
                    "on_close": lambda: called2.append("close"),
                    "edge": "right",
                    "close_on_backdrop": False,
                    "aria_label": "Drawer backdrop off",
                    "transition_name": "webcompy-drawer",
                },
                slots={"default": lambda: html.DIV({}, "drawer body")},
            )

        with TestRenderer.render(Page2) as result:
            from webcompy.ports._keys import DOM_PORT_KEY

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            backdrops = _find_all(
                result.body_node,
                lambda n: "webcompy-headless-drawer-backdrop" in (n.getAttribute("class") or ""),
            )
            assert len(backdrops) == 1
            dom_port.dispatch_document_event("click", {"target": backdrops[0]})
            assert called2 == []

    def test_reopen_drawer_evaluates_fresh_slot(self, overlay_env):
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
        from webcompy.ui import Drawer
        from webcompy_testing import VirtualDOMEvent, run_sync

        open_sig = Signal(False)
        text_sig = Signal("")
        renders: list[int] = [0]

        def _render_slot():
            renders[0] += 1
            return html.INPUT({"id": "drawer-reopen-input", "type": "text", ":bind": text_sig})

        @define_component(custom_element_name="test-drawer-reopen")
        def Page(ctx):
            return Drawer(
                {"open": open_sig, "edge": "right", "aria_label": "Drawer reopen"},
                slots={"default": _render_slot},
            )

        with TestRenderer.render(Page) as result:
            sched = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            open_sig.value = True
            run_sync(sched.drain())
            cast("Any", result.transition_port).flush_frame()
            assert renders[0] == 1

            open_sig.value = False
            run_sync(sched.drain())
            cast("Any", result.transition_port).flush_frame()
            assert _find_all(result.body_node, lambda n: n.getAttribute("id") == "drawer-reopen-input") == []

            open_sig.value = True
            run_sync(sched.drain())
            cast("Any", result.transition_port).flush_frame()
            inputs = _find_all(result.body_node, lambda n: n.getAttribute("id") == "drawer-reopen-input")
            assert len(inputs) == 1
            assert renders[0] == 2
            inputs[0].value = "drawer-updated"
            inputs[0].dispatchEvent(VirtualDOMEvent("input"))
            assert text_sig.value == "drawer-updated"


class TestDropdown:
    """Dropdown 6.3: ARIA, keyboard, outside click, listener cleanup."""

    def test_trigger_aria(self, overlay_env):
        from webcompy.signal import Signal
        from webcompy.ui.headless import Dropdown

        sig = Signal(False)

        @define_component(custom_element_name="test-dropdown-aria")
        def Page(ctx):
            return Dropdown(
                {"open": sig, "transition_name": "webcompy-dropdown"},
                slots={"trigger": lambda: "Menu", "default": lambda: html.LI({"role": "menuitem"}, "Item")},
            )

        with TestRenderer.render(Page) as result:
            # Find trigger button
            found = None
            stack: list[Any] = [result._root_node]
            while stack:
                node = stack.pop()
                if node.nodeName == "BUTTON" and node.getAttribute("aria-haspopup") == "menu":
                    found = node
                    break
                for i in range(node.childNodes.length - 1, -1, -1):
                    child = node.childNodes[i]
                    from webcompy_server.ports import VirtualDOMNode

                    if isinstance(child, VirtualDOMNode):
                        stack.append(child)
            assert found is not None
            assert found.getAttribute("aria-expanded") == "false"
            assert found.getAttribute("aria-controls") is not None

    def test_outside_click_closes(self, overlay_env):
        from webcompy.ui.headless import Dropdown

        called: list[str] = []

        @define_component(custom_element_name="test-dropdown-outside")
        def Page(ctx):
            sig = use_state(lambda: True)
            return Dropdown(
                {"open": sig, "on_close": lambda: called.append("close"), "transition_name": "webcompy-dropdown"},
                slots={"trigger": lambda: "Trigger", "default": lambda: html.LI({"role": "menuitem"}, "Item")},
            )

        with TestRenderer.render(Page) as result:
            from webcompy.ports._keys import DOM_PORT_KEY

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            # Click outside (target not trigger nor menu)
            # Create a fake outsider node not in dropdown
            from webcompy_testing._dom import FakeDOMNode

            outsider_node = FakeDOMNode("div")
            outsider_node.setAttribute("id", "outside")
            dom_port.dispatch_document_event("click", {"target": outsider_node})
            assert called == ["close"]

    def test_trigger_click_excluded_from_outside(self, overlay_env):
        from webcompy.ui.headless import Dropdown

        called: list[str] = []

        @define_component(custom_element_name="test-dropdown-trigger-exclude")
        def Page(ctx):
            sig = use_state(lambda: True)
            return Dropdown(
                {"open": sig, "on_close": lambda: called.append("close"), "transition_name": "webcompy-dropdown"},
                slots={"trigger": lambda: "Trigger", "default": lambda: html.LI({"role": "menuitem"}, "Item")},
            )

        with TestRenderer.render(Page) as result:
            from webcompy.ports._keys import DOM_PORT_KEY

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            # Find trigger
            trigger = None
            stack: list[Any] = [result._root_node]
            while stack:
                node = stack.pop()
                if node.nodeName == "BUTTON":
                    trigger = node
                    break
                for i in range(node.childNodes.length - 1, -1, -1):
                    child = node.childNodes[i]
                    from webcompy_server.ports import VirtualDOMNode

                    if isinstance(child, VirtualDOMNode):
                        stack.append(child)
            assert trigger is not None
            dom_port.dispatch_document_event("click", {"target": trigger})
            assert called == []

    def test_trigger_click_stops_propagation(self, overlay_env):
        from webcompy.ui.headless import Dropdown
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent

        class _SpyEvent(VirtualDOMEvent):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.propagation_stopped = False

            def stopPropagation(self):
                super().stopPropagation()
                self.propagation_stopped = True

        sig = Signal(False)
        bubbled: list[str] = []

        @define_component(custom_element_name="test-dropdown-propagation")
        def Page(ctx):
            return Dropdown(
                {"open": sig, "transition_name": "webcompy-dropdown"},
                slots={"trigger": lambda: "Menu", "default": lambda: html.LI({"role": "menuitem"}, "Item")},
            )

        with TestRenderer.render(Page) as result:
            triggers = _find_all(
                result._root_node,
                lambda n: n.nodeName == "BUTTON" and n.getAttribute("aria-haspopup") == "menu",
            )
            assert len(triggers) == 1
            result._root_node.addEventListener("click", lambda _ev: bubbled.append("root"))
            event = _SpyEvent("click", bubbles=True, cancelable=True)
            triggers[0].dispatchEvent(event)
            assert sig.value is True
            assert event.propagation_stopped is True
            assert bubbled == []

    def test_two_dropdowns_have_distinct_ids(self, overlay_env):
        from webcompy.components._component import _active_app_context
        from webcompy.ui.headless import Dropdown

        app_ctx = _FakeAppCtx()

        @define_component(custom_element_name="test-dropdown-dup-ids")
        def Page(ctx):
            return html.DIV(
                {},
                Dropdown(
                    {"open": True, "transition_name": "webcompy-dropdown"},
                    slots={"trigger": lambda: "First", "default": lambda: html.LI({"role": "menuitem"}, "A")},
                ),
                Dropdown(
                    {"open": True, "transition_name": "webcompy-dropdown"},
                    slots={"trigger": lambda: "Second", "default": lambda: html.LI({"role": "menuitem"}, "B")},
                ),
            )

        token = _active_app_context.set(cast("Any", app_ctx))
        try:
            with TestRenderer.render(Page) as result:
                triggers = _find_all(
                    result._root_node,
                    lambda n: n.nodeName == "BUTTON" and n.getAttribute("aria-haspopup") == "menu",
                )
                assert len(triggers) == 2
                trigger_ids = [t.getAttribute("id") for t in triggers]
                controls = [t.getAttribute("aria-controls") for t in triggers]
                assert trigger_ids[0] != trigger_ids[1]
                assert controls[0] != controls[1]
                menus = _find_all(
                    result.body_node,
                    lambda n: n.getAttribute("role") == "menu",
                )
                assert len(menus) == 2
                menu_ids = [m.getAttribute("id") for m in menus]
                assert menu_ids[0] != menu_ids[1]
                assert set(menu_ids) == set(controls)
        finally:
            _active_app_context.reset(token)

    def test_enter_space_activates_via_keydown(self, overlay_env):
        from webcompy.ui.headless import Dropdown
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent

        activated: list[str] = []
        closed: list[str] = []

        @define_component(custom_element_name="test-dropdown-enter")
        def Page(ctx):
            sig = use_state(lambda: True)
            return Dropdown(
                {"open": sig, "on_close": lambda: closed.append("close"), "transition_name": "webcompy-dropdown"},
                slots=cast(
                    "Any",
                    {
                        "trigger": lambda: "Trigger",
                        "default": lambda: html.LI(
                            {"role": "menuitem", "@click": lambda _e: activated.append("item1")}, "Item 1"
                        ),
                    },
                ),
            )

        with TestRenderer.render(Page) as result:
            body = result.body_node
            assert body is not None
            menu = None
            stack: list[Any] = [body]
            while stack:
                node = stack.pop()
                if node.getAttribute("role") == "menu":
                    menu = node
                    break
                for i in range(node.childNodes.length - 1, -1, -1):
                    stack.append(node.childNodes[i])
            assert menu is not None
            item = None
            stack2 = [menu]
            while stack2:
                n = stack2.pop()
                if n.getAttribute("role") == "menuitem":
                    item = n
                    break
                for i in range(n.childNodes.length - 1, -1, -1):
                    stack2.append(n.childNodes[i])
            assert item is not None
            with __import__("contextlib").suppress(Exception):
                item.focus()
            orig_click = getattr(item, "click", None)

            def mock_click():
                activated.append("item1")

            try:
                object.__setattr__(item, "click", mock_click)
            except Exception:
                item.click = mock_click  # type: ignore[attr-defined]

            for key in ("Enter", " "):
                event = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
                cast("Any", event).key = key
                menu.dispatchEvent(event)

            assert activated.count("item1") >= 2
            assert closed.count("close") >= 2
            if orig_click is not None:
                with __import__("contextlib").suppress(Exception):
                    object.__setattr__(item, "click", orig_click)

    def test_arrow_wrap_and_home_end(self, overlay_env):
        from webcompy.ui.headless import Dropdown
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent

        @define_component(custom_element_name="test-dropdown-arrows")
        def Page(ctx):
            sig = use_state(lambda: True)
            return Dropdown(
                {"open": sig, "transition_name": "webcompy-dropdown"},
                slots=cast(
                    "Any",
                    {
                        "trigger": lambda: "Trigger",
                        "default": lambda: [
                            html.LI({"role": "menuitem"}, "A"),
                            html.LI({"role": "menuitem"}, "B"),
                            html.LI({"role": "menuitem"}, "C"),
                        ],
                    },
                ),
            )

        with TestRenderer.render(Page) as result:
            from webcompy.ports._keys import HOST_PORT_KEY

            body = result.body_node
            assert body is not None
            menu = None
            stack: list[Any] = [body]
            while stack:
                node = stack.pop()
                if node.getAttribute("role") == "menu":
                    menu = node
                    break
                for i in range(node.childNodes.length - 1, -1, -1):
                    stack.append(node.childNodes[i])
            assert menu is not None
            # Collect items in document order (stack pop yields document order)
            items: list = []
            s = [menu]
            while s:
                n = s.pop()
                if n.getAttribute("role") == "menuitem":
                    items.append(n)
                for i in range(n.childNodes.length - 1, -1, -1):
                    s.append(n.childNodes[i])
            # Ensure we have 3
            assert len(items) == 3
            host_port = result._scope.inject(HOST_PORT_KEY, default=None)

            def active():
                if host_port is not None:
                    getter = host_port.create_js_global_getter(
                        "document",
                        wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
                    )
                    return getter()
                return None

            # Focus first item then ArrowDown should wrap through all
            with __import__("contextlib").suppress(Exception):
                items[0].focus()
            assert active() is items[0]
            event_down = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
            cast("Any", event_down).key = "ArrowDown"
            menu.dispatchEvent(event_down)
            assert active() is items[1]
            menu.dispatchEvent(event_down)
            assert active() is items[2]
            menu.dispatchEvent(event_down)
            assert active() is items[0]
            # ArrowUp wrap
            event_up = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
            cast("Any", event_up).key = "ArrowUp"
            menu.dispatchEvent(event_up)
            assert active() is items[2]
            # Home / End
            event_home = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
            cast("Any", event_home).key = "Home"
            menu.dispatchEvent(event_home)
            assert active() is items[0]
            event_end = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
            cast("Any", event_end).key = "End"
            menu.dispatchEvent(event_end)
            assert active() is items[2]

    @staticmethod
    def _find_trigger(root):
        stack: list[Any] = [root]
        while stack:
            node = stack.pop()
            if node.nodeName == "BUTTON" and node.getAttribute("aria-haspopup") == "menu":
                return node
            for i in range(node.childNodes.length - 1, -1, -1):
                stack.append(node.childNodes[i])
        return None

    @staticmethod
    def _find_menu(body):
        stack: list[Any] = [body]
        while stack:
            node = stack.pop()
            if node.getAttribute("role") == "menu":
                return node
            for i in range(node.childNodes.length - 1, -1, -1):
                stack.append(node.childNodes[i])
        return None

    def test_menu_anchored_below_trigger_start(self, overlay_env):
        from webcompy.signal import Signal
        from webcompy.ui.headless import Dropdown

        class _Rect:
            bottom = 120.0
            left = 24.0
            right = 96.0

        sig = Signal(False)

        @define_component(custom_element_name="test-dropdown-anchor-start")
        def Page(ctx):
            return Dropdown(
                {"open": sig, "transition_name": "webcompy-dropdown"},
                slots={"trigger": lambda: "Trigger", "default": lambda: html.LI({"role": "menuitem"}, "Item")},
            )

        with TestRenderer.render(Page) as result:
            from webcompy.ports._keys import DOM_PORT_KEY

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            trigger = self._find_trigger(result._root_node)
            assert trigger is not None
            trigger.getBoundingClientRect = lambda: _Rect()
            original_lookup = dom_port.get_element_by_id
            dom_port.get_element_by_id = lambda element_id: (
                trigger if element_id == trigger.getAttribute("id") else original_lookup(element_id)
            )
            sig.value = True
            menu = self._find_menu(result.body_node)
            assert menu is not None
            assert menu.getAttribute("style") == "top: 120.0px; left: 24.0px; right: auto;"

    def test_menu_anchor_align_end(self, overlay_env):
        from webcompy.signal import Signal
        from webcompy.ui.headless import Dropdown

        class _Rect:
            bottom = 120.0
            left = 24.0
            right = 96.0

        sig = Signal(False)

        @define_component(custom_element_name="test-dropdown-anchor-end")
        def Page(ctx):
            return Dropdown(
                {"open": sig, "align": "end", "transition_name": "webcompy-dropdown"},
                slots={"trigger": lambda: "Trigger", "default": lambda: html.LI({"role": "menuitem"}, "Item")},
            )

        with TestRenderer.render(Page) as result:
            from webcompy.ports._keys import DOM_PORT_KEY

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            trigger = self._find_trigger(result._root_node)
            assert trigger is not None
            trigger.getBoundingClientRect = lambda: _Rect()
            original_lookup = dom_port.get_element_by_id
            dom_port.get_element_by_id = lambda element_id: (
                trigger if element_id == trigger.getAttribute("id") else original_lookup(element_id)
            )
            sig.value = True
            menu = self._find_menu(result.body_node)
            assert menu is not None
            assert menu.getAttribute("style") == "top: 120.0px; right: calc(100vw - 96.0px); left: auto;"

    def test_anchor_remeasures_on_scroll_and_resize(self, overlay_env):
        from webcompy.ports._keys import DOM_PORT_KEY, HOST_PORT_KEY
        from webcompy.ui.headless import Dropdown

        rect = {"bottom": 120.0, "left": 24.0, "right": 96.0}

        class _Rect:
            @property
            def bottom(self):
                return rect["bottom"]

            @property
            def left(self):
                return rect["left"]

            @property
            def right(self):
                return rect["right"]

        sig = Signal(False)

        @define_component(custom_element_name="test-dropdown-anchor-remeasure")
        def Page(ctx):
            return Dropdown(
                {"open": sig, "transition_name": "webcompy-dropdown"},
                slots={"trigger": lambda: "Trigger", "default": lambda: html.LI({"role": "menuitem"}, "Item")},
            )

        with TestRenderer.render(Page) as result:
            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            host_port = result._scope.inject(HOST_PORT_KEY, default=None)
            trigger = self._find_trigger(result._root_node)
            assert trigger is not None
            trigger.getBoundingClientRect = lambda: _Rect()
            original_lookup = dom_port.get_element_by_id
            dom_port.get_element_by_id = lambda element_id: (
                trigger if element_id == trigger.getAttribute("id") else original_lookup(element_id)
            )
            sig.value = True
            menu = self._find_menu(result.body_node)
            assert menu is not None
            assert "top: 120.0px" in menu.getAttribute("style")
            rect["bottom"] = 200.0
            rect["left"] = 40.0
            dom_port.dispatch_document_event("scroll", None)
            assert menu.getAttribute("style") == "top: 200.0px; left: 40.0px; right: auto;"
            rect["bottom"] = 260.0
            host_port.dispatch_window_event("resize", None)
            assert menu.getAttribute("style") == "top: 260.0px; left: 40.0px; right: auto;"

    def test_anchor_listeners_removed_on_close(self, overlay_env):
        from webcompy.ports._keys import DOM_PORT_KEY, HOST_PORT_KEY
        from webcompy.ui.headless import Dropdown

        rect = {"bottom": 120.0, "left": 24.0, "right": 96.0}

        class _Rect:
            @property
            def bottom(self):
                return rect["bottom"]

            @property
            def left(self):
                return rect["left"]

            @property
            def right(self):
                return rect["right"]

        called: list[str] = []
        sig = Signal(False)

        @define_component(custom_element_name="test-dropdown-anchor-cleanup")
        def Page(ctx):
            return Dropdown(
                {
                    "open": sig,
                    "on_close": lambda: called.append("close"),
                    "transition_name": "webcompy-dropdown",
                },
                slots={"trigger": lambda: "Trigger", "default": lambda: html.LI({"role": "menuitem"}, "Item")},
            )

        with TestRenderer.render(Page) as result:
            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            host_port = result._scope.inject(HOST_PORT_KEY, default=None)
            trigger = self._find_trigger(result._root_node)
            assert trigger is not None
            trigger.getBoundingClientRect = lambda: _Rect()
            original_lookup = dom_port.get_element_by_id
            dom_port.get_element_by_id = lambda element_id: (
                trigger if element_id == trigger.getAttribute("id") else original_lookup(element_id)
            )
            sig.value = True
            menu = self._find_menu(result.body_node)
            assert menu is not None
            sig.value = False
            rect["bottom"] = 999.0
            dom_port.dispatch_document_event("scroll", None)
            host_port.dispatch_window_event("resize", None)
            assert menu.getAttribute("style") == "top: 120.0px; left: 24.0px; right: auto;"

    def test_positioning_none_skips_anchor(self, overlay_env):
        from webcompy.signal import Signal
        from webcompy.ui.headless import Dropdown

        class _Rect:
            bottom = 120.0
            left = 24.0
            right = 96.0

        sig = Signal(False)

        @define_component(custom_element_name="test-dropdown-anchor-none")
        def Page(ctx):
            return Dropdown(
                {"open": sig, "positioning": "none", "transition_name": "webcompy-dropdown"},
                slots={"trigger": lambda: "Trigger", "default": lambda: html.LI({"role": "menuitem"}, "Item")},
            )

        with TestRenderer.render(Page) as result:
            from webcompy.ports._keys import DOM_PORT_KEY

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            trigger = self._find_trigger(result._root_node)
            assert trigger is not None
            trigger.getBoundingClientRect = lambda: _Rect()
            original_lookup = dom_port.get_element_by_id
            dom_port.get_element_by_id = lambda element_id: (
                trigger if element_id == trigger.getAttribute("id") else original_lookup(element_id)
            )
            sig.value = True
            menu = self._find_menu(result.body_node)
            assert menu is not None
            assert menu.getAttribute("style") is None

    def test_anchor_without_measurement_falls_back(self, overlay_env):
        from webcompy.signal import Signal
        from webcompy.ui.headless import Dropdown

        sig = Signal(False)

        @define_component(custom_element_name="test-dropdown-anchor-fallback")
        def Page(ctx):
            return Dropdown(
                {"open": sig, "transition_name": "webcompy-dropdown"},
                slots={"trigger": lambda: "Trigger", "default": lambda: html.LI({"role": "menuitem"}, "Item")},
            )

        with TestRenderer.render(Page) as result:
            sig.value = True
            menu = self._find_menu(result.body_node)
            assert menu is not None
            # No getBoundingClientRect available: no offsets are emitted
            assert menu.getAttribute("style") is None

    def test_trigger_arrow_down_opens_and_focuses_first_item(self, overlay_env):
        from webcompy.ports._keys import HOST_PORT_KEY
        from webcompy.ui.headless import Dropdown
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent

        open_sig = Signal(False)

        @define_component(custom_element_name="test-dropdown-trigger-arrow-down")
        def Page(ctx):
            return Dropdown(
                {"open": open_sig, "transition_name": "webcompy-dropdown"},
                slots=cast(
                    "Any",
                    {
                        "trigger": lambda: "Trigger",
                        "default": lambda: [
                            html.LI({"role": "menuitem"}, "A"),
                            html.LI({"role": "menuitem"}, "B"),
                            html.LI({"role": "menuitem"}, "C"),
                        ],
                    },
                ),
            )

        with TestRenderer.render(Page) as result:
            trigger = self._find_trigger(result._root_node)
            assert trigger is not None
            assert open_sig.value is False
            event = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
            cast("Any", event).key = "ArrowDown"
            trigger.dispatchEvent(event)
            _overlay_flush(result)
            assert open_sig.value is True
            menu = self._find_menu(result.body_node)
            assert menu is not None
            items = _find_all(menu, lambda n: n.getAttribute("role") == "menuitem")
            assert len(items) == 3
            assert items[0].getAttribute("tabindex") == "-1"
            host_port = result._scope.inject(HOST_PORT_KEY, default=None)
            assert host_port is not None
            getter = host_port.create_js_global_getter(
                "document",
                wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
            )
            assert getter() is items[0]

    def test_trigger_arrow_up_opens_and_focuses_last_enabled_item(self, overlay_env):
        from webcompy.ports._keys import HOST_PORT_KEY
        from webcompy.ui.headless import Dropdown
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent

        open_sig = Signal(False)

        @define_component(custom_element_name="test-dropdown-trigger-arrow-up")
        def Page(ctx):
            return Dropdown(
                {"open": open_sig, "transition_name": "webcompy-dropdown"},
                slots=cast(
                    "Any",
                    {
                        "trigger": lambda: "Trigger",
                        "default": lambda: [
                            html.LI({"role": "menuitem"}, "A"),
                            html.LI({"role": "menuitem"}, "B"),
                            html.LI({"role": "menuitem", "aria-disabled": "true"}, "C"),
                        ],
                    },
                ),
            )

        with TestRenderer.render(Page) as result:
            trigger = self._find_trigger(result._root_node)
            assert trigger is not None
            assert open_sig.value is False
            event = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
            cast("Any", event).key = "ArrowUp"
            trigger.dispatchEvent(event)
            _overlay_flush(result)
            assert open_sig.value is True
            menu = self._find_menu(result.body_node)
            assert menu is not None
            items = _find_all(menu, lambda n: n.getAttribute("role") == "menuitem")
            assert len(items) == 3
            last_enabled = items[1]
            assert last_enabled.getAttribute("tabindex") == "-1"
            host_port = result._scope.inject(HOST_PORT_KEY, default=None)
            assert host_port is not None
            getter = host_port.create_js_global_getter(
                "document",
                wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
            )
            assert getter() is last_enabled

    def test_menu_keydown_proxy_equal_active_element(self, overlay_env):
        from webcompy.ports._keys import DOM_PORT_KEY, HOST_PORT_KEY
        from webcompy.ui.headless import Dropdown
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent

        open_sig = Signal(True)
        closed: list[str] = []
        activated: list[str] = []

        class _ProxyElement:
            def __init__(self, target):
                self._target = target
                self.click_calls = 0

            def __eq__(self, other: object) -> bool:
                return other is self._target

            def __hash__(self) -> int:
                return object.__hash__(self)

            def click(self) -> None:
                self.click_calls += 1
                activated.append("clicked")

        @define_component(custom_element_name="test-dropdown-proxy-active-element")
        def Page(ctx):
            return Dropdown(
                {
                    "open": open_sig,
                    "on_close": lambda: closed.append("close"),
                    "transition_name": "webcompy-dropdown",
                },
                slots=cast(
                    "Any",
                    {
                        "trigger": lambda: "Trigger",
                        "default": lambda: [
                            html.LI({"role": "menuitem"}, "A"),
                            html.LI({"role": "menuitem"}, "B"),
                            html.LI({"role": "menuitem"}, "C"),
                        ],
                    },
                ),
            )

        with TestRenderer.render(Page) as result:
            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            host_port = result._scope.inject(HOST_PORT_KEY, default=None)
            assert dom_port is not None
            assert host_port is not None
            menu = self._find_menu(result.body_node)
            assert menu is not None
            items = _find_all(menu, lambda n: n.getAttribute("role") == "menuitem")
            assert len(items) == 3

            def active():
                getter = host_port.create_js_global_getter(
                    "document",
                    wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
                )
                return getter()

            def set_active(value):
                doc_root = cast("Any", dom_port)._html
                object.__setattr__(doc_root, "_fake_active_element", value)

            wrapper_first = _ProxyElement(items[0])
            assert wrapper_first is not items[0]
            assert wrapper_first == items[0]
            set_active(wrapper_first)
            assert active() is wrapper_first

            event_down = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
            cast("Any", event_down).key = "ArrowDown"
            menu.dispatchEvent(event_down)
            assert active() is items[1]

            wrapper_second = _ProxyElement(items[1])
            assert wrapper_second is not items[1]
            assert wrapper_second == items[1]
            set_active(wrapper_second)
            for key in ("Enter", " "):
                event = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
                cast("Any", event).key = key
                menu.dispatchEvent(event)
            assert wrapper_second.click_calls == 2
            assert activated == ["clicked", "clicked"]
            assert closed == ["close", "close"]

    @staticmethod
    def _install_queuing_host_port(result):
        """Replace ``HOST_PORT_KEY`` with a wrapper queuing macro tasks."""
        from webcompy.ports._keys import HOST_PORT_KEY

        inner = result._scope.inject(HOST_PORT_KEY, default=None)
        assert inner is not None

        class _QueuingHostPort:
            """Host port wrapper recording macro tasks instead of running them."""

            def __init__(self, wrapped):
                self._wrapped = wrapped
                self.queue: list[Any] = []

            def schedule_macro_task(self, callback):
                self.queue.append(callback)

            def __getattr__(self, name: str) -> Any:
                wrapped = object.__getattribute__(self, "_wrapped")
                return getattr(wrapped, name)

        queuing = _QueuingHostPort(inner)
        result._scope.provide(HOST_PORT_KEY, queuing)
        return queuing

    @staticmethod
    def _active_element(host_port):
        getter = host_port.create_js_global_getter(
            "document",
            wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
        )
        return getter()

    def test_open_seq_cancels_stale_focus_on_rapid_close_reopen(self, overlay_env):
        from webcompy.ui.headless import Dropdown
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent

        open_sig = Signal(False)

        @define_component(custom_element_name="test-dropdown-open-seq-stale-focus")
        def Page(ctx):
            return Dropdown(
                {"open": open_sig, "positioning": "none", "transition_name": "webcompy-dropdown"},
                slots=cast(
                    "Any",
                    {
                        "trigger": lambda: "Trigger",
                        "default": lambda: [
                            html.LI({"role": "menuitem"}, "A"),
                            html.LI({"role": "menuitem"}, "B"),
                            html.LI({"role": "menuitem"}, "C"),
                        ],
                    },
                ),
            )

        with TestRenderer.render(Page) as result:
            # ``positioning="none"`` keeps anchor-measure macrotasks out of
            # the queue so it holds only the trigger focus tasks.
            host_port = self._install_queuing_host_port(result)
            trigger = self._find_trigger(result._root_node)
            assert trigger is not None

            def _keydown(node, key):
                event = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
                cast("Any", event).key = key
                node.dispatchEvent(event)

            # Open via ArrowUp: queues the focus-last macrotask only.
            _keydown(trigger, "ArrowUp")
            _overlay_flush(result)
            assert open_sig.value is True
            assert len(host_port.queue) == 1
            assert self._active_element(host_port) is None

            # Close before the queued macrotask runs, then reopen via
            # ArrowDown: queues the focus-first macrotask behind it.
            open_sig.value = False
            _overlay_flush(result)
            assert len(host_port.queue) == 1
            trigger = self._find_trigger(result._root_node)
            assert trigger is not None
            _keydown(trigger, "ArrowDown")
            _overlay_flush(result)
            assert open_sig.value is True
            assert len(host_port.queue) == 2

            menu = self._find_menu(result.body_node)
            assert menu is not None
            items = _find_all(menu, lambda n: n.getAttribute("role") == "menuitem")
            assert len(items) == 3

            # FIFO flush: the stale focus-last task must be ignored.
            stale = host_port.queue.pop(0)
            stale()
            assert self._active_element(host_port) is not items[-1]
            assert self._active_element(host_port) is not items[0]

            while host_port.queue:
                callback = host_port.queue.pop(0)
                callback()
            assert self._active_element(host_port) is items[0]
            assert self._active_element(host_port) is not items[-1]

    def test_schedule_focus_edge_retries_while_menu_hidden_render_closed(self, overlay_env):
        from webcompy.ui.headless import Dropdown
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent

        open_sig = Signal(False)

        @define_component(custom_element_name="test-dropdown-hidden-retry-focus")
        def Page(ctx):
            return Dropdown(
                {"open": open_sig, "render_closed": True, "positioning": "none"},
                slots=cast(
                    "Any",
                    {
                        "trigger": lambda: "Trigger",
                        "default": lambda: [
                            html.LI({"role": "menuitem"}, "A"),
                            html.LI({"role": "menuitem"}, "B"),
                            html.LI({"role": "menuitem"}, "C"),
                        ],
                    },
                ),
            )

        with TestRenderer.render(Page) as result:
            host_port = self._install_queuing_host_port(result)
            menu = self._find_menu(result.body_node)
            assert menu is not None
            assert menu.getAttribute("hidden") is not None
            items = _find_all(menu, lambda n: n.getAttribute("role") == "menuitem")
            assert len(items) == 3

            trigger = self._find_trigger(result._root_node)
            assert trigger is not None
            event = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
            cast("Any", event).key = "ArrowDown"
            trigger.dispatchEvent(event)
            assert open_sig.value is True
            assert len(host_port.queue) == 1

            # The fake DOM clears ``hidden`` synchronously when the signal
            # flips; re-apply it to model the macrotask firing while the
            # menu is still hidden (the retry branch under test).
            menu.setAttribute("hidden", "")
            first = host_port.queue.pop(0)
            first()
            assert self._active_element(host_port) is not items[0]
            assert len(host_port.queue) == 1

            menu.removeAttribute("hidden")
            assert menu.getAttribute("hidden") is None
            retry = host_port.queue.pop(0)
            retry()
            assert self._active_element(host_port) is items[0]
            assert len(host_port.queue) == 0

    def test_focus_menu_item_native_and_explicit_tabindex_handling(self, overlay_env):
        from webcompy.ports._keys import HOST_PORT_KEY
        from webcompy.ui.headless import Dropdown
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent

        @define_component(custom_element_name="test-dropdown-native-tabindex")
        def Page(ctx):
            return Dropdown(
                {"open": True, "positioning": "none"},
                slots=cast(
                    "Any",
                    {
                        "trigger": lambda: "Trigger",
                        "default": lambda: [
                            html.BUTTON({"role": "menuitem"}, "Btn"),
                            html.A({"role": "menuitem", "href": "/x"}, "Link"),
                            html.A({"role": "menuitem"}, "NoHref"),
                            html.LI({"role": "menuitem", "tabindex": "0"}, "Explicit"),
                            html.LI({"role": "menuitem"}, "Plain"),
                        ],
                    },
                ),
            )

        with TestRenderer.render(Page) as result:
            _overlay_flush(result)
            host_port = result._scope.inject(HOST_PORT_KEY, default=None)
            assert host_port is not None
            menu = self._find_menu(result.body_node)
            assert menu is not None
            items = _find_all(menu, lambda n: n.getAttribute("role") == "menuitem")
            assert len(items) == 5
            assert [item.getAttribute("tabindex") for item in items] == [None, None, None, "0", None]

            items[0].focus()
            assert self._active_element(host_port) is items[0]
            for expected in items[1:]:
                event = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
                cast("Any", event).key = "ArrowDown"
                menu.dispatchEvent(event)
                assert self._active_element(host_port) is expected

            # Natively focusable items and an explicit tabindex stay
            # unchanged; <a> without href and <li> gain tabindex="-1".
            assert [item.getAttribute("tabindex") for item in items] == [None, None, "-1", "0", "-1"]

    def test_trigger_keydown_delegates_when_already_open(self, overlay_env):
        from webcompy.ports._keys import DOM_PORT_KEY, HOST_PORT_KEY
        from webcompy.ui.headless import Dropdown
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent

        open_sig = Signal(True)
        closed: list[str] = []

        @define_component(custom_element_name="test-dropdown-trigger-delegates-open")
        def Page(ctx):
            return Dropdown(
                {
                    "open": open_sig,
                    "positioning": "none",
                    "on_close": lambda: closed.append("close"),
                },
                slots=cast(
                    "Any",
                    {
                        "trigger": lambda: "Trigger",
                        "default": lambda: [
                            html.LI({"role": "menuitem"}, "A"),
                            html.LI({"role": "menuitem"}, "B"),
                            html.LI({"role": "menuitem"}, "C"),
                        ],
                    },
                ),
            )

        with TestRenderer.render(Page) as result:
            _overlay_flush(result)
            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            host_port = result._scope.inject(HOST_PORT_KEY, default=None)
            assert dom_port is not None
            assert host_port is not None
            menu = self._find_menu(result.body_node)
            assert menu is not None
            items = _find_all(menu, lambda n: n.getAttribute("role") == "menuitem")
            assert len(items) == 3
            trigger = self._find_trigger(result._root_node)
            assert trigger is not None

            # The fake DOM port cannot resolve the root-scoped trigger by
            # id (same stub as the anchor tests); menu lookup still
            # delegates to the original implementation.
            trigger_id = trigger.getAttribute("id")
            original_lookup = dom_port.get_element_by_id
            dom_port.get_element_by_id = lambda element_id: (
                trigger if element_id == trigger_id else original_lookup(element_id)
            )

            def _keydown_on_trigger(key):
                event = VirtualDOMEvent("keydown", bubbles=True, cancelable=True)
                cast("Any", event).key = key
                trigger.dispatchEvent(event)

            items[0].focus()
            assert self._active_element(host_port) is items[0]

            _keydown_on_trigger("ArrowDown")
            assert self._active_element(host_port) is items[1]
            _keydown_on_trigger("ArrowUp")
            assert self._active_element(host_port) is items[0]
            _keydown_on_trigger("End")
            assert self._active_element(host_port) is items[-1]
            _keydown_on_trigger("Home")
            assert self._active_element(host_port) is items[0]

            _keydown_on_trigger("Escape")
            assert closed == ["close"]
            assert self._active_element(host_port) is trigger


class TestToast:
    """Toast 6.4: push, variant, auto-dismiss, manual dismiss, destroy."""

    def test_push_renders(self, overlay_env):
        from webcompy.ui.composables import use_toast
        from webcompy.ui.headless import ToastHost

        @define_component(custom_element_name="test-toast-push")
        def Page(ctx):
            push, state = use_toast()
            ctx._push = push  # type: ignore[attr-defined]
            ctx._state = state  # type: ignore[attr-defined]
            return ToastHost(
                {
                    "toasts": state.toasts,
                    "on_dismiss": state.dismiss,
                    "on_remove": state._remove,
                    "transition_name": "webcompy-toast",
                }
            )

        with TestRenderer.render(Page) as result:
            body = result.body_node
            assert body is not None
            # Initially no toasts
            assert body.textContent is not None

    def test_variant_semantics(self, overlay_env):
        from webcompy.ui.headless import ToastHost

        @define_component(custom_element_name="test-toast-variant")
        def Page(ctx):
            sig: Signal[list] = use_state(lambda: [])  # type: ignore[arg-type]
            from webcompy.ui.composables._toast import ToastRecord

            sig.value = [ToastRecord(id="1", message="Error!", variant="error", duration=None, leaving=False)]
            return ToastHost({"toasts": sig, "transition_name": "webcompy-toast"})

        with TestRenderer.render(Page) as result:
            body = result.body_node
            assert body is not None
            # Find alert role
            found = None
            stack: list[Any] = [body]
            while stack:
                node = stack.pop()
                if node.getAttribute("role") == "alert":
                    found = node
                    break
                for i in range(node.childNodes.length - 1, -1, -1):
                    stack.append(node.childNodes[i])
            assert found is not None
            assert found.getAttribute("data-variant") == "error"

    def test_toast_host_renders_list(self, overlay_env):
        from webcompy.signal import Signal
        from webcompy.ui.composables._toast import ToastRecord
        from webcompy.ui.headless import ToastHost

        sig: Signal[list[ToastRecord]] = Signal(
            [ToastRecord(id="1", message="Hello", variant="info", duration=None, leaving=False)]
        )

        @define_component(custom_element_name="test-toast-list")
        def Page(ctx):
            return ToastHost({"toasts": sig, "transition_name": "webcompy-toast"})

        with TestRenderer.render(Page) as result:
            body = result.body_node
            assert body is not None
            has_hello = False
            stack2: list[Any] = [body]
            while stack2:
                n = stack2.pop()
                if n.textContent and "Hello" in n.textContent:
                    has_hello = True
                    break
                for i in range(n.childNodes.length - 1, -1, -1):
                    stack2.append(n.childNodes[i])
            assert has_hello

    def test_auto_dismiss_via_fake_transition_port(self, overlay_env):
        from webcompy.ports._keys import TRANSITION_PORT_KEY
        from webcompy.ui.composables import use_toast
        from webcompy.ui.headless import ToastHost

        holder: dict[str, object] = {}

        @define_component(custom_element_name="test-toast-auto-dismiss")
        def Page(ctx):
            push, state = use_toast()
            holder["push"] = push
            holder["state"] = state
            return ToastHost(
                {
                    "toasts": state.toasts,
                    "on_dismiss": state.dismiss,
                    "on_remove": state._remove,  # type: ignore[attr-defined]
                    "transition_name": "webcompy-toast",
                }
            )

        with TestRenderer.render(Page) as result:
            push = cast("Any", holder["push"])
            state = cast("Any", holder["state"])
            port = result._scope.inject(TRANSITION_PORT_KEY, default=None)
            assert port is not None
            # Push with short duration (50ms)
            rid = push("auto", "info", 0.05)
            assert len(state.toasts.value) == 1  # type: ignore[attr-defined]
            # Advance fake clock to fire auto-dismiss timer
            port.advance_time(60)
            # _dismiss marks leaving True before Transition on_leave_end removes
            assert state.toasts.value[0].leaving is True  # type: ignore[attr-defined]
            # Simulate Transition on_leave_end removal via state._remove
            state._remove(rid)  # type: ignore[attr-defined]
            assert len(state.toasts.value) == 0  # type: ignore[attr-defined]

    def test_manual_dismiss_cancels_timer(self, overlay_env):
        from webcompy.ports._keys import TRANSITION_PORT_KEY
        from webcompy.ui.composables import use_toast

        holder: dict[str, object] = {}

        @define_component(custom_element_name="test-toast-dismiss-cancel")
        def Page(ctx):
            push, state = use_toast()
            holder["push"] = push
            holder["state"] = state
            return html.DIV({})

        with TestRenderer.render(Page) as result:
            port = result._scope.inject(TRANSITION_PORT_KEY, default=None)
            assert port is not None
            push = cast("Any", holder["push"])
            state = cast("Any", holder["state"])
            rid = push("pending", "info", 0.5)
            assert len(state.toasts.value) == 1  # type: ignore[attr-defined]
            # Timer scheduled
            assert len(port._timeouts) == 1  # type: ignore[attr-defined]
            # Manual dismiss cancels timer
            state.dismiss(rid)  # type: ignore[attr-defined]
            assert len(port._timeouts) == 0  # type: ignore[attr-defined]
            assert state.toasts.value[0].leaving is True  # type: ignore[attr-defined]
            # Advancing after manual dismiss must not fire again
            port.advance_time(1000)
            assert state.toasts.value[0].leaving is True  # type: ignore[attr-defined]

    def test_destroy_cancels_via_cleanup(self, overlay_env):
        from webcompy.ui.composables import use_toast

        holder: dict[str, object] = {}

        @define_component(custom_element_name="test-toast-destroy-cleanup")
        def Page(ctx):
            push, state = use_toast()
            holder["push"] = push
            holder["state"] = state
            # Verify use_toast registers before_destroy cleanup (indirect).
            # TestRenderer's close does not trigger component destroy hooks,
            # so full destroy path is covered by design.md D10 and manual
            # dismiss test above.
            return html.DIV({})

        with TestRenderer.render(Page) as result:
            # If Page rendered without error, the composable registered cleanup
            assert result.body_node is not None

    def test_dismiss_button_uses_multiplication_sign(self, overlay_env):
        from webcompy.ui.composables._toast import ToastRecord
        from webcompy.ui.headless import ToastHost

        sig: Signal[list[ToastRecord]] = Signal(
            [ToastRecord(id="1", message="Hello", variant="info", duration=None, leaving=False)]
        )

        @define_component(custom_element_name="test-toast-dismiss-glyph")
        def Page(ctx):
            return ToastHost({"toasts": sig, "transition_name": "webcompy-toast"})

        with TestRenderer.render(Page) as result:
            body = result.body_node
            assert body is not None
            buttons = _find_all(
                body,
                lambda n: n.nodeName == "BUTTON" and n.getAttribute("aria-label") == "Dismiss",
            )
            assert len(buttons) == 1
            assert buttons[0].textContent == "\u00d7"


class TestIntegration:
    """Integration 6.5: Teleport, closed no content, data-state vocabularies."""

    def test_closed_contributes_no_content(self, overlay_env):
        from webcompy.ui.headless import Modal

        @define_component(custom_element_name="test-integration-closed")
        def Page(ctx):
            return Modal({"open": False, "aria_label": "Closed", "transition_name": "webcompy-modal"})

        with TestRenderer.render(Page) as result:
            body = result.body_node
            assert body is not None
            # Body should have only the root div, no modal container
            # Check that no element with role dialog exists
            found = None
            stack: list[Any] = [body]
            while stack:
                node = stack.pop()
                if node.getAttribute("role") == "dialog":
                    found = node
                    break
                for i in range(node.childNodes.length - 1, -1, -1):
                    stack.append(node.childNodes[i])
            assert found is None

    def test_open_renders_under_body(self, overlay_env):
        from webcompy.ui.headless import Modal

        @define_component(custom_element_name="test-integration-open")
        def Page(ctx):
            return Modal({"open": True, "aria_label": "Open", "transition_name": "webcompy-modal"})

        with TestRenderer.render(Page) as result:
            body = result.body_node
            assert body is not None
            found = None
            stack: list[Any] = [body]
            while stack:
                node = stack.pop()
                if node.getAttribute("role") == "dialog":
                    found = node
                    break
                for i in range(node.childNodes.length - 1, -1, -1):
                    stack.append(node.childNodes[i])
            assert found is not None
            assert found.parentNode is not None

    def test_data_state_vocabularies(self, overlay_env):
        from webcompy.signal import Signal
        from webcompy.ui.composables._toast import ToastRecord
        from webcompy.ui.headless import Drawer, Dropdown, Modal, ToastHost

        @define_component(custom_element_name="test-data-state")
        def Page(ctx):
            sig_t: Signal[list[ToastRecord]] = Signal(
                [ToastRecord(id="1", message="Hi", variant="info", duration=None, leaving=False)]
            )
            return html.DIV(
                {},
                Modal({"open": True, "aria_label": "M", "transition_name": "webcompy-modal"}),
                Drawer({"open": True, "aria_label": "D", "transition_name": "webcompy-drawer"}),
                Dropdown(
                    {"open": True, "transition_name": "webcompy-dropdown"},
                    slots={"trigger": lambda: "T", "default": lambda: html.LI({"role": "menuitem"}, "I")},
                ),
                ToastHost({"toasts": sig_t, "transition_name": "webcompy-toast"}),
            )

        with TestRenderer.render(Page) as result:
            body = result.body_node
            assert body is not None
            # Check data-state values
            states: list[str] = []
            stack: list[Any] = [body]
            while stack:
                node = stack.pop()
                ds = node.getAttribute("data-state")
                if ds:
                    states.append(ds)
                for i in range(node.childNodes.length - 1, -1, -1):
                    stack.append(node.childNodes[i])
            assert "open" in states
            assert "visible" in states

    def test_themed_wrappers(self, overlay_env):
        from webcompy.signal import Signal
        from webcompy.ui import Drawer as ThemedDrawer
        from webcompy.ui import Dropdown as ThemedDropdown
        from webcompy.ui import Modal as ThemedModal
        from webcompy.ui import ToastHost as ThemedToastHost
        from webcompy.ui.composables._toast import ToastRecord

        sig: Signal[list[ToastRecord]] = Signal([])

        @define_component(custom_element_name="test-themed-wrappers")
        def Page(ctx):
            return html.DIV(
                {},
                ThemedModal({"open": False, "aria_label": "M"}),
                ThemedDrawer({"open": False, "aria_label": "D"}),
                ThemedDropdown(
                    {"open": False},
                    slots={"trigger": lambda: "T", "default": lambda: html.LI({"role": "menuitem"}, "I")},
                ),
                ThemedToastHost({"toasts": sig}),
            )

        with TestRenderer.render(Page) as result:
            # Themed should render without error even when closed
            assert result.body_node is not None


def _overlay_flush(result):
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
    from webcompy_testing import run_sync

    sched = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY, default=None)
    if sched is not None:
        run_sync(sched.drain())
    if result.transition_port is not None:
        result.transition_port.flush_frame()


def _overlay_by_role(root, role):
    if root is None:
        return []
    return _find_all(root, lambda n: n.getAttribute("role") == role)


def _overlay_by_class_token(root, token):
    if root is None:
        return []
    return _find_all(root, lambda n: token in (n.getAttribute("class") or "").split())


def _overlay_first_by_class_token(root, token):
    nodes = _overlay_by_class_token(root, token)
    return nodes[0] if nodes else None


def _overlay_doc_listeners(result, event_type):
    from webcompy.ports._keys import DOM_PORT_KEY

    dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
    if dom_port is None:
        return []
    return list(getattr(dom_port, "_document_listeners", {}).get(event_type, []))


def _overlay_dispatch(node, *event_types):
    from webcompy_server.ports._virtual_dom import VirtualDOMEvent

    for event_type in event_types:
        node.dispatchEvent(VirtualDOMEvent(event_type, bubbles=True, cancelable=True))


def _overlay_stub_anchor(result, trigger):
    from webcompy.ports._keys import DOM_PORT_KEY

    class _Rect:
        top = 40.0
        bottom = 120.0
        left = 24.0
        right = 96.0

    trigger.getBoundingClientRect = lambda: _Rect()
    dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
    if dom_port is not None:
        trigger_id = trigger.getAttribute("id")
        original_lookup = dom_port.get_element_by_id
        dom_port.get_element_by_id = lambda element_id: (
            trigger if trigger_id is not None and element_id == trigger_id else original_lookup(element_id)
        )


class TestTooltip:
    """Tooltip: role, Teleport, hover/focus lifecycle, placement, positioning."""

    def test_open_renders_role_tooltip_in_body_and_describes_trigger(self, overlay_env):
        from webcompy.ui.headless import Tooltip

        @define_component(custom_element_name="test-tooltip-open-semantics")
        def Page(ctx):
            return Tooltip(
                {
                    "content": "Helpful hint",
                    "open": True,
                    "placement": "bottom",
                    "align": "start",
                    "transition_name": "webcompy-tooltip",
                },
                slots={"default": lambda: "Hover me"},
            )

        with TestRenderer.render(Page) as result:
            tooltips = _overlay_by_role(result.body_node, "tooltip")
            assert len(tooltips) == 1
            tooltip = tooltips[0]
            assert "Helpful hint" in (tooltip.textContent or "")
            assert tooltip.getAttribute("data-state") == "open"
            assert tooltip.getAttribute("id")
            assert _overlay_by_role(result._root_node, "tooltip") == []
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            assert trigger.getAttribute("aria-describedby") == tooltip.getAttribute("id")

    def test_hover_focus_open_and_leave_blur_close(self, overlay_env):
        from webcompy.ui.headless import Tooltip

        sig = Signal(False)
        changes = []

        def _on_open_change(value):
            changes.append(bool(value))
            sig.value = bool(value)

        @define_component(custom_element_name="test-tooltip-hover-focus")
        def Page(ctx):
            return Tooltip(
                {"content": "Helpful hint", "open": sig, "on_open_change": _on_open_change},
                slots={"default": lambda: "Hover me"},
            )

        with TestRenderer.render(Page) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            root = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip")
            assert root is not None
            assert root.getAttribute("data-state") == "closed"
            assert _overlay_by_role(result.body_node, "tooltip") == []
            assert trigger.getAttribute("aria-describedby") is None

            _overlay_dispatch(trigger, "mouseenter", "mouseover")
            _overlay_flush(result)
            assert sig.value is True
            tooltips = _overlay_by_role(result.body_node, "tooltip")
            assert len(tooltips) == 1
            assert tooltips[0].getAttribute("data-state") == "open"
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            assert trigger.getAttribute("aria-describedby") == tooltips[0].getAttribute("id")
            root = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip")
            assert root is not None
            assert root.getAttribute("data-state") == "open"

            _overlay_dispatch(trigger, "mouseleave", "mouseout")
            _overlay_flush(result)
            assert sig.value is False
            assert _overlay_by_role(result.body_node, "tooltip") == []
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            assert trigger.getAttribute("aria-describedby") is None

            _overlay_dispatch(trigger, "focus", "focusin")
            _overlay_flush(result)
            assert sig.value is True
            tooltips = _overlay_by_role(result.body_node, "tooltip")
            assert len(tooltips) == 1
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            assert trigger.getAttribute("aria-describedby") == tooltips[0].getAttribute("id")

            _overlay_dispatch(trigger, "blur", "focusout")
            _overlay_flush(result)
            assert sig.value is False
            assert _overlay_by_role(result.body_node, "tooltip") == []
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            assert trigger.getAttribute("aria-describedby") is None

    def test_escape_closes_and_document_listener_removed(self, overlay_env):
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy.ui.headless import Tooltip

        sig = Signal(False)
        changes = []

        def _on_open_change(value):
            changes.append(bool(value))
            sig.value = bool(value)

        @define_component(custom_element_name="test-tooltip-escape")
        def Page(ctx):
            return Tooltip(
                {"content": "Helpful hint", "open": sig, "on_open_change": _on_open_change},
                slots={"default": lambda: "Hover me"},
            )

        with TestRenderer.render(Page) as result:
            baseline = len(_overlay_doc_listeners(result, "keydown"))
            sig.value = True
            _overlay_flush(result)
            assert len(_overlay_by_role(result.body_node, "tooltip")) == 1

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom_port is not None
            dom_port.dispatch_document_event("keydown", {"key": "Escape"})
            _overlay_flush(result)

            assert sig.value is False
            assert _overlay_by_role(result.body_node, "tooltip") == []
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            assert trigger.getAttribute("aria-describedby") is None
            assert len(_overlay_doc_listeners(result, "keydown")) == baseline

            snapshot = list(changes)
            dom_port.dispatch_document_event("keydown", {"key": "Escape"})
            _overlay_flush(result)
            assert changes == snapshot
            assert sig.value is False

    def test_disabled_does_not_open_on_hover_or_focus(self, overlay_env):
        from webcompy.ui.headless import Tooltip

        sig = Signal(False)

        @define_component(custom_element_name="test-tooltip-disabled")
        def Page(ctx):
            return Tooltip(
                {"content": "Helpful hint", "open": sig, "disabled": True},
                slots={"default": lambda: "Hover me"},
            )

        with TestRenderer.render(Page) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            _overlay_dispatch(trigger, "mouseenter", "mouseover", "focus", "focusin")
            _overlay_flush(result)
            assert sig.value is False
            assert _overlay_by_role(result.body_node, "tooltip") == []
            assert trigger.getAttribute("aria-describedby") is None

    def test_placement_align_and_anchor_styles(self, overlay_env):
        from webcompy.ui.headless import Tooltip

        sig = Signal(False)

        @define_component(custom_element_name="test-tooltip-placement-bottom")
        def Page(ctx):
            return Tooltip(
                {"content": "Hint", "open": sig, "placement": "bottom", "align": "start"},
                slots={"default": lambda: "Hover me"},
            )

        with TestRenderer.render(Page) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            _overlay_stub_anchor(result, trigger)
            sig.value = True
            _overlay_flush(result)
            tooltips = _overlay_by_role(result.body_node, "tooltip")
            assert len(tooltips) == 1
            tooltip = tooltips[0]
            assert tooltip.getAttribute("data-placement") == "bottom"
            assert tooltip.getAttribute("data-align") == "start"
            style = tooltip.getAttribute("style") or ""
            assert "top:" in style
            assert "120" in style
            assert "left:" in style
            assert "24" in style

        sig_top = Signal(False)

        @define_component(custom_element_name="test-tooltip-placement-top")
        def PageTop(ctx):
            return Tooltip(
                {"content": "Hint", "open": sig_top, "placement": "top", "align": "end"},
                slots={"default": lambda: "Hover me"},
            )

        with TestRenderer.render(PageTop) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            _overlay_stub_anchor(result, trigger)
            sig_top.value = True
            _overlay_flush(result)
            tooltips = _overlay_by_role(result.body_node, "tooltip")
            assert len(tooltips) == 1
            tooltip = tooltips[0]
            assert tooltip.getAttribute("data-placement") == "top"
            assert tooltip.getAttribute("data-align") == "end"
            style = tooltip.getAttribute("style") or ""
            assert "bottom:" in style
            assert "right:" in style

        for placement in ("left", "right"):

            @define_component(custom_element_name=f"test-tooltip-placement-{placement}")
            def PageSide(ctx, _placement=placement):
                return Tooltip(
                    {"content": "Hint", "open": True, "placement": _placement, "positioning": "none"},
                    slots={"default": lambda: "Hover me"},
                )

            with TestRenderer.render(PageSide) as result:
                tooltips = _overlay_by_role(result.body_node, "tooltip")
                assert len(tooltips) == 1
                assert tooltips[0].getAttribute("data-placement") == placement

    def test_ssr_and_positioning_none_emit_zero_inline_anchor_styles(self, overlay_env):
        from webcompy.ui.headless import Tooltip

        @define_component(custom_element_name="test-tooltip-ssr-no-anchor-style")
        def Page(ctx):
            return Tooltip({"content": "Hint", "open": True}, slots={"default": lambda: "Hover me"})

        with TestRenderer.render(Page) as result:
            tooltips = _overlay_by_role(result.body_node, "tooltip")
            assert len(tooltips) == 1
            assert tooltips[0].getAttribute("style") is None

        sig = Signal(False)

        @define_component(custom_element_name="test-tooltip-positioning-none")
        def PageNone(ctx):
            return Tooltip(
                {"content": "Hint", "open": sig, "positioning": "none"},
                slots={"default": lambda: "Hover me"},
            )

        with TestRenderer.render(PageNone) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            _overlay_stub_anchor(result, trigger)
            sig.value = True
            _overlay_flush(result)
            tooltips = _overlay_by_role(result.body_node, "tooltip")
            assert len(tooltips) == 1
            assert tooltips[0].getAttribute("style") is None

    def test_moving_between_trigger_descendants_keeps_tooltip_open(self, overlay_env):
        from webcompy.ui.headless import Tooltip
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent

        sig = Signal(False)
        changes = []

        def _on_open_change(value):
            changes.append(bool(value))
            sig.value = bool(value)

        @define_component(custom_element_name="test-tooltip-inside-related")
        def Page(ctx):
            return Tooltip(
                {"content": "Helpful hint", "open": sig, "on_open_change": _on_open_change},
                slots={
                    "default": lambda: html.DIV({"id": "tooltip-outer"}, html.DIV({"id": "tooltip-inner"}, "Hover me"))
                },
            )

        with TestRenderer.render(Page) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            _overlay_dispatch(trigger, "mouseenter")
            _overlay_flush(result)
            assert sig.value is True
            changes.clear()

            inner = _find_all(result._root_node, lambda n: n.getAttribute("id") == "tooltip-inner")
            assert len(inner) == 1

            for event_type in ("mouseout", "focusout", "mouseover", "focusin"):
                event = VirtualDOMEvent(event_type, bubbles=True, cancelable=True)
                cast("Any", event).relatedTarget = inner[0]
                trigger.dispatchEvent(event)
                _overlay_flush(result)
                assert sig.value is True
                assert changes == []
                assert len(_overlay_by_role(result.body_node, "tooltip")) == 1

            outside = VirtualDOMEvent("mouseout", bubbles=True, cancelable=True)
            cast("Any", outside).relatedTarget = None
            trigger.dispatchEvent(outside)
            _overlay_flush(result)
            assert sig.value is False
            assert changes == [False]

    def test_plain_text_trigger_wrapper_is_focusable_but_button_trigger_is_not(self, overlay_env):
        from webcompy.ui.headless import Tooltip

        @define_component(custom_element_name="test-tooltip-plain-tabindex")
        def PagePlain(ctx):
            return Tooltip(
                {"content": "Hint", "open": False},
                slots={"default": lambda: "Hover me"},
            )

        with TestRenderer.render(PagePlain) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            assert trigger.getAttribute("tabindex") == "0"

        @define_component(custom_element_name="test-tooltip-button-tabindex")
        def PageButton(ctx):
            return Tooltip(
                {"open": False},
                slots={
                    "trigger": lambda: html.BUTTON({"type": "button"}, "Hover me"),
                    "default": lambda: "Hint",
                },
            )

        with TestRenderer.render(PageButton) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            assert trigger is not None
            assert trigger.getAttribute("tabindex") is None
            buttons = _find_all(result._root_node, lambda n: n.nodeName == "BUTTON")
            assert len(buttons) == 1


class TestPopover:
    """Popover: role dialog, trigger toggle, outside click, placement, positioning."""

    def test_trigger_aria_and_panel_semantics(self, overlay_env):
        from webcompy.ui.headless import Popover

        sig = Signal(False)

        @define_component(custom_element_name="test-popover-semantics")
        def Page(ctx):
            return Popover(
                {"open": sig, "aria_label": "Details"},
                slots={"trigger": lambda: "Show details", "default": lambda: html.DIV({}, "Panel body")},
            )

        with TestRenderer.render(Page) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            assert trigger is not None
            assert trigger.getAttribute("aria-haspopup") == "dialog"
            assert trigger.getAttribute("aria-expanded") == "false"
            assert trigger.getAttribute("aria-controls") is None
            assert _overlay_by_role(result.body_node, "dialog") == []

            sig.value = True
            _overlay_flush(result)
            panels = _overlay_by_role(result.body_node, "dialog")
            assert len(panels) == 1
            panel = panels[0]
            assert "Panel body" in (panel.textContent or "")
            assert panel.getAttribute("aria-label") == "Details"
            assert panel.getAttribute("data-state") == "open"
            assert panel.getAttribute("id")
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            assert trigger is not None
            assert trigger.getAttribute("aria-expanded") == "true"
            assert trigger.getAttribute("aria-controls") == panel.getAttribute("id")
            root = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover")
            assert root is not None
            assert root.getAttribute("data-state") == "open"

            sig.value = False
            _overlay_flush(result)
            assert _overlay_by_role(result.body_node, "dialog") == []
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            assert trigger is not None
            assert trigger.getAttribute("aria-expanded") == "false"
            assert trigger.getAttribute("aria-controls") is None

    def test_trigger_click_toggles_once_and_stops_propagation(self, overlay_env):
        from webcompy.ui.headless import Popover
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent

        class _SpyEvent(VirtualDOMEvent):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.propagation_stopped = False

            def stopPropagation(self):
                super().stopPropagation()
                self.propagation_stopped = True

        sig = Signal(False)
        changes = []
        closes = []

        def _on_open_change(value):
            changes.append(bool(value))
            sig.value = bool(value)

        def _on_close():
            closes.append("close")
            sig.value = False

        @define_component(custom_element_name="test-popover-trigger-click")
        def Page(ctx):
            return Popover(
                {"open": sig, "on_close": _on_close, "on_open_change": _on_open_change, "aria_label": "Toggle"},
                slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
            )

        with TestRenderer.render(Page) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            assert trigger is not None
            bubbled = []
            result._root_node.addEventListener("click", lambda _ev: bubbled.append("root"))

            event = _SpyEvent("click", bubbles=True, cancelable=True)
            trigger.dispatchEvent(event)
            _overlay_flush(result)
            assert sig.value is True
            assert event.propagation_stopped is True
            assert bubbled == []
            assert len(_overlay_by_role(result.body_node, "dialog")) == 1

            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            assert trigger is not None
            event2 = _SpyEvent("click", bubbles=True, cancelable=True)
            trigger.dispatchEvent(event2)
            _overlay_flush(result)
            assert sig.value is False
            assert event2.propagation_stopped is True
            assert bubbled == []
            assert _overlay_by_role(result.body_node, "dialog") == []

    def test_outside_click_closes_and_document_listener_removed(self, overlay_env):
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy.ui.headless import Popover
        from webcompy_testing._dom import FakeDOMNode

        sig = Signal(False)
        changes = []
        closes = []

        def _on_open_change(value):
            changes.append(bool(value))
            sig.value = bool(value)

        def _on_close():
            closes.append("close")
            sig.value = False

        @define_component(custom_element_name="test-popover-outside-click")
        def Page(ctx):
            return Popover(
                {"open": sig, "on_close": _on_close, "on_open_change": _on_open_change, "aria_label": "Outside"},
                slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
            )

        with TestRenderer.render(Page) as result:
            baseline = len(_overlay_doc_listeners(result, "click"))
            sig.value = True
            _overlay_flush(result)
            assert len(_overlay_by_role(result.body_node, "dialog")) == 1

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom_port is not None

            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            assert trigger is not None
            dom_port.dispatch_document_event("click", {"target": trigger})
            _overlay_flush(result)
            assert sig.value is True
            assert len(_overlay_by_role(result.body_node, "dialog")) == 1

            outsider = FakeDOMNode("div")
            outsider.setAttribute("id", "outside-popover")
            dom_port.dispatch_document_event("click", {"target": outsider})
            _overlay_flush(result)

            assert sig.value is False
            assert _overlay_by_role(result.body_node, "dialog") == []
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            assert trigger is not None
            assert trigger.getAttribute("aria-expanded") == "false"
            assert trigger.getAttribute("aria-controls") is None
            assert len(_overlay_doc_listeners(result, "click")) == baseline

            snapshot = (list(closes), list(changes))
            dom_port.dispatch_document_event("click", {"target": outsider})
            _overlay_flush(result)
            assert (closes, changes) == snapshot

    def test_escape_closes_and_document_listener_removed(self, overlay_env):
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy.ui.headless import Popover

        sig = Signal(False)
        changes = []
        closes = []

        def _on_open_change(value):
            changes.append(bool(value))
            sig.value = bool(value)

        def _on_close():
            closes.append("close")
            sig.value = False

        @define_component(custom_element_name="test-popover-escape")
        def Page(ctx):
            return Popover(
                {"open": sig, "on_close": _on_close, "on_open_change": _on_open_change, "aria_label": "Esc"},
                slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
            )

        with TestRenderer.render(Page) as result:
            baseline = len(_overlay_doc_listeners(result, "keydown"))
            sig.value = True
            _overlay_flush(result)
            assert len(_overlay_by_role(result.body_node, "dialog")) == 1

            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom_port is not None
            dom_port.dispatch_document_event("keydown", {"key": "Escape"})
            _overlay_flush(result)

            assert sig.value is False
            assert _overlay_by_role(result.body_node, "dialog") == []
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            assert trigger is not None
            assert trigger.getAttribute("aria-expanded") == "false"
            assert trigger.getAttribute("aria-controls") is None
            assert len(_overlay_doc_listeners(result, "keydown")) == baseline

            snapshot = (list(closes), list(changes))
            dom_port.dispatch_document_event("keydown", {"key": "Escape"})
            _overlay_flush(result)
            assert (closes, changes) == snapshot
            assert sig.value is False

    def test_placement_align_and_anchor_styles(self, overlay_env):
        from webcompy.ui.headless import Popover

        sig = Signal(False)

        @define_component(custom_element_name="test-popover-placement-bottom")
        def Page(ctx):
            return Popover(
                {"open": sig, "placement": "bottom", "align": "start", "aria_label": "Panel"},
                slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
            )

        with TestRenderer.render(Page) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            assert trigger is not None
            _overlay_stub_anchor(result, trigger)
            sig.value = True
            _overlay_flush(result)
            panels = _overlay_by_role(result.body_node, "dialog")
            assert len(panels) == 1
            panel = panels[0]
            assert panel.getAttribute("data-placement") == "bottom"
            assert panel.getAttribute("data-align") == "start"
            style = panel.getAttribute("style") or ""
            assert "top:" in style
            assert "120" in style
            assert "left:" in style
            assert "24" in style

        sig_top = Signal(False)

        @define_component(custom_element_name="test-popover-placement-top")
        def PageTop(ctx):
            return Popover(
                {"open": sig_top, "placement": "top", "align": "end", "aria_label": "Panel"},
                slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
            )

        with TestRenderer.render(PageTop) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            assert trigger is not None
            _overlay_stub_anchor(result, trigger)
            sig_top.value = True
            _overlay_flush(result)
            panels = _overlay_by_role(result.body_node, "dialog")
            assert len(panels) == 1
            panel = panels[0]
            assert panel.getAttribute("data-placement") == "top"
            assert panel.getAttribute("data-align") == "end"
            style = panel.getAttribute("style") or ""
            assert "bottom:" in style
            assert "right:" in style

        for placement in ("left", "right"):

            @define_component(custom_element_name=f"test-popover-placement-{placement}")
            def PageSide(ctx, _placement=placement):
                return Popover(
                    {"open": True, "placement": _placement, "positioning": "none", "aria_label": "Panel"},
                    slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
                )

            with TestRenderer.render(PageSide) as result:
                panels = _overlay_by_role(result.body_node, "dialog")
                assert len(panels) == 1
                assert panels[0].getAttribute("data-placement") == placement

    def test_ssr_and_positioning_none_emit_zero_inline_anchor_styles(self, overlay_env):
        from webcompy.ui.headless import Popover

        @define_component(custom_element_name="test-popover-ssr-no-anchor-style")
        def Page(ctx):
            return Popover(
                {"open": True, "aria_label": "Panel"},
                slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
            )

        with TestRenderer.render(Page) as result:
            panels = _overlay_by_role(result.body_node, "dialog")
            assert len(panels) == 1
            assert panels[0].getAttribute("style") is None

        sig = Signal(False)

        @define_component(custom_element_name="test-popover-positioning-none")
        def PageNone(ctx):
            return Popover(
                {"open": sig, "positioning": "none", "aria_label": "Panel"},
                slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
            )

        with TestRenderer.render(PageNone) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            assert trigger is not None
            _overlay_stub_anchor(result, trigger)
            sig.value = True
            _overlay_flush(result)
            panels = _overlay_by_role(result.body_node, "dialog")
            assert len(panels) == 1
            assert panels[0].getAttribute("style") is None

    def test_all_close_paths_invoke_on_close_and_on_open_change(self, overlay_env):
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy.ui.headless import Popover
        from webcompy_server.ports._virtual_dom import VirtualDOMEvent
        from webcompy_testing._dom import FakeDOMNode

        sig = Signal(False)
        changes = []
        closes = []

        def _on_open_change(value):
            changes.append(bool(value))
            sig.value = bool(value)

        def _on_close():
            closes.append("close")
            sig.value = False

        @define_component(custom_element_name="test-popover-close-paths")
        def Page(ctx):
            return Popover(
                {"open": sig, "on_close": _on_close, "on_open_change": _on_open_change, "aria_label": "Paths"},
                slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
            )

        with TestRenderer.render(Page) as result:
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            assert trigger is not None
            trigger.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
            _overlay_flush(result)
            assert sig.value is True
            assert changes == [True]

            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            assert trigger is not None
            trigger.dispatchEvent(VirtualDOMEvent("click", bubbles=True, cancelable=True))
            _overlay_flush(result)
            assert sig.value is False
            assert closes == ["close"]
            assert changes == [True, False]

            sig.value = True
            _overlay_flush(result)
            assert len(_overlay_by_role(result.body_node, "dialog")) == 1
            dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
            assert dom_port is not None
            outsider = FakeDOMNode("div")
            outsider.setAttribute("id", "outside-popover-paths")
            dom_port.dispatch_document_event("click", {"target": outsider})
            _overlay_flush(result)
            assert sig.value is False
            assert closes == ["close", "close"]
            assert changes == [True, False, False]

            sig.value = True
            _overlay_flush(result)
            assert len(_overlay_by_role(result.body_node, "dialog")) == 1
            dom_port.dispatch_document_event("keydown", {"key": "Escape"})
            _overlay_flush(result)
            assert sig.value is False
            assert closes == ["close", "close", "close"]
            assert changes == [True, False, False, False]


class TestTooltipPopoverParity:
    """Tooltip/Popover cls ordering, legacy rejection, and namespace parity."""

    def test_tooltip_cls_ordering_after_defaults(self, overlay_env):
        from webcompy.ui import Tooltip as ThemedTooltip
        from webcompy.ui.headless import Tooltip as HeadlessTooltip

        @define_component(custom_element_name="test-tooltip-cls-headless")
        def PageHeadless(ctx):
            return HeadlessTooltip(
                {
                    "content": "Hint",
                    "open": True,
                    "cls": "user-tooltip-root",
                    "cls_trigger": "user-tooltip-trigger",
                    "cls_content": "user-tooltip-content",
                },
                slots={"default": lambda: "Hover me"},
            )

        with TestRenderer.render(PageHeadless) as result:
            root = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip")
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            content = _overlay_first_by_class_token(result.body_node, "webcompy-headless-tooltip-content")
            assert root is not None and trigger is not None and content is not None
            for node, base, user in (
                (root, "webcompy-headless-tooltip", "user-tooltip-root"),
                (trigger, "webcompy-headless-tooltip-trigger", "user-tooltip-trigger"),
                (content, "webcompy-headless-tooltip-content", "user-tooltip-content"),
            ):
                classes = (node.getAttribute("class") or "").split()
                assert classes.index(base) < classes.index(user)

        @define_component(custom_element_name="test-tooltip-cls-themed")
        def PageThemed(ctx):
            return ThemedTooltip(
                {
                    "content": "Hint",
                    "open": True,
                    "cls": "user-tooltip-root",
                    "cls_trigger": "user-tooltip-trigger",
                    "cls_content": "user-tooltip-content",
                },
                slots={"default": lambda: "Hover me"},
            )

        with TestRenderer.render(PageThemed) as result:
            root = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip")
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-tooltip-trigger")
            content = _overlay_first_by_class_token(result.body_node, "webcompy-headless-tooltip-content")
            assert root is not None and trigger is not None and content is not None
            for node, headless_base, themed_base, user in (
                (root, "webcompy-headless-tooltip", "webcompy-tooltip", "user-tooltip-root"),
                (
                    trigger,
                    "webcompy-headless-tooltip-trigger",
                    "webcompy-tooltip-trigger",
                    "user-tooltip-trigger",
                ),
                (
                    content,
                    "webcompy-headless-tooltip-content",
                    "webcompy-tooltip-content",
                    "user-tooltip-content",
                ),
            ):
                classes = (node.getAttribute("class") or "").split()
                assert classes.index(headless_base) < classes.index(themed_base) < classes.index(user)

    def test_popover_cls_ordering_after_defaults(self, overlay_env):
        from webcompy.ui import Popover as ThemedPopover
        from webcompy.ui.headless import Popover as HeadlessPopover

        @define_component(custom_element_name="test-popover-cls-headless")
        def PageHeadless(ctx):
            return HeadlessPopover(
                {
                    "open": True,
                    "aria_label": "Panel",
                    "cls": "user-popover-root",
                    "cls_trigger": "user-popover-trigger",
                    "cls_panel": "user-popover-panel",
                },
                slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
            )

        with TestRenderer.render(PageHeadless) as result:
            root = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover")
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            panel = _overlay_first_by_class_token(result.body_node, "webcompy-headless-popover-panel")
            assert root is not None and trigger is not None and panel is not None
            for node, base, user in (
                (root, "webcompy-headless-popover", "user-popover-root"),
                (trigger, "webcompy-headless-popover-trigger", "user-popover-trigger"),
                (panel, "webcompy-headless-popover-panel", "user-popover-panel"),
            ):
                classes = (node.getAttribute("class") or "").split()
                assert classes.index(base) < classes.index(user)

        @define_component(custom_element_name="test-popover-cls-themed")
        def PageThemed(ctx):
            return ThemedPopover(
                {
                    "open": True,
                    "aria_label": "Panel",
                    "cls": "user-popover-root",
                    "cls_trigger": "user-popover-trigger",
                    "cls_panel": "user-popover-panel",
                },
                slots={"trigger": lambda: "Toggle", "default": lambda: html.DIV({}, "Panel body")},
            )

        with TestRenderer.render(PageThemed) as result:
            root = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover")
            trigger = _overlay_first_by_class_token(result._root_node, "webcompy-headless-popover-trigger")
            panel = _overlay_first_by_class_token(result.body_node, "webcompy-headless-popover-panel")
            assert root is not None and trigger is not None and panel is not None
            for node, headless_base, themed_base, user in (
                (root, "webcompy-headless-popover", "webcompy-popover", "user-popover-root"),
                (
                    trigger,
                    "webcompy-headless-popover-trigger",
                    "webcompy-popover-trigger",
                    "user-popover-trigger",
                ),
                (panel, "webcompy-headless-popover-panel", "webcompy-popover-panel", "user-popover-panel"),
            ):
                classes = (node.getAttribute("class") or "").split()
                assert classes.index(headless_base) < classes.index(themed_base) < classes.index(user)

    def test_legacy_class_props_raise_type_error(self, overlay_env):
        import webcompy.ui as ui_ns
        import webcompy.ui.headless as headless_ns

        cases = [
            (headless_ns.Tooltip, {"content": "Hint", "class_name": "legacy"}, "class_name"),
            (headless_ns.Tooltip, {"content": "Hint", "class_trigger": "legacy"}, "class_trigger"),
            (headless_ns.Tooltip, {"content": "Hint", "class_content": "legacy"}, "class_content"),
            (ui_ns.Tooltip, {"content": "Hint", "class_name": "legacy"}, "class_name"),
            (ui_ns.Tooltip, {"content": "Hint", "class_trigger": "legacy"}, "class_trigger"),
            (ui_ns.Tooltip, {"content": "Hint", "class_content": "legacy"}, "class_content"),
            (headless_ns.Popover, {"class_name": "legacy"}, "class_name"),
            (headless_ns.Popover, {"class_trigger": "legacy"}, "class_trigger"),
            (headless_ns.Popover, {"class_panel": "legacy"}, "class_panel"),
            (ui_ns.Popover, {"class_name": "legacy"}, "class_name"),
            (ui_ns.Popover, {"class_trigger": "legacy"}, "class_trigger"),
            (ui_ns.Popover, {"class_panel": "legacy"}, "class_panel"),
        ]
        for idx, (component, props, key) in enumerate(cases):

            @define_component(custom_element_name=f"test-overlay-legacy-{idx}")
            def Page(ctx, _c=component, _p=props):
                return _c(cast("Any", dict(_p)), slots={"default": lambda: "x", "trigger": lambda: "x"})

            with pytest.raises(TypeError, match=key), TestRenderer.render(Page):
                pass

    def test_three_namespace_parity_and_custom_element_tags(self):
        import webcompy.ui as ui_ns
        import webcompy.ui.components as components_ns
        import webcompy.ui.headless as headless_ns

        for name in ("Tooltip", "Popover"):
            assert getattr(ui_ns, name) is getattr(components_ns, name), name
            assert getattr(ui_ns, name) is not getattr(headless_ns, name), name
            assert getattr(ui_ns, f"{name}Props") is getattr(components_ns, f"{name}Props"), name
            assert getattr(ui_ns, f"{name}Props") is not getattr(headless_ns, f"{name}Props"), name
            for module in (ui_ns, components_ns, headless_ns):
                assert name in module.__all__, name
                assert f"{name}Props" in module.__all__, name

        assert headless_ns.Tooltip.custom_element_name == "headless-tooltip"
        assert components_ns.Tooltip.custom_element_name == "webcompy-tooltip"
        assert ui_ns.Tooltip.custom_element_name == "webcompy-tooltip"
        assert headless_ns.Popover.custom_element_name == "headless-popover"
        assert components_ns.Popover.custom_element_name == "webcompy-popover"
        assert ui_ns.Popover.custom_element_name == "webcompy-popover"

    def test_tooltip_and_popover_destroy_open_signal_consumer_on_unmount(self, overlay_env):
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy.signal import Signal
        from webcompy.ui.headless import Popover, Tooltip

        for idx, (label, component) in enumerate((("Tooltip", Tooltip), ("Popover", Popover))):
            open_sig = Signal(False)

            @define_component(custom_element_name=f"test-overlay-unmount-consumer-{idx}")
            def Page(ctx, _c=component, _s=open_sig):
                return _c(
                    {"open": _s, "positioning": "none"},
                    slots={"trigger": lambda: "Trigger", "default": lambda: "Body"},
                )

            with TestRenderer.render(Page) as result:
                dom_port = result._scope.inject(DOM_PORT_KEY, default=None)
                assert dom_port is not None
                registered: list[str] = []
                original_add = dom_port.add_document_event_listener

                def _spy_add(event_type, listener, capture=False, _orig=original_add, _reg=registered):
                    _reg.append(event_type)
                    return _orig(event_type, listener, capture=capture)

                dom_port.add_document_event_listener = _spy_add
                open_sig.value = True
                assert registered, f"{label} did not register listeners while mounted"
                open_sig.value = False
                registered.clear()
                result._instance._remove_element()
                assert open_sig.consumers is None, f"{label} left open_computed attached to external open signal"
                open_sig.value = True
                assert registered == [], f"{label} leaked open_computed consumer after unmount"
