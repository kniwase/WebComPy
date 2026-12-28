"""Unit tests for component styling integration in routers and RouterLink."""

from __future__ import annotations

from typing import Any, ClassVar, cast

import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue, div, switch
from webcompy.router import Router, RouterLink, RouterView, SubRouter
from webcompy.router._pages import WebComPyRouterException
from webcompy.signal import Signal
from webcompy_server import ServerRenderContext
from webcompy_testing import FakeHistoryPort, TestRenderer


def _consumer_count(sig: Any) -> int:
    count = 0
    edge = sig.consumers
    while edge is not None:
        if edge.active:
            count += 1
        edge = edge.next_consumer
    return count


def _make_router() -> Router:
    def HomePage(context: ComponentContext[Any]):
        return div["home"]

    def DocsPage(context: ComponentContext[Any]):
        return div["docs"]

    router = Router(history=FakeHistoryPort(mode="history"))
    router.add_page("/", HomePage)
    router.add_page("/docs", DocsPage)
    return router


def test_router_page_accepts_static_cls_and_rejects_reactive_signal() -> None:
    from webcompy.css import StyleSheet

    class PageStyles(StyleSheet):
        root: ClassVar[dict[str, str]] = {"padding": "1rem"}

    root_cls = cast("ClassValue", PageStyles.root)
    router = Router(history=FakeHistoryPort(mode="history"), preload=False)

    @router.page("/", cls=root_cls)
    def StyledHomePage(context: ComponentContext[Any]):
        return div["home"]

    with TestRenderer.render(StyledHomePage) as result:
        host = result.query_selector("home-page")
        assert host is not None
        classes = (host.getAttribute("class") or "").split()
        assert str(root_cls) in classes

    with pytest.raises(TypeError):

        @router.page("/bad", cls=Signal("bad"))
        def BadPage(context: ComponentContext[Any]):
            return div["bad"]


def test_router_predecorated_generator_with_cls_conflicts() -> None:
    @define_component(custom_element_name="predecorated-home")
    def PredecoratedHome(context: ComponentContext[Any]):
        return div["home"]

    router = Router(history=FakeHistoryPort(mode="history"), preload=False)
    with pytest.raises(WebComPyRouterException, match=r"cls|custom_element_name"):
        router.page("/", cls="extra")(PredecoratedHome)
    assert router.__pages__ == ()


def test_subrouter_layout_and_not_found_cls_reach_host_wrappers() -> None:
    router = Router(history=FakeHistoryPort(mode="history"), preload=False)
    sub = SubRouter(prefix="/docs")

    @sub.layout(cls="docs-shell")
    def DocsLayout(context: ComponentContext[Any]):
        return div[RouterView()]

    @sub.page("/{slug}")
    def DocsArticle(context: ComponentContext[Any]):
        return div["article"]

    router.include_router(sub)

    @router.not_found(cls="missing-shell")
    def MissingPage(context: ComponentContext[Any]):
        return div["missing"]

    @define_component(custom_element_name="router-styling-root")
    def StylingRoot(context: ComponentContext[Any]):
        return RouterView()

    with TestRenderer.render(StylingRoot, parent_scope=_router_scope(router)) as result:
        router.__set_path__("/docs/intro", None)
        layout = result.query_selector("docs-layout")
        assert layout is not None
        assert "docs-shell" in (layout.getAttribute("class") or "").split()
        article = result.query_selector("docs-slug-page")
        assert article is not None and result.find_by_text("article") is not None
        router.__set_path__("/unknown", None)
        missing = result.query_selector("not-found-page")
        assert missing is not None
        assert "missing-shell" in (missing.getAttribute("class") or "").split()


def _router_scope(router: Router) -> Any:
    from webcompy.di import DIScope
    from webcompy.di._keys import _ROUTER_KEY

    scope = DIScope()
    scope.provide(_ROUTER_KEY, router)
    return scope


def test_router_link_cls_orders_before_active_class_updates_and_registers_rules() -> None:
    from webcompy.css import StyleSheet

    class LinkStyles(StyleSheet):
        base: ClassVar[dict[str, str]] = {"text-decoration": "none"}

    base_cls = cast("ClassValue", LinkStyles.base)
    pin = Signal(False)
    router = _make_router()

    @define_component(custom_element_name="link-styling-nav")
    def Nav(context: ComponentContext[Any]):
        return div[
            RouterLink(
                to="/docs",
                cls=[base_cls, {"pinned": pin}],
                active_class="is-active",
            )["Docs"]
        ]

    app = WebComPyApp(
        root_component=Nav,
        router=router,
        config=WebComPyAppConfig(base_url="/"),
        _render_context_class=ServerRenderContext,
    )
    ctx = app.create_render_context("/docs")
    try:
        with TestRenderer.render(Nav, parent_scope=ctx.di_scope) as result:
            link = result.query_selector("a")
            assert link is not None
            assert (link.getAttribute("class") or "").split() == [str(base_cls), "is-active"]
            assert ctx._critical_css.render_css().count(str(base_cls)) >= 1
            pin.value = True
            assert (link.getAttribute("class") or "").split() == [str(base_cls), "pinned", "is-active"]
            assert str(base_cls) in ctx._critical_css.render_css()
    finally:
        ctx.dispose()


def test_router_link_discarded_intermediate_zero_edges_and_attrs_class_collision() -> None:
    router = _make_router()
    to_sig = Signal("/docs")
    pin = Signal(True)
    with pytest.raises(TypeError):
        RouterLink(to="/docs", cls="a", attrs={"class": "b"})

    app = WebComPyApp(
        root_component=define_component(custom_element_name="discard-root")(lambda _c: div["x"]),
        router=router,
        config=WebComPyAppConfig(base_url="/"),
        _render_context_class=ServerRenderContext,
    )
    ctx = app.create_render_context("/docs")
    try:
        with ctx.di_scope:
            discarded = RouterLink(to=to_sig, cls=["base", {"pinned": pin}], active_class="is-active")["Docs"]
            assert discarded is not None
            assert _consumer_count(to_sig) == 0
            assert _consumer_count(pin) == 0
            assert _consumer_count(ctx._router.current_match) == 0 if ctx._router is not None else True
    finally:
        ctx.dispose()


def test_router_link_cls_cleans_up_edges_on_unmount() -> None:
    router = _make_router()
    pin = Signal(True)
    show = Signal(True)

    @define_component(custom_element_name="unmount-link-root")
    def Root(context: ComponentContext[Any]):
        return div[
            switch(
                {
                    "case": show,
                    "generator": lambda: RouterLink(
                        to="/docs", cls=["base", {"pinned": pin}], active_class="is-active"
                    )["Docs"],
                },
                default=lambda: div["off"],
            )
        ]

    app = WebComPyApp(
        root_component=Root,
        router=router,
        config=WebComPyAppConfig(base_url="/"),
        _render_context_class=ServerRenderContext,
    )
    ctx = app.create_render_context("/docs")
    try:
        with TestRenderer.render(Root, parent_scope=ctx.di_scope) as result:
            link = result.query_selector("a")
            assert link is not None
            assert _consumer_count(pin) > 0
            show.value = False
            assert _consumer_count(pin) == 0
    finally:
        ctx.dispose()


def test_router_link_cls_cleans_up_owned_computed_edges_on_unmount() -> None:
    from webcompy.signal._computed import _OwnedComputed

    router = _make_router()
    source = Signal("tone")
    owned = _OwnedComputed(lambda: source.value)
    show = Signal(True)

    @define_component(custom_element_name="owned-cls-link-root")
    def Root(context: ComponentContext[Any]):
        return div[
            switch(
                {
                    "case": show,
                    "generator": lambda: RouterLink(to="/x", cls=[owned])["X"],
                },
                default=lambda: div["off"],
            )
        ]

    app = WebComPyApp(
        root_component=Root,
        router=router,
        config=WebComPyAppConfig(base_url="/"),
        _render_context_class=ServerRenderContext,
    )
    ctx = app.create_render_context("/")
    try:
        with TestRenderer.render(Root, parent_scope=ctx.di_scope) as result:
            link = result.query_selector("a")
            assert link is not None
            assert link.getAttribute("class") == "tone"
            assert _consumer_count(source) > 0
            assert _consumer_count(owned) > 0
            show.value = False
            assert _consumer_count(source) == 0
            assert _consumer_count(owned) == 0
    finally:
        ctx.dispose()
