from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

import pytest

from tests.unit.conftest import MockHistoryPort
from webcompy.components import ComponentContext, define_component
from webcompy.di import DIScope
from webcompy.di._keys import _ROUTER_KEY
from webcompy.elements import raw as html
from webcompy.router import Router, RouterContext, RouterView
from webcompy_testing import TestRenderer

if TYPE_CHECKING:
    from webcompy_testing import TestRendererResult

_setup_counts: dict[str, list[int]] = {}


def _count(name: str) -> int:
    counts = _setup_counts.setdefault(name, [0])
    counts[0] += 1
    return counts[0]


def _reset_counts() -> None:
    _setup_counts.clear()


@define_component()
def RootLayout(context: ComponentContext[None]):
    return html.DIV({"data-testid": "root"}, RouterView())


@define_component()
def DocsLayout(context: ComponentContext[RouterContext]):
    _count("DocsLayout")
    return html.DIV(
        {"data-testid": "docs-layout"},
        html.SPAN({"data-testid": "docs-layout-count"}, str(_setup_counts["DocsLayout"][0])),
        RouterView(),
    )


@define_component()
def GuidePage(context: ComponentContext[RouterContext]):
    _count("GuidePage")
    return html.DIV({"data-testid": "guide-page"}, f"guide-{_setup_counts['GuidePage'][0]}")


@define_component()
def ApiPage(context: ComponentContext[RouterContext]):
    _count("ApiPage")
    return html.DIV({"data-testid": "api-page"}, f"api-{_setup_counts['ApiPage'][0]}")


@define_component()
def ParamPage(context: ComponentContext[RouterContext]):
    _count("ParamPage")
    return html.DIV(
        {"data-testid": "param-page"},
        html.SPAN({"data-testid": "param-name"}, str(context.props.path_params.get("name"))),
        html.SPAN({"data-testid": "param-count"}, str(_setup_counts["ParamPage"][0])),
    )


@define_component()
def DeepNestedPage(context: ComponentContext[RouterContext]):
    _count("DeepNestedPage")
    return html.DIV({"data-testid": "deep-nested-page"}, "deep")


@define_component()
def NotFoundPage(context: ComponentContext[RouterContext]):
    _count("NotFoundPage")
    return html.DIV({"data-testid": "not-found-page"}, "default")


@define_component()
def DeepLayout(context: ComponentContext[RouterContext]):
    _count("DeepLayout")
    return html.DIV(
        {"data-testid": "deep-layout"},
        RouterView(),
        RouterView(),
    )


@define_component()
def LevelOneLeaf(context: ComponentContext[RouterContext]):
    _count("LevelOneLeaf")
    return html.DIV(
        {"data-testid": "leaf-page"},
        html.DIV({"data-testid": "deep-slot"}, RouterView()),
    )


def _make_router(*, mode: Any = "hash") -> tuple[Router, MockHistoryPort]:
    _reset_counts()
    hist = MockHistoryPort(mode=mode)
    router = Router(
        {
            "path": "/docs",
            "component": DocsLayout,
            "children": [
                {"path": "/guide", "component": GuidePage},
                {"path": "/api", "component": ApiPage},
                {"path": "/{name}", "component": ParamPage},
                {
                    "path": "/deep",
                    "component": DeepLayout,
                    "children": [{"path": "/x", "component": DeepNestedPage}],
                },
            ],
        },
        history=hist,
        preload=False,
    )
    return router, hist


def _render(router: Router) -> TestRendererResult:
    scope = DIScope()
    scope.provide(_ROUTER_KEY, router)
    return TestRenderer.render(RootLayout, parent_scope=scope)


class TestRouterViewLevelRendering:
    def test_root_view_renders_layout_and_nested_view_renders_leaf(self):
        router, hist = _make_router()
        hist.navigate("/docs/guide", None)
        with _render(router) as result:
            assert result.find_by_attribute("data-testid", "docs-layout") is not None
            assert result.find_by_attribute("data-testid", "guide-page") is not None
            assert result.find_by_attribute("data-testid", "api-page") is None

    def test_view_deeper_than_chain_renders_empty(self):
        router, hist = _make_router()
        hist.navigate("/docs/deep/x", None)
        with _render(router) as result:
            assert result.find_by_attribute("data-testid", "deep-layout") is not None
            assert result.find_by_attribute("data-testid", "deep-nested-page") is not None

        hist.navigate("/docs/guide", None)
        with _render(router) as result:
            assert result.find_by_attribute("data-testid", "docs-layout") is not None
            assert result.find_by_attribute("data-testid", "guide-page") is not None

    def test_mounted_view_deeper_than_chain_renders_empty(self):
        hist = MockHistoryPort(mode="hash")
        router = Router(
            {
                "path": "/docs",
                "component": DocsLayout,
                "children": [{"path": "/guide", "component": LevelOneLeaf}],
            },
            history=hist,
            preload=False,
        )
        _reset_counts()
        hist.navigate("/docs/guide", None)
        with _render(router) as result:
            assert result.find_by_attribute("data-testid", "leaf-page") is not None
            deep_slot = result.find_by_attribute("data-testid", "deep-slot")
            assert deep_slot is not None
            assert deep_slot.childNodes.length == 0, "depth-2 view must render empty when the chain has 2 levels"
            assert _setup_counts["LevelOneLeaf"][0] == 1

    def test_no_match_renders_empty_view(self):
        router, hist = _make_router()
        hist.navigate("/nonexistent", None)
        with _render(router) as result:
            assert result.find_by_attribute("data-testid", "root") is not None
            assert result.find_by_attribute("data-testid", "docs-layout") is None

    def test_no_match_with_default_renders_default(self):
        hist = MockHistoryPort(mode="hash")
        router = Router(
            {"path": "/docs", "component": DocsLayout},
            default=NotFoundPage,
            history=hist,
            preload=False,
        )
        _reset_counts()
        hist.navigate("/nonexistent", None)
        with _render(router) as result:
            assert result.find_by_attribute("data-testid", "not-found-page") is not None
            assert _setup_counts["NotFoundPage"][0] == 1

            router.__set_path__("/docs", None)

            assert result.find_by_attribute("data-testid", "docs-layout") is not None
            assert result.find_by_attribute("data-testid", "not-found-page") is None

            router.__set_path__("/another-missing", None)

            assert result.find_by_attribute("data-testid", "not-found-page") is not None
            assert _setup_counts["NotFoundPage"][0] == 2, "default must remount on path change"

    def test_no_match_without_default_shows_not_found_text(self):
        router, hist = _make_router()
        hist.navigate("/nonexistent", None)
        with _render(router) as result:
            assert result.find_by_text("Not Found") is not None


class TestRouterViewReuse:
    def test_sibling_navigation_preserves_parent_instance(self):
        router, hist = _make_router()
        hist.navigate("/docs/guide", None)
        with _render(router) as result:
            assert result.find_by_attribute("data-testid", "guide-page") is not None
            assert _setup_counts["DocsLayout"][0] == 1
            assert _setup_counts["GuidePage"][0] == 1

            router.__set_path__("/docs/api", None)

            assert result.find_by_attribute("data-testid", "api-page") is not None
            assert result.find_by_attribute("data-testid", "guide-page") is None
            assert _setup_counts["DocsLayout"][0] == 1, "layout setup must NOT re-run"
            assert _setup_counts["ApiPage"][0] == 1
            assert _setup_counts["GuidePage"][0] == 1

    def test_deeper_view_reacts_when_ancestor_preserved(self):
        router, hist = _make_router()
        hist.navigate("/docs/guide", None)
        with _render(router) as result:
            assert result.find_by_attribute("data-testid", "guide-page") is not None
            assert _setup_counts["GuidePage"][0] == 1

            router.__set_path__("/docs/api", None)

            # The remount guard must NOT over-skip: with all ancestors preserved,
            # the depth-1 view reacts on its own and remounts the leaf once.
            assert _setup_counts["DocsLayout"][0] == 1, "layout must be preserved"
            assert _setup_counts["ApiPage"][0] == 1, "leaf must be created exactly once"
            assert result.find_by_attribute("data-testid", "api-page") is not None
            assert result.find_by_attribute("data-testid", "guide-page") is None

    def test_param_change_remounts_leaf_only(self):
        router, hist = _make_router()
        hist.navigate("/docs/foo", None)
        with _render(router) as result:
            assert result.find_by_attribute("data-testid", "param-page") is not None
            assert _setup_counts["DocsLayout"][0] == 1
            assert _setup_counts["ParamPage"][0] == 1
            param_name = result.find_by_attribute("data-testid", "param-name")
            assert param_name is not None
            assert param_name.textContent == "foo"

            router.__set_path__("/docs/bar", None)

            assert _setup_counts["DocsLayout"][0] == 1, "layout setup must NOT re-run"
            assert _setup_counts["ParamPage"][0] == 2, "leaf must remount on param change"
            param_name = result.find_by_attribute("data-testid", "param-name")
            assert param_name is not None
            assert param_name.textContent == "bar"

    def test_query_change_remounts_level(self):
        router, hist = _make_router()
        hist.navigate("/docs/guide", None)
        with _render(router) as result:
            assert result.find_by_attribute("data-testid", "guide-page") is not None
            assert _setup_counts["GuidePage"][0] == 1

            router.__set_path__("/docs/guide?tab=b", None)

            # query is part of every level identity -> layout remounts too.
            # the depth-1 view defers to the remounting layout (no transient
            # leaf creation), so the leaf is created exactly once by the fresh
            # nested view inside the new layout.
            assert _setup_counts["DocsLayout"][0] == 2, "layout must remount (query is part of level identity)"
            assert _setup_counts["GuidePage"][0] == 2, "leaf must be created once (no transient creation)"
            assert result.find_by_attribute("data-testid", "guide-page") is not None

    def test_navigating_away_destroys_and_back_remounts(self):
        router, hist = _make_router()
        hist.navigate("/docs/guide", None)
        with _render(router) as result:
            assert result.find_by_attribute("data-testid", "guide-page") is not None
            assert _setup_counts["DocsLayout"][0] == 1

            router.__set_path__("/nonexistent", None)

            assert result.find_by_attribute("data-testid", "docs-layout") is None
            assert result.find_by_attribute("data-testid", "guide-page") is None

            router.__set_path__("/docs/guide", None)

            assert result.find_by_attribute("data-testid", "docs-layout") is not None
            assert result.find_by_attribute("data-testid", "guide-page") is not None
            assert _setup_counts["DocsLayout"][0] == 2, "layout must remount after no-match"

    def test_ancestor_param_change_remounts_descendants(self):
        router, hist = MockHistoryPort(mode="hash"), None
        _reset_counts()

        def _param_route_router() -> tuple[Router, MockHistoryPort]:
            hist = MockHistoryPort(mode="hash")
            router = Router(
                {
                    "path": "/users/{uid}",
                    "component": DocsLayout,
                    "children": [{"path": "/docs/{name}", "component": ParamPage}],
                },
                history=hist,
                preload=False,
            )
            return router, hist

        router, hist = _param_route_router()
        hist.navigate("/users/1/docs/a", None)
        with _render(router) as result:
            assert _setup_counts["DocsLayout"][0] == 1
            assert _setup_counts["ParamPage"][0] == 1
            param_name = result.find_by_attribute("data-testid", "param-name")
            assert param_name is not None
            assert param_name.textContent == "a"

            router.__set_path__("/users/2/docs/b", None)

            assert _setup_counts["DocsLayout"][0] == 2, "ancestor param change must remount layout"
            assert _setup_counts["ParamPage"][0] == 2, "descendant must be created once (no transient creation)"
            param_name = result.find_by_attribute("data-testid", "param-name")
            assert param_name is not None
            assert param_name.textContent == "b"


class TestRouterViewInFlightNavigation:
    def test_stale_route_render_callbacks_are_skipped(self):
        import asyncio

        from webcompy.components._component import _active_app_context
        from webcompy.components._hooks import on_after_rendering

        fired: list[str] = []

        @define_component()
        def HomePage(context: ComponentContext[RouterContext]):
            return html.DIV({"data-testid": "home-page"}, "home")

        @define_component()
        async def SlowPage(context: ComponentContext[RouterContext]):
            @on_after_rendering
            def after():
                fired.append("slow")

            await asyncio.sleep(0.02)
            return html.DIV({"data-testid": "slow-page"}, "slow")

        @define_component()
        async def FastPage(context: ComponentContext[RouterContext]):
            @on_after_rendering
            def after():
                fired.append("fast")

            await asyncio.sleep(0.001)
            return html.DIV({"data-testid": "fast-page"}, "fast")

        class _FakeDeferApp:
            def __init__(self):
                self._defer_depth = 0
                self._deferred_callbacks: list = []

        pages = [
            {"path": "/home", "component": HomePage},
            {"path": "/slow", "component": SlowPage},
            {"path": "/fast", "component": FastPage},
        ]
        hist = MockHistoryPort(mode="hash")
        router = Router(*cast("Any", pages), history=hist, preload=False)
        hist.navigate("/home", None)
        _reset_counts()
        with _render(router) as result:
            view = result._instance._children[0]._children[0]

            scratch = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
            cast("Any", scratch._history).navigate("/slow", None)
            match_slow = scratch.current_match.value
            cast("Any", scratch._history).navigate("/fast", None)
            match_fast = scratch.current_match.value

            fake_app = _FakeDeferApp()
            token = _active_app_context.set(cast("Any", fake_app))
            try:
                from webcompy_testing._utils import run_sync

                async def _race():
                    await asyncio.gather(
                        cast("Any", view)._on_match_changed(match_slow),
                        cast("Any", view)._on_match_changed(match_fast),
                    )

                run_sync(_race())
            finally:
                _active_app_context.reset(token)

            assert fired == ["fast"], "stale render callbacks must not run after a newer navigation committed"
            assert cast("Any", view)._mounted_component is not None
            assert fake_app._defer_depth == 0, "defer depth must be balanced after a stale render"

    @pytest.mark.asyncio
    async def test_outgoing_dom_stays_attached_while_async_destination_awaits(self):
        import asyncio

        gate = asyncio.Event()

        @define_component()
        def RouteA(context: ComponentContext[RouterContext]):
            return html.DIV({"data-testid": "route-a"}, "page-a")

        @define_component()
        async def AsyncRouteB(context: ComponentContext[RouterContext]):
            await gate.wait()
            return html.DIV({"data-testid": "route-b"}, "page-b")

        pages = [
            {"path": "/a", "component": RouteA},
            {"path": "/b", "component": AsyncRouteB},
        ]
        hist = MockHistoryPort(mode="hash")
        router = Router(*cast("Any", pages), history=hist, preload=False)
        hist.navigate("/a", None)
        with _render(router) as result:
            view = result._instance._children[0]._children[0]
            a_identity = cast("Any", view)._mounted_identity

            scratch = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
            cast("Any", scratch._history).navigate("/b", None)
            match_b = scratch.current_match.value

            swap_task = asyncio.create_task(cast("Any", view)._on_match_changed(match_b))
            await asyncio.sleep(0)

            assert result.find_by_attribute("data-testid", "route-a") is not None
            assert result.find_by_attribute("data-testid", "route-b") is None
            assert cast("Any", view)._mounted_identity == a_identity

            gate.set()
            await swap_task

            assert result.find_by_attribute("data-testid", "route-a") is None
            assert result.find_by_attribute("data-testid", "route-b") is not None

    @pytest.mark.asyncio
    async def test_ssr_prerendered_nodes_not_falsely_adopted_during_staging(self, fake_browser_full, eager_scheduler):
        import asyncio

        from tests.unit.test_hydration_preservation_helpers import make_prerendered_parent, prerendered_div
        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY, _HEAD_PROPS_KEY
        from webcompy.di._scope import _active_di_scope
        from webcompy.ports._keys import CUSTOM_ELEMENT_PORT_KEY
        from webcompy_testing import FakeCustomElementPort, FakeDOMNode

        gate = asyncio.Event()

        @define_component()
        def SsrRouteA(context: ComponentContext[RouterContext]):
            return html.DIV({"data-testid": "page-shell", "class": "docs-page"}, "from-ssr")

        @define_component()
        async def AsyncRouteB(context: ComponentContext[RouterContext]):
            await gate.wait()
            return html.DIV({"data-testid": "page-shell", "class": "docs-page"}, "from-b")

        pages = [
            {"path": "/a", "component": SsrRouteA},
            {"path": "/b", "component": AsyncRouteB},
        ]
        hist = MockHistoryPort(mode="history")
        router = Router(*cast("Any", pages), history=hist, preload=False)
        hist.navigate("/a", None)

        scope = _active_di_scope.get(None)
        assert scope is not None
        scope.provide(_ROUTER_KEY, router)
        scope.provide(_HEAD_PROPS_KEY, HeadPropsStore())
        scope.provide(_COMPONENT_STORE_KEY, ComponentStore())
        scope.provide(CUSTOM_ELEMENT_PORT_KEY, FakeCustomElementPort())

        view = RouterView()
        content_ssr = prerendered_div("from-ssr")
        content_ssr.setAttribute("data-testid", "page-shell")
        content_ssr.setAttribute("class", "docs-page")
        page_ssr = FakeDOMNode("ssr-route-a")
        page_ssr.__webcompy_prerendered_node__ = True
        page_ssr.appendChild(content_ssr)
        parent = make_prerendered_parent(page_ssr)
        view._parent = parent
        view._node_idx = 0
        parent._children = [view]

        view._hydrate_node()
        await view._render()
        await eager_scheduler.await_pending()

        writes_before_nav = content_ssr.textContent_write_count
        attrs_before_nav = content_ssr.setAttribute_count

        scratch = Router(*cast("Any", pages), history=MockHistoryPort(mode="history"), preload=False)
        cast("Any", scratch._history).navigate("/b", None)
        match_b = scratch.current_match.value

        swap_task = asyncio.create_task(cast("Any", view)._on_match_changed(match_b))
        await asyncio.sleep(0)

        assert page_ssr.parentNode is parent._node_cache
        assert content_ssr.textContent == "from-ssr"
        assert content_ssr.textContent_write_count == writes_before_nav
        assert content_ssr.setAttribute_count == attrs_before_nav

        gate.set()
        await swap_task

        assert page_ssr.parentNode is None
        assert parent._node_cache is not None
        assert parent._node_cache.childNodes.length == 1
        new_node = parent._node_cache.childNodes[0]
        assert new_node is not page_ssr
        assert new_node.textContent == "from-b"

    @pytest.mark.asyncio
    async def test_nested_router_view_staging_with_siblings(self, monkeypatch):
        import asyncio

        from webcompy.ports._async_scheduler import AsyncSchedulerPort
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

        gate = asyncio.Event()

        class _LiveTaskScheduler(AsyncSchedulerPort):
            def __init__(self) -> None:
                self.tasks: list[asyncio.Task[object]] = []

            def schedule(self, coro, *, render: bool = False):
                task = asyncio.create_task(coro)
                self.tasks.append(task)
                return task

            async def await_pending(self, *, only_render: bool = False) -> None:
                while self.tasks:
                    batch = self.tasks[:]
                    self.tasks.clear()
                    await asyncio.gather(*batch)

        @define_component()
        def ChromeRoot(context: ComponentContext[None]):
            return html.DIV(
                {"data-testid": "chrome-root"},
                html.HEADER({"data-testid": "hdr"}, "hdr"),
                RouterView(),
                html.FOOTER({"data-testid": "ftr"}, "ftr"),
            )

        @define_component()
        def OtherPage(context: ComponentContext[RouterContext]):
            return html.DIV({"data-testid": "other-page"}, "other")

        @define_component()
        def NestedLayout(context: ComponentContext[RouterContext]):
            return html.DIV(
                {"data-testid": "nested-layout"},
                html.ASIDE({"data-testid": "nav"}, "nav"),
                RouterView(),
            )

        @define_component()
        async def AsyncNestedLeaf(context: ComponentContext[RouterContext]):
            await gate.wait()
            return html.ARTICLE({"data-testid": "nested-leaf"}, "leaf")

        pages = [
            {"path": "/other", "component": OtherPage},
            {
                "path": "/docs",
                "component": NestedLayout,
                "children": [{"path": "/guide", "component": AsyncNestedLeaf}],
            },
        ]
        hist = MockHistoryPort(mode="hash")
        router = Router(*cast("Any", pages), history=hist, preload=False)
        hist.navigate("/other", None)
        scope = DIScope()
        scope.provide(_ROUTER_KEY, router)
        with TestRenderer.render(ChromeRoot, parent_scope=scope) as result:
            scheduler = _LiveTaskScheduler()
            result._scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)
            monkeypatch.setattr("webcompy.aio._aio.IS_BROWSER_MAIN", True)

            chrome_div = result._parent_node.childNodes[0].childNodes[0]
            outer_view = result._instance._children[0]._children[1]
            assert chrome_div.childNodes[0].getAttribute("data-testid") == "hdr"
            assert chrome_div.childNodes[1].childNodes[0].getAttribute("data-testid") == "other-page"
            assert chrome_div.childNodes[2].getAttribute("data-testid") == "ftr"

            router.__set_path__("/docs/guide", None)
            assert router._has_pending_view_swaps() is True
            await asyncio.sleep(0)
            await asyncio.sleep(0)

            assert result.find_by_attribute("data-testid", "other-page") is not None
            assert result.find_by_attribute("data-testid", "nested-leaf") is None
            assert chrome_div.childNodes[1].childNodes[0].getAttribute("data-testid") == "other-page"

            gate.set()
            await scheduler.await_pending()

            assert router._has_pending_view_swaps() is False
            assert result.find_by_attribute("data-testid", "other-page") is None
            assert result.find_by_attribute("data-testid", "nested-leaf") is not None
            assert chrome_div.childNodes.length == 3
            assert chrome_div.childNodes[0].getAttribute("data-testid") == "hdr"
            assert chrome_div.childNodes[2].getAttribute("data-testid") == "ftr"
            assert outer_view._node_idx == 1
            assert result._instance._children[0]._children[2]._node_idx == 2
            layout_comp = cast("Any", outer_view)._mounted_component._children[0]
            inner_view = layout_comp._children[0]._children[1]
            assert inner_view._mounted_depth == 1

    @pytest.mark.asyncio
    async def test_rapid_navigation_cancels_inflight_slow_route_before_post_await_work(self):
        import asyncio

        from webcompy.components._component import _active_app_context
        from webcompy.components._hooks import on_after_rendering, on_before_destroy

        gate_b = asyncio.Event()
        events: list[str] = []

        @define_component()
        def PageA(context: ComponentContext[RouterContext]):
            return html.DIV({"data-testid": "page-a"}, "a")

        @define_component()
        async def SlowPageB(context: ComponentContext[RouterContext]):
            @on_before_destroy
            def _destroy():
                events.append("b_destroyed")

            @on_after_rendering
            def _after():
                events.append("b_after")

            events.append("b_before_await")
            await gate_b.wait()
            events.append("b_after_await")
            return html.DIV({"data-testid": "page-b"}, "b")

        @define_component()
        async def FastPageC(context: ComponentContext[RouterContext]):
            @on_after_rendering
            def _after():
                events.append("c_after")

            await asyncio.sleep(0)
            return html.DIV({"data-testid": "page-c"}, "c")

        class _FakeDeferApp:
            def __init__(self):
                self._defer_depth = 0
                self._deferred_callbacks: list = []

        pages = [
            {"path": "/a", "component": PageA},
            {"path": "/b", "component": SlowPageB},
            {"path": "/c", "component": FastPageC},
        ]
        hist = MockHistoryPort(mode="hash")
        router = Router(*cast("Any", pages), history=hist, preload=False)
        hist.navigate("/a", None)
        with _render(router) as result:
            view = result._instance._children[0]._children[0]

            scratch = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
            cast("Any", scratch._history).navigate("/b", None)
            match_b = scratch.current_match.value
            cast("Any", scratch._history).navigate("/c", None)
            match_c = scratch.current_match.value

            fake_app = _FakeDeferApp()
            token = _active_app_context.set(cast("Any", fake_app))
            try:
                task_b = asyncio.create_task(cast("Any", view)._on_match_changed(match_b))
                await asyncio.sleep(0)
                task_c = asyncio.create_task(cast("Any", view)._on_match_changed(match_c))
                await asyncio.gather(task_b, task_c)
            finally:
                _active_app_context.reset(token)

            assert "b_before_await" in events
            assert "b_after_await" not in events
            assert "b_destroyed" in events
            assert "b_after" not in events
            assert "c_after" in events
            assert fake_app._defer_depth == 0
            assert result.find_by_attribute("data-testid", "page-a") is None
            assert result.find_by_attribute("data-testid", "page-b") is None
            assert result.find_by_attribute("data-testid", "page-c") is not None

    @pytest.mark.asyncio
    async def test_returning_to_still_mounted_route_cancels_slow_b_and_preserves_a(self):
        import asyncio

        from webcompy.components._hooks import on_after_rendering

        gate_b = asyncio.Event()
        events: list[str] = []

        @define_component()
        def PreservedA(context: ComponentContext[RouterContext]):
            _count("PreservedA")
            return html.DIV({"data-testid": "preserved-a"}, f"a-{_setup_counts['PreservedA'][0]}")

        @define_component()
        async def SlowB(context: ComponentContext[RouterContext]):
            @on_after_rendering
            def _after():
                events.append("b_after")

            await gate_b.wait()
            events.append("b_after_await")
            return html.DIV({"data-testid": "slow-b"}, "b")

        pages = [
            {"path": "/a", "component": PreservedA},
            {"path": "/b", "component": SlowB},
        ]
        _reset_counts()
        hist = MockHistoryPort(mode="hash")
        router = Router(*cast("Any", pages), history=hist, preload=False)
        hist.navigate("/a", None)
        with _render(router) as result:
            view = result._instance._children[0]._children[0]
            node_a = result.find_by_attribute("data-testid", "preserved-a")
            assert node_a is not None
            assert _setup_counts["PreservedA"][0] == 1

            match_a = router.current_match.value
            scratch = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
            cast("Any", scratch._history).navigate("/b", None)
            match_b = scratch.current_match.value

            task_b = asyncio.create_task(cast("Any", view)._on_match_changed(match_b))
            await asyncio.sleep(0)
            await cast("Any", view)._on_match_changed(match_a)
            await task_b

            assert _setup_counts["PreservedA"][0] == 1
            assert result.find_by_attribute("data-testid", "preserved-a") is node_a
            assert result.find_by_attribute("data-testid", "slow-b") is None
            assert events == []

    @pytest.mark.asyncio
    async def test_cancelled_async_route_clears_pre_await_head_entries(self):
        import asyncio

        from webcompy.di._keys import _HEAD_PROPS_KEY

        gate_b = asyncio.Event()

        @define_component()
        def HeadPageA(context: ComponentContext[RouterContext]):
            context.set_title("Page A")
            context.set_meta("description", {"name": "description", "content": "desc-a"})
            return html.DIV({"data-testid": "head-a"}, "a")

        @define_component()
        async def SlowHeadPageB(context: ComponentContext[RouterContext]):
            context.set_title("Page B")
            context.set_meta("description", {"name": "description", "content": "desc-b"})
            context.set_meta("extra", {"name": "extra", "content": "leak"})
            await gate_b.wait()
            return html.DIV({"data-testid": "head-b"}, "b")

        pages = [
            {"path": "/a", "component": HeadPageA},
            {"path": "/b", "component": SlowHeadPageB},
        ]
        hist = MockHistoryPort(mode="hash")
        router = Router(*cast("Any", pages), history=hist, preload=False)
        hist.navigate("/a", None)
        with _render(router) as result:
            head_props = result._scope.inject(_HEAD_PROPS_KEY)
            assert head_props.title.value == "Page A"
            assert head_props.head_meta.value == {"description": {"name": "description", "content": "desc-a"}}

            view = result._instance._children[0]._children[0]
            match_a = router.current_match.value
            scratch = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
            cast("Any", scratch._history).navigate("/b", None)
            match_b = scratch.current_match.value

            task_b = asyncio.create_task(cast("Any", view)._on_match_changed(match_b))
            await asyncio.sleep(0)
            await cast("Any", view)._on_match_changed(match_a)
            await task_b

            assert head_props.title.value == "Page A"
            assert head_props.head_meta.value == {"description": {"name": "description", "content": "desc-a"}}

    @pytest.mark.asyncio
    async def test_cancelled_staged_teleport_clears_remote_target(self, monkeypatch):
        import asyncio

        from webcompy.elements import Teleport

        gate_b = asyncio.Event()
        monkeypatch.setattr("webcompy.elements.types._teleport.is_live_client", lambda: True)

        def _has_attr(root, name: str, value: str) -> bool:
            if getattr(root, "getAttribute", None) and root.getAttribute(name) == value:
                return True
            return any(_has_attr(root.childNodes[i], name, value) for i in range(root.childNodes.length))

        @define_component()
        def RouteA(context: ComponentContext[RouterContext]):
            return html.DIV({"data-testid": "route-a"}, "a")

        @define_component()
        async def AsyncBodyChild(context: ComponentContext[None]):
            await gate_b.wait()
            return html.DIV({"data-testid": "async-body"}, "done")

        @define_component()
        def StagedTeleportRouteB(context: ComponentContext[RouterContext]):
            return html.DIV(
                {"data-testid": "route-b"},
                Teleport({"to": "body"}, html.DIV({"data-testid": "staged-modal"}, "modal")),
                AsyncBodyChild(None),
            )

        @define_component()
        def RouteC(context: ComponentContext[RouterContext]):
            return html.DIV({"data-testid": "route-c"}, "c")

        pages = [
            {"path": "/a", "component": RouteA},
            {"path": "/b", "component": StagedTeleportRouteB},
            {"path": "/c", "component": RouteC},
        ]
        hist = MockHistoryPort(mode="hash")
        router = Router(*cast("Any", pages), history=hist, preload=False)
        hist.navigate("/a", None)
        with _render(router) as result:
            view = result._instance._children[0]._children[0]
            scratch = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
            cast("Any", scratch._history).navigate("/b", None)
            match_b = scratch.current_match.value
            cast("Any", scratch._history).navigate("/c", None)
            match_c = scratch.current_match.value

            task_b = asyncio.create_task(cast("Any", view)._on_match_changed(match_b))
            await asyncio.sleep(0)
            assert _has_attr(result.body_node, "data-testid", "staged-modal")

            await cast("Any", view)._on_match_changed(match_c)
            await task_b

            assert not _has_attr(result.body_node, "data-testid", "staged-modal")
            assert result.find_by_attribute("data-testid", "route-c") is not None

    @pytest.mark.asyncio
    async def test_on_after_rendering_observes_live_dom_attachment(self):
        import asyncio

        from webcompy.components._hooks import on_after_rendering

        gate = asyncio.Event()
        observations: list[tuple[bool, bool]] = []

        @define_component()
        def RouteA(context: ComponentContext[RouterContext]):
            return html.DIV({"data-testid": "route-a"}, "a")

        pages = [
            {"path": "/a", "component": RouteA},
        ]
        hist = MockHistoryPort(mode="hash")
        router = Router(*cast("Any", pages), history=hist, preload=False)
        hist.navigate("/a", None)
        with _render(router) as result:

            @define_component()
            async def AsyncRouteB(context: ComponentContext[RouterContext]):
                @on_after_rendering
                def _after():
                    observations.append(
                        (
                            result.find_by_attribute("data-testid", "route-a") is None,
                            result.find_by_attribute("data-testid", "route-b") is not None,
                        )
                    )

                await gate.wait()
                return html.DIV({"data-testid": "route-b"}, "b")

            pages_with_b = [
                {"path": "/a", "component": RouteA},
                {"path": "/b", "component": AsyncRouteB},
            ]
            view = result._instance._children[0]._children[0]
            scratch = Router(*cast("Any", pages_with_b), history=MockHistoryPort(mode="hash"), preload=False)
            cast("Any", scratch._history).navigate("/b", None)
            match_b = scratch.current_match.value

            task_b = asyncio.create_task(cast("Any", view)._on_match_changed(match_b))
            await asyncio.sleep(0)
            gate.set()
            await task_b

            assert observations == [(True, True)]
