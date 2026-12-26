from __future__ import annotations

from typing import Any, cast
from unittest.mock import MagicMock

from tests.unit.conftest import MockHistoryPort
from webcompy.components import ComponentGenerator, define_component
from webcompy.di import DIScope
from webcompy.elements import raw as html
from webcompy.router._router import Router


def _mock_comp(name="C"):
    return MagicMock(spec=ComponentGenerator)


class TestFlattenNested:
    def test_nested_two_levels(self):
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp("Layout"),
                "children": [{"path": "/guide", "component": _mock_comp("Guide")}],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        assert len(r.__routes__) == 1
        assert r.__routes__[0][0] == "docs/guide"
        assert len(r.__chains__[0].chain) == 2
        assert [node.segment for node in r.__chains__[0].chain] == ["docs", "guide"]

    def test_index_child(self):
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp("Layout"),
                "children": [{"path": "", "component": _mock_comp("Index")}],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        assert len(r.__routes__) == 1
        assert r.__routes__[0][0] == "docs"
        assert len(r.__chains__[0].chain) == 2
        assert [node.segment for node in r.__chains__[0].chain] == ["docs", ""]

    def test_bare_parent_no_index_no_leaf(self):
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp("Layout"),
                "children": [{"path": "/guide", "component": _mock_comp("Guide")}],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        assert all(route[0] != "docs" for route in r.__routes__)

    def test_flat_route_single_level_chain(self):
        pages = [{"path": "/users/{id}", "component": _mock_comp()}]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        assert len(r.__routes__) == 1
        assert len(r.__chains__[0].chain) == 1
        assert r.__chains__[0].per_level_param_names == (["id"],)

    def test_deep_nesting(self):
        pages = [
            {
                "path": "/a",
                "component": _mock_comp(),
                "children": [
                    {
                        "path": "/b",
                        "component": _mock_comp(),
                        "children": [{"path": "/c", "component": _mock_comp()}],
                    }
                ],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        assert r.__routes__[0][0] == "a/b/c"
        assert len(r.__chains__[0].chain) == 3

    def test_path_joining_normalizes_slashes(self):
        pages = [
            {
                "path": "docs/",
                "component": _mock_comp(),
                "children": [{"path": "/guide/", "component": _mock_comp()}],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        assert r.__routes__[0][0] == "docs/guide"

    def test_routes_and_chains_parallel(self):
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp(),
                "children": [
                    {"path": "", "component": _mock_comp()},
                    {"path": "/guide", "component": _mock_comp()},
                ],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        assert len(r.__routes__) == len(r.__chains__) == 2
        assert r.__routes__[0][0] == r.__chains__[0].full_path == "docs"
        assert r.__routes__[1][0] == r.__chains__[1].full_path == "docs/guide"

    def test_full_param_names_concatenated(self):
        pages = [
            {
                "path": "/users/{uid}",
                "component": _mock_comp(),
                "children": [{"path": "/docs/{doc_id}", "component": _mock_comp()}],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        _path, _matcher, param_names, _comp, _page = r.__routes__[0]
        assert param_names == ["uid", "doc_id"]

    def test_leaf_component_is_deepest(self):
        guide = _mock_comp("Guide")
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp("Layout"),
                "children": [{"path": "/guide", "component": guide}],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        assert r.__routes__[0][3] is guide
        assert r.__routes__[0][4]["path"] == "/guide"

    def test_multiple_root_pages(self):
        pages = [
            {"path": "/home", "component": _mock_comp()},
            {
                "path": "/docs",
                "component": _mock_comp(),
                "children": [{"path": "/guide", "component": _mock_comp()}],
            },
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        assert [route[0] for route in r.__routes__] == ["home", "docs/guide"]


class TestCloneForRequest:
    def test_clone_preserves_page_tree(self):
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp(),
                "children": [{"path": "/guide", "component": _mock_comp()}],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        cloned = r._clone_for_request()
        assert len(cloned.__routes__) == 1
        assert cloned.__routes__[0][0] == "docs/guide"
        assert len(cloned.__chains__[0].chain) == 2
        assert cloned is not r

    def test_clone_preserves_default_mode_base_url(self):
        default_gen = _mock_comp("Default")
        pages = [{"path": "/", "component": _mock_comp()}]
        r = Router(
            *cast("Any", pages),
            default=default_gen,
            history=MockHistoryPort(mode="history"),
            base_url="/app/",
            preload=False,
        )
        cloned = r._clone_for_request()
        assert cloned._default is default_gen
        assert cloned.__mode__ == "history"
        assert cloned.__base_url__ == "app"
        assert cloned._preload is False

    def test_clone_preserves_hooks_as_independent_lists(self):
        r = Router(
            {"path": "/docs", "component": _mock_comp()},
            history=MockHistoryPort(mode="hash"),
            preload=False,
        )
        before = lambda frm, to: None
        after = lambda path: None
        on_error = lambda exc: None
        r.before_route_change.append(before)
        r.after_route_change.append(after)
        r.on_route_error.append(on_error)

        clone = r._clone_for_request()

        assert clone.before_route_change == [before]
        assert clone.after_route_change == [after]
        assert clone.on_route_error == [on_error]
        assert clone.before_route_change is not r.before_route_change
        assert clone.after_route_change is not r.after_route_change
        assert clone.on_route_error is not r.on_route_error


class TestChainMatching:
    def test_match_nested_with_params(self):
        pages = [
            {
                "path": "/users/{uid}",
                "component": _mock_comp(),
                "children": [{"path": "/docs/{doc_id}", "component": _mock_comp()}],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        cast("Any", r._history).navigate("/users/42/docs/7", None)
        match = r.current_match.value
        assert match is not None
        assert match.path_params == {"uid": "42", "doc_id": "7"}
        assert match.per_level_params == ({"uid": "42"}, {"doc_id": "7"})

    def test_no_match_returns_none(self):
        r = Router(history=MockHistoryPort(mode="hash"), preload=False)
        cast("Any", r._history).navigate("/nonexistent", None)
        assert r.current_match.value is None

    def test_index_match_chain(self):
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp(),
                "children": [{"path": "", "component": _mock_comp("Index")}],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        cast("Any", r._history).navigate("/docs", None)
        match = r.current_match.value
        assert match is not None
        assert len(match.chain) == 2
        assert match.chain[1].segment == ""

    def test_overlapping_sibling_patterns_first_wins(self):
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp(),
                "children": [
                    {"path": "/new", "component": _mock_comp("New")},
                    {"path": "/{name}", "component": _mock_comp("Named")},
                ],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        cast("Any", r._history).navigate("/docs/new", None)
        match = r.current_match.value
        assert match is not None
        assert match.chain[1].segment == "new"
        assert match.path_params == {}

        cast("Any", r._history).navigate("/docs/other", None)
        match = r.current_match.value
        assert match is not None
        assert match.chain[1].segment == "{name}"
        assert match.path_params == {"name": "other"}

    def test_index_vs_param_collision_definition_order(self):
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp(),
                "children": [
                    {"path": "", "component": _mock_comp("Index")},
                    {"path": "/{name}", "component": _mock_comp("Named")},
                ],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        cast("Any", r._history).navigate("/docs", None)
        match = r.current_match.value
        assert match is not None
        assert match.chain[1].segment == ""
        assert match.path_params == {}

        cast("Any", r._history).navigate("/docs/some-page", None)
        match = r.current_match.value
        assert match is not None
        assert match.chain[1].segment == "{name}"
        assert match.path_params == {"name": "some-page"}

    def test_duplicate_full_path_first_definition_wins(self):
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp(),
                "children": [
                    {"path": "", "component": _mock_comp("FirstIndex")},
                    {"path": "/", "component": _mock_comp("SecondIndex")},
                ],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        cast("Any", r._history).navigate("/docs", None)
        match = r.current_match.value
        assert match is not None
        assert match.chain[1].component == pages[0]["children"][0]["component"]

    def test_query_parsing(self):
        r = Router(
            {"path": "/", "component": _mock_comp()},
            history=MockHistoryPort(mode="hash"),
            preload=False,
        )
        cast("Any", r._history).navigate("/?tab=a&filter=active", None)
        match = r.current_match.value
        assert match is not None
        assert match.query == {"tab": "a", "filter": "active"}

    def test_query_empty(self):
        r = Router(
            {"path": "/", "component": _mock_comp()},
            history=MockHistoryPort(mode="hash"),
            preload=False,
        )
        cast("Any", r._history).navigate("/", None)
        match = r.current_match.value
        assert match is not None
        assert match.query == {}

    def test_history_mode_with_base_url(self):
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp(),
                "children": [{"path": "/guide", "component": _mock_comp()}],
            }
        ]
        r = Router(
            *cast("Any", pages),
            history=MockHistoryPort(mode="history"),
            base_url="app",
            preload=False,
        )
        cast("Any", r._history).navigate("/app/docs/guide", None)
        match = r.current_match.value
        assert match is not None
        assert match.path == "/docs/guide"
        assert len(match.chain) == 2

    def test_state_captured(self):
        r = Router(
            {"path": "/", "component": _mock_comp()},
            history=MockHistoryPort(mode="hash"),
            preload=False,
        )
        cast("Any", r._history).navigate("/", {"k": "v"})
        match = r.current_match.value
        assert match is not None
        assert match.state == {"k": "v"}

    def test_flat_route_single_level_match(self):
        r = Router(
            {"path": "/users/{id}", "component": _mock_comp()},
            history=MockHistoryPort(mode="hash"),
            preload=False,
        )
        cast("Any", r._history).navigate("/users/42", None)
        match = r.current_match.value
        assert match is not None
        assert len(match.chain) == 1
        assert match.path_params == {"id": "42"}
        assert match.per_level_params == ({"id": "42"},)


class TestHooksOncePerNavigation:
    def test_hooks_fire_once_on_nested_navigation(self):
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp(),
                "children": [
                    {"path": "/guide", "component": _mock_comp()},
                    {"path": "/api", "component": _mock_comp()},
                ],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
        before_calls: list[tuple[str, str]] = []
        after_calls: list[str] = []

        def guard(frm, to):
            before_calls.append((frm, to))
            return None

        r.before_route_change.append(guard)
        r.after_route_change.append(after_calls.append)

        r.__set_path__("/docs/api", None)
        assert len(before_calls) == 1
        assert len(after_calls) == 1
        assert after_calls[0] == "/docs/api/"

        r.__set_path__("/docs/guide", None)
        assert len(before_calls) == 2
        assert len(after_calls) == 2
        assert after_calls[1] == "/docs/guide/"


class TestRouteVariants:
    def _router(self, pages):
        return Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)

    def test_flat_route_without_params_has_no_variants(self):
        r = self._router([{"path": "/docs", "component": _mock_comp()}])
        assert r.__route_variants__ == [None]

    def test_flat_route_with_path_params_uses_page_variants(self):
        r = self._router(
            [{"path": "/users/{uid}", "component": _mock_comp(), "path_params": [{"uid": "a"}, {"uid": "b"}]}]
        )
        assert r.__route_variants__ == [[{"uid": "a"}, {"uid": "b"}]]

    def test_nested_dynamic_parent_variants_merge_into_full_path(self):
        r = self._router(
            [
                {
                    "path": "/users/{uid}",
                    "component": _mock_comp(),
                    "path_params": [{"uid": "alice"}, {"uid": "bob"}],
                    "children": [{"path": "/docs", "component": _mock_comp()}],
                }
            ]
        )
        assert r.__route_variants__ == [[{"uid": "alice"}, {"uid": "bob"}]]

    def test_multiple_dynamic_levels_produce_cartesian_product(self):
        r = self._router(
            [
                {
                    "path": "/users/{uid}",
                    "component": _mock_comp(),
                    "path_params": [{"uid": "a"}, {"uid": "b"}],
                    "children": [
                        {
                            "path": "/docs/{doc}",
                            "component": _mock_comp(),
                            "path_params": [{"doc": "x"}, {"doc": "y"}],
                        }
                    ],
                }
            ]
        )
        expected = [
            {"uid": "a", "doc": "x"},
            {"uid": "a", "doc": "y"},
            {"uid": "b", "doc": "x"},
            {"uid": "b", "doc": "y"},
        ]
        actual = r.__route_variants__[0]
        assert actual is not None
        assert sorted(tuple(sorted(v.items())) for v in actual) == sorted(tuple(sorted(v.items())) for v in expected)

    def test_child_param_collision_wins_over_ancestor(self):
        r = self._router(
            [
                {
                    "path": "/users/{uid}",
                    "component": _mock_comp(),
                    "path_params": [{"uid": "a"}],
                    "children": [
                        {"path": "/uid/{uid}", "component": _mock_comp(), "path_params": [{"uid": "override"}]}
                    ],
                }
            ]
        )
        assert r.__route_variants__ == [[{"uid": "override"}]]

    def test_leaf_only_params_keep_old_flat_behavior(self):
        r = self._router(
            [
                {
                    "path": "/docs",
                    "component": _mock_comp(),
                    "children": [{"path": "/{name}", "component": _mock_comp(), "path_params": [{"name": "x"}]}],
                }
            ]
        )
        assert r.__route_variants__ == [[{"name": "x"}]]


class TestPreloadDedup:
    def test_shared_lazy_generator_is_preloaded_once(self):
        import sys
        import types

        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.router._lazy import LazyComponentGenerator

        scope = DIScope()
        store = ComponentStore()
        scope.provide(_COMPONENT_STORE_KEY, store)
        scope.__enter__()

        try:

            @define_component()
            def SharedLeaf(ctx):
                return html.DIV({})

            leaf_gen = SharedLeaf
            fake_module = types.ModuleType("shared_leaf_module")
            cast("Any", fake_module).SharedLeaf = leaf_gen
            sys.modules["shared_leaf_module"] = fake_module

            shared_lazy = LazyComponentGenerator("shared_leaf_module:SharedLeaf", __file__)
            pages = [
                {
                    "path": "/docs",
                    "component": _mock_comp(),
                    "children": [
                        {"path": "/a", "component": shared_lazy},
                        {"path": "/b", "component": shared_lazy},
                    ],
                }
            ]
            r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)

            preload_calls: list[int] = []
            original_preload = shared_lazy._preload

            def counting_preload():
                preload_calls.append(1)
                return original_preload()

            shared_lazy._preload = counting_preload

            r._preload = True
            r.preload_lazy_routes()

            assert len(preload_calls) == 1, "shared lazy generator must be preloaded exactly once"
            assert shared_lazy._resolved is leaf_gen
        finally:
            scope.__exit__(None, None, None)


class TestResolvedLazyReRegistration:
    def test_resolved_lazy_registers_into_later_component_stores(self):
        import sys
        import types

        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.router._lazy import LazyComponentGenerator

        @define_component()
        def ReRegisteredLeaf(ctx):

            return html.DIV({})

        leaf_gen = ReRegisteredLeaf
        fake_module = types.ModuleType("re_registered_module")
        cast("Any", fake_module).ReRegisteredLeaf = leaf_gen
        sys.modules["re_registered_module"] = fake_module

        lazy_gen = LazyComponentGenerator("re_registered_module:ReRegisteredLeaf", __file__)

        scope1 = DIScope()
        store1 = ComponentStore()
        scope1.provide(_COMPONENT_STORE_KEY, store1)
        scope1.__enter__()
        try:
            assert lazy_gen._resolved is None
            lazy_gen._resolve()
            assert "ReRegisteredLeaf" in store1.components
        finally:
            scope1.__exit__(None, None, None)

        scope2 = DIScope()
        store2 = ComponentStore()
        scope2.provide(_COMPONENT_STORE_KEY, store2)
        scope2.__enter__()
        try:
            assert "ReRegisteredLeaf" not in store2.components, "fresh store must start without the component"
            lazy_gen._resolve()
            assert "ReRegisteredLeaf" in store2.components, "resolved lazy must re-register in later contexts"
        finally:
            scope2.__exit__(None, None, None)
        sys.modules.pop("re_registered_module", None)


class TestPreloadTreeWalk:
    def test_preload_traverses_all_levels(self):
        import sys
        import types

        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.router._lazy import LazyComponentGenerator

        scope = DIScope()
        store = ComponentStore()
        scope.provide(_COMPONENT_STORE_KEY, store)
        scope.__enter__()

        try:

            @define_component()
            def TreeLayout(ctx):
                return html.DIV({})

            layout_gen = TreeLayout

            @define_component()
            def TreeLeaf(ctx):
                return html.DIV({})

            leaf_gen = TreeLeaf
            fake_module = types.ModuleType("tree_module")
            cast("Any", fake_module).TreeLayout = layout_gen
            cast("Any", fake_module).TreeLeaf = leaf_gen
            sys.modules["tree_module"] = fake_module

            lazy_layout = LazyComponentGenerator("tree_module:TreeLayout", __file__)
            lazy_leaf = LazyComponentGenerator("tree_module:TreeLeaf", __file__)
            pages = [
                {
                    "path": "/docs",
                    "component": lazy_layout,
                    "children": [
                        {"path": "/guide", "component": lazy_leaf},
                        {"path": "/api", "component": lazy_leaf},
                    ],
                }
            ]
            r = Router(*cast("Any", pages), history=MockHistoryPort(mode="hash"), preload=False)
            assert lazy_layout._resolved is None
            assert lazy_leaf._resolved is None

            r._preload = True
            r.preload_lazy_routes()

            assert lazy_layout._resolved is layout_gen, "layout lazy component must be preloaded"
            assert lazy_leaf._resolved is leaf_gen
        finally:
            scope.__exit__(None, None, None)


class TestPreloadRoute:
    def test_preload_route_resolves_nested_lazy_chain(self):
        import sys
        import types

        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.router._lazy import LazyComponentGenerator

        scope = DIScope()
        store = ComponentStore()
        scope.provide(_COMPONENT_STORE_KEY, store)
        scope.__enter__()
        try:

            @define_component()
            def ChainLayout(ctx):
                return html.DIV({})

            @define_component()
            def ChainLeaf(ctx):
                return html.DIV({})

            fake_module = types.ModuleType("chain_preload_module")
            cast("Any", fake_module).ChainLayout = ChainLayout
            cast("Any", fake_module).ChainLeaf = ChainLeaf
            sys.modules["chain_preload_module"] = fake_module

            lazy_layout = LazyComponentGenerator("chain_preload_module:ChainLayout", __file__)
            lazy_leaf = LazyComponentGenerator("chain_preload_module:ChainLeaf", __file__)
            pages = [
                {
                    "path": "/docs",
                    "component": lazy_layout,
                    "children": [{"path": "/guide", "component": lazy_leaf}],
                }
            ]
            r = Router(*cast("Any", pages), history=MockHistoryPort(mode="history"), preload=False)
            r.preload_route("/docs/guide?q=1#heading")

            assert lazy_layout._resolved is ChainLayout
            assert lazy_leaf._resolved is ChainLeaf
        finally:
            sys.modules.pop("chain_preload_module", None)
            scope.__exit__(None, None, None)

    def test_preload_route_schedules_deduplicated_chain_resources_in_browser(self, monkeypatch):
        import asyncio

        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, RESOURCE_PORT_KEY
        from webcompy_testing import FakeAsyncSchedulerPort

        class _RecordingResourcePort:
            def __init__(self) -> None:
                self.preloaded_batches: list[tuple[str, ...]] = []

            async def preload(self, paths) -> None:
                self.preloaded_batches.append(tuple(paths))

        monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", True)
        resource_port = _RecordingResourcePort()
        scheduler = FakeAsyncSchedulerPort()
        scope = DIScope()
        scope.provide(RESOURCE_PORT_KEY, resource_port)
        scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp("Layout"),
                "resources": ["docs/layout.md", "docs/shared.md"],
                "children": [
                    {
                        "path": "/guide",
                        "component": _mock_comp("Guide"),
                        "resources": ["docs/shared.md", "docs/guide.md"],
                    },
                    {
                        "path": "/empty",
                        "component": _mock_comp("Empty"),
                    },
                ],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="history"), preload=False)
        with scope:
            r.preload_route("/docs/guide#section")
            assert len(scheduler._coroutines) == 1
            assert scheduler._render_coroutines == []
            asyncio.run(scheduler.drain())
            assert resource_port.preloaded_batches == [
                ("docs/layout.md", "docs/shared.md", "docs/guide.md"),
            ]

            r.preload_route("/nonexistent")
            assert scheduler._coroutines == []

    def test_preload_route_does_not_schedule_resources_outside_browser(self):
        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, RESOURCE_PORT_KEY
        from webcompy_testing import FakeAsyncSchedulerPort

        class _RecordingResourcePort:
            async def preload(self, _paths) -> None:
                raise AssertionError("Should not run in SSR/non-browser-main")

        scheduler = FakeAsyncSchedulerPort()
        scope = DIScope()
        scope.provide(RESOURCE_PORT_KEY, _RecordingResourcePort())
        scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)
        pages = [
            {
                "path": "/docs",
                "component": _mock_comp("Docs"),
                "resources": ["docs/guide.md"],
            }
        ]
        r = Router(*cast("Any", pages), history=MockHistoryPort(mode="history"), preload=False)
        with scope:
            r.preload_route("/docs")
            assert scheduler._coroutines == []

    def test_preload_route_strips_hash_prefix_in_hash_mode(self, monkeypatch):
        import asyncio

        from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, RESOURCE_PORT_KEY
        from webcompy_testing import FakeAsyncSchedulerPort

        class _RecordingResourcePort:
            def __init__(self) -> None:
                self.preloaded_batches: list[tuple[str, ...]] = []

            async def preload(self, paths) -> None:
                self.preloaded_batches.append(tuple(paths))

        monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", True)
        resource_port = _RecordingResourcePort()
        scheduler = FakeAsyncSchedulerPort()
        scope = DIScope()
        scope.provide(RESOURCE_PORT_KEY, resource_port)
        scope.provide(ASYNC_SCHEDULER_PORT_KEY, scheduler)
        r = Router(
            {"path": "/docs", "component": _mock_comp("Docs"), "resources": ["docs/index.md"]},
            history=MockHistoryPort(mode="hash"),
            preload=False,
        )
        with scope:
            r.preload_route("#/docs?tab=1#top")
            assert len(scheduler._coroutines) == 1
            asyncio.run(scheduler.drain())
            assert resource_port.preloaded_batches == [("docs/index.md",)]

    def test_bare_string_resources_raises_router_exception(self):
        import pytest

        from webcompy.router._pages import WebComPyRouterException

        with pytest.raises(WebComPyRouterException, match="sequence of resource paths"):
            Router(
                {
                    "path": "/docs",
                    "component": _mock_comp("Docs"),
                    "resources": "docs/guide.md",
                },
                history=MockHistoryPort(mode="history"),
                preload=False,
            )
