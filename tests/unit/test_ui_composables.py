"""Tests for MediaQueryPort extensions and lifecycle-safe UI composables."""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import warnings
from types import SimpleNamespace
from typing import Any, cast

import pytest

from webcompy.components._generator import define_component
from webcompy.di._scope import DIScope, _active_di_scope
from webcompy.elements import raw as html
from webcompy.elements.generators import suspense
from webcompy.elements.raw import noderef
from webcompy.elements.types._refference import DomNodeRef
from webcompy.exception import WebComPyException
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, DOM_PORT_KEY, HOST_PORT_KEY, MEDIA_QUERY_PORT_KEY
from webcompy.signal import ReadonlySignal, use_computed
from webcompy.ui.composables import use_focus_trap, use_id, use_media_query, use_outside_click
from webcompy_testing import FakeBrowserDOMPort, TestRenderer


def _click_event(target: Any) -> SimpleNamespace:
    return SimpleNamespace(target=target, type="click", composedPath=lambda target=target: [target])


@pytest.mark.spec("TEST-PORT-039")
class TestMediaQueryPortContract:
    def test_exports_and_abstract_surface(self):
        from webcompy.ports import MEDIA_QUERY_PORT_KEY as key
        from webcompy.ports import MediaQueryPort

        assert key is not None
        assert "matches" in dir(MediaQueryPort)
        assert "subscribe" in dir(MediaQueryPort)
        assert tuple(inspect.signature(MediaQueryPort.matches).parameters) == ("self", "query")
        assert tuple(inspect.signature(MediaQueryPort.subscribe).parameters) == ("self", "query", "callback")

    def test_browser_main_guard(self, monkeypatch):
        import webcompy.ports._browser._media_query as mq_mod

        monkeypatch.setattr(mq_mod, "IS_BROWSER_MAIN", False)
        with pytest.raises(WebComPyException):
            mq_mod.BrowserMediaQueryPort()

    def test_browser_matches_subscribe_and_teardown(self, monkeypatch):
        import webcompy.ports._browser._media_query as mq_mod

        class _FakeMQL:
            def __init__(self, matches: bool) -> None:
                self.matches = matches
                self._listeners: list = []

            def addEventListener(self, event_type: str, callback: Any) -> None:
                if event_type == "change":
                    self._listeners.append(callback)

            def removeEventListener(self, event_type: str, callback: Any) -> None:
                if callback in self._listeners:
                    self._listeners.remove(callback)

            def add_listener(self, callback: Any) -> None:
                self._listeners.append(callback)

            def remove_listener(self, callback: Any) -> None:
                if callback in self._listeners:
                    self._listeners.remove(callback)

            def trigger(self, value: bool) -> None:
                self.matches = value
                event = SimpleNamespace(matches=value, type="change")
                for callback in list(self._listeners):
                    callback(event)

        class _FakeWindow:
            def __init__(self) -> None:
                self.mqls: dict[str, _FakeMQL] = {}
                self.queries: list[str] = []

            def matchMedia(self, query: str) -> _FakeMQL:
                self.queries.append(query)
                return self.mqls.setdefault(query, _FakeMQL(query == "(max-width: 640px)"))

        query = "(max-width: 640px)"
        window = _FakeWindow()
        monkeypatch.setattr(mq_mod, "IS_BROWSER_MAIN", True)
        monkeypatch.setattr(mq_mod, "_raw_browser", SimpleNamespace(window=window))
        port = mq_mod.BrowserMediaQueryPort()
        assert port.matches(query) is True
        calls: list[bool] = []
        unsubscribe = port.subscribe(query, calls.append)
        mql = window.mqls[query]
        mql.trigger(False)
        assert calls == [False]
        assert port.matches(query) is False
        unsubscribe()
        assert mql._listeners == []
        mql.trigger(True)
        assert calls == [False]

    def test_server_false_and_noop_unsubscribe(self):
        from webcompy_server.ports._media_query import ServerMediaQueryPort

        port = ServerMediaQueryPort()
        assert port.prefers_dark() is False
        assert port.prefers_reduced_motion() is False
        assert port.matches("(max-width: 640px)") is False
        calls: list[bool] = []
        unsubscribe = port.subscribe("(max-width: 640px)", calls.append)
        assert callable(unsubscribe)
        assert unsubscribe() is None
        assert calls == []


@pytest.mark.spec("TEST-TESTMOD-024")
class TestFakeMediaQueryPort:
    def test_symbols_result_exposure_and_set_query_until_unsubscribe(self):
        from webcompy_testing import (
            FakeAsyncSchedulerPort,
            FakeCustomElementPort,
            FakeHistoryPort,
            FakeMediaQueryPort,
            FakeStoragePort,
            FakeTransitionPort,
            restore_signal_values,
        )

        assert all(
            symbol is not None
            for symbol in (
                FakeAsyncSchedulerPort,
                FakeCustomElementPort,
                FakeHistoryPort,
                FakeMediaQueryPort,
                FakeStoragePort,
                FakeTransitionPort,
                restore_signal_values,
            )
        )

        @define_component()
        def ComposablesPage(context):
            return html.DIV({}, "page")

        with TestRenderer.render(ComposablesPage) as result:
            assert result.transition_port is not None
            assert result.storage_port is not None
            port = result.media_query_port
            assert port is not None
            assert isinstance(port, FakeMediaQueryPort)
            query = "(max-width: 640px)"
            assert port.matches(query) is False
            calls: list[bool] = []
            unsubscribe = port.subscribe(query, calls.append)
            port.set_query(query, True)
            assert port.matches(query) is True
            assert calls == [True]
            port.set_query(query, False)
            assert calls == [True, False]
            unsubscribe()
            port.set_query(query, True)
            assert port.matches(query) is True
            assert calls == [True, False]


@pytest.mark.spec("TEST-UICOMP-005")
class TestUiComposableSignatures:
    def test_all_four_exported_with_exact_signatures(self):
        import webcompy.ui.composables as composables

        for name in ("use_id", "use_outside_click", "use_focus_trap", "use_media_query"):
            assert name in composables.__all__
            assert callable(getattr(composables, name))

        id_params = inspect.signature(use_id).parameters
        assert id_params["prefix"].default == "wc"
        assert id_params["prefix"].kind == inspect.Parameter.POSITIONAL_OR_KEYWORD

        click_params = inspect.signature(use_outside_click).parameters
        assert tuple(click_params) == ("ref", "handler", "enabled", "capture")
        assert click_params["enabled"].kind == inspect.Parameter.KEYWORD_ONLY
        assert click_params["enabled"].default is True
        assert click_params["capture"].kind == inspect.Parameter.KEYWORD_ONLY
        assert click_params["capture"].default is True

        trap_params = inspect.signature(use_focus_trap).parameters
        assert tuple(trap_params) == ("ref", "enabled")
        assert trap_params["enabled"].kind == inspect.Parameter.KEYWORD_ONLY
        assert trap_params["enabled"].default is True

        media_params = inspect.signature(use_media_query).parameters
        assert tuple(media_params) == ("query", "default")
        assert media_params["default"].kind == inspect.Parameter.KEYWORD_ONLY
        assert media_params["default"].default is False


@pytest.mark.spec("TEST-UICOMP-005")
class TestUseId:
    def test_deterministic_transfer_id_and_ordinal_across_two_isolated_renders(self):
        seen: list[tuple[list[str], str]] = []

        @define_component()
        def ComposablesPage(context):
            ids = [use_id(), use_id(), use_id("custom")]
            seen.append((ids, context.transfer_id))
            return html.DIV({}, ids[0])

        with TestRenderer.render(ComposablesPage):
            pass
        with TestRenderer.render(ComposablesPage):
            pass

        assert len(seen) == 2
        assert seen[0][1] == seen[1][1]
        assert seen[0][0] == seen[1][0]
        assert len(set(seen[0][0])) == 3
        assert seen[0][0][0].startswith("wc")
        assert seen[0][0][1].startswith("wc")
        assert seen[0][0][2].startswith("custom")
        transfer_id = seen[0][1]
        rendered = seen[0][0][0]
        assert (
            transfer_id in rendered
            or transfer_id.replace("#", "-") in rendered
            or transfer_id.replace("#", "_") in rendered
        )


def _scope_with_dom() -> tuple[DIScope, FakeBrowserDOMPort, Any]:
    from webcompy_testing import FakeBrowserHostPort

    dom = FakeBrowserDOMPort()
    scope = DIScope()
    scope.provide(DOM_PORT_KEY, dom)
    scope.provide(HOST_PORT_KEY, FakeBrowserHostPort(dom))
    from webcompy_testing import FakeMediaQueryPort

    scope.provide(MEDIA_QUERY_PORT_KEY, FakeMediaQueryPort())
    token = _active_di_scope.set(scope)
    return scope, dom, token


@pytest.mark.spec("TEST-UICOMP-005")
class TestOutsideSetupWarnings:
    def test_outside_click_outside_setup_warns_without_listeners(self):
        scope, dom, token = _scope_with_dom()
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                use_outside_click(DomNodeRef(), lambda ev: None)
        finally:
            _active_di_scope.reset(token)
            scope.dispose()
        assert any(issubclass(w.category, UserWarning) and "outside" in str(w.message) for w in caught)
        assert dom._document_listeners.get("click", []) == []

    def test_focus_trap_outside_setup_warns_without_listeners(self):
        scope, dom, token = _scope_with_dom()
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                use_focus_trap(DomNodeRef())
        finally:
            _active_di_scope.reset(token)
            scope.dispose()
        assert any(issubclass(w.category, UserWarning) and "outside" in str(w.message) for w in caught)
        assert dom._document_listeners.get("keydown", []) == []

    def test_media_query_outside_setup_warns_and_returns_default(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            sig = use_media_query("(max-width: 640px)", default=True)
        assert any(issubclass(w.category, UserWarning) and "outside" in str(w.message) for w in caught)
        assert isinstance(sig, ReadonlySignal)
        assert sig.value is True


@pytest.mark.spec("TEST-UICOMP-005")
class TestUseOutsideClick:
    def test_outside_only_handler_and_destroy_cleanup(self):
        calls: list = []
        ref = DomNodeRef()

        @define_component()
        def ComposablesPage(context):
            use_outside_click(ref, lambda ev: calls.append(ev))
            return html.DIV({noderef: ref, "data-testid": "panel"}, html.SPAN({}, "inside"))

        with TestRenderer.render(ComposablesPage) as result:
            dom = result._scope.inject(DOM_PORT_KEY)
            assert len(dom._document_listeners.get("click", [])) == 1
            panel = result.find_by_attribute("data-testid", "panel")
            assert panel is not None
            dom.dispatch_document_event("click", _click_event(panel))
            assert calls == []
            dom.dispatch_document_event("click", _click_event(result.body_node))
            assert len(calls) == 1
            result._instance._remove_element()
            assert dom._document_listeners.get("click") == []
            dom.dispatch_document_event("click", _click_event(result.body_node))
            assert len(calls) == 1

    def test_enabled_false_registers_no_listener(self):
        ref = DomNodeRef()

        @define_component()
        def ComposablesPage(context):
            use_outside_click(ref, lambda ev: None, enabled=False)
            return html.DIV({noderef: ref}, "panel")

        with TestRenderer.render(ComposablesPage) as result:
            dom = result._scope.inject(DOM_PORT_KEY)
            assert dom._document_listeners.get("click", []) == []

    def test_capture_true_is_the_default(self):
        param = inspect.signature(use_outside_click).parameters["capture"]
        assert param.default is True


@pytest.mark.spec("TEST-UICOMP-005")
class TestUseFocusTrap:
    def test_registers_and_cleans_up_on_destroy(self):
        ref = DomNodeRef()

        @define_component()
        def ComposablesPage(context):
            use_focus_trap(ref)
            return html.DIV(
                {noderef: ref, "data-testid": "panel"},
                html.BUTTON({}, "first"),
                html.BUTTON({}, "last"),
            )

        with TestRenderer.render(ComposablesPage) as result:
            dom = result._scope.inject(DOM_PORT_KEY)
            panel = result.find_by_attribute("data-testid", "panel")
            assert panel is not None
            document_keydown = dom._document_listeners.get("keydown", [])
            panel_keydown = [h for et, h in getattr(panel, "_event_listeners", []) if et == "keydown"]
            assert document_keydown or panel_keydown
            result._instance._remove_element()
            assert dom._document_listeners.get("keydown", []) == []
            assert [h for et, h in getattr(panel, "_event_listeners", []) if et == "keydown"] == []

    def test_tab_and_shift_tab_wrap_at_boundaries(self):
        ref = DomNodeRef()

        @define_component()
        def ComposablesPage(context):
            use_focus_trap(ref)
            return html.DIV(
                {noderef: ref, "data-testid": "panel"},
                html.BUTTON({}, "first"),
                html.BUTTON({}, "last"),
            )

        with TestRenderer.render(ComposablesPage) as result:
            dom = result._scope.inject(DOM_PORT_KEY)
            host_port = result._scope.inject(HOST_PORT_KEY, default=None)
            panel = result.find_by_attribute("data-testid", "panel")
            assert panel is not None
            first = panel.childNodes[0]
            last = panel.childNodes[1]

            def active() -> Any:
                if host_port is None:
                    return None
                getter = host_port.create_js_global_getter(
                    "document",
                    wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
                )
                return getter()

            prevented: list[bool] = []

            def tab_event(shift: bool) -> Any:
                return SimpleNamespace(
                    key="Tab",
                    shiftKey=shift,
                    preventDefault=lambda: prevented.append(True),
                )

            last.focus()
            assert active() is last
            dom.dispatch_document_event("keydown", tab_event(False))
            assert active() is first
            assert prevented == [True]

            first.focus()
            assert active() is first
            dom.dispatch_document_event("keydown", tab_event(True))
            assert active() is last
            assert prevented == [True, True]

    def test_outside_focus_recaptured_to_first_and_last(self):
        ref = DomNodeRef()

        @define_component()
        def ComposablesPage(context):
            use_focus_trap(ref)
            return html.DIV(
                {noderef: ref, "data-testid": "panel"},
                html.BUTTON({}, "first"),
                html.BUTTON({}, "last"),
            )

        with TestRenderer.render(ComposablesPage) as result:
            dom = result._scope.inject(DOM_PORT_KEY)
            host_port = result._scope.inject(HOST_PORT_KEY, default=None)
            panel = result.find_by_attribute("data-testid", "panel")
            assert panel is not None
            assert result.body_node is not None
            first = panel.childNodes[0]
            last = panel.childNodes[1]

            def active() -> Any:
                if host_port is None:
                    return None
                getter = host_port.create_js_global_getter(
                    "document",
                    wrapper=lambda doc: getattr(doc, "activeElement", None) if doc is not None else None,
                )
                return getter()

            prevented: list[bool] = []

            def tab_event(shift: bool) -> Any:
                return SimpleNamespace(
                    key="Tab",
                    shiftKey=shift,
                    preventDefault=lambda: prevented.append(True),
                )

            result.body_node.focus()
            assert active() is result.body_node
            dom.dispatch_document_event("keydown", tab_event(False))
            assert active() is first
            assert prevented == [True]

            result.body_node.focus()
            assert active() is result.body_node
            dom.dispatch_document_event("keydown", tab_event(True))
            assert active() is last
            assert prevented == [True, True]

    def test_enabled_false_registers_no_listener(self):
        ref = DomNodeRef()

        @define_component()
        def ComposablesPage(context):
            use_focus_trap(ref, enabled=False)
            return html.DIV({noderef: ref, "data-testid": "panel"}, html.BUTTON({}, "only"))

        with TestRenderer.render(ComposablesPage) as result:
            dom = result._scope.inject(DOM_PORT_KEY)
            panel = result.find_by_attribute("data-testid", "panel")
            assert panel is not None
            assert dom._document_listeners.get("keydown", []) == []
            assert [h for et, h in getattr(panel, "_event_listeners", []) if et == "keydown"] == []


@pytest.mark.spec("TEST-UICOMP-005")
class TestUseMediaQuery:
    def test_tracks_fake_port_set_query_and_unsubscribes_on_destroy(self):
        captured: dict[str, Any] = {}
        query = "(max-width: 640px)"

        @define_component()
        def ComposablesPage(context):
            match = use_media_query(query)
            captured["match"] = match
            label = use_computed(lambda: str(match.value))
            return html.DIV({"data-testid": "mq"}, label)

        with TestRenderer.render(ComposablesPage) as result:
            port = result.media_query_port
            assert port is not None
            node = result.find_by_attribute("data-testid", "mq")
            assert node is not None
            assert node.textContent == "False"
            port.set_query(query, True)
            assert captured["match"].value is True
            assert node.textContent == "True"
            result._instance._remove_element()
            port.set_query(query, False)
            assert captured["match"].value is True


def _ssr_html(root) -> str:
    from webcompy_testing import create_test_app, render_app_html

    app = create_test_app(root_component=root)
    return render_app_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
    )


@pytest.mark.spec("TEST-UICOMP-005")
class TestSsrComposables:
    @pytest.mark.parametrize(("default", "text"), [(True, ">True<"), (False, ">False<")])
    def test_media_query_ssr_seeds_default_without_warning(self, default, text):
        @define_component()
        def ComposablesPage(context):
            match = use_media_query("(max-width: 640px)", default=default)
            return html.DIV({"data-testid": "mq"}, str(match.value))

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            rendered = _ssr_html(ComposablesPage)
        assert not [w for w in caught if issubclass(w.category, UserWarning)]
        assert text in rendered

    def test_outside_click_and_focus_trap_ssr_skip_listeners_without_warning(self):
        captured: dict[str, bool] = {}

        @define_component()
        def ComposablesPage(context):
            use_outside_click(DomNodeRef(), lambda ev: None)
            captured["outside"] = True
            use_focus_trap(DomNodeRef())
            captured["trap"] = True
            return html.DIV({}, "ssr-ok")

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            rendered = _ssr_html(ComposablesPage)
        assert not [w for w in caught if issubclass(w.category, UserWarning)]
        assert "ssr-ok" in rendered
        assert captured == {"outside": True, "trap": True}

    def test_use_id_ssr_is_deterministic(self):
        import re

        @define_component()
        def ComposablesPage(context):
            return html.DIV({"id": use_id()}, "page")

        def _extract() -> str:
            match = re.search(r'id="([^"]+)"', _ssr_html(ComposablesPage))
            assert match is not None
            return match.group(1)

        assert _extract() == _extract()


@pytest.mark.spec("TEST-UICOMP-005")
class TestAsyncSetupCleanup:
    @pytest.mark.asyncio
    async def test_async_failure_cleans_up_outside_click_listeners(self, monkeypatch):
        monkeypatch.setattr("webcompy.elements.types._suspense.is_live_client", lambda: True)
        captured: dict[str, bool] = {}

        @define_component()
        async def FailingChild(context):
            await asyncio.sleep(0)
            use_outside_click(DomNodeRef(), lambda ev: None)
            captured["called"] = True
            raise RuntimeError("boom")

        @define_component()
        def TestRoot(context):
            return html.DIV(
                {},
                suspense(
                    fallback=lambda: html.P({}, "loading"),
                    children=lambda: FailingChild(None),
                    error_fallback=lambda: html.P({"data-testid": "error-fallback"}, "error"),
                ),
            )

        with TestRenderer.render(TestRoot) as result:
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            dom = result._scope.inject(DOM_PORT_KEY)
            assert captured.get("called") is True
            assert dom._document_listeners.get("click", []) == []
            assert result.find_by_attribute("data-testid", "error-fallback") is not None

    @pytest.mark.asyncio
    async def test_async_failure_cleans_up_focus_trap_listeners(self, monkeypatch):
        monkeypatch.setattr("webcompy.elements.types._suspense.is_live_client", lambda: True)
        captured: dict[str, bool] = {}

        @define_component()
        async def FailingChild(context):
            await asyncio.sleep(0)
            use_focus_trap(DomNodeRef())
            captured["called"] = True
            raise RuntimeError("boom")

        @define_component()
        def TestRoot(context):
            return html.DIV(
                {},
                suspense(
                    fallback=lambda: html.P({}, "loading"),
                    children=lambda: FailingChild(None),
                    error_fallback=lambda: html.P({"data-testid": "error-fallback"}, "error"),
                ),
            )

        with TestRenderer.render(TestRoot) as result:
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            dom = result._scope.inject(DOM_PORT_KEY)
            assert captured.get("called") is True
            assert dom._document_listeners.get("keydown", []) == []
            assert result.find_by_attribute("data-testid", "error-fallback") is not None

    @pytest.mark.asyncio
    async def test_async_failure_unsubscribes_media_query(self, monkeypatch):
        monkeypatch.setattr("webcompy.elements.types._suspense.is_live_client", lambda: True)
        captured: dict[str, Any] = {}
        query = "(max-width: 640px)"

        @define_component()
        async def FailingChild(context):
            await asyncio.sleep(0)
            captured["match"] = use_media_query(query)
            captured["called"] = True
            raise RuntimeError("boom")

        @define_component()
        def TestRoot(context):
            return html.DIV(
                {},
                suspense(
                    fallback=lambda: html.P({}, "loading"),
                    children=lambda: FailingChild(None),
                    error_fallback=lambda: html.P({"data-testid": "error-fallback"}, "error"),
                ),
            )

        with TestRenderer.render(TestRoot) as result:
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            assert captured.get("called") is True
            port = result.media_query_port
            assert port is not None
            port.set_query(query, True)
            assert captured["match"].value is False

    def test_async_cancel_cleans_up_outside_click_listeners(self, monkeypatch):
        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore, _register_deferred_components
        from webcompy.di._keys import _COMPONENT_STORE_KEY, _HEAD_PROPS_KEY
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.elements.types._suspense import SuspenseElement
        from webcompy.ports._keys import DOM_PORT_KEY, FFI_PORT_KEY, HOST_PORT_KEY
        from webcompy_server.ports import VirtualDOMNode
        from webcompy_testing import FakeAsyncSchedulerPort, FakeBrowserFFIPort, FakeBrowserHostPort

        monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", True)
        captured: dict[str, bool] = {}

        @define_component()
        async def SlowChild(context):
            await asyncio.sleep(0)
            use_outside_click(DomNodeRef(), lambda ev: None)
            captured["called"] = True
            await asyncio.sleep(30)

        host = FakeBrowserHostPort()
        dom = FakeBrowserDOMPort()
        scope = DIScope()
        scope.provide(HOST_PORT_KEY, host)
        scope.provide(ASYNC_SCHEDULER_PORT_KEY, FakeAsyncSchedulerPort())
        scope.provide(DOM_PORT_KEY, dom)
        scope.provide(FFI_PORT_KEY, FakeBrowserFFIPort())
        scope.provide(_HEAD_PROPS_KEY, HeadPropsStore())
        scope.provide(_COMPONENT_STORE_KEY, ComponentStore())
        token = _active_di_scope.set(scope)
        _register_deferred_components()

        class _DummyParent:
            def __init__(self, node):
                self._node = node
                self._node.__webcompy_node__ = False
                self._node.__webcompy_prerendered_node__ = True

            def _get_node(self):
                return self._node

            def _get_belonging_component(self):
                return ""

            def _get_belonging_components(self):
                return ()

            def _re_index_children(self, recursive):
                pass

        async def _run():
            el = SuspenseElement(
                fallback=lambda: html.P({}, "loading"),
                children=lambda: SlowChild(None),
            )
            parent = _DummyParent(VirtualDOMNode("div"))
            el._parent = cast("Any", parent)
            el._node_idx = 0
            await el._render()
            scheduler = scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            task = asyncio.ensure_future(scheduler._coroutines.pop(0))
            el._pending_tasks.append(task)
            for _ in range(100):
                await asyncio.sleep(0)
                if dom._document_listeners.get("click") or captured.get("called") or task.done():
                    break
            el._remove_element(recursive=False, remove_node=False)
            with contextlib.suppress(asyncio.CancelledError, NotImplementedError):
                await task
            return dom

        try:
            result_dom = asyncio.run(_run())
            assert captured.get("called") is True
            assert result_dom._document_listeners.get("click") == []
        finally:
            _active_di_scope.reset(token)
            scope.dispose()
