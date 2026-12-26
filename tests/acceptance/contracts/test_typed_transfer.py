from __future__ import annotations

import html as html_module
import json
from dataclasses import dataclass

import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from webcompy.ajax import HttpClient
from webcompy.components import define_component, use_async_result
from webcompy.di import inject
from webcompy.elements import raw as html
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY, FETCH_PORT_KEY
from webcompy_server import generate_html
from webcompy_testing import create_test_app, run_sync


@dataclass
class User:
    id: int
    name: str


@define_component()
def TypedFetchRoot(context):
    result = use_async_result(lambda: HttpClient.get("/api/user", response_type=User))
    return html.DIV({"data-testid": "typed-root"}, result.data.value.name if result.data.value else "")


@define_component()
def NoTransferRoot(context):
    result = use_async_result(
        lambda: HttpClient.get("/api/secret", response_type=User),
        transfer=False,
    )
    return html.DIV({"data-testid": "notransfer-root"}, result.data.value.name if result.data.value else "")


def _render_with_api(root, *, api_path="/api/user", payload=None):
    async def handler(request):
        return JSONResponse(payload if payload is not None else {"id": 1, "name": "ada"})

    app = create_test_app(root_component=root)
    asgi = Starlette(routes=[Route(api_path, endpoint=handler)])
    html_str, fetch_port = _render(app, asgi)
    return app, fetch_port, html_str


def _render(app, asgi):
    async def go():
        ctx = app.create_render_context("/")
        try:
            fetch_port = inject(FETCH_PORT_KEY)
            fetch_port.configure(asgi, blocked_paths=[])
            scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
            await scheduler.await_pending()
            html_str = await generate_html(
                ctx,
                app_package_name="test_pkg",
                dev_mode=False,
                prerender=True,
                wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            )
            return html_str, fetch_port
        finally:
            ctx.dispose()

    return run_sync(go())


def _extract_payload(html_str: str) -> dict:
    marker = 'id="__webcompy_data__">'
    start = html_str.index(marker) + len(marker)
    end = html_str.index("</script>", start)
    return json.loads(html_module.unescape(html_str[start:end]))


class TestTypedFetchDuringSsr:
    @pytest.mark.spec("TEST-CODEC-005")
    def test_typed_self_site_fetch_uses_asgi_transport_and_populates_cache(self):
        _app, fetch_port, html_str = _render_with_api(TypedFetchRoot)

        assert "typed-root" in html_str

        transfer_data = fetch_port.get_transfer_data()
        assert "/api/user" in transfer_data
        cached = transfer_data["/api/user"]
        assert cached.status_code == 200
        assert cached.body == '{"id":1,"name":"ada"}' or json.loads(cached.body) == {"id": 1, "name": "ada"}

        payload = _extract_payload(html_str)
        assert payload["async_results"], "expected a transferred async-result entry"

    @pytest.mark.spec("TEST-TRESP-004")
    def test_transfer_false_absent_from_hydration_payload(self):
        _app, fetch_port, html_str = _render_with_api(
            NoTransferRoot,
            api_path="/api/secret",
            payload={"id": 9, "name": "secret-ada"},
        )

        assert "notransfer-root" in html_str

        assert "/api/secret" in fetch_port.get_transfer_data()

        payload = _extract_payload(html_str)
        assert payload["async_results"] == {}

    @pytest.mark.spec("TEST-SIGXFER-003")
    def test_typed_render_transfers_fetch_and_async_result(self):
        _app, fetch_port, html_str = _render_with_api(TypedFetchRoot)
        payload = _extract_payload(html_str)
        assert payload["async_results"], "expected a collected async-result entry"
        assert "/api/user" in payload["fetches"] or "/api/user" in fetch_port.get_transfer_data()
