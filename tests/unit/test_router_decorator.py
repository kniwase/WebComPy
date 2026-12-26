from __future__ import annotations

import json
import re
import subprocess
import sys
import types
from pathlib import Path

import pytest

from tests.unit.conftest import MockHistoryPort
from webcompy.app._app import WebComPyApp
from webcompy.app._config import WebComPyAppConfig
from webcompy.components import ComponentContext, ComponentGenerator, define_component
from webcompy.di import DIScope
from webcompy.di._keys import _ROUTER_KEY
from webcompy.elements import raw as html
from webcompy.router import Router, RouterContext, RouterView, SubRouter
from webcompy.router._lazy import LazyComponentGenerator
from webcompy.router._pages import RouterPage, WebComPyRouterException
from webcompy.router._sub_router import _derive_custom_element_name
from webcompy_server import configure_server_context
from webcompy_server._html import generate_html
from webcompy_testing import TestRenderer

_CUSTOM_ELEMENT_RE = re.compile(r"^[a-z][a-z0-9._-]*$")
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def _make_root() -> ComponentGenerator[None]:
    @define_component(custom_element_name="test-app-root")
    def AppRoot(context: ComponentContext[None]):
        return html.DIV({"class": "app-root"}, RouterView())

    return AppRoot


def _make_scope(router: Router) -> DIScope:
    scope = DIScope()
    scope.provide(_ROUTER_KEY, router)
    return scope


class TestDualApiCoexistence:
    def test_table_only_decorator_only_and_mixed_routes(self):
        @define_component(custom_element_name="legacy-page")
        def LegacyPage(context: ComponentContext[RouterContext]):
            return html.DIV({}, "legacy")

        router = Router(
            RouterPage(path="/legacy", component=LegacyPage),
            history=MockHistoryPort(mode="hash"),
            preload=False,
        )

        @router.page("/modern")
        def modern(context: ComponentContext[RouterContext]):
            return html.DIV({}, "modern")

        sub = SubRouter(prefix="/sub")

        @sub.page("/item")
        def item(context: ComponentContext[RouterContext]):
            return html.DIV({}, "sub-item")

        router.include_router(sub)

        assert [r[0] for r in router.__routes__] == ["legacy", "modern", "sub/item"]
        assert [c.full_path for c in router.__chains__] == ["legacy", "modern", "sub/item"]

        root = _make_root()
        with TestRenderer.render(root, parent_scope=_make_scope(router)) as rendered:
            router.__set_path__("/legacy", None)
            assert rendered.find_by_text("legacy") is not None
            router.__set_path__("/modern", None)
            assert rendered.find_by_text("modern") is not None
            router.__set_path__("/sub/item", None)
            assert rendered.find_by_text("sub-item") is not None


class TestLazyCompilationAndSubclassSetters:
    def test_dynamic_app_routes_reflects_late_registration(self):
        router = Router(history=MockHistoryPort(mode="hash"), preload=False)
        app = WebComPyApp(root_component=_make_root(), router=router, config=WebComPyAppConfig())

        assert app.routes == []

        @router.page("/late")
        def late(context: ComponentContext[RouterContext]):
            return html.DIV({}, "late")

        assert app.routes is not None
        assert [r[0] for r in app.routes] == ["late"]

    def test_repeated_property_reads_reuse_cached_compilation(self, monkeypatch):
        router = Router(history=MockHistoryPort(mode="hash"), preload=False)

        @router.page("/cached")
        def cached(context: ComponentContext[RouterContext]):
            return html.DIV({}, "cached")

        call_count = 0
        original = router._generate_routes

        def _counting_generate(pages):
            nonlocal call_count
            call_count += 1
            return original(pages)

        monkeypatch.setattr(router, "_generate_routes", _counting_generate)

        assert len(router.__routes__) == 1
        assert len(router.__chains__) == 1
        assert len(router.__route_variants__) == 1
        assert call_count == 1

        @router.page("/second")
        def second(context: ComponentContext[RouterContext]):
            return html.DIV({}, "second")

        assert len(router.__routes__) == 2
        assert call_count == 2

    def test_subclass_direct_attribute_assignments_succeed(self):
        class CustomRouter(Router):
            def __init__(self):
                self._history = MockHistoryPort(mode="hash")
                self.__routes__ = []
                self.__chains__ = []
                self.__route_variants__ = []
                self.__pages__ = []
                self.before_route_change = []
                self.after_route_change = []
                self.on_route_error = []

        r = CustomRouter()
        assert r.__routes__ == []
        assert r.__chains__ == []
        assert r.__route_variants__ == []
        assert r.__pages__ == ()


class TestPageAndLazyContract:
    def test_raw_sync_and_async_functions_return_component_generator(self):
        router = Router(history=MockHistoryPort(mode="hash"), preload=False)

        @router.page("/sync")
        def sync_page(context: ComponentContext[RouterContext]):
            return html.DIV({"class": "sync"}, "sync-body")

        @router.page("/async")
        async def async_page(context: ComponentContext[RouterContext]):
            return html.DIV({"class": "async"}, "async-body")

        assert isinstance(sync_page, ComponentGenerator)
        assert isinstance(async_page, ComponentGenerator)
        assert sync_page.custom_element_name == "sync-page"
        assert async_page.custom_element_name == "async-page"

        sync_page.scoped_style = {".sync": {"color": "red"}}
        assert "color: red;" in sync_page.scoped_style

    def test_pre_decorated_component_is_not_double_wrapped(self):
        @define_component(custom_element_name="custom-home")
        def HomePage(context: ComponentContext[RouterContext]):
            return html.H1({}, "Home")

        router = Router(history=MockHistoryPort(mode="hash"), preload=False)
        returned = router.page("/")(HomePage)
        assert returned is HomePage
        assert returned.custom_element_name == "custom-home"

    def test_conflicting_options_on_pre_decorated_component_fail_closed(self):
        @define_component(custom_element_name="custom-home")
        def HomePage(context: ComponentContext[RouterContext]):
            return html.H1({}, "Home")

        router = Router(history=MockHistoryPort(mode="hash"), preload=False)

        with pytest.raises(WebComPyRouterException, match="custom_element_name"):
            router.page("/", custom_element_name="other-home")(HomePage)
        assert router.__pages__ == ()

        with pytest.raises(WebComPyRouterException, match="display"):
            router.page("/", display="block")(HomePage)
        assert router.__pages__ == ()

    def test_add_lazy_page_creates_lazy_component_generator_with_resources(self):
        sub = SubRouter(prefix="/reports")
        lazy_comp = sub.add_lazy_page(
            "/heavy",
            "myapp.pages.heavy:HeavyPage",
            __file__,
            resources=["data.json"],
        )
        assert isinstance(lazy_comp, LazyComponentGenerator)

        router = Router(history=MockHistoryPort(mode="hash"), preload=False)
        router.include_router(sub)
        assert router.__routes__[0][0] == "reports/heavy"
        assert router.__routes__[0][3] is lazy_comp
        assert router.__routes__[0][4]["resources"] == ["data.json"]

    def test_add_page_with_display_and_invalid_display_on_raw_function(self):
        router = Router(history=MockHistoryPort(mode="hash"), preload=False)

        @router.page("/block", display="block")
        def block_page(context: ComponentContext[RouterContext]):
            return html.DIV({}, "block")

        assert block_page.display == "block"

        with pytest.raises(WebComPyRouterException, match="Invalid display value"):

            @router.page("/bad-display", display="invalid-mode")  # type: ignore[arg-type]
            def bad_page(context: ComponentContext[RouterContext]):
                return html.DIV({}, "bad")

    def test_direct_add_page_runtime_contract(self):
        router = Router(history=MockHistoryPort(mode="hash"), preload=False)

        def raw_page(context: ComponentContext[RouterContext]):
            return html.DIV({}, "direct-raw")

        gen = router.add_page("/direct", raw_page, custom_element_name="direct-raw-page", display="flex")
        assert isinstance(gen, ComponentGenerator)
        assert gen.custom_element_name == "direct-raw-page"
        assert gen.display == "flex"

        with pytest.raises(WebComPyRouterException, match="custom_element_name"):
            router.add_page("/direct-dup", gen, custom_element_name="other-tag")
        assert len(router.__pages__) == 1

        assert router.add_page("/direct-same", gen) is gen
        assert len(router.__pages__) == 2


class TestStaticTypeContract:
    def _run_pyright(self, fixture_dir: Path, target_file: Path) -> subprocess.CompletedProcess[str]:
        config_path = fixture_dir / "pyrightconfig.json"
        config_path.write_text(
            json.dumps(
                {
                    "pythonVersion": "3.12",
                    "typeCheckingMode": "basic",
                    "reportInvalidTypeForm": "warning",
                    "extraPaths": [str(_REPO_ROOT / "packages" / "webcompy" / "src")],
                    "include": [target_file.name],
                }
            ),
            encoding="utf-8",
        )
        return subprocess.run(
            ["uv", "run", "pyright", "--project", str(config_path), "--outputjson"],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_valid_signatures_pass_pyright(self, tmp_path: Path):
        valid_file = tmp_path / "valid_routes.py"
        valid_file.write_text(
            """
from typing import Any, TypedDict
from webcompy.components import ComponentContext, define_component
from webcompy.elements import raw as html
from webcompy.router import Router, RouterContext, RouterView, SubRouter, create_typed_route
from webcompy.router._context import TypedRouterContext

class UserPathParams(TypedDict):
    id: str

UserRouteCtx, _UserLink = create_typed_route(path_params_type=UserPathParams)

router = Router()
sub = SubRouter(prefix="/users")

@router.page("/")
def home(context: ComponentContext[RouterContext]):
    return html.H1({}, context.props.path)

@router.page("/async")
async def async_home(context: ComponentContext[RouterContext]):
    return html.H1({}, context.props.path)

@define_component(custom_element_name="typed-user-page")
def TypedUserPage(context: ComponentContext[UserRouteCtx]):
    return html.DIV({}, context.props.path_params["id"])

@define_component(custom_element_name="concrete-user-page")
def ConcreteUserPage(context: ComponentContext[TypedRouterContext[dict[str, Any], dict[str, str], UserPathParams]]):
    return html.DIV({}, context.props.path_params["id"])

@define_component(custom_element_name="typed-user-layout")
def TypedUserLayout(context: ComponentContext[UserRouteCtx]):
    return html.DIV({}, RouterView())

sub.add_page("/{id}", TypedUserPage)
sub.add_page("/concrete/{id}", ConcreteUserPage)
typed_sub = SubRouter(prefix="/typed", layout=TypedUserLayout)
router.include_router(typed_sub, layout=TypedUserLayout)

@sub.layout
def bare_layout(context: ComponentContext[RouterContext]):
    return html.DIV({}, RouterView())

sub_param = SubRouter(prefix="/p")

@sub_param.layout(custom_element_name="param-layout")
def param_layout(context: ComponentContext[RouterContext]):
    return html.DIV({}, RouterView())

@router.not_found
def bare_not_found(context: ComponentContext[RouterContext]):
    return html.H1({}, "404")

@router.not_found(custom_element_name="param-not-found")
def param_not_found(context: ComponentContext[RouterContext]):
    return html.H1({}, "404")

@router.add_before_change_hook
async def guard(from_path: str, to_path: str):
    return True

@router.add_after_change_hook
def after(to_path: str) -> None:
    pass

@router.add_route_error_hook
def on_error(exc: Exception) -> bool | None:
    return None
""",
            encoding="utf-8",
        )
        proc = self._run_pyright(tmp_path, valid_file)
        payload = json.loads(proc.stdout)
        assert proc.returncode == 0, f"Unexpected pyright errors: {payload}"
        assert payload["summary"]["errorCount"] == 0

    @pytest.mark.parametrize(
        ("fixture_name", "func_code"),
        [
            (
                "invalid_none_context.py",
                "def bad(context: ComponentContext[None]):\n    return html.DIV({}, 'x')\n",
            ),
            (
                "invalid_zero_arg.py",
                "def bad():\n    return html.DIV({}, 'x')\n",
            ),
            (
                "invalid_int_context.py",
                "def bad(context: ComponentContext[int]):\n    return html.DIV({}, 'x')\n",
            ),
        ],
    )
    def test_invalid_signatures_fail_pyright(self, tmp_path: Path, fixture_name: str, func_code: str):
        bad_file = tmp_path / fixture_name
        bad_file.write_text(
            "from webcompy.components import ComponentContext\n"
            "from webcompy.elements import raw as html\n"
            "from webcompy.router import Router\n\n"
            "router = Router()\n\n"
            "@router.page('/bad')\n" + func_code,
            encoding="utf-8",
        )
        proc = self._run_pyright(tmp_path, bad_file)
        payload = json.loads(proc.stdout)
        assert proc.returncode != 0
        assert payload["summary"]["errorCount"] >= 1


class TestCustomElementNameDerivationAndCollision:
    @pytest.mark.parametrize(
        ("path", "suffix", "expected"),
        [
            ("/", "page", "home-page"),
            ("", "page", "home-page"),
            ("/user/status", "page", "user-status-page"),
            ("/users/{id}", "page", "users-id-page"),
            ("/users/{userId}", "page", "users-user-id-page"),
            ("/users/{user_id}", "page", "users-user-id-page"),
            ("/404", "page", "page-404"),
            ("/2026/news", "page", "page-2026-news"),
            ("/documents", "layout", "documents-layout"),
            ("", "layout", "root-layout"),
            ("/", "layout", "root-layout"),
        ],
    )
    def test_derivation_decision_table(self, path: str, suffix: str, expected: str):
        derived = _derive_custom_element_name(path, suffix=suffix)  # type: ignore[arg-type]
        assert derived == expected
        assert "-" in derived
        assert _CUSTOM_ELEMENT_RE.fullmatch(derived)

    def test_cross_module_index_functions_do_not_collide(self):
        docs = SubRouter(prefix="/docs")
        blog = SubRouter(prefix="/blog")

        @docs.page("")
        def index(context: ComponentContext[RouterContext]):
            return html.DIV({}, "docs-index")

        docs_index = index

        @blog.page("")
        def index(context: ComponentContext[RouterContext]):
            return html.DIV({}, "blog-index")

        blog_index = index

        router = Router(history=MockHistoryPort(mode="hash"), preload=False)
        router.include_router(docs)
        router.include_router(blog)

        assert docs_index.custom_element_name == "docs-page"
        assert blog_index.custom_element_name == "blog-page"
        assert [r[0] for r in router.__routes__] == ["docs", "blog"]

    def test_genuine_tag_collision_raises_with_hint(self):
        from webcompy.components._generator import _all_component_generators

        router = Router(history=MockHistoryPort(mode="hash"), preload=False)

        @router.page("/users/id")
        def static_user(context: ComponentContext[RouterContext]):
            return html.DIV({}, "static")

        count_before = len(_all_component_generators)

        def dynamic_user(context: ComponentContext[RouterContext]):
            return html.DIV({}, "dynamic")

        with pytest.raises(WebComPyRouterException, match="custom_element_name"):
            router.page("/users/{id}")(dynamic_user)

        assert len(_all_component_generators) == count_before
        assert not getattr(dynamic_user, "__webcompy_component_definition__", False)

    def test_symmetric_not_found_and_layout_collisions(self):
        router = Router(history=MockHistoryPort(mode="hash"), preload=False)

        @router.not_found
        def missing(context: ComponentContext[RouterContext]):
            return html.DIV({}, "404")

        with pytest.raises(WebComPyRouterException, match="custom_element_name"):

            @router.page("/not-found")
            def conflict_page(context: ComponentContext[RouterContext]):
                return html.DIV({}, "conflict")

        @define_component(custom_element_name="shared-shell-tag")
        def ShellLayout(context: ComponentContext[RouterContext]):
            return html.DIV({}, RouterView())

        @define_component(custom_element_name="shared-shell-tag")
        def CollidingChild(context: ComponentContext[RouterContext]):
            return html.DIV({}, "child")

        sub = SubRouter(prefix="/z", layout=ShellLayout)
        with pytest.raises(WebComPyRouterException, match="custom_element_name"):
            sub.add_page("/a", CollidingChild)

    def test_independent_routers_are_isolated(self):
        r1 = Router(history=MockHistoryPort(mode="hash"), preload=False)
        r2 = Router(history=MockHistoryPort(mode="hash"), preload=False)

        @r1.page("/")
        def home_one(context: ComponentContext[RouterContext]):
            return html.DIV({}, "one")

        @r2.page("/")
        def home_two(context: ComponentContext[RouterContext]):
            return html.DIV({}, "two")

        assert home_one.custom_element_name == "home-page"
        assert home_two.custom_element_name == "home-page"
        assert len(r1.__routes__) == 1
        assert len(r2.__routes__) == 1


class TestSubRouterExpansionInheritanceAndCycles:
    def test_layout_mode_vs_flat_mode_chains(self):
        layout_mounts: list[int] = []
        docs = SubRouter(prefix="/docs")

        @docs.layout
        def docs_layout(context: ComponentContext[RouterContext]):
            layout_mounts.append(1)
            return html.DIV({"class": "docs-shell"}, RouterView())

        @docs.page("/{slug}")
        def article(context: ComponentContext[RouterContext]):
            return html.ARTICLE({}, context.props.path_params["slug"])

        api = SubRouter(prefix="/v1")

        @api.page("/users")
        def users(context: ComponentContext[RouterContext]):
            return html.DIV({}, "users-list")

        router = Router(history=MockHistoryPort(mode="hash"), preload=False)
        router.include_router(docs)
        router.include_router(api)

        assert docs_layout.custom_element_name == "docs-layout"
        assert len(router.__chains__[0].chain) == 2
        assert router.__chains__[0].full_path == "docs/{slug}"
        assert len(router.__chains__[1].chain) == 1
        assert router.__chains__[1].full_path == "v1/users"

        with TestRenderer.render(_make_root(), parent_scope=_make_scope(router)) as rendered:
            router.__set_path__("/docs/intro", None)
            assert rendered.find_by_text("intro") is not None
            assert len(layout_mounts) == 1

            router.__set_path__("/docs/guide", None)
            assert rendered.find_by_text("guide") is not None
            assert len(layout_mounts) == 1

            router.__set_path__("/v1/users", None)
            assert rendered.find_by_text("users-list") is not None

    def test_parameterized_layout_and_duplicate_layout_rejection(self):
        sub = SubRouter(prefix="/admin")

        @sub.layout(custom_element_name="custom-admin-shell")
        def admin_shell(context: ComponentContext[RouterContext]):
            return html.DIV({}, RouterView())

        assert admin_shell.custom_element_name == "custom-admin-shell"

        with pytest.raises(WebComPyRouterException, match="already registered"):

            @sub.layout
            def duplicate_layout(context: ComponentContext[RouterContext]):
                return html.DIV({}, RouterView())

    def test_group_inheritance_include_override_and_three_level_nesting(self):
        child = SubRouter(
            prefix="/v2",
            meta={"tier": "child-group"},
            resources=["v2.json"],
            path_params=[{"lang": "en"}, {"lang": "ja"}],
        )

        @child.page(
            "/items/{item}",
            meta={"section": "items"},
            resources=["v2.json", "items.json"],
            path_params=[{"item": "a"}],
        )
        def items(context: ComponentContext[RouterContext]):
            return html.DIV({}, "items")

        @child.page("/override", prerender=True)
        def override_page(context: ComponentContext[RouterContext]):
            return html.DIV({}, "override")

        parent = SubRouter(prefix="/api", prerender=False, resources=["api.json"], meta={"app": "api"})
        parent.include_router(child)

        router = Router(history=MockHistoryPort(mode="hash"), preload=False)
        router.include_router(parent, prefix="/app")

        assert [r[0] for r in router.__routes__] == ["app/api/v2/items/{item}", "app/api/v2/override"]
        assert router.get_route_prerender(0) is False
        assert router.get_route_prerender(1) is True

        items_page = router.__routes__[0][4]
        assert items_page["meta"] == {"app": "api", "tier": "child-group", "section": "items"}
        assert items_page["resources"] == ["api.json", "v2.json", "items.json"]
        assert router.__route_variants__[0] == [
            {"lang": "en", "item": "a"},
            {"lang": "ja", "item": "a"},
        ]

        override_sub = SubRouter(
            prefix="/ov",
            prerender=True,
            meta={"source": "group", "keep": True},
            resources=["group.json"],
            path_params=[{"env": "group"}, {"shared": "from-group"}],
        )

        @override_sub.page(
            "/{id}",
            meta={"source": "child"},
            resources=["child.json"],
            path_params=[{"shared": "from-child"}],
        )
        def ov_page(context: ComponentContext[RouterContext]):
            return html.DIV({}, "ov")

        @define_component(custom_element_name="include-override-layout")
        def OverrideLayout(context: ComponentContext[RouterContext]):
            return html.DIV({}, RouterView())

        router2 = Router(history=MockHistoryPort(mode="hash"), preload=False)
        router2.include_router(
            override_sub,
            prefix="/ext",
            prerender=False,
            meta={"source": "include", "inc": 1},
            resources=["include.json"],
            path_params=[{"shared": "from-include"}],
        )
        ov_entry = router2.__routes__[0][4]
        assert router2.__routes__[0][0] == "ext/ov/{id}"
        assert router2.get_route_prerender(0) is False
        assert ov_entry["meta"] == {"source": "child", "keep": True, "inc": 1}
        assert ov_entry["resources"] == ["group.json", "include.json", "child.json"]
        assert router2.__route_variants__[0] == [
            {"env": "group", "shared": "from-child"},
            {"shared": "from-child"},
        ]

        flat_with_layout = SubRouter(prefix="/wrapped")

        @flat_with_layout.page("/inner")
        def inner(context: ComponentContext[RouterContext]):
            return html.DIV({}, "inner")

        router3 = Router(history=MockHistoryPort(mode="hash"), preload=False)
        router3.include_router(flat_with_layout, layout=OverrideLayout)
        assert len(router3.__chains__[0].chain) == 2
        assert router3.__chains__[0].chain[0].component is OverrideLayout

    def test_self_inclusion_and_cycles_raise(self):
        a = SubRouter(prefix="/a")
        with pytest.raises(WebComPyRouterException, match="Circular"):
            a.include_router(a)

        b = SubRouter(prefix="/b")
        c = SubRouter(prefix="/c")
        a.include_router(b)
        with pytest.raises(WebComPyRouterException, match="Circular"):
            b.include_router(a)

        b.include_router(c)
        with pytest.raises(WebComPyRouterException, match="Circular"):
            c.include_router(a)


class TestNotFoundDecorator:
    def test_bare_and_parameterized_not_found(self):
        router = Router(history=MockHistoryPort(mode="hash"), preload=False)

        @router.not_found
        def missing(context: ComponentContext[RouterContext]):
            return html.H1({}, "missing-page")

        assert missing.custom_element_name == "not-found-page"

        with TestRenderer.render(_make_root(), parent_scope=_make_scope(router)) as rendered:
            router.__set_path__("/does-not-exist", None)
            assert rendered.find_by_text("missing-page") is not None

        router2 = Router(history=MockHistoryPort(mode="hash"), preload=False)

        @router2.not_found(custom_element_name="custom-missing-page")
        def custom_missing(context: ComponentContext[RouterContext]):
            return html.H1({}, "custom-404")

        assert custom_missing.custom_element_name == "custom-missing-page"
        with TestRenderer.render(_make_root(), parent_scope=_make_scope(router2)) as rendered:
            router2.__set_path__("/does-not-exist", None)
            assert rendered.find_by_text("custom-404") is not None

        @define_component(custom_element_name="predecorated-missing")
        def PreMissing(context: ComponentContext[RouterContext]):
            return html.H1({}, "pre-404")

        assert router2.not_found(PreMissing) is PreMissing
        with TestRenderer.render(_make_root(), parent_scope=_make_scope(router2)) as rendered:
            router2.__set_path__("/still-missing", None)
            assert rendered.find_by_text("pre-404") is not None


class TestSSRAndCLICompatibility:
    @pytest.mark.asyncio
    async def test_ssr_renders_decorator_subrouter_and_not_found_with_disposal(self):
        router = Router(mode="history", preload=False)

        @router.page("/")
        def home(context: ComponentContext[RouterContext]):
            return html.H1({}, "ssr-home")

        docs = SubRouter(prefix="/docs")

        @docs.layout
        def docs_layout(context: ComponentContext[RouterContext]):
            return html.SECTION({"class": "ssr-docs-layout"}, RouterView())

        @docs.page("/{slug}")
        def doc_page(context: ComponentContext[RouterContext]):
            return html.P({}, f"doc:{context.props.path_params['slug']}")

        router.include_router(docs)

        @router.not_found
        def missing(context: ComponentContext[RouterContext]):
            return html.H1({}, "ssr-not-found")

        app = WebComPyApp(root_component=_make_root(), router=router, config=WebComPyAppConfig())
        configure_server_context(app)

        for path, expected_tag, expected_text in [
            ("/", "home-page", "ssr-home"),
            ("/docs/intro", "docs-slug-page", "doc:intro"),
            ("/unknown", "not-found-page", "ssr-not-found"),
        ]:
            ctx = app.create_render_context(path)
            try:
                html_str = await generate_html(
                    ctx,
                    app_package_name="test_pkg",
                    dev_mode=False,
                    prerender=True,
                    wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
                )
            finally:
                ctx.dispose()
            assert f"<{expected_tag}" in html_str
            assert expected_text in html_str

    def test_variants_prerender_and_preload_lazy_routes_match_cli_contract(self):
        fake_mod = types.ModuleType("decorator_lazy_cli_mod")

        @define_component(custom_element_name="cli-lazy-page")
        def CliLazyPage(context: ComponentContext[RouterContext]):
            return html.DIV({}, "cli-lazy")

        fake_mod.CliLazyPage = CliLazyPage  # type: ignore[attr-defined]
        sys.modules["decorator_lazy_cli_mod"] = fake_mod
        try:
            docs = SubRouter(prefix="/docs", prerender=True, resources=["index.json"])

            @docs.page("/{slug}", path_params=[{"slug": "a"}, {"slug": "b"}])
            def doc_article(context: ComponentContext[RouterContext]):
                return html.DIV({}, context.props.path_params["slug"])

            lazy_gen = docs.add_lazy_page("/lazy", "decorator_lazy_cli_mod:CliLazyPage", __file__)

            router = Router(history=MockHistoryPort(mode="hash"), preload=True)
            router.include_router(docs)

            assert router.__route_variants__[0] == [{"slug": "a"}, {"slug": "b"}]
            assert router.get_route_prerender(0) is True
            assert router.__routes__[0][4]["resources"] == ["index.json"]

            router.preload_lazy_routes()
            assert isinstance(lazy_gen, LazyComponentGenerator)
            assert lazy_gen._resolved is CliLazyPage
        finally:
            sys.modules.pop("decorator_lazy_cli_mod", None)


class TestVerbHookMethods:
    def test_decorator_direct_and_list_append_execute_in_fifo_order(self):
        router = Router(history=MockHistoryPort(mode="hash"), preload=False)
        order: list[str] = []

        @router.add_before_change_hook
        def guard_a(from_path: str, to_path: str):
            order.append("a")
            return True

        def guard_b(from_path: str, to_path: str):
            order.append("b")
            return not to_path.startswith("/blocked")

        def guard_c(from_path: str, to_path: str):
            order.append("c")
            return True

        assert router.add_before_change_hook(guard_b) is guard_b
        router.before_route_change.append(guard_c)
        assert router.before_route_change == [guard_a, guard_b, guard_c]

        after_calls: list[str] = []

        @router.add_after_change_hook
        def after_hook(to_path: str) -> None:
            after_calls.append(to_path)

        router.__set_path__("/ok", None)
        assert order == ["a", "b", "c"]
        assert after_calls == ["/ok/"]

        order.clear()
        router.__set_path__("/blocked", None)
        assert order == ["a", "b"]
        assert after_calls == ["/ok/"]

    def test_route_error_hook_handles_guard_exception(self):
        router = Router(history=MockHistoryPort(mode="hash"), preload=False)
        caught: list[Exception] = []

        @router.add_before_change_hook
        def exploding_guard(from_path: str, to_path: str):
            raise RuntimeError("boom")

        @router.add_route_error_hook
        def handle_error(exc: Exception) -> bool:
            caught.append(exc)
            return True

        router.__set_path__("/anywhere", None)
        assert len(caught) == 1
        assert str(caught[0]) == "boom"

    def test_clone_for_request_inherits_and_isolates_verb_hooks(self):
        router = Router(history=MockHistoryPort(mode="hash"), preload=False)
        seen: list[str] = []

        @router.add_before_change_hook
        def parent_guard(from_path: str, to_path: str):
            seen.append(f"parent-before:{to_path}")
            if to_path.startswith("/boom"):
                raise RuntimeError("parent-boom")
            return True

        @router.add_after_change_hook
        def parent_after(to_path: str) -> None:
            seen.append(f"parent-after:{to_path}")

        @router.add_route_error_hook
        def parent_error(exc: Exception) -> bool:
            seen.append(f"parent-error:{exc}")
            return True

        clone = router._clone_for_request()
        clone._history = MockHistoryPort(mode="hash")

        @clone.add_before_change_hook
        def clone_guard(from_path: str, to_path: str):
            seen.append(f"clone-before:{to_path}")
            return True

        @clone.add_after_change_hook
        def clone_after(to_path: str) -> None:
            seen.append(f"clone-after:{to_path}")

        @clone.add_route_error_hook
        def clone_error(exc: Exception) -> bool:
            seen.append(f"clone-error:{exc}")
            return True

        clone.__set_path__("/test", None)
        assert seen == [
            "parent-before:/test/",
            "clone-before:/test/",
            "parent-after:/test/",
            "clone-after:/test/",
        ]

        seen.clear()
        clone.__set_path__("/boom", None)
        assert seen == ["parent-before:/boom/", "parent-error:parent-boom"]
        assert len(router.before_route_change) == 1
        assert len(router.after_route_change) == 1
        assert len(router.on_route_error) == 1
        assert len(clone.before_route_change) == 2
        assert len(clone.after_route_change) == 2
        assert len(clone.on_route_error) == 2


class TestEndToEndMultiModuleFlow:
    @pytest.mark.asyncio
    async def test_multi_module_navigation_lifecycle_client_and_ssr(self):
        layout_inits: list[int] = []
        router = Router(mode="history", preload=False)

        @router.page("/")
        def home(context: ComponentContext[RouterContext]):
            return html.H1({}, "flow-home")

        @router.page("/login")
        def login(context: ComponentContext[RouterContext]):
            return html.H1({}, "flow-login")

        docs = SubRouter(prefix="/docs")

        @docs.layout
        def docs_layout(context: ComponentContext[RouterContext]):
            layout_inits.append(1)
            return html.DIV({"class": "flow-docs"}, RouterView())

        @docs.page("/{slug}")
        def doc_article(context: ComponentContext[RouterContext]):
            return html.P({}, f"flow-doc:{context.props.path_params['slug']}")

        admin = SubRouter(prefix="/admin")

        @admin.page("")
        def admin_home(context: ComponentContext[RouterContext]):
            return html.H1({}, "flow-admin")

        router.include_router(docs)
        router.include_router(admin)

        @router.not_found
        def not_found(context: ComponentContext[RouterContext]):
            return html.H1({}, "flow-404")

        @router.add_before_change_hook
        def auth_guard(from_path: str, to_path: str):
            if to_path.startswith("/admin"):
                return "/login"
            return True

        root = _make_root()
        hist = MockHistoryPort(mode="history")
        client_router = router._clone_for_request()
        client_router._history = hist

        with TestRenderer.render(root, parent_scope=_make_scope(client_router)) as rendered:
            client_router.__set_path__("/", None)
            assert rendered.find_by_text("flow-home") is not None

            client_router.__set_path__("/docs/intro", None)
            assert rendered.find_by_text("flow-doc:intro") is not None
            assert len(layout_inits) == 1

            client_router.__set_path__("/docs/guide", None)
            assert rendered.find_by_text("flow-doc:guide") is not None
            assert len(layout_inits) == 1

            client_router.__set_path__("/admin", None)
            assert rendered.find_by_text("flow-login") is not None
            assert hist.value == "/login/"

            client_router.__set_path__("/unknown", None)
            assert rendered.find_by_text("flow-404") is not None

        app = WebComPyApp(root_component=root, router=router, config=WebComPyAppConfig())
        configure_server_context(app)

        for path, expected in [
            ("/", "flow-home"),
            ("/docs/intro", "flow-doc:intro"),
            ("/docs/guide", "flow-doc:guide"),
            ("/login", "flow-login"),
            ("/unknown", "flow-404"),
        ]:
            ctx = app.create_render_context(path)
            try:
                html_str = await generate_html(
                    ctx,
                    app_package_name="test_pkg",
                    dev_mode=False,
                    prerender=True,
                    wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
                )
            finally:
                ctx.dispose()
            assert expected in html_str
