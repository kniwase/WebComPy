"""Acceptance tests for RouterLink subscript children and zero intermediate edges."""

from __future__ import annotations

from typing import Any

import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.elements import switch
from webcompy.exception import WebComPyException
from webcompy.html import div, span
from webcompy.router import Router, RouterLink, use_router
from webcompy.signal import Signal
from webcompy_server import ServerRenderContext
from webcompy_testing import FakeHistoryPort, TestRenderer, VirtualDOMEvent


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


@pytest.mark.spec("TEST-ROUTER-038")
def test_router_link_subscript_children_navigate_and_apply_active_class() -> None:
    router = _make_router()

    @define_component()
    def NavComp(context: ComponentContext[None]):
        return div[
            RouterLink(to="/docs", active_class="active")[span["Docs"], " Guide"],
            RouterLink(to="/", text=["Home"]),
        ]

    app = WebComPyApp(
        root_component=NavComp,
        router=router,
        config=WebComPyAppConfig(base_url="/"),
        _render_context_class=ServerRenderContext,
    )
    ctx = app.create_render_context("/docs")
    try:
        with TestRenderer.render(NavComp, parent_scope=ctx.di_scope) as result:
            links = result.query_selector_all("a")
            assert len(links) == 2
            docs_link = links[0]
            home_link = links[1]
            assert docs_link.getAttribute("class") == "active"
            assert docs_link.getAttribute("aria-current") == "page"
            assert ">Docs</span> Guide" in result.to_html()
            assert home_link.textContent == "Home"

            home_link.dispatchEvent(VirtualDOMEvent("click"))
            assert docs_link.getAttribute("class") is None
            assert docs_link.getAttribute("aria-current") is None
    finally:
        ctx.dispose()


@pytest.mark.spec("TEST-ROUTER-038")
def test_router_link_discarded_intermediate_leaves_zero_reactive_edges() -> None:
    router = _make_router()
    to_sig = Signal("/docs")
    show = Signal(True)

    @define_component()
    def DummyRoot(context: ComponentContext[None]):
        return div["dummy"]

    active_routers: list[Router] = []

    @define_component()
    def SubscriptComp(context: ComponentContext[None]):
        active_routers.append(use_router())
        return div[
            switch(
                {
                    "case": show,
                    "generator": lambda: RouterLink(to=to_sig, active_class="active")["Docs"],
                },
                default=lambda: span["off"],
            )
        ]

    app = WebComPyApp(
        root_component=DummyRoot,
        router=router,
        config=WebComPyAppConfig(base_url="/"),
        _render_context_class=ServerRenderContext,
    )
    ctx = app.create_render_context("/docs")
    try:
        with ctx.di_scope:
            active_router = use_router()
            unmounted = RouterLink(to=to_sig, active_class="active")["Docs"]
            assert unmounted is not None
            assert _consumer_count(to_sig) == 0
            assert _consumer_count(active_router.current_match) == 0

        with TestRenderer.render(SubscriptComp, parent_scope=ctx.di_scope) as result:
            assert result.query_selector("a") is not None
            mounted_router = active_routers[0]
            assert _consumer_count(to_sig) > 0
            assert _consumer_count(mounted_router.current_match) > 0

            show.value = False
            assert _consumer_count(to_sig) == 0
            assert _consumer_count(mounted_router.current_match) == 0
    finally:
        ctx.dispose()


@pytest.mark.spec("TEST-ROUTER-038")
def test_router_link_rejects_conflicting_text_and_subscript_children() -> None:
    router = _make_router()

    @define_component()
    def ConflictComp(context: ComponentContext[None]):
        with pytest.raises(WebComPyException, match=r"(?i)text|subscript|children") as exc1:
            _ = RouterLink(to="/docs", text=["Docs"])["Duplicate"]
        assert type(exc1.value).__name__ == "WebComPyRouterException"
        with pytest.raises(WebComPyException, match=r"(?i)text|subscript|children") as exc2:
            _ = RouterLink(to="/docs")["A"]["B"]
        assert type(exc2.value).__name__ == "WebComPyRouterException"
        return div["ok"]

    app = WebComPyApp(
        root_component=ConflictComp,
        router=router,
        config=WebComPyAppConfig(base_url="/"),
        _render_context_class=ServerRenderContext,
    )
    ctx = app.create_render_context("/docs")
    try:
        with TestRenderer.render(ConflictComp, parent_scope=ctx.di_scope):
            pass
    finally:
        ctx.dispose()


@pytest.mark.spec("TEST-ROUTER-038")
def test_router_link_reactive_to_preserves_subscript_child_reactive_bindings() -> None:
    router = _make_router()
    to_sig = Signal("/docs")
    flag = Signal(False)

    @define_component()
    def NavComp(context: ComponentContext[None]):
        return div[RouterLink(to=to_sig, active_class="active")[span(id="link-label", cls={"hl": flag})["Docs"],]]

    app = WebComPyApp(
        root_component=NavComp,
        router=router,
        config=WebComPyAppConfig(base_url="/"),
        _render_context_class=ServerRenderContext,
    )
    ctx = app.create_render_context("/docs")
    try:
        with TestRenderer.render(NavComp, parent_scope=ctx.di_scope) as result:
            link = result.query_selector("a")
            label = result.find_by_attribute("id", "link-label")
            assert link is not None and label is not None
            assert link.getAttribute("href") == "/docs/"
            assert label.getAttribute("class") is None

            to_sig.value = "/"
            assert link.getAttribute("href") == "/"

            flag.value = True
            label_after = result.find_by_attribute("id", "link-label")
            assert label_after is not None
            assert label_after is label
            assert label_after.getAttribute("class") == "hl"
    finally:
        ctx.dispose()
