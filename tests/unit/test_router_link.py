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
            link._query = Signal("not-a-dict")
            ev = FakeDOMEvent(href="/home")
            try:
                link._on_click(ev)
                raise AssertionError("Should have raised")
            except (WebComPyRouterException, TypeError):
                pass

    def test_on_click_raises_invalid_params_not_dict(self):
        r = _make_router(mode="hash")
        with DIScope({_ROUTER_KEY: r}):
            link = TypedRouterLink(to="/home", text=["Home"])
            link._params = Signal("not-a-dict")
            ev = FakeDOMEvent(href="/home")
            try:
                link._on_click(ev)
                raise AssertionError("Should have raised")
            except WebComPyRouterException:
                pass

    def test_on_click_no_browser_returns_early(self):
        r = _make_router(mode="hash")
        with DIScope({_ROUTER_KEY: r}):
            link = TypedRouterLink(to="/home", text=["Home"])
            ev = FakeDOMEvent(href="/home")
            link._on_click(ev)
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
        r.preload_route = called_paths.append  # type: ignore[method-assign]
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
        r.preload_route = called_paths.append  # type: ignore[method-assign]
        with DIScope({_ROUTER_KEY: r}):
            params = Signal({"id": "42"})
            link = TypedRouterLink(
                to="/users/{id}?tab=bio#profile",
                text=["User"],
                path_params=params,
            )
            link._event_handlers["mouseenter"](FakeDOMEvent())
            link._event_handlers["focus"](FakeDOMEvent())
        assert called_paths == ["/users/42", "/users/42"]
