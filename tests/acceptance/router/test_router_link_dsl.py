"""Acceptance tests for RouterLink subscript children and zero intermediate edges."""

from __future__ import annotations

from typing import Any

import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.elements import ErrorBoundary, switch
from webcompy.exception import WebComPyException
from webcompy.html import div, span
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY
from webcompy.router import Router, RouterLink, use_router
from webcompy.signal import Signal
from webcompy_server import ServerRenderContext
from webcompy_testing import FakeHistoryPort, TestRenderer, VirtualDOMEvent, run_sync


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


@pytest.mark.spec("TEST-ROUTER-039")
def test_router_link_on_click_runs_before_navigation_across_subscript_text_and_reactive_to() -> None:
    router = _make_router()
    to_sig = Signal("/")
    events: list[tuple[str, bool, str | None]] = []
    active_routers: list[Router] = []

    def make_hook(label: str):
        def hook(ev: Any) -> None:
            current = active_routers[0].current_match.value
            events.append((label, bool(ev.defaultPrevented), current.path if current is not None else None))

        return hook

    @define_component()
    def NavComp(context: ComponentContext[None]):
        active_routers.append(use_router())
        return div[
            RouterLink(to="/docs", on_click=make_hook("sub"))["Docs"],
            RouterLink(to="/", text=["Home"], on_click=make_hook("text")),
            RouterLink(to=to_sig, on_click=make_hook("reactive"))["Dynamic"],
        ]

    app = WebComPyApp(
        root_component=NavComp,
        router=router,
        config=WebComPyAppConfig(base_url="/"),
        _render_context_class=ServerRenderContext,
    )
    ctx = app.create_render_context("/")
    try:
        with TestRenderer.render(NavComp, parent_scope=ctx.di_scope) as result:
            mounted_router = active_routers[0]
            links = result.query_selector_all("a")
            assert len(links) == 3
            assert links[2].getAttribute("href") == "/"

            links[0].dispatchEvent(VirtualDOMEvent("click", cancelable=True))
            assert mounted_router.current_match.value is not None
            assert mounted_router.current_match.value.path.rstrip("/") == "/docs"

            links[1].dispatchEvent(VirtualDOMEvent("click", cancelable=True))
            assert mounted_router.current_match.value is not None
            assert mounted_router.current_match.value.path == "/"

            to_sig.value = "/docs"
            run_sync(inject(ASYNC_SCHEDULER_PORT_KEY).await_pending())
            links = result.query_selector_all("a")
            assert links[2].getAttribute("href") == "/docs/"
            links[2].dispatchEvent(VirtualDOMEvent("click", cancelable=True))
            assert mounted_router.current_match.value is not None
            assert mounted_router.current_match.value.path.rstrip("/") == "/docs"

            assert events == [
                ("sub", True, "/"),
                ("text", True, "/docs/"),
                ("reactive", True, "/"),
            ]
    finally:
        ctx.dispose()


@pytest.mark.spec("TEST-ROUTER-039")
def test_router_link_on_click_supports_async_handlers_and_routes_sync_async_errors() -> None:
    router = _make_router()
    async_calls: list[str] = []
    caught_sync: list[str] = []
    caught_async: list[str] = []

    async def async_hook(ev: Any) -> None:
        async_calls.append(f"ok:{bool(ev.defaultPrevented)}")

    def sync_fail(_ev: Any) -> None:
        raise RuntimeError("sync click error")

    async def async_fail(_ev: Any) -> None:
        raise RuntimeError("async click error")

    @define_component()
    def AsyncOkComp(context: ComponentContext[None]):
        return div[RouterLink(to="/docs", on_click=async_hook)["Docs"]]

    @define_component()
    def SyncErrComp(context: ComponentContext[None]):
        return ErrorBoundary(
            lambda: RouterLink(to="/docs", on_click=sync_fail)["Docs"],
            lambda err, _reset: span[f"sync-fallback:{err}"],
            on_error=lambda err: caught_sync.append(str(err)),
            catch_events=True,
        )

    @define_component()
    def AsyncErrComp(context: ComponentContext[None]):
        return ErrorBoundary(
            lambda: RouterLink(to="/docs", on_click=async_fail)["Docs"],
            lambda err, _reset: span[f"async-fallback:{err}"],
            on_error=lambda err: caught_async.append(str(err)),
            catch_events=True,
        )

    app = WebComPyApp(
        root_component=AsyncOkComp,
        router=router,
        config=WebComPyAppConfig(base_url="/"),
        _render_context_class=ServerRenderContext,
    )
    ctx = app.create_render_context("/")
    try:
        with ctx.di_scope:
            mounted_router = use_router()
        with TestRenderer.render(AsyncOkComp, parent_scope=ctx.di_scope) as res_ok:
            link_ok = res_ok.query_selector("a")
            assert link_ok is not None
            link_ok.dispatchEvent(VirtualDOMEvent("click", cancelable=True))
            assert mounted_router.current_match.value is not None
            assert mounted_router.current_match.value.path.rstrip("/") == "/docs"
            run_sync(inject(ASYNC_SCHEDULER_PORT_KEY).await_pending())
            assert async_calls == ["ok:True"]
    finally:
        ctx.dispose()

    sync_router = _make_router()
    sync_app = WebComPyApp(
        root_component=SyncErrComp,
        router=sync_router,
        config=WebComPyAppConfig(base_url="/"),
        _render_context_class=ServerRenderContext,
    )
    sync_ctx = sync_app.create_render_context("/")
    try:
        with sync_ctx.di_scope:
            mounted_sync_router = use_router()
        with TestRenderer.render(SyncErrComp, parent_scope=sync_ctx.di_scope) as res_sync:
            link_sync = res_sync.query_selector("a")
            assert link_sync is not None
            link_sync.dispatchEvent(VirtualDOMEvent("click", cancelable=True))
            assert mounted_sync_router.current_match.value is not None
            assert mounted_sync_router.current_match.value.path == "/"
            assert caught_sync == ["sync click error"]
            assert "sync-fallback:sync click error" in res_sync.to_html()
    finally:
        sync_ctx.dispose()

    async_router = _make_router()
    async_app = WebComPyApp(
        root_component=AsyncErrComp,
        router=async_router,
        config=WebComPyAppConfig(base_url="/"),
        _render_context_class=ServerRenderContext,
    )
    async_ctx = async_app.create_render_context("/")
    try:
        with async_ctx.di_scope:
            mounted_async_router = use_router()
        with TestRenderer.render(AsyncErrComp, parent_scope=async_ctx.di_scope) as res_async:
            link_async = res_async.query_selector("a")
            assert link_async is not None
            link_async.dispatchEvent(VirtualDOMEvent("click", cancelable=True))
            assert mounted_async_router.current_match.value is not None
            assert mounted_async_router.current_match.value.path.rstrip("/") == "/docs"
            run_sync(inject(ASYNC_SCHEDULER_PORT_KEY).await_pending())
            assert caught_async == ["async click error"]
            assert "async-fallback:async click error" in res_async.to_html()
    finally:
        async_ctx.dispose()


@pytest.mark.spec("TEST-ROUTER-039")
def test_router_link_on_click_rejects_non_callable_and_leaves_zero_intermediate_edges() -> None:
    router = _make_router()
    to_sig = Signal("/docs")
    bad_handler: Any = 123

    @define_component()
    def DummyRoot(context: ComponentContext[None]):
        return div["dummy"]

    app = WebComPyApp(
        root_component=DummyRoot,
        router=router,
        config=WebComPyAppConfig(base_url="/"),
        _render_context_class=ServerRenderContext,
    )
    ctx = app.create_render_context("/docs")
    try:
        with ctx.di_scope:
            with pytest.raises(TypeError, match="on_click"):
                _ = RouterLink(to="/docs", on_click=bad_handler)

            active_router = use_router()
            unmounted = RouterLink(to=to_sig, active_class="active", on_click=lambda _ev: None)["Docs"]
            assert unmounted is not None
            assert _consumer_count(to_sig) == 0
            assert _consumer_count(active_router.current_match) == 0
    finally:
        ctx.dispose()

