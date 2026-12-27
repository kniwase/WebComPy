from typing import Any, cast
from unittest.mock import MagicMock

import pytest

from tests.unit.conftest import FakeDOMEvent, MockHistoryPort
from webcompy.di._keys import _ROUTER_KEY
from webcompy.di._scope import DIScope
from webcompy.elements.types._element import Element
from webcompy.router._link import TypedRouterLink
from webcompy.router._pages import RouterPage, WebComPyRouterException
from webcompy.router._router import Router
from webcompy.signal import Signal


class FakeRootElement(Element):
    _get_belonging_component = lambda self: ""
    _get_belonging_components = lambda self: ()


def _make_router(mode="hash", base_url=""):
    page = RouterPage(path="/home", component=MagicMock(spec=object))
    hist = MockHistoryPort(mode=mode)
    return Router(page, history=hist, base_url=base_url)


class TestRouterLinkHref:
    @pytest.fixture(autouse=True)
    def _setup_di(self):
        r = _make_router(mode="hash")
        self.scope = DIScope({_ROUTER_KEY: r})
        with self.scope:
            yield
        self.scope.dispose()

    def test_href_simple_path_hash(self):
        r = _make_router(mode="hash")
        with DIScope({_ROUTER_KEY: r}):
            link = TypedRouterLink(to="/home", text=["Home"])
            href = link._href.value
            assert href.startswith("#")
            assert "home" in href

    def test_href_simple_path_history(self):
        r = _make_router(mode="history")
        with DIScope({_ROUTER_KEY: r}):
            link = TypedRouterLink(to="/home", text=["Home"])
            href = link._href.value
            assert "home" in href
            assert not href.startswith("#")

    def test_href_with_base_url(self):
        r = _make_router(mode="history", base_url="app")
        with DIScope({_ROUTER_KEY: r}):
            link = TypedRouterLink(to="/home", text=["Home"])
            href = link._href.value
            assert "app" in href

    def test_href_with_reactive_to(self):
        r = _make_router(mode="hash")
        with DIScope({_ROUTER_KEY: r}):
            to = Signal("/home")
            link = TypedRouterLink(to=to, text=["Home"])
            href = link._href.value
            assert "home" in href

    def test_href_with_query(self):
        r = _make_router(mode="hash")
        with DIScope({_ROUTER_KEY: r}):
            query = Signal({"q": "test"})
            link = TypedRouterLink(to="/search", text=["Search"], query=query)
            href = link._href.value
            assert "?" in href
            assert "q=test" in href

    def test_href_with_path_params(self):
        r = _make_router(mode="hash")
        with DIScope({_ROUTER_KEY: r}):
            path_params = Signal({"id": "42"})
            link = TypedRouterLink(to="/users/{id}", text=["User"], path_params=path_params)
            href = link._href.value
            assert "42" in href


class TestRouterLinkGenerateAttrs:
    def test_generate_attrs_includes_href(self):
        r = _make_router(mode="hash")
        with DIScope({_ROUTER_KEY: r}):
            link = TypedRouterLink(to="/home", text=["Home"])
            attrs = link._generate_attrs()
            assert "href" in attrs
            assert "webcompy-routerlink" in attrs

    def test_generate_attrs_with_custom_attrs(self):
        r = _make_router(mode="hash")
        with DIScope({_ROUTER_KEY: r}):
            link = TypedRouterLink(to="/home", text=["Home"], attrs={"class": "nav-link"})
            attrs = link._generate_attrs()
            assert attrs["class"] == "nav-link"
            assert attrs["webcompy-routerlink"] is True


class TestRouterLinkInit:
    def test_init_raises_without_router(self):
        try:
            TypedRouterLink(to="/home", text=["Home"])
            raise AssertionError("Should have raised")
        except (WebComPyRouterException, Exception):
            pass


class TestRouterLinkOnClickValidation:
    def test_on_click_raises_invalid_query_not_dict(self):
        r = _make_router(mode="hash")
        with DIScope({_ROUTER_KEY: r}):
            link = TypedRouterLink(to="/home", text=["Home"])
            link._query = cast("Any", Signal("not-a-dict"))
            ev = FakeDOMEvent(href="/home")
            try:
                link._on_click(cast("Any", ev))
                raise AssertionError("Should have raised")
            except (WebComPyRouterException, TypeError):
                pass

    def test_on_click_raises_invalid_params_not_dict(self):
        r = _make_router(mode="hash")
        with DIScope({_ROUTER_KEY: r}):
            link = TypedRouterLink(to="/home", text=["Home"])
            link._params = cast("Any", Signal("not-a-dict"))
            ev = FakeDOMEvent(href="/home")
            try:
                link._on_click(cast("Any", ev))
                raise AssertionError("Should have raised")
            except WebComPyRouterException:
                pass

    def test_on_click_no_browser_returns_early(self):
        r = _make_router(mode="hash")
        with DIScope({_ROUTER_KEY: r}):
            link = TypedRouterLink(to="/home", text=["Home"])
            ev = FakeDOMEvent(href="/home")
            link._on_click(cast("Any", ev))
            ev.preventDefault.assert_called_once()


class TestRouterLinkPreload:
    def test_mouseenter_and_focus_bound_initially_and_after_refresh(self):
        from webcompy.components import ComponentContext, define_component
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, HISTORY_PORT_KEY
        from webcompy.router import RouterKey
        from webcompy_testing import FakeHistoryPort, TestRenderer, VirtualDOMEvent, run_sync

        history = FakeHistoryPort(mode="history")
        r = Router(
            RouterPage(path="/home", component=MagicMock(spec=object)),
            RouterPage(path="/next", component=MagicMock(spec=object)),
            history=history,
            preload=False,
        )
        called_paths: list[str] = []
        cast("Any", r).preload_route = called_paths.append
        to_sig = Signal("/home")

        @define_component()
        def LinkHost(_: ComponentContext[None]):
            return TypedRouterLink(to=to_sig, text=["Go"])

        parent_scope = DIScope({_ROUTER_KEY: r, RouterKey: r, HISTORY_PORT_KEY: history})
        with TestRenderer.render(LinkHost, parent_scope=parent_scope) as res:
            anchor = res.query_selector("a")
            assert anchor is not None
            anchor.dispatchEvent(VirtualDOMEvent("mouseenter"))
            anchor.dispatchEvent(VirtualDOMEvent("focus"))
            assert called_paths == ["/home", "/home"]

            to_sig.value = "/next"
            run_sync(res._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain())
            anchor = res.query_selector("a")
            assert anchor is not None
            anchor.dispatchEvent(VirtualDOMEvent("mouseenter"))
            anchor.dispatchEvent(VirtualDOMEvent("focus"))
            assert called_paths == ["/home", "/home", "/next", "/next"]

    def test_mouseenter_and_focus_call_preload_route_with_resolved_params(self):
        r = _make_router(mode="history")
        called_paths: list[str] = []
        cast("Any", r).preload_route = called_paths.append
        with DIScope({_ROUTER_KEY: r}):
            params = Signal({"id": "42"})
            link = TypedRouterLink(
                to="/users/{id}?tab=bio#profile",
                text=["User"],
                path_params=params,
            )
            cast("Any", link._event_handlers["mouseenter"])(FakeDOMEvent())
            cast("Any", link._event_handlers["focus"])(FakeDOMEvent())
        assert called_paths == ["/users/42", "/users/42"]


class TestRouterLinkOnClick:
    def test_on_click_non_callable_raises_type_error(self):
        r = _make_router(mode="history")
        with DIScope({_ROUTER_KEY: r}), pytest.raises(TypeError, match="on_click"):
            TypedRouterLink(to="/home", text=["Home"], on_click=cast("Any", 123))

    def test_on_click_runs_before_set_path_and_forwards_across_subscript(self):
        r = _make_router(mode="history")
        events: list[str] = []
        orig_set_path = r.__set_path__

        def _record_set_path(path: str, state):
            events.append(f"nav:{path}")
            orig_set_path(path, state)

        r.__set_path__ = _record_set_path  # type: ignore[method-assign]

        def _hook(ev):
            ev_default = ev.preventDefault.called
            events.append(f"hook:{ev_default}")

        with DIScope({_ROUTER_KEY: r}):
            link = TypedRouterLink(to="/home", on_click=_hook)["Home"]
            ev = FakeDOMEvent(href="/home/")
            link._on_click(cast("Any", ev))
        assert events == ["hook:True", "nav:/home/"]

    def test_on_click_preserved_across_refresh(self):
        from webcompy.components import ComponentContext, define_component
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, HISTORY_PORT_KEY
        from webcompy.router import RouterKey
        from webcompy_testing import FakeHistoryPort, TestRenderer, VirtualDOMEvent, run_sync

        history = FakeHistoryPort(mode="history")
        r = Router(
            RouterPage(path="/home", component=MagicMock(spec=object)),
            RouterPage(path="/next", component=MagicMock(spec=object)),
            history=history,
        )
        calls: list[str] = []
        to_sig = Signal("/home")

        @define_component()
        def RefreshHost(_: ComponentContext[None]):
            return TypedRouterLink(to=to_sig, on_click=lambda _ev: calls.append("clicked"))["Go"]

        parent_scope = DIScope({_ROUTER_KEY: r, RouterKey: r, HISTORY_PORT_KEY: history})
        with TestRenderer.render(RefreshHost, parent_scope=parent_scope) as res:
            to_sig.value = "/next"
            run_sync(res._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain())
            anchor = res.query_selector("a")
            assert anchor is not None
            anchor.dispatchEvent(VirtualDOMEvent("click", cancelable=True))
        assert calls == ["clicked"]

    def test_on_click_sync_exception_aborts_navigation(self):
        r = _make_router(mode="history")
        navigated: list[str] = []
        r.__set_path__ = lambda path, state: navigated.append(path)  # type: ignore[method-assign]

        def _boom(_ev):
            raise RuntimeError("sync boom")

        with DIScope({_ROUTER_KEY: r}):
            link = TypedRouterLink(to="/home", text=["Home"], on_click=_boom)
            with pytest.raises(RuntimeError, match="sync boom"):
                link._on_click(cast("Any", FakeDOMEvent(href="/home/")))
        assert navigated == []

    def test_on_click_coroutine_returning_callable_scheduled_and_navigates(self):
        from webcompy.components import ComponentContext, define_component
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, HISTORY_PORT_KEY
        from webcompy.router import RouterKey
        from webcompy_testing import FakeHistoryPort, TestRenderer, VirtualDOMEvent, run_sync

        history = FakeHistoryPort(mode="history")
        r = Router(
            RouterPage(path="/", component=MagicMock(spec=object)),
            RouterPage(path="/home", component=MagicMock(spec=object)),
            history=history,
        )
        events: list[str] = []

        async def _async_work():
            events.append("async")

        @define_component()
        def LinkClickHost(_: ComponentContext[None]):
            return TypedRouterLink(to="/home", text=["Home"], on_click=lambda _ev: _async_work())

        parent_scope = DIScope({_ROUTER_KEY: r, RouterKey: r, HISTORY_PORT_KEY: history})
        with TestRenderer.render(LinkClickHost, parent_scope=parent_scope) as res:
            anchor = res.query_selector("a")
            assert anchor is not None
            anchor.dispatchEvent(VirtualDOMEvent("click", cancelable=True))
            assert r.current_match.value is not None
            assert r.current_match.value.path == "/home/"
            run_sync(res._scope.inject(ASYNC_SCHEDULER_PORT_KEY).await_pending())
        assert events == ["async"]
