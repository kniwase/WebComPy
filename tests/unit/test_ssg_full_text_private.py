from __future__ import annotations

import base64
import html as html_module
import json
import re
import sys
import types
import zlib
from typing import Any, cast

import pytest

from webcompy import load_text
from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import define_component
from webcompy.di import inject
from webcompy.elements import raw as html
from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY
from webcompy.router import Router, RouterView
from webcompy.router._lazy import lazy
from webcompy_server import configure_server_context
from webcompy_server._html import generate_html
from webcompy_server.ports._resource import ServerResourcePort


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
    """Build an app whose nested layout route lazily imports a styled component.

    The layout module is only reachable through the nested ``/docs`` route, so it
    is first imported while a render context is active (via the RouterView
    preload) — the exact pattern that previously left the imported component's
    generator invisible to every later render context.
    """

    @define_component()
    def IsoSidebar(context):
        return html.DIV({}, "sidebar")

    IsoSidebar.scoped_style = {".iso-sidebar": {"color": "red"}}

    sidebar_mod = types.ModuleType("iso_sidebar_mod")
    cast("Any", sidebar_mod).IsoSidebar = IsoSidebar
    sys.modules["iso_sidebar_mod"] = sidebar_mod

    layout_mod = types.ModuleType("iso_layout_mod")
    exec(
        "from webcompy.components import define_component\n"
        "from webcompy.elements import raw as html\n"
        "from iso_sidebar_mod import IsoSidebar\n"
        "@define_component()\n"
        "def IsoLayout(context):\n"
        "    return html.DIV({}, IsoSidebar(None))\n"
        "IsoLayout.scoped_style = {'.iso-layout': {'color': 'blue'}}\n",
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


def _style_cids(html: str) -> set[str]:
    return set(re.findall(r'data-webcompy-cid="([^"]+)"', html))


def _decode_payload(html_str: str) -> dict:
    marker = 'id="__webcompy_data__">'
    start = html_str.index(marker) + len(marker)
    end = html_str.index("</script>", start)
    outer = json.loads(html_module.unescape(html_str[start:end]))
    if outer.get("__webcompy_compressed__"):
        outer = json.loads(zlib.decompress(base64.b64decode(outer["data"])).decode("utf-8"))
    return outer


def _make_resource_app(pkg) -> WebComPyApp:
    @define_component()
    async def IsoResPage(context):
        text = await load_text("documents/a.md")
        return html.DIV({}, text)

    @define_component()
    def IsoResRoot(context):
        return html.DIV({}, RouterView())

    router = Router({"path": "/", "component": IsoResPage}, mode="history", base_url="")
    app = WebComPyApp(root_component=IsoResRoot, router=router, config=WebComPyAppConfig(base_url="/"))
    configure_server_context(
        app,
        resource_port=ServerResourcePort(
            app_package_path=pkg, allow_list=frozenset({"documents/a.md", "assets/logo.png"})
        ),
    )
    return app


@pytest.mark.asyncio
async def test_all_text_transfer_mode_embeds_unloaded_text_resources(tmp_path):
    pkg = tmp_path / "resapp"
    (pkg / "documents").mkdir(parents=True)
    (pkg / "documents" / "a.md").write_text("# A", encoding="utf-8")
    (pkg / "documents" / "b.md").write_text("# B", encoding="utf-8")

    app = _make_resource_app(pkg)
    app._ssg_full_text_resources = {
        "documents/a.md": b"# A",
        "documents/b.md": b"# B",
    }

    html_output = await _render_html(app, "/")

    resources = _decode_payload(html_output)["resources"]
    assert "documents/a.md" in resources
    assert "documents/b.md" in resources, "a stashed text resource must be embedded even if the page never loaded it"


@pytest.mark.asyncio
async def test_all_text_transfer_mode_deterministic_across_pages(tmp_path):
    pkg = tmp_path / "resapp"
    (pkg / "documents").mkdir(parents=True)
    (pkg / "documents" / "a.md").write_text("# A", encoding="utf-8")
    (pkg / "documents" / "b.md").write_text("# B", encoding="utf-8")

    app = _make_resource_app(pkg)
    app._ssg_full_text_resources = {
        "documents/a.md": b"# A",
        "documents/b.md": b"# B",
    }

    html_1 = await _render_html(app, "/")
    html_2 = await _render_html(app, "/")

    res_1 = _decode_payload(html_1)["resources"]
    res_2 = _decode_payload(html_2)["resources"]
    assert res_1 == {"documents/a.md": _b64(b"# A"), "documents/b.md": _b64(b"# B")}
    assert res_2 == res_1


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")
