"""Router matching, validation, lazy preload, and RouterView semantics (tier-2)."""

from __future__ import annotations

import sys
import types as _types
from typing import Any, Literal, cast

import httpx
import pytest

from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.elements import html
from webcompy.exception import WebComPyException
from webcompy.router import Router, RouterView, lazy
from webcompy_testing import FakeHistoryPort, TestRenderer, create_test_asgi_app

_SETUP_COUNTS: dict[str, int] = {}


def _count(name: str) -> None:
    _SETUP_COUNTS[name] = _SETUP_COUNTS.get(name, 0) + 1


@define_component()
def HomePage(ctx):
    _count("home")
    return html.DIV({"data-testid": "home"}, "home")


@define_component()
def UserPage(ctx):
    _count("user")
    return html.DIV({"data-testid": "user"}, "user")


@define_component()
def PostPage(ctx):
    _count("post")
    return html.DIV({"data-testid": "post"}, "post")


@define_component()
def LayoutPage(ctx):
    _count("layout")
    return html.DIV({"data-testid": "layout"}, RouterView())


@define_component()
def DetailPage(ctx):
    _count("detail")
    return html.DIV({"data-testid": "detail"}, str(ctx.props.path_params.get("id")))


@define_component()
def ParamPage(ctx):
    _count("param")
    return html.DIV(
        {"data-testid": "param"},
        str(ctx.props.path_params.get("name")),
    )


@define_component()
def GuidePage(ctx):
    _count("guide")
    return html.DIV({"data-testid": "guide"}, "guide")


@define_component()
def ApiPage(ctx):
    _count("api")
    return html.DIV({"data-testid": "api"}, "api")


@define_component()
def DocsLayout(ctx):
    _count("docs-layout")
    return html.DIV({"data-testid": "docs-layout"}, RouterView())


@define_component()
def RootLayout(ctx):
    return html.DIV({"data-testid": "root"}, RouterView())


@define_component()
def DefaultPage(ctx):
    return html.DIV({"data-testid": "default-page"}, "fallback")


def _make_router(
    pages: Any,
    path: str,
    *,
    mode: Literal["hash", "history"] = "history",
    base_url: str = "",
    **kwargs: Any,
):
    history = FakeHistoryPort(mode=mode, initial_path=path)
    preload = kwargs.pop("preload", False)
    router = Router(*pages, history=history, base_url=base_url, preload=preload, **kwargs)
    return router, history


def _current(router):
    current = router.current_match
    return current.value if hasattr(current, "value") else current


@pytest.mark.spec("TEST-ROUTER-001")
def test_first_matching_route_wins_in_declaration_order() -> None:
    pages = [
        {"path": "/users/new", "component": HomePage},
        {"path": "/users/{id}", "component": UserPage},
    ]
    router, _history = _make_router(pages, "/users/new")
    match = _current(router)
    assert match is not None
    assert match.path_params == {}
    assert list(match.chain)[-1].component is HomePage

    router2, _history2 = _make_router(list(reversed(pages)), "/users/new")
    match2 = _current(router2)
    assert match2 is not None
    assert match2.path_params == {"id": "new"}
    assert list(match2.chain)[-1].component is UserPage


@pytest.mark.spec("TEST-ROUTER-001")
def test_nested_match_splits_params_by_level_and_accumulates() -> None:
    pages = [
        {
            "path": "/users/{id}",
            "component": LayoutPage,
            "children": [{"path": "posts/{pid}", "component": PostPage}],
        }
    ]
    router, _history = _make_router(pages, "/users/7/posts/9")
    match = _current(router)
    assert match is not None
    assert match.path_params == {"id": "7", "pid": "9"}
    assert list(match.per_level_params) == [{"id": "7"}, {"pid": "9"}]
    assert [node.component for node in match.chain] == [LayoutPage, PostPage]
    assert match.path == "/users/7/posts/9"


@pytest.mark.spec("TEST-ROUTER-001")
def test_empty_segment_child_is_index_of_parent() -> None:
    pages = [
        {
            "path": "/users/{id}",
            "component": LayoutPage,
            "children": [
                {"path": "/", "component": DetailPage},
                {"path": "posts/{pid}", "component": PostPage},
            ],
        }
    ]
    router, _history = _make_router(pages, "/users/7")
    match = _current(router)
    assert match is not None
    assert match.path_params == {"id": "7"}
    assert list(match.per_level_params) == [{"id": "7"}, {}]
    assert list(match.chain)[-1].component is DetailPage


@pytest.mark.spec("TEST-ROUTER-003")
def test_query_parsing_last_wins_and_drops_empty_values() -> None:
    pages = [{"path": "/users/{id}", "component": UserPage}]
    router, _history = _make_router(pages, "/users/42?tab=a&tab=b&empty=&flag&ok=1&=novalue")
    match = _current(router)
    assert match is not None
    assert match.query == {"tab": "b", "ok": "1"}

    router2, _history2 = _make_router(pages, "/users/42?q=a%26b%3D1")
    match2 = _current(router2)
    assert match2 is not None
    assert match2.query == {"q": "a", "b": "1"}

    router3, _history3 = _make_router(pages, "/users/42")
    match3 = _current(router3)
    assert match3 is not None
    assert match3.query == {}


@pytest.mark.spec("TEST-ROUTER-001")
def test_match_decodes_percent_escapes_and_tolerates_trailing_slash() -> None:
    pages = [{"path": "/users/{id}", "component": UserPage}]
    router, _history = _make_router(pages, "/users/a%20b/")
    match = _current(router)
    assert match is not None
    assert match.path_params == {"id": "a b"}
    assert match.path == "/users/a b/"


@pytest.mark.spec("TEST-ROUTER-001")
def test_no_match_and_root_index_match() -> None:
    pages = [
        {"path": "/", "component": HomePage},
        {"path": "/users/{id}", "component": UserPage},
    ]
    router, _history = _make_router(pages, "/missing/deep")
    assert _current(router) is None

    router2, _history2 = _make_router(pages, "/")
    match2 = _current(router2)
    assert match2 is not None
    assert match2.path_params == {}
    assert list(match2.chain)[-1].component is HomePage


@pytest.mark.spec("TEST-ROUTER-001")
def test_match_carries_history_state_and_defaults_to_empty_dict() -> None:
    pages: list[Any] = [{"path": "/users/{id}", "component": UserPage}]
    history = FakeHistoryPort(mode="history", initial_path="/users/1")
    history.navigate("/users/1", {"return_to": "/home"})
    router = Router(*pages, history=history, preload=False)
    match = _current(router)
    assert match is not None
    assert match.state == {"return_to": "/home"}

    router2, _history2 = _make_router(pages, "/users/1")
    match2 = _current(router2)
    assert match2 is not None
    assert match2.state == {}


@pytest.mark.spec("TEST-ROUTER-001")
def test_base_url_is_stripped_only_in_history_mode() -> None:
    pages = [{"path": "/users/{id}", "component": UserPage}]
    router, _history = _make_router(pages, "/app/users/1", base_url="/app/")
    match = _current(router)
    assert match is not None
    assert match.path_params == {"id": "1"}
    assert match.path == "/users/1"

    router2, _history2 = _make_router(pages, "/other/users/1", base_url="app")
    assert _current(router2) is None

    router3, _history3 = _make_router(pages, "/app/users/1", mode="hash", base_url="app")
    assert _current(router3) is None

    router4, _history4 = _make_router(pages, "/users/1", mode="hash", base_url="app")
    match4 = _current(router4)
    assert match4 is not None
    assert match4.path_params == {"id": "1"}


@pytest.mark.spec("TEST-ROUTER-001")
def test_history_port_mode_overrides_constructor_mode() -> None:
    pages: list[Any] = [{"path": "/users/{id}", "component": UserPage}]
    history = FakeHistoryPort(mode="hash", initial_path="/app/users/1")
    router = Router(*pages, history=history, mode="history", base_url="app", preload=False)
    assert _current(router) is None


@pytest.mark.spec("TEST-ROUTER-001")
def test_router_rejects_invalid_resources_and_prerender_fields() -> None:
    history = FakeHistoryPort(mode="history", initial_path="/")
    with pytest.raises(WebComPyException, match="must be a sequence of resource paths"):
        Router({"path": "/x", "component": HomePage, "resources": "a.css"}, history=history, preload=False)
    with pytest.raises(WebComPyException, match="items for path '/x' must be strings"):
        Router(cast("Any", {"path": "/x", "component": HomePage, "resources": [123]}), history=history, preload=False)
    with pytest.raises(WebComPyException, match="must be a bool, got str"):
        Router(cast("Any", {"path": "/x", "component": HomePage, "prerender": "yes"}), history=history, preload=False)
    with pytest.raises(WebComPyException, match="must be a bool, got int"):
        Router(cast("Any", {"path": "/x", "component": HomePage, "prerender": 1}), history=history, preload=False)
    with pytest.raises(WebComPyException, match="must be a bool, got NoneType"):
        Router(cast("Any", {"path": "/x", "component": HomePage, "prerender": None}), history=history, preload=False)
    with pytest.raises(WebComPyException, match="must be a sequence of resource paths"):
        Router(
            cast(
                "Any",
                {
                    "path": "/x",
                    "component": HomePage,
                    "children": [{"path": "y", "component": UserPage, "resources": 3}],
                },
            ),
            history=history,
            preload=False,
        )
    valid = Router(
        {"path": "/x", "component": HomePage, "resources": ("a.css",), "prerender": False},
        history=FakeHistoryPort(mode="history", initial_path="/x"),
        preload=False,
    )
    assert valid.before_route_change == []
    assert valid.after_route_change == []
    assert valid.on_route_error == []


@pytest.mark.spec("TEST-ROUTER-001")
def test_lazy_rejects_malformed_import_paths() -> None:
    with pytest.raises(WebComPyException, match=r"must be 'module:Attribute' format"):
        lazy("NoColon", "routes.py")
    with pytest.raises(WebComPyException, match="must have non-empty module and attribute"):
        lazy(":Target", "routes.py")
    with pytest.raises(WebComPyException, match="must have non-empty module and attribute"):
        lazy("some.module:", "routes.py")
    with pytest.raises(WebComPyException, match="does not support relative module paths"):
        lazy(".some.module:Target", "routes.py")
    with pytest.raises(WebComPyException, match="caller_file must not be empty"):
        lazy("some.module:Target", "")


@define_component()
def LazyTargetPage(ctx):
    return html.DIV({"data-testid": "lazy-target"}, "lazy-loaded")


def _plain_function(ctx):
    return "plain"


@pytest.mark.spec("TEST-ROUTER-001")
def test_lazy_resolves_and_renders_on_first_use() -> None:
    lazy_gen = lazy(f"{__name__}:LazyTargetPage", "routes.py")
    with TestRenderer.render(lazy_gen) as result:
        assert result.find_by_attribute("data-testid", "lazy-target") is not None

    bad_gen = lazy(f"{__name__}:_plain_function", "routes.py")
    with pytest.raises(WebComPyException, match="is not a ComponentGenerator"), TestRenderer.render(bad_gen):
        pass


def _fake_lazy_module(name: str) -> _types.ModuleType:
    module = _types.ModuleType(name)

    @define_component()
    def FakeTarget(ctx):
        return html.DIV({"data-testid": "fake-lazy"}, "fake-lazy-content")

    module.FakeTarget = FakeTarget  # type: ignore[attr-defined]
    return module


def _render_lazy(gen) -> str:
    with TestRenderer.render(gen) as result:
        return result.to_html()


@pytest.mark.spec("TEST-ROUTER-001")
def test_preload_lazy_routes_respects_disabled_flag_and_force() -> None:
    mod_name = "wave12_fake_lazy_mod2"
    sys.modules[mod_name] = _fake_lazy_module(mod_name)
    try:
        lazy_gen = lazy(f"{mod_name}:FakeTarget", "routes.py")
        router, _history = _make_router([{"path": "/lazy", "component": lazy_gen}], "/lazy", preload=False)
        router.preload_lazy_routes()
        del sys.modules[mod_name]
        with pytest.raises(ModuleNotFoundError):
            _render_lazy(lazy_gen)

        sys.modules[mod_name] = _fake_lazy_module(mod_name)
        lazy_gen2 = lazy(f"{mod_name}:FakeTarget", "routes.py")
        router2, _history2 = _make_router([{"path": "/lazy", "component": lazy_gen2}], "/lazy", preload=False)
        router2.preload_lazy_routes(force=True)
        del sys.modules[mod_name]
        assert "fake-lazy-content" in _render_lazy(lazy_gen2)
    finally:
        sys.modules.pop(mod_name, None)


@pytest.mark.spec("TEST-ROUTER-001")
def test_preload_lazy_routes_recurses_into_children() -> None:
    mod_name = "wave12_fake_lazy_mod3"
    sys.modules[mod_name] = _fake_lazy_module(mod_name)
    try:
        lazy_gen = lazy(f"{mod_name}:FakeTarget", "routes.py")
        pages = [
            {
                "path": "/parent",
                "component": LayoutPage,
                "children": [{"path": "child", "component": lazy_gen}],
            }
        ]
        router, _history = _make_router(pages, "/parent/child", preload=True)
        router.preload_lazy_routes()
        del sys.modules[mod_name]
        assert "fake-lazy-content" in _render_lazy(lazy_gen)
    finally:
        sys.modules.pop(mod_name, None)


def _docs_pages():
    return [
        {
            "path": "/docs",
            "component": DocsLayout,
            "children": [
                {"path": "guide", "component": GuidePage},
                {"path": "api", "component": ApiPage},
                {"path": "{name}", "component": ParamPage},
            ],
        }
    ]


def _app_for_pages(pages, **router_kwargs):
    router = Router(*pages, mode="history", preload=False, **router_kwargs)
    return WebComPyApp(
        root_component=RootLayout,
        router=router,
        config=WebComPyAppConfig(base_url="/"),
    )


async def _get(app, path: str) -> str:
    transport = httpx.ASGITransport(app=create_test_asgi_app(app))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get(path)
    assert response.status_code == 200
    return response.text


@pytest.mark.asyncio
@pytest.mark.spec("TEST-ROUTER-001")
async def test_router_view_ssr_renders_nested_leaf_and_params() -> None:
    app = _app_for_pages(_docs_pages())
    guide_html = await _get(app, "/docs/guide")
    assert "guide-page" in guide_html
    assert "api-page" not in guide_html

    api_html = await _get(app, "/docs/api")
    assert "api-page" in api_html
    assert "guide-page" not in api_html

    param_html = await _get(app, "/docs/widget")
    assert "param" in param_html
    assert "widget" in param_html


@pytest.mark.asyncio
@pytest.mark.spec("TEST-ROUTER-001")
async def test_router_view_ssr_no_match_renders_default_or_not_found() -> None:
    pages = [{"path": "/only", "component": HomePage}]
    app = _app_for_pages(pages)
    missing_html = await _get(app, "/missing")
    assert "Not Found" in missing_html

    app2 = _app_for_pages(pages, default=DefaultPage)
    default_html = await _get(app2, "/missing")
    assert "default-page" in default_html
    assert "fallback" in default_html
