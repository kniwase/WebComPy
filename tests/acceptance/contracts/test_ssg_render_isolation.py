from __future__ import annotations

import asyncio
import base64
import html as html_module
import json
import sys
import types
import zlib

import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from webcompy import load_text
from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.css import css
from webcompy.di import inject
from webcompy.elements import raw as html
from webcompy.ports import ASYNC_SCHEDULER_PORT_KEY, FETCH_PORT_KEY
from webcompy.router import Router, RouterView, lazy
from webcompy_server import configure_server_context, generate_html
from webcompy_server.ports import ServerResourcePort


async def _render_html(app: WebComPyApp, path: str) -> str:
    ctx = app.create_render_context(path)
    try:
        scheduler = inject(ASYNC_SCHEDULER_PORT_KEY)
        await scheduler.await_pending()
        return await generate_html(
            ctx,
            app_package_name="iso_app",
            dev_mode=False,
            prerender=True,
            wheel_filename="iso.whl",
        )
    finally:
        ctx.dispose()


def _make_isolation_app() -> WebComPyApp:
    """Build an app whose nested layout route lazily imports styled components.

    The layout module is only reachable through the nested ``/docs`` route, so
    it is first imported while a render context is active (via the RouterView
    preload).
    """

    sidebar_rule = css(color="red")

    @define_component(cls=sidebar_rule)
    def IsoSidebar(context):
        return html.DIV({}, "sidebar")

    sidebar_mod = types.ModuleType("iso_sidebar_mod")
    from typing import Any, cast

    cast("Any", sidebar_mod).IsoSidebar = IsoSidebar
    cast("Any", sidebar_mod).sidebar_rule = sidebar_rule
    sys.modules["iso_sidebar_mod"] = sidebar_mod

    layout_mod = types.ModuleType("iso_layout_mod")
    exec(
        "from webcompy.components import define_component\n"
        "from webcompy.css import css\n"
        "from webcompy.elements import raw as html\n"
        "from iso_sidebar_mod import IsoSidebar\n"
        "from iso_sidebar_mod import sidebar_rule\n"
        "layout_rule = css(color='blue')\n"
        "@define_component(cls=layout_rule)\n"
        "def IsoLayout(context):\n"
        "    return html.DIV({}, IsoSidebar(None))\n",
        layout_mod.__dict__,
    )
    sys.modules["iso_layout_mod"] = layout_mod

    @define_component()
    def IsoHome(context):
        return html.DIV({}, "home", RouterView())

    @define_component()
    def IsoChild(context):
        return html.DIV({}, "child")

    router = Router(
        {"path": "/", "component": IsoHome},
        {
            "path": "/docs",
            "component": lazy("iso_layout_mod:IsoLayout", __file__),
            "children": [{"path": "child", "component": IsoChild}],
        },
        mode="history",
        base_url="",
    )
    app = WebComPyApp(root_component=IsoHome, router=router, config=WebComPyAppConfig(base_url="/"))
    configure_server_context(app)
    return app


def _critical_css(html: str) -> str:
    marker = "<style data-webcompy-css"
    start = html.index(marker)
    content_start = html.index(">", start) + 1
    end = html.index("</style>", content_start)
    return html[content_start:end]


def _decode_payload(html_str: str) -> dict:
    marker = 'id="__webcompy_data__">'
    start = html_str.index(marker) + len(marker)
    end = html_str.index("</script>", start)
    outer = json.loads(html_module.unescape(html_str[start:end]))
    if outer.get("__webcompy_compressed__"):
        outer = json.loads(zlib.decompress(base64.b64decode(outer["data"])).decode("utf-8"))
    return outer


@pytest.mark.asyncio
@pytest.mark.spec("TEST-CTX-001")
async def test_lazy_layout_component_registered_in_later_render_contexts():
    app = _make_isolation_app()
    sidebar_rule = css(color="red")
    layout_rule = css(color="blue")

    await _render_html(app, "/")

    docs_html = await _render_html(app, "/docs/child")
    assert "<style data-webcompy-css" in docs_html
    assert f".{sidebar_rule}" in docs_html
    assert f".{layout_rule}" in docs_html
    assert "@layer app" in _critical_css(docs_html)
    assert "webcompy-cid" not in docs_html


@pytest.mark.asyncio
@pytest.mark.spec("TEST-CTX-004")
async def test_identical_style_sets_across_render_contexts():
    app = _make_isolation_app()
    sidebar_rule = css(color="red")
    layout_rule = css(color="blue")

    await _render_html(app, "/")

    docs_html_a = await _render_html(app, "/docs/child")
    docs_html_b = await _render_html(app, "/docs/child")
    assert _critical_css(docs_html_a) == _critical_css(docs_html_b)
    for html_str in (docs_html_a, docs_html_b):
        assert f".{sidebar_rule}" in html_str
        assert f".{layout_rule}" in html_str
        assert "webcompy-cid" not in html_str


@pytest.mark.asyncio
@pytest.mark.spec("TEST-SSG-009")
async def test_component_imported_during_current_render_style_in_same_page_head():
    app = _make_isolation_app()
    sidebar_rule = css(color="red")
    layout_rule = css(color="blue")

    docs_html = await _render_html(app, "/docs/child")
    critical = _critical_css(docs_html)
    assert "@layer app" in critical
    assert f".{sidebar_rule}" in critical
    assert f".{layout_rule}" in critical


@pytest.mark.asyncio
@pytest.mark.spec("TEST-SSG-008")
async def test_reactive_scoped_style_from_async_setup_in_ssg_head():
    rule = css(color="var(--rx-color)")

    @define_component(cls=rule)
    async def IsoAsyncRx(context):
        await asyncio.sleep(0)
        return html.DIV({"class": "iso-rx-box", "style": "--rx-color: blue;"}, "rx")

    app = WebComPyApp(root_component=IsoAsyncRx, config=WebComPyAppConfig(base_url="/"))
    configure_server_context(app)

    html_output = await _render_html(app, "/")
    critical = _critical_css(html_output)
    assert f".{rule}" in critical
    assert "var(--rx-color)" in critical
    assert "--rx-color: blue;" in html_output
    assert "webcompy-cid" not in html_output


@pytest.mark.asyncio
@pytest.mark.spec("TEST-SSG-004")
async def test_resource_payload_isolated_per_render_context(tmp_path):
    pkg = tmp_path / "resapp"
    (pkg / "documents").mkdir(parents=True)
    (pkg / "documents" / "a.md").write_text("# A", encoding="utf-8")
    (pkg / "documents" / "b.md").write_text("# B", encoding="utf-8")

    @define_component()
    async def IsoDocA(context):
        text = await load_text("documents/a.md")
        return html.DIV({}, text)

    @define_component()
    async def IsoDocB(context):
        text = await load_text("documents/b.md")
        return html.DIV({}, text)

    @define_component()
    def IsoDocRoot(context):
        return html.DIV({}, RouterView())

    router = Router(
        {"path": "/a", "component": IsoDocA},
        {"path": "/b", "component": IsoDocB},
        mode="history",
        base_url="",
    )
    app = WebComPyApp(root_component=IsoDocRoot, router=router, config=WebComPyAppConfig(base_url="/"))
    configure_server_context(
        app,
        resource_port=ServerResourcePort(
            app_package_path=pkg, allow_list=frozenset({"documents/a.md", "documents/b.md"})
        ),
    )

    html_a = await _render_html(app, "/a")
    html_b = await _render_html(app, "/b")

    res_a = _decode_payload(html_a)["resources"]
    res_b = _decode_payload(html_b)["resources"]
    assert "documents/a.md" in res_a
    assert "documents/b.md" not in res_a, "a page's payload must not carry another page's resources"
    assert "documents/b.md" in res_b
    assert "documents/a.md" not in res_b


@pytest.mark.asyncio
@pytest.mark.spec("TEST-SSG-004")
async def test_fetch_payload_isolated_per_render_context():
    @define_component()
    async def IsoFetchOne(context):
        port = inject(FETCH_PORT_KEY)
        resp = await port.fetch("/api/one")
        return html.DIV({}, resp.text)

    @define_component()
    async def IsoFetchTwo(context):
        port = inject(FETCH_PORT_KEY)
        resp = await port.fetch("/api/two")
        return html.DIV({}, resp.text)

    @define_component()
    def IsoFetchRoot(context):
        return html.DIV({}, RouterView())

    api_asgi = Starlette(
        routes=[
            Route("/api/one", endpoint=lambda _: JSONResponse({"n": 1})),
            Route("/api/two", endpoint=lambda _: JSONResponse({"n": 2})),
        ]
    )

    router = Router(
        {"path": "/one", "component": IsoFetchOne},
        {"path": "/two", "component": IsoFetchTwo},
        mode="history",
        base_url="",
    )
    app = WebComPyApp(root_component=IsoFetchRoot, router=router, config=WebComPyAppConfig(base_url="/"))
    configure_server_context(app, root_app=api_asgi)

    html_one = await _render_html(app, "/one")
    html_two = await _render_html(app, "/two")

    fetches_one = _decode_payload(html_one)["fetches"]
    fetches_two = _decode_payload(html_two)["fetches"]
    assert "/api/one" in fetches_one
    assert "/api/two" not in fetches_one, "a page's payload must not carry another page's fetch entries"
    assert "/api/two" in fetches_two
    assert "/api/one" not in fetches_two
