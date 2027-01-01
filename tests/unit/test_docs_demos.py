import asyncio
import importlib.util
from pathlib import Path
from typing import Any, cast

import pytest

from webcompy.app._app import WebComPyApp
from webcompy.di._scope import DIScope
from webcompy.ports._fetch import Response
from webcompy.ports._keys import FETCH_PORT_KEY
from webcompy_server.ports import VirtualDOMEvent
from webcompy_testing import FakeFetchPort, TestRenderer, mock_app_run

DOCS_APP_DIR = Path(__file__).parent.parent.parent / "docs_app"

_MATPLOTLIB_AVAILABLE = (
    importlib.util.find_spec("matplotlib") is not None and importlib.util.find_spec("numpy") is not None
)
skip_matplotlib = pytest.mark.skipif(not _MATPLOTLIB_AVAILABLE, reason="Requires numpy and matplotlib")


@pytest.fixture(autouse=True)
def _add_docs_app_path(monkeypatch):
    import sys

    monkeypatch.setattr(sys, "path", [str(DOCS_APP_DIR), *sys.path])


def test_mock_app_run_replaces_run_with_noop():
    original = WebComPyApp.run
    with mock_app_run():
        assert WebComPyApp.run is not original
    assert WebComPyApp.run is original


def test_mock_app_run_restores_on_exception():
    original = WebComPyApp.run
    try:
        with mock_app_run():
            raise ValueError("test")
    except ValueError:
        pass
    assert WebComPyApp.run is original


def test_helloworld_renders_heading():
    with mock_app_run():
        from static._demos.helloworld.app import HelloWorld as App

        with TestRenderer.render(App) as result:
            html = result.to_html()
            assert "Hello WebComPy!" in html
            assert "<h1" in html.lower()


def test_helloworld_heading_text():
    with mock_app_run():
        from static._demos.helloworld.app import HelloWorld as App

        with TestRenderer.render(App) as result:
            heading = result.query_selector("h1")
            assert heading is not None
            assert heading.textContent == "Hello WebComPy!"


def test_todo_initial_items():
    with mock_app_run():
        from static._demos.todo.app import TodoApp as App

        with TestRenderer.render(App) as result:
            html = result.to_html()
            assert "Try WebComPy" in html
            assert "Create WebComPy project" in html


def test_todo_add_item():
    with mock_app_run():
        from static._demos.todo.app import TodoApp as App

        with TestRenderer.render(App) as result:
            input_elems = result.query_selector_all("input")
            title_input = input_elems[0] if input_elems else None
            assert title_input is not None
            title_input.value = "Test item"
            add_btn = result.find_by_text("Add ToDo")
            assert add_btn is not None
            add_btn.dispatchEvent(VirtualDOMEvent("click"))
            items = result.query_selector_all("li")
            assert any("Test item" in (item.textContent or "") for item in items)


def test_todo_toggle_checkbox():
    with mock_app_run():
        from static._demos.todo.app import TodoApp as App

        with TestRenderer.render(App) as result:
            checkboxes = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "checkbox"]
            assert len(checkboxes) >= 1
            checkbox = checkboxes[0]
            checkbox.checked = True
            checkbox.dispatchEvent(VirtualDOMEvent("change"))
            span = result.query_selector("span")
            assert span is not None
            assert "line-through" in (span.getAttribute("style") or "")


def test_todo_remove_done_items():
    with mock_app_run():
        from static._demos.todo.app import TodoApp as App

        with TestRenderer.render(App) as result:
            checkboxes = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "checkbox"]
            assert len(checkboxes) >= 1
            checkbox = checkboxes[0]
            checkbox.checked = True
            checkbox.dispatchEvent(VirtualDOMEvent("change"))
            remove_btn = result.find_by_text("Remove Done Items")
            assert remove_btn is not None
            remove_btn.dispatchEvent(VirtualDOMEvent("click"))
            items = result.query_selector_all("li")
            assert not any("Try WebComPy" in (item.textContent or "") for item in items)
            assert any("Create WebComPy project" in (item.textContent or "") for item in items)


def test_todo_filter_and_empty_state():
    with mock_app_run():
        from static._demos.todo.app import TodoApp as App

        with TestRenderer.render(App) as result:
            done_btn = result.find_by_text("Done")
            assert done_btn is not None
            done_btn.dispatchEvent(VirtualDOMEvent("click"))
            assert len(result.query_selector_all("li")) == 0
            assert "No matching tasks." in result.to_html()

            all_btn = result.find_by_text("All")
            assert all_btn is not None
            all_btn.dispatchEvent(VirtualDOMEvent("click"))
            checkboxes = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "checkbox"]
            checkboxes[0].checked = True
            checkboxes[0].dispatchEvent(VirtualDOMEvent("change"))

            done_btn = result.find_by_text("Done")
            assert done_btn is not None
            done_btn.dispatchEvent(VirtualDOMEvent("click"))
            done_items = result.query_selector_all("li")
            assert len(done_items) == 1
            assert "Try WebComPy" in (done_items[0].textContent or "")
            assert "No matching tasks." not in result.to_html()

            active_btn = result.find_by_text("Active")
            assert active_btn is not None
            active_btn.dispatchEvent(VirtualDOMEvent("click"))
            active_items = result.query_selector_all("li")
            assert len(active_items) == 1
            assert "Create WebComPy project" in (active_items[0].textContent or "")


def test_teleport_demo_renders_controls():
    with mock_app_run():
        from static._demos.teleport.app import TeleportDemo as App

        with TestRenderer.render(App) as result:
            html = result.to_html()
            assert "Teleport Demo" in html
            assert "Open Modal" in html
            assert "Toggle Dropdown" in html
            assert "Teleported Modal" not in html


def test_transition_demo_renders_controls():
    with mock_app_run():
        from static._demos.transition.app import TransitionDemo as App

        with TestRenderer.render(App) as result:
            html = result.to_html()
            assert "Transition Demo" in html
            assert "Toggle Fade" in html
            assert "Toggle Slide" in html
            assert "Fade content" not in html
            assert "Slide content" not in html


def test_transition_demo_toggle_fade():
    with mock_app_run():
        from static._demos.transition.app import TransitionDemo as App

        with TestRenderer.render(App) as result:
            toggle = result.find_by_text("Toggle Fade")
            assert toggle is not None
            toggle.dispatchEvent(VirtualDOMEvent("click"))
            box = result.find_by_text("Fade content")
            assert box is not None
            assert "fade-enter-from" in (box.getAttribute("class") or "").split()

            cast("Any", result.transition_port).set_style(box, "transition-duration", "400ms")
            cast("Any", result.transition_port).flush_frame()
            classes = (box.getAttribute("class") or "").split()
            assert "fade-enter-from" not in classes
            assert "fade-enter-active" in classes
            assert "fade-enter-to" in classes

            cast("Any", result.transition_port).advance_time(400)
            assert (box.getAttribute("class") or "").split() == ["demo-fade-box"]


@pytest.mark.asyncio
async def test_fetch_page_loads():
    demo_dir = DOCS_APP_DIR / "static" / "_demos" / "fetch_sample"
    responses = {
        ("GET", f"/_demos/fetch_sample/{name}"): Response(
            text=(demo_dir / name).read_text(),
            headers={"content-type": "application/json"},
            status_code=200,
            status_text="OK",
            ok=True,
        )
        for name in ("sample_object.json", "sample_array.json", "sample_scalar.json")
    }
    scope = DIScope()
    scope.provide(FETCH_PORT_KEY, FakeFetchPort(responses=responses))

    with mock_app_run():
        from static._demos.fetch_sample.app import FetchSample as App

        with TestRenderer.render(App, parent_scope=scope) as result:
            # Yield to the event loop so that fire-and-forget async tasks
            # scheduled via resolve_async / _aio_run_server during
            # on_after_rendering have a chance to complete before we
            # assert the rendered output.
            await asyncio.sleep(0)
            html = result.to_html()
            assert "User Data" in html
            assert "Alice" in html
            assert "Bob" in html
            assert "Charlie" in html
            assert "Total users: 3" in html


@skip_matplotlib
def test_matplotlib_page_heading():
    with mock_app_run():
        from static._demos.matplotlib_sample.app import MatplotlibSample as App

        with TestRenderer.render(App) as result:
            html = result.to_html()
            assert "Square Wave" in html


@skip_matplotlib
def test_matplotlib_initial_value():
    with mock_app_run():
        from static._demos.matplotlib_sample.app import MatplotlibSample as App

        with TestRenderer.render(App) as result:
            html = result.to_html()
            assert "Value: 15" in html


@skip_matplotlib
def test_matplotlib_increment_button():
    with mock_app_run():
        from static._demos.matplotlib_sample.app import MatplotlibSample as App

        with TestRenderer.render(App) as result:
            add_btn = result.find_by_text("+")
            assert add_btn is not None
            add_btn.dispatchEvent(VirtualDOMEvent("click"))
            assert "Value: 16" in result.to_html()


@skip_matplotlib
def test_matplotlib_image_rendered():
    with mock_app_run():
        from static._demos.matplotlib_sample.app import MatplotlibSample as App

        with TestRenderer.render(App) as result:
            img = result.query_selector("img")
            assert img is not None
            src = img.getAttribute("src")
            assert src is not None
            assert src.startswith("data:image/png;base64,")


def _make_router_scope(mod_router, path: str = "/") -> tuple[DIScope, object]:
    from tests.unit.conftest import MockHistoryPort
    from webcompy.di._keys import _ROUTER_KEY
    from webcompy.ports._keys import HISTORY_PORT_KEY
    from webcompy.router import Router, RouterKey

    hist = MockHistoryPort()
    hist.navigate(path, None)
    test_router = Router(*mod_router.__pages__, default=mod_router._default, history=hist, preload=False)
    scope = DIScope()
    scope.provide(_ROUTER_KEY, test_router)
    scope.provide(RouterKey, test_router)
    scope.provide(HISTORY_PORT_KEY, hist)
    return scope, hist


def _make_failing_fetch_port():
    from webcompy.ports._fetch import FetchPort

    class _FailingFetchPort(FetchPort):
        async def fetch(
            self,
            url: str,
            *,
            method: str = "GET",
            headers: dict[str, str] | None = None,
            body: str | bytes | None = None,
        ) -> Response:
            raise AssertionError(f"Unexpected network call: {method} {url}")

    return _FailingFetchPort()


def test_todo_tutorial_step1_renders_and_filters():
    with mock_app_run():
        from static._demos.todo_tutorial.step1.app import TodoApp as App

        with TestRenderer.render(App) as result:
            html = result.to_html()
            assert "ToDo Tutorial" in html
            assert "2 remaining" in html
            assert len(result.query_selector_all("li")) == 3

            active_btn = result.find_by_text("Active")
            assert active_btn is not None
            active_btn.dispatchEvent(VirtualDOMEvent("click"))
            items = result.query_selector_all("li")
            assert len(items) == 2
            assert all("Read Getting Started" not in (item.textContent or "") for item in items)

            done_btn = result.find_by_text("Done")
            assert done_btn is not None
            done_btn.dispatchEvent(VirtualDOMEvent("click"))
            done_items = result.query_selector_all("li")
            assert len(done_items) == 1
            assert "Read Getting Started" in (done_items[0].textContent or "")


def test_todo_tutorial_step2_renders_extracted_components():
    with mock_app_run():
        from static._demos.todo_tutorial.step2.app import TodoApp as App

        with TestRenderer.render(App) as result:
            assert result.query_selector("todo-toolbar") is not None
            assert len(result.query_selector_all("todo-item")) == 3
            assert "2 remaining" in result.to_html()


def test_todo_tutorial_step3_navigation():
    with mock_app_run():
        from static._demos.todo_tutorial.step3.app import TodoApp as App
        from static._demos.todo_tutorial.step3.app import router as mod_router

        from tests.unit.conftest import MockHistoryPort

        scope, hist = _make_router_scope(mod_router, "/")
        assert isinstance(hist, MockHistoryPort)
        with TestRenderer.render(App, parent_scope=scope) as result:
            assert len(result.query_selector_all("li")) == 3
            hist.navigate("/active", None)
            active_items = result.query_selector_all("li")
            assert len(active_items) == 2
            assert all("Read Getting Started" not in (item.textContent or "") for item in active_items)
            hist.navigate("/done", None)
            done_items = result.query_selector_all("li")
            assert len(done_items) == 1
            assert "Read Getting Started" in (done_items[0].textContent or "")


@pytest.mark.asyncio
async def test_todo_tutorial_step4_add_task_form():
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

    with mock_app_run():
        from static._demos.todo_tutorial.step4.app import TodoApp as App
        from static._demos.todo_tutorial.step4.app import router as mod_router

        scope, _ = _make_router_scope(mod_router, "/")
        with TestRenderer.render(App, parent_scope=scope) as result:
            assert len(result.query_selector_all("li")) == 3
            text_inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "text"]
            assert len(text_inputs) == 1
            text_inputs[0].value = "Write tutorial tests"
            text_inputs[0].dispatchEvent(VirtualDOMEvent("input"))
            form_el = result.query_selector("form")
            assert form_el is not None
            form_el.dispatchEvent(VirtualDOMEvent("submit"))
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            items = result.query_selector_all("li")
            assert len(items) == 4
            assert any("Write tutorial tests" in (item.textContent or "") for item in items)


@pytest.mark.asyncio
async def test_todo_tutorial_step5_middleware_direct():
    import json

    from webcompy.ports._middleware import FetchRequest

    with mock_app_run():
        from static._demos.todo_tutorial.step5.app import create_tasks_api

        mw = create_tasks_api()

        async def fail_next(req: FetchRequest, *, response: Any = None):
            raise AssertionError(f"next should not be called for {req.method} {req.url}")

        res_get = await mw(
            FetchRequest(url="/api/tasks", method="GET", headers=None, body=None), cast("Any", fail_next)
        )
        assert isinstance(res_get, Response)
        assert res_get.status_code == 200
        assert len(json.loads(res_get.text)) == 3

        res_post = await mw(
            FetchRequest(url="/api/tasks", method="POST", headers=None, body=json.dumps({"title": "Ship docs"})),
            cast("Any", fail_next),
        )
        assert isinstance(res_post, Response)
        assert res_post.status_code == 201
        created = json.loads(res_post.text)
        assert created["title"] == "Ship docs"
        assert created["done"] is False

        res_patch = await mw(
            FetchRequest(
                url="/api/tasks/2",
                method="PATCH",
                headers=None,
                body=json.dumps({"done": True}),
            ),
            cast("Any", fail_next),
        )
        assert isinstance(res_patch, Response)
        assert res_patch.status_code == 200
        assert json.loads(res_patch.text)["done"] is True

        passed_urls: list[str] = []

        async def ok_next(req: FetchRequest, *, response: Any = None):
            passed_urls.append(req.url)
            return Response(text="ok", headers={}, status_code=200, status_text="OK", ok=True)

        await mw(FetchRequest(url="/other", method="GET", headers=None, body=None), cast("Any", ok_next))
        assert passed_urls == ["/other"]


@pytest.mark.asyncio
async def test_todo_tutorial_step5_renders_with_middleware():
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, FETCH_MIDDLEWARE_KEY
    from webcompy.ports._middleware import FetchMiddlewareRegistry, _MiddlewareFetchPort

    with mock_app_run():
        from static._demos.todo_tutorial.step5.app import TodoApp as App
        from static._demos.todo_tutorial.step5.app import router as mod_router

        scope, _ = _make_router_scope(mod_router, "/")
        registry = FetchMiddlewareRegistry()
        scope.provide(FETCH_MIDDLEWARE_KEY, registry)
        scope.provide(FETCH_PORT_KEY, _MiddlewareFetchPort(_make_failing_fetch_port(), registry))

        with TestRenderer.render(App, parent_scope=scope) as result:
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            html = result.to_html()
            assert "Connect to /api/tasks" in html
            assert "2 remaining" in html
            text_inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "text"]
            assert len(text_inputs) == 1
            text_inputs[0].value = "Verify mock submit"
            text_inputs[0].dispatchEvent(VirtualDOMEvent("input"))
            form_el = result.query_selector("form")
            assert form_el is not None
            form_el.dispatchEvent(VirtualDOMEvent("submit"))
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            items = result.query_selector_all("li")
            assert len(items) == 4
            assert any("Verify mock submit" in (item.textContent or "") for item in items)


@pytest.mark.asyncio
async def test_todo_tutorial_step6_renders_with_error_boundary():
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, FETCH_MIDDLEWARE_KEY
    from webcompy.ports._middleware import FetchMiddlewareRegistry, _MiddlewareFetchPort

    with mock_app_run():
        from static._demos.todo_tutorial.step6.app import TodoApp as App
        from static._demos.todo_tutorial.step6.app import router as mod_router

        scope, _ = _make_router_scope(mod_router, "/")
        registry = FetchMiddlewareRegistry()
        scope.provide(FETCH_MIDDLEWARE_KEY, registry)
        scope.provide(FETCH_PORT_KEY, _MiddlewareFetchPort(_make_failing_fetch_port(), registry))

        with TestRenderer.render(App, parent_scope=scope) as result:
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            html = result.to_html()
            assert "Prepare for static deploy" in html
            assert len(result.query_selector_all("li")) == 3


def test_routing_demo_nested_layout_and_guard():
    with mock_app_run():
        from static._demos.routing.app import RoutingDemoApp as App
        from static._demos.routing.app import router as mod_router

        from webcompy.di._keys import _ROUTER_KEY

        scope, _hist = _make_router_scope(mod_router, "/")
        test_router = scope.inject(_ROUTER_KEY)
        test_router.before_route_change = list(mod_router.before_route_change)

        with TestRenderer.render(App, parent_scope=scope) as result:
            assert "Home View" in result.to_html()
            test_router.__set_path__("/workspace", None)
            assert "Workspace Overview" in result.to_html()
            assert "Sidebar: expanded" in result.to_html()
            toggle_btn = result.find_by_text("Toggle Sidebar")
            assert toggle_btn is not None
            toggle_btn.dispatchEvent(VirtualDOMEvent("click"))
            assert "Sidebar: compact" in result.to_html()

            test_router.__set_path__("/workspace/items/42", None)
            html = result.to_html()
            assert "Workspace Item #42" in html
            assert "Sidebar: compact" in html

            test_router.__set_path__("/admin", None)
            html = result.to_html()
            assert "Sign In" in html
            assert "Redirected from /admin" in html

            sign_in_btn = result.find_by_text("Sign in as Admin")
            assert sign_in_btn is not None
            sign_in_btn.dispatchEvent(VirtualDOMEvent("click"))
            assert "Protected Admin" in result.to_html()


def test_storage_sync_demo_state_updates():
    with mock_app_run():
        from static._demos.storage_sync.app import StorageSyncDemo as App

        with TestRenderer.render(App) as result:
            assert "Theme: ocean" in result.to_html()
            assert "Count: 0" in result.to_html()
            forest_btn = result.find_by_text("Forest")
            assert forest_btn is not None
            forest_btn.dispatchEvent(VirtualDOMEvent("click"))
            inc_btn = result.find_by_text("+1 Counter")
            assert inc_btn is not None
            inc_btn.dispatchEvent(VirtualDOMEvent("click"))
            html = result.to_html()
            assert "Theme: forest" in html
            assert "Count: 1" in html


def test_i18n_playground_switches_locale_and_plural():
    with mock_app_run():
        from static._demos.i18n_playground.app import I18nPlaygroundApp as App
        from static._demos.i18n_playground.app import I18nPlaygroundRoot, make_i18n_manager

        from webcompy.i18n import I18N_KEY

        with TestRenderer.render(I18nPlaygroundRoot) as root_result:
            assert "Current locale: en" in root_result.to_html()
            assert "3 items" in root_result.to_html()

        scope = DIScope()
        scope.provide(I18N_KEY, make_i18n_manager())
        with TestRenderer.render(App, parent_scope=scope) as result:
            assert "Current locale: en" in result.to_html()
            assert "3 items" in result.to_html()

            ja_btn = result.find_by_text("日本語")
            assert ja_btn is not None
            ja_btn.dispatchEvent(VirtualDOMEvent("click"))
            assert "現在のロケール: ja" in result.to_html()
            assert "3 個のアイテム" in result.to_html()

            plus_btn = result.find_by_text("+")
            assert plus_btn is not None
            plus_btn.dispatchEvent(VirtualDOMEvent("click"))
            assert "4 個のアイテム" in result.to_html()


@pytest.mark.asyncio
async def test_fetch_middleware_mock_demo_direct_and_rendered():
    import json

    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, FETCH_MIDDLEWARE_KEY
    from webcompy.ports._middleware import FetchMiddlewareRegistry, FetchRequest, _MiddlewareFetchPort

    with mock_app_run():
        from static._demos.fetch_middleware_mock.app import FetchMiddlewareDemo as App
        from static._demos.fetch_middleware_mock.app import create_notes_mock

        mw = create_notes_mock()

        async def fail_next(req: FetchRequest, *, response: Any = None):
            raise AssertionError(f"next should not be called for {req.method} {req.url}")

        res_get = await mw(
            FetchRequest(url="/api/notes", method="GET", headers=None, body=None), cast("Any", fail_next)
        )
        assert isinstance(res_get, Response)
        assert len(json.loads(res_get.text)) == 2

        scope = DIScope()
        registry = FetchMiddlewareRegistry()
        scope.provide(FETCH_MIDDLEWARE_KEY, registry)
        scope.provide(FETCH_PORT_KEY, _MiddlewareFetchPort(_make_failing_fetch_port(), registry))

        with TestRenderer.render(App, parent_scope=scope) as result:
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            await asyncio.sleep(0)
            html = result.to_html()
            assert "Intercept GET /api/notes" in html
            assert "GET /api/notes -&gt; 200" in html or "GET /api/notes -> 200" in html

            inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "text"]
            assert len(inputs) == 1
            inputs[0].value = "Added mock note"
            inputs[0].dispatchEvent(VirtualDOMEvent("input"))
            add_btn = result.find_by_text("Add Note")
            assert add_btn is not None
            add_btn.dispatchEvent(VirtualDOMEvent("click"))
            await asyncio.sleep(0)
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            assert "Added mock note" in result.to_html()


@pytest.mark.asyncio
async def test_rpc_middleware_mock_demo_single_and_batch():
    from webcompy.di._keys import RPC_MIDDLEWARE_KEY, RPC_REGISTRY_KEY
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
    from webcompy.rpc._middleware import RpcMiddlewareRegistry
    from webcompy.rpc._registry import ProcedureRegistry

    with mock_app_run():
        from static._demos.rpc_middleware_mock.app import RpcMiddlewareDemo as App

        scope = DIScope()
        scope.provide(RPC_REGISTRY_KEY, ProcedureRegistry())
        scope.provide(RPC_MIDDLEWARE_KEY, RpcMiddlewareRegistry())
        scope.provide(FETCH_PORT_KEY, _make_failing_fetch_port())

        with TestRenderer.render(App, parent_scope=scope) as result:
            monitor_btn = result.find_by_text("Monitor")
            assert monitor_btn is not None
            monitor_btn.dispatchEvent(VirtualDOMEvent("click"))
            plus_btn = result.find_by_text("+")
            assert plus_btn is not None
            plus_btn.dispatchEvent(VirtualDOMEvent("click"))

            quote_btn = result.find_by_text("Request Quote")
            assert quote_btn is not None
            quote_btn.dispatchEvent(VirtualDOMEvent("click"))
            await asyncio.sleep(0)
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            assert "3x Monitor @ $340" in result.to_html()
            assert "Total: $1020" in result.to_html()

            batch_btn = result.find_by_text("Run Batch")
            assert batch_btn is not None
            batch_btn.dispatchEvent(VirtualDOMEvent("click"))
            await asyncio.sleep(0)
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            assert "Catalog size: 3 items (USD)" in result.to_html()


@pytest.mark.asyncio
async def test_migration_users_demo_direct_and_rendered():
    import json

    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, FETCH_MIDDLEWARE_KEY
    from webcompy.ports._middleware import FetchMiddlewareRegistry, FetchRequest, _MiddlewareFetchPort

    with mock_app_run():
        from static._demos.migration_users.app import MigrationUsersApp as App
        from static._demos.migration_users.app import create_users_mock

        mw = create_users_mock()

        async def fail_next(req: FetchRequest, *, response: Any = None):
            raise AssertionError(f"next should not be called for {req.method} {req.url}")

        res_get = await mw(
            FetchRequest(url="/api/users", method="GET", headers=None, body=None), cast("Any", fail_next)
        )
        assert isinstance(res_get, Response)
        assert res_get.status_code == 200
        assert len(json.loads(res_get.text)) == 6

        scope = DIScope()
        registry = FetchMiddlewareRegistry()
        scope.provide(FETCH_MIDDLEWARE_KEY, registry)
        scope.provide(FETCH_PORT_KEY, _MiddlewareFetchPort(_make_failing_fetch_port(), registry))

        with TestRenderer.render(App, parent_scope=scope) as result:
            await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
            await asyncio.sleep(0)
            html = result.to_html()
            assert "Showing 6 of 6 users" in html
            assert "Alice Chen" in html
            assert "Frank Sato" in html

            search_inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "search"]
            assert len(search_inputs) == 1
            search_input = search_inputs[0]

            search_input.value = "Alice"
            search_input.dispatchEvent(VirtualDOMEvent("input"))
            html = result.to_html()
            assert "Showing 1 of 6 users" in html
            assert "Alice Chen" in html
            assert "Bob Martinez" not in html

            search_input.value = "no-such-user"
            search_input.dispatchEvent(VirtualDOMEvent("input"))
            html = result.to_html()
            assert "Showing 0 of 6 users" in html
            assert "No matching users." in html

            buttons = {b.textContent: b for b in result.query_selector_all("button")}
            clear_btn = buttons["Clear"]
            clear_btn.dispatchEvent(VirtualDOMEvent("click"))
            html = result.to_html()
            assert "Showing 6 of 6 users" in html
            assert "Alice Chen" in html

            admin_btn = buttons["Admin"]
            admin_btn.dispatchEvent(VirtualDOMEvent("click"))
            html = result.to_html()
            assert "Showing 2 of 6 users" in html
            assert "Elena Novak" in html
            assert "Carol Okafor" not in html


def test_demo_shell_supports_theme_sync_and_auto_resize():
    shell_html = (DOCS_APP_DIR / "static" / "_demos" / "standard.html").read_text()
    assert "__WEBCOMPY_UI_INDEX_CSS__" in shell_html
    assert "__WEBCOMPY_UI_PROSE_CSS__" in shell_html
    assert "data-webcompy-dynamic" in shell_html
    assert "MutationObserver" in shell_html
    assert "ResizeObserver" in shell_html
    assert "webcompy-theme" in shell_html
    assert "data-demo-auto-resize" in shell_html


def test_demo_shell_supports_zip_files_inheritance():
    shell_html = (DOCS_APP_DIR / "static" / "_demos" / "standard.html").read_text()
    assert "wc-manifest" in shell_html
    assert 'wheel.endsWith(".zip")' in shell_html
    assert '"./"' in shell_html


def test_demo_shell_waits_for_loading_parent_py_config():
    shell_html = (DOCS_APP_DIR / "static" / "_demos" / "standard.html").read_text()
    assert 'readyState === "loading"' in shell_html
    assert "DOMContentLoaded" in shell_html
    assert "hasParentMainScript" in shell_html
    assert "hasParentRuntimeConfig" in shell_html
    assert "bootDemo" in shell_html


def test_demo_shell_cdn_fallback_version_matches_pyodide_version():
    from webcompy_server._html import PYODIDE_VERSION

    shell_html = (DOCS_APP_DIR / "static" / "_demos" / "standard.html").read_text()
    assert f'const ver = m ? m[1] : "{PYODIDE_VERSION}";' in shell_html


def _rule_css_of(rule: Any) -> str:
    return rule._rule_css


def test_routing_demo_initial_path_and_component_styles():
    with mock_app_run():
        from static._demos.routing import app as routing_app
        from static._demos.routing.app import RoutingDemoApp
        from static._demos.routing.app import router as mod_router

        assert ".route-card" in _rule_css_of(routing_app.HomeViewStyles.root)
        assert ".workspace-shell" in _rule_css_of(routing_app.WorkspaceLayoutStyles.root)
        assert ".leaf-panel" in _rule_css_of(routing_app.WorkspaceOverviewStyles.root)
        assert ".leaf-panel" in _rule_css_of(routing_app.WorkspaceSettingsStyles.root)
        assert ".leaf-panel" in _rule_css_of(routing_app.WorkspaceItemStyles.root)
        assert ".route-card" in _rule_css_of(routing_app.LoginViewStyles.root)
        assert ".route-card" in _rule_css_of(routing_app.AdminViewStyles.root)
        assert ".route-card" in _rule_css_of(routing_app.NotFoundViewStyles.root)

        scope, _hist = _make_router_scope(mod_router, "")
        with TestRenderer.render(RoutingDemoApp, parent_scope=scope) as result:
            badges = [n for n in result.query_selector_all("span") if "path-badge" in (n.getAttribute("class") or "")]
            assert len(badges) == 1
            assert badges[0].textContent == "Path: /"


def test_migration_users_owns_directory_styles():
    with mock_app_run():
        from static._demos.migration_users import app as migration_app
        from static._demos.migration_users.app import PageShell, UserDirectory

        assert ".user-list" not in _rule_css_of(migration_app.PageShellStyles.root)
        assert ".user-list" in _rule_css_of(migration_app.UserDirectoryStyles.root)
        assert ".user-item" in _rule_css_of(migration_app.UserDirectoryStyles.root)
        assert PageShell is not None and UserDirectory is not None


def test_migration_flow_demo_renders_and_interacts():
    with mock_app_run():
        from static._demos.migration_flow.app import MigrationFlowApp as App

        with TestRenderer.render(App) as result:
            html = result.to_html()
            assert "Flow UI Explorer" in html
            assert "Hello, Ada! Budget: 50%" in html
            assert "Details are visible." in html
            assert "Reports" in html
            assert "Alerts" in html
            assert "Linus" in html
            assert "Selected task: None" in html

            text_inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "text"]
            assert len(text_inputs) == 1
            text_inputs[0].value = "Grace"
            text_inputs[0].dispatchEvent(VirtualDOMEvent("input"))
            assert "Hello, Grace! Budget: 50%" in result.to_html()

            range_inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "range"]
            budget_slider = next(n for n in range_inputs if n.getAttribute("aria-label") == "Budget")
            budget_slider.value = "75"
            budget_slider.dispatchEvent(VirtualDOMEvent("input"))
            assert "Hello, Grace! Budget: 75%" in result.to_html()

            switch = next(n for n in result.query_selector_all("input") if n.getAttribute("role") == "switch")
            switch.checked = False
            switch.dispatchEvent(VirtualDOMEvent("click"))
            switch.dispatchEvent(VirtualDOMEvent("change"))
            assert "Details are hidden." in result.to_html()
            assert "Details are visible." not in result.to_html()

            range_inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "range"]
            threshold_slider = next(n for n in range_inputs if n.getAttribute("aria-label") == "Threshold")
            threshold_slider.value = "80"
            threshold_slider.dispatchEvent(VirtualDOMEvent("input"))
            assert "Dirty: True" in result.to_html()
            assert "Applied threshold: 80%" not in result.to_html()

            apply_btn = result.find_by_text("Apply")
            assert apply_btn is not None
            apply_btn.dispatchEvent(VirtualDOMEvent("click"))
            assert "Applied threshold: 80%" in result.to_html()
            assert "Dirty: False" in result.to_html()

            row_checkboxes = [
                n for n in result.query_selector_all("input") if n.getAttribute("aria-label") == "Select row"
            ]
            assert len(row_checkboxes) == 3
            row_checkboxes[0].checked = True
            row_checkboxes[0].dispatchEvent(VirtualDOMEvent("click"))
            row_checkboxes[0].dispatchEvent(VirtualDOMEvent("change"))
            assert "Selected task: 1" in result.to_html()


def test_basic_flow_ui_demo_renders_and_interacts():
    with mock_app_run():
        from static._demos.basic_flow_ui.app import FlowQuickDemo as App

        with TestRenderer.render(App) as result:
            html = result.to_html()
            assert "Flow UI Quick Demo" in html
            assert "Active" in html
            assert "Project: Ada (P3)" in html
            assert "Details are visible." in html
            assert "Design" in html
            assert "Build" in html
            assert "Ship" in html
            assert "<status-chip" in html.lower()
            chip = result.query_selector("status-chip")
            assert chip is not None
            assert chip.textContent == "Active"

            text_inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "text"]
            assert len(text_inputs) == 1
            text_inputs[0].value = "Grace"
            text_inputs[0].dispatchEvent(VirtualDOMEvent("input"))
            assert "Project: Grace (P3)" in result.to_html()

            range_inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "range"]
            priority_slider = next(n for n in range_inputs if n.getAttribute("aria-label") == "Priority")
            priority_slider.value = "5"
            priority_slider.dispatchEvent(VirtualDOMEvent("input"))
            assert "Project: Grace (P5)" in result.to_html()

            switch = next(n for n in result.query_selector_all("input") if n.getAttribute("role") == "switch")
            switch.checked = False
            switch.dispatchEvent(VirtualDOMEvent("click"))
            switch.dispatchEvent(VirtualDOMEvent("change"))
            html = result.to_html()
            assert "Paused" in html
            assert "Active" not in html
            assert "Details are hidden." in html
            assert "Details are visible." not in html
            chip = result.query_selector("status-chip")
            assert chip is not None
            assert chip.textContent == "Paused"

            switch = next(n for n in result.query_selector_all("input") if n.getAttribute("role") == "switch")
            switch.checked = True
            switch.dispatchEvent(VirtualDOMEvent("click"))
            switch.dispatchEvent(VirtualDOMEvent("change"))
            html = result.to_html()
            assert "Active" in html
            assert "Paused" not in html
            assert "Details are visible." in html
            assert "Details are hidden." not in html
            chip = result.query_selector("status-chip")
            assert chip is not None
            assert chip.textContent == "Active"


def test_flow_tutorial_step1_demo_renders_and_filters():
    with mock_app_run():
        from static._demos.flow_tutorial.step1.app import ExperimentStep1App as App

        with TestRenderer.render(App) as result:

            def _stats() -> list[str | None]:
                return [
                    n.textContent
                    for n in result.query_selector_all("span")
                    if "stat-value" in (n.getAttribute("class") or "")
                ]

            html = result.to_html()
            assert "Experiment Metrics Dashboard" in html
            assert "Minimum accuracy: 80%" in html
            assert _stats() == ["4", "88.8%", "94%"]

            select = result.query_selector_all("select")[0]
            select.value = "Vision"
            select.dispatchEvent(VirtualDOMEvent("change"))
            assert _stats() == ["2", "86.5%", "91%"]

            range_inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "range"]
            slider = next(n for n in range_inputs if n.getAttribute("aria-label") == "Minimum accuracy")
            slider.value = "90"
            slider.dispatchEvent(VirtualDOMEvent("input"))
            assert "Minimum accuracy: 90%" in result.to_html()
            assert _stats() == ["1", "91.0%", "91%"]


def test_flow_tutorial_step2_demo_renders_tabs_table_and_charts():
    with mock_app_run():
        from static._demos.flow_tutorial.step2.app import ExperimentStep2App as App

        with TestRenderer.render(App) as result:
            html = result.to_html()
            assert "Experiment Metrics Dashboard" in html
            assert "Runs Table" in html
            assert "Charts" in html
            assert "Selected run: none" in html
            assert "Accuracy by run" in html
            assert "Latency (ms) by run" in html
            assert len(result.query_selector_all("svg")) >= 2

            row_checkboxes = [
                n for n in result.query_selector_all("input") if n.getAttribute("aria-label") == "Select row"
            ]
            assert len(row_checkboxes) == 4

            charts_tab = next(
                n
                for n in result.query_selector_all("button")
                if (n.textContent or "").strip() == "Charts" and n.getAttribute("role") == "tab"
            )
            charts_tab.dispatchEvent(VirtualDOMEvent("click"))
            assert charts_tab.getAttribute("data-state") == "active"

            runs_tab = next(
                n
                for n in result.query_selector_all("button")
                if (n.textContent or "").strip() == "Runs Table" and n.getAttribute("role") == "tab"
            )
            runs_tab.dispatchEvent(VirtualDOMEvent("click"))
            assert runs_tab.getAttribute("data-state") == "active"

            row_checkboxes = [
                n for n in result.query_selector_all("input") if n.getAttribute("aria-label") == "Select row"
            ]
            row_checkboxes[1].checked = True
            row_checkboxes[1].dispatchEvent(VirtualDOMEvent("click"))
            row_checkboxes[1].dispatchEvent(VirtualDOMEvent("change"))
            assert "Selected run: run-02" in result.to_html()

            select = result.query_selector_all("select")[0]
            select.value = "Vision"
            select.dispatchEvent(VirtualDOMEvent("change"))
            html = result.to_html()
            assert "86.5%" in html
            assert "91%" in html
            row_checkboxes = [
                n for n in result.query_selector_all("input") if n.getAttribute("aria-label") == "Select row"
            ]
            assert len(row_checkboxes) == 2


def test_flow_tutorial_step3_demo_stages_form_and_updates_passing_runs():
    with mock_app_run():
        from static._demos.flow_tutorial.step3.app import ExperimentStep3App as App

        with TestRenderer.render(App) as result:

            def _stats() -> list[str | None]:
                return [
                    n.textContent
                    for n in result.query_selector_all("span")
                    if "stat-value" in (n.getAttribute("class") or "")
                ]

            html = result.to_html()
            assert "Experiment Metrics Dashboard" in html
            assert "No edits applied yet" in html
            assert "run-01 (Vision): 82%" in html
            assert "run-03 (Vision): 96%" not in html
            assert _stats() == ["4", "88.8%", "94%"]
            assert result.find_by_text("Apply Parameters") is not None

            number_inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "number"]
            assert len(number_inputs) == 12
            accuracy_input = number_inputs[4]
            accuracy_input.value = "96"
            accuracy_input.dispatchEvent(VirtualDOMEvent("input"))
            accuracy_input.dispatchEvent(VirtualDOMEvent("change"))
            html = result.to_html()
            assert "Unapplied parameter edits" in html
            assert "run-03 (Vision): 96%" not in html
            assert _stats() == ["4", "88.8%", "94%"]

            apply_btn = result.find_by_text("Apply Parameters")
            assert apply_btn is not None
            apply_btn.dispatchEvent(VirtualDOMEvent("click"))
            html = result.to_html()
            assert "Unapplied parameter edits" not in html
            assert "minimum accuracy 80%" in html
            assert "run-03 (Vision): 96%" in html
            assert _stats() == ["5", "90.2%", "96%"]

            range_inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "range"]
            slider = next(n for n in range_inputs if n.getAttribute("aria-label") == "Minimum accuracy")
            slider.value = "90"
            slider.dispatchEvent(VirtualDOMEvent("input"))
            html = result.to_html()
            assert "Unapplied parameter edits" in html
            assert _stats() == ["5", "90.2%", "96%"]

            apply_btn = result.find_by_text("Apply Parameters")
            assert apply_btn is not None
            apply_btn.dispatchEvent(VirtualDOMEvent("click"))
            html = result.to_html()
            assert "Unapplied parameter edits" not in html
            assert "minimum accuracy 90%" in html
            assert "run-01 (Vision): 82%" not in html
            assert "run-03 (Vision): 96%" in html
            assert _stats() == ["3", "93.7%", "96%"]


def test_flow_tutorial_step4_demo_mounts_declarative_badge_and_interacts():
    with mock_app_run():
        from static._demos.flow_tutorial.step4.app import ExperimentStep4App as App

        with TestRenderer.render(App) as result:

            def _stats() -> list[str | None]:
                return [
                    n.textContent
                    for n in result.query_selector_all("span")
                    if "stat-value" in (n.getAttribute("class") or "")
                ]

            html = result.to_html()
            assert "Experiment Metrics Dashboard" in html
            assert "Runs Table" in html
            assert "Accuracy by run" in html
            assert _stats() == ["4", "88.8%", "94%"]

            badge = result.query_selector("run-health-badge")
            assert badge is not None
            assert badge.textContent == "Target met"

            range_inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "range"]
            slider = next(n for n in range_inputs if n.getAttribute("aria-label") == "Minimum accuracy")
            slider.value = "95"
            slider.dispatchEvent(VirtualDOMEvent("input"))
            assert "Unapplied parameter edits" in result.to_html()
            badge = result.query_selector("run-health-badge")
            assert badge is not None
            assert badge.textContent == "Target met"

            apply_btn = result.find_by_text("Apply Parameters")
            assert apply_btn is not None
            apply_btn.dispatchEvent(VirtualDOMEvent("click"))
            badge = result.query_selector("run-health-badge")
            assert badge is not None
            assert badge.textContent == "Below target"
            assert "--color-warning" in result.to_html()
            assert _stats() == ["0", "—", "—"]
            assert "run-01 (Vision): 82%" not in result.to_html()

            range_inputs = [n for n in result.query_selector_all("input") if n.getAttribute("type") == "range"]
            slider = next(n for n in range_inputs if n.getAttribute("aria-label") == "Minimum accuracy")
            slider.value = "80"
            slider.dispatchEvent(VirtualDOMEvent("input"))
            apply_btn = result.find_by_text("Apply Parameters")
            assert apply_btn is not None
            apply_btn.dispatchEvent(VirtualDOMEvent("click"))
            badge = result.query_selector("run-health-badge")
            assert badge is not None
            assert badge.textContent == "Target met"
            assert _stats() == ["4", "88.8%", "94%"]


@pytest.mark.parametrize("step_name", ["step3", "step4", "step5", "step6"])
def test_todo_tutorial_routed_steps_own_task_list_styles(step_name: str):
    import importlib

    with mock_app_run():
        mod = importlib.import_module(f"static._demos.todo_tutorial.{step_name}.app")
        assert ".task-list" not in _rule_css_of(mod.TodoAppStyles.root)
        assert ".task-list" in _rule_css_of(mod.TodoAllPageStyles.root)
        assert ".task-list" in _rule_css_of(mod.TodoActivePageStyles.root)
        assert ".task-list" in _rule_css_of(mod.TodoDonePageStyles.root)


@pytest.mark.asyncio
async def test_web_workers_demo_runs_worker_contracts_in_process(monkeypatch):
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
    from webcompy_testing import InProcessWorkerPort

    with mock_app_run():
        import static._demos.web_workers.app as demo_app
        from static._demos.web_workers.app import WebWorkersDemo as App
        from static._demos.web_workers.worker import compute_worker

        monkeypatch.setattr(demo_app, "STREAM_DELAY_MS", 1)

        def _find_by_class(tag: str, class_name: str):
            matches = [
                n for n in result.query_selector_all(tag) if class_name in (n.getAttribute("class") or "").split()
            ]
            assert len(matches) == 1
            return matches[0]

        with TestRenderer.render(App) as result:
            port = result.worker_port
            assert isinstance(port, InProcessWorkerPort)
            port.register(compute_worker)
            assert port.spawn_calls == []
            scheduler = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            buttons = {b.textContent: b for b in result.query_selector_all("button")}

            buttons["Count primes"].dispatchEvent(VirtualDOMEvent("click"))
            await scheduler.drain()
            primes_text = _find_by_class("p", "primes-result").textContent
            assert "count=5,133" in primes_text
            assert "largest=49,999" in primes_text
            assert port.spawn_calls == ["compute"]

            buttons["Start stream"].dispatchEvent(VirtualDOMEvent("click"))
            await scheduler.drain()
            assert "Status: completed (12/12)" in result.to_html()
            log_ul = _find_by_class("ul", "ww-log")
            assert sum(1 for c in log_ul.childNodes if getattr(c, "nodeName", "") == "LI") == 12

            buttons["Transform bytes"].dispatchEvent(VirtualDOMEvent("click"))
            await scheduler.drain()
            binary_text = _find_by_class("p", "binary-result").textContent
            assert "4096 bytes transformed" in binary_text
            assert "checksum 63488" in binary_text
            assert "round-trip verified" in binary_text

            buttons["+1 on main thread"].dispatchEvent(VirtualDOMEvent("click"))
            assert "Main-thread clicks: 1" in _find_by_class("span", "main-counter").textContent
            assert port.spawn_calls == ["compute"]
            assert any(len(bufs) > 0 for _, bufs in port.active_connections[0].sent_frames)


@pytest.mark.asyncio
async def test_web_workers_worker_stream_cancellation_and_cpython_import():
    from static._demos.web_workers import worker as worker_mod

    from webcompy.utils import IS_WORKER
    from webcompy.worker import WorkerClient
    from webcompy_testing import InProcessWorkerPort

    assert IS_WORKER is False
    port = InProcessWorkerPort()
    client = WorkerClient(await port.spawn(worker_mod.compute_worker), registry=worker_mod.compute_worker.rpc)
    try:
        stream = worker_mod.stream_steps(client, worker_mod.StepParams(steps=50, delay_ms=1))
        first = await stream.__anext__()
        assert (first.step, first.total, first.value) == (1, 50, 1)
        stream.close()
        assert [chunk async for chunk in stream] == []

        masked = await worker_mod.xor_mask(client, worker_mod.MaskJob(payload=b"\x00\xff", mask=0x0F))
        assert (masked.payload, masked.length) == (b"\x0f\xf0", 2)
    finally:
        await client.close()


def test_docs_app_registers_no_workers_and_shell_whitelists_web_workers():
    from docs_app.app import app as docs_app_instance

    registry = getattr(docs_app_instance, "_worker_registry", None)
    assert registry is None or len(registry) == 0
    shell_html = (DOCS_APP_DIR / "static" / "_demos" / "standard.html").read_text()
    assert "web_workers: []" in shell_html


def test_web_workers_example_lists_complete_worker_source():
    worker_src = (DOCS_APP_DIR / "static" / "_demos" / "web_workers" / "worker.py").read_text().rstrip("\n")
    example_md = (DOCS_APP_DIR / "documents" / "example_web_workers.md").read_text()
    assert f"```python\n{worker_src}\n```" in example_md


def test_worker_matplotlib_shell_keeps_main_thread_packages_empty():
    shell_html = (DOCS_APP_DIR / "static" / "_demos" / "standard.html").read_text()
    assert "worker_matplotlib: []" in shell_html
    assert "web_workers: []" in shell_html
    assert 'matplotlib_sample: ["numpy", "matplotlib"]' in shell_html


def test_worker_matplotlib_main_module_does_not_import_heavy_packages():
    import ast

    tree = ast.parse((DOCS_APP_DIR / "static" / "_demos" / "worker_matplotlib" / "app.py").read_text())
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported.isdisjoint({"numpy", "matplotlib", "micropip", "scipy"})


def test_worker_matplotlib_worker_config_clears_local_runtime_and_adds_packages():
    with mock_app_run():
        import static._demos.worker_matplotlib.app as demo_app

        assert demo_app.chart_worker.script == "/_demos/worker_matplotlib/worker.py"
        assert demo_app.chart_worker.config == {
            "packages": ["numpy", "matplotlib"],
            "interpreter": None,
            "lockFileURL": None,
        }


def test_worker_matplotlib_example_lists_complete_worker_source():
    worker_src = (DOCS_APP_DIR / "static" / "_demos" / "worker_matplotlib" / "worker.py").read_text().rstrip("\n")
    example_md = (DOCS_APP_DIR / "documents" / "example_worker_matplotlib.md").read_text()
    assert f"```python\n{worker_src}\n```" in example_md


@skip_matplotlib
@pytest.mark.asyncio
async def test_worker_matplotlib_demo_renders_chart_through_worker_lazily():
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
    from webcompy_testing import InProcessWorkerPort

    with mock_app_run():
        from static._demos.worker_matplotlib.app import WorkerMatplotlibDemo as App
        from static._demos.worker_matplotlib.worker import chart_worker

        with TestRenderer.render(App) as result:
            port = result.worker_port
            assert isinstance(port, InProcessWorkerPort)
            port.register(chart_worker)
            scheduler = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
            html_before = result.to_html()
            assert "Main micropip at mount: False" in html_before
            assert "numpy/matplotlib loaded on main: " in html_before  # CPython test process may already hold numpy
            assert port.spawn_calls == []
            assert not result.query_selector_all("img")

            buttons = {b.textContent: b for b in result.query_selector_all("button")}
            buttons["Render chart in Worker"].dispatchEvent(VirtualDOMEvent("click"))
            await scheduler.drain()

            assert port.spawn_calls == ["chart"]
            images = result.query_selector_all("img")
            assert len(images) == 1
            first_src = images[0].getAttribute("src")
            assert first_src is not None
            assert first_src.startswith("blob:fake://")
            assert result.blob_url_port is not None
            assert result.blob_url_port.blobs[first_src][0].startswith(b"\x89PNG")
            assert result.blob_url_port.blobs[first_src][1] == "image/png"
            html_after = result.to_html()
            assert "Chart rendered in the worker." in html_after
            assert "Main micropip after worker RPC: False" in html_after

            buttons_after = {b.textContent: b for b in result.query_selector_all("button")}
            buttons_after["Download PNG"].dispatchEvent(VirtualDOMEvent("click"))
            assert result.download_port is not None
            assert len(result.download_port.downloads) == 1
            assert result.download_port.downloads[0].filename.endswith(".png")
            assert result.download_port.downloads[0].mime_type == "image/png"
            assert result.download_port.downloads[0].data.startswith(b"\x89PNG")

            buttons["Strong"].dispatchEvent(VirtualDOMEvent("click"))
            buttons["Render chart in Worker"].dispatchEvent(VirtualDOMEvent("click"))
            await scheduler.drain()
            assert port.spawn_calls == ["chart"]
            second_src = result.query_selector_all("img")[0].getAttribute("src")
            assert second_src != first_src
            assert second_src is not None
            assert second_src.startswith("blob:fake://")


def test_docs_immutable_cache_headers_only_target_hashed_paths():
    import re
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[2]
    headers_path = repo_root / "docs_app" / "static" / "_headers"
    allowed_immutable_prefixes = (
        "/_webcompy-assets/",
        "/_webcompy-app-package/",
        "/_webcompy-resource/",
        "/_webcompy-worker/",
        "/_webcompy-runtime/",
        "/_webcompy-ui/",
        "/_webcompy-static/",
    )

    current_path: str | None = None
    for raw_line in headers_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if not raw_line.startswith((" ", "\t")):
            current_path = line
            continue
        if "immutable" in line.lower():
            assert current_path is not None
            assert current_path.startswith(allowed_immutable_prefixes), (
                f"Unhashed path {current_path!r} in docs_app/static/_headers must not use immutable caching"
            )

    config_path = repo_root / "docs_app" / "webcompy_config.py"
    config_src = config_path.read_text(encoding="utf-8")
    for route_match in re.finditer(r"StaticRoute\(([\s\S]*?)\)", config_src):
        body = route_match.group(1)
        if "immutable" in body.lower():
            path_match = re.search(r'path\s*=\s*["\']([^"\']+)["\']', body)
            assert path_match is not None
            route_path = path_match.group(1)
            assert route_path.startswith(allowed_immutable_prefixes) or re.search(r"-[0-9a-f]{8,}\.", route_path), (
                f"StaticRoute {route_path!r} must not use immutable caching without a content hash"
            )


def test_docs_delivery_assets_and_cache_rules():
    from pathlib import Path

    repo_root = Path(__file__).resolve().parents[2]
    favicon = repo_root / "docs_app" / "static" / "favicon.ico"
    assert favicon.is_file() and favicon.stat().st_size > 0, "docs_app/static/favicon.ico must exist and be non-empty"

    app_src = (repo_root / "docs_app" / "app.py").read_text(encoding="utf-8")
    assert '"/favicon.ico"' in app_src or "'/favicon.ico'" in app_src, "docs_app/app.py must link /favicon.ico"

    headers_text = (repo_root / "docs_app" / "static" / "_headers").read_text(encoding="utf-8")
    assert "/_webcompy-ui/*" in headers_text, "docs_app/static/_headers must define a cache rule for /_webcompy-ui/*"
    assert "/_demos/*" in headers_text, "docs_app/static/_headers must define a cache rule for /_demos/*"


def test_docs_app_static_routes_include_sqlite_demo_assets():
    from docs_app.webcompy_config import config

    routes = config.static_routes() if callable(config.static_routes) else []
    route_paths = {r.path for r in routes}
    assert "/_demos/local_sqlite_analytics/webcompy_data.zip" not in route_paths
    assert "/_demos/local_sqlite_analytics/_wc_executor.py" in route_paths


def test_local_sqlite_analytics_example_lists_complete_db_worker_source():
    worker_src = (
        (DOCS_APP_DIR / "static" / "_demos" / "local_sqlite_analytics" / "db_worker.py").read_text().rstrip("\n")
    )
    example_md = (DOCS_APP_DIR / "documents" / "example_local_sqlite_analytics.md").read_text()
    assert f"```python\n{worker_src}\n```" in example_md

    shell_html = (DOCS_APP_DIR / "static" / "_demos" / "standard.html").read_text()
    assert "local_sqlite_analytics: []" in shell_html


@pytest.mark.asyncio
async def test_local_sqlite_analytics_demo_sync_crud_p2p_and_db_export_import():
    from webcompy.di._keys import _WORKER_CLIENT_POOL_KEY
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY, INDEXED_DB_PORT_KEY, WORKER_PORT_KEY
    from webcompy.worker._composable import _WorkerClientPool
    from webcompy_testing import FakeIndexedDBPort, InProcessWorkerPort

    with mock_app_run():
        import static._demos.local_sqlite_analytics.db_worker as db_worker_mod  # noqa: F401
        from static._demos.local_sqlite_analytics.app import (
            LocalSqliteAnalyticsDemo as App,
        )
        from static._demos.local_sqlite_analytics.app import (
            MockServerSalesSource,
        )
        from static._demos.local_sqlite_analytics.contracts import (
            DbSnapshotBytes,
            import_db,
            sales_db_worker,
        )

        from webcompy.data import WorkerDataSource, provide_data_source

        scope = DIScope()
        idb = FakeIndexedDBPort()
        port = InProcessWorkerPort(parent_scope=scope)
        pool = _WorkerClientPool(di_scope=scope)
        port.register(sales_db_worker)
        scope.provide(INDEXED_DB_PORT_KEY, idb)
        scope.provide(WORKER_PORT_KEY, port)
        scope.provide(_WORKER_CLIENT_POOL_KEY, pool)

        with scope:
            provide_data_source(MockServerSalesSource(), name="server")
            local_src = WorkerDataSource(sales_db_worker, name="local", pin=True)
            provide_data_source(local_src, name="local")

            with TestRenderer.render(App, parent_scope=scope) as result:
                assert result.worker_port is port
                scheduler = result._scope.inject(ASYNC_SCHEDULER_PORT_KEY)
                await scheduler.drain()
                await asyncio.sleep(0)
                assert "Rows shown: 0" in result.to_html()

                buttons = {b.textContent: b for b in result.query_selector_all("button")}
                buttons["Sync Seed (Replace)"].dispatchEvent(VirtualDOMEvent("click"))
                await scheduler.drain()
                await asyncio.sleep(0)
                await scheduler.drain()
                assert "Rows shown: 4" in result.to_html()
                assert "Cloud Edge Pro" in result.to_html()

                buttons["Apply Delta Batch (Upsert)"].dispatchEvent(VirtualDOMEvent("click"))
                await scheduler.drain()
                await asyncio.sleep(0)
                await scheduler.drain()
                assert "Worker Pool Add-on" in result.to_html()
                assert "Telemetry Kit" not in result.to_html()

                buttons["Run Parallel Aggregation"].dispatchEvent(VirtualDOMEvent("click"))
                await scheduler.drain()
                await asyncio.sleep(0.05)
                await scheduler.drain()
                assert "Parallel P2P aggregation complete" in result.to_html()
                assert "AMERICAS: 1 order(s)" in result.to_html()

                from webcompy.data import get_query_cache

                buttons["Export .db"].dispatchEvent(VirtualDOMEvent("click"))
                await scheduler.drain()
                await asyncio.sleep(0)
                assert result.download_port is not None
                assert len(result.download_port.downloads) == 1
                assert result.download_port.downloads[0].filename == "sales-snapshot.db"
                exported_bytes = result.download_port.downloads[0].data
                assert exported_bytes[:16] == b"SQLite format 3\x00"

                buttons["Add Row"].dispatchEvent(VirtualDOMEvent("click"))
                await scheduler.drain()
                await asyncio.sleep(0)
                await scheduler.drain()
                assert "Rows shown: 5" in result.to_html()

                await local_src.call_mutation(import_db, DbSnapshotBytes(data=exported_bytes))
                get_query_cache().invalidate(tags=("sales",))
                await scheduler.drain()
                await asyncio.sleep(0)
                await scheduler.drain()
                assert "Rows shown: 4" in result.to_html()
                await local_src.close()


def test_ui_form_controls_demo_registers_notes_updates_marketing_and_standalone_agree_field():
    source = (DOCS_APP_DIR / "static" / "_demos" / "ui_form_controls" / "app.py").read_text(encoding="utf-8")

    use_form_start = source.index("use_form(")
    use_form_end = source.index("\n    )", use_form_start)
    use_form_block = source[use_form_start:use_form_end]
    assert "notes=notes_field" in use_form_block
    assert "updates=updates_field" in use_form_block
    assert "marketing=marketing_field" in use_form_block

    toggles_start = source.index('div(cls="ufc-demo-toggles")')
    agree_field_markup = 'FormField(field=agree_field, label="I accept the terms")[Checkbox(field=agree_field)]'
    agree_pos = source.index(agree_field_markup)
    assert agree_pos > toggles_start
    assert "agree_field" not in source[toggles_start:agree_pos]
    assert "Checkbox" not in source[toggles_start:agree_pos]


@pytest.mark.asyncio
async def test_demo_display_decodes_octet_stream_content_as_utf8():
    from docs_app.components.demo_display import DemoDisplay
    from webcompy.components import ComponentContext, define_component
    from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY

    @define_component(custom_element_name="test-demo-display-page")
    def _Page(_context: ComponentContext[None]) -> Any:
        return DemoDisplay(title="Demo", app_name="demo", demo_path="/_demos/demo/app.py")

    scope = DIScope()
    scope.provide(
        FETCH_PORT_KEY,
        FakeFetchPort(
            responses={
                ("GET", "/_demos/demo/app.py"): Response(
                    text="",
                    headers={"content-type": "application/octet-stream"},
                    status_code=200,
                    status_text="OK",
                    ok=True,
                    content=b"print('demo ok')",
                )
            }
        ),
    )

    with TestRenderer.render(_Page, parent_scope=scope) as result:
        await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
        await asyncio.sleep(0)
        await result._scope.inject(ASYNC_SCHEDULER_PORT_KEY).drain()
        assert "demo ok" in result.to_html()
        code = result.query_selector("code")
        assert code is not None
        assert "print('demo ok')" in (code.textContent or "")


def test_docs_headers_defines_python_content_type_for_demo_py_files():
    import re

    headers_text = (DOCS_APP_DIR / "static" / "_headers").read_text(encoding="utf-8")
    assert re.search(r"^/_demos/\*\.py\s*\n\s+Content-Type: text/x-python; charset=utf-8$", headers_text, re.MULTILINE)
