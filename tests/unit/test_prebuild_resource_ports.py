# browser-dualrun: skip

from __future__ import annotations

import base64
import html as html_module
import json
import zlib
from pathlib import Path

import pytest

from webcompy import load_text
from webcompy.app import WebComPyApp, WebComPyAppConfig
from webcompy.components import ComponentContext, define_component
from webcompy.elements import raw as html
from webcompy.ports._keys import RESOURCE_PORT_KEY
from webcompy.ports._resource import ResourceNotFoundError, ResourcePort
from webcompy_server import InMemoryServerResourcePort, configure_server_context
from webcompy_server.ports._resource import ServerResourcePort, _RecordingResourcePortAdapter


@pytest.mark.asyncio
async def test_server_resource_port_uncached_default_reads_disk_every_time(tmp_path: Path):
    target = tmp_path / "note.txt"
    target.write_text("v1", encoding="utf-8")

    port = ServerResourcePort(tmp_path, frozenset({"note.txt"}))
    assert port.cache is False
    assert await port.load_text("note.txt") == "v1"

    target.write_text("v2", encoding="utf-8")
    assert await port.load_text("note.txt") == "v2"
    assert await port.fresh().load_text("note.txt") == "v2"


@pytest.mark.asyncio
async def test_server_resource_port_cached_shares_bytes_but_isolates_recorded(tmp_path: Path):
    (tmp_path / "a.txt").write_text("alpha", encoding="utf-8")
    (tmp_path / "b.txt").write_text("beta", encoding="utf-8")

    proto = ServerResourcePort(tmp_path, frozenset({"a.txt", "b.txt"}), cache=True)
    req1 = proto.fresh()
    assert await req1.load_text("a.txt") == "alpha"
    assert req1.get_recorded_resources() == {"a.txt": b"alpha"}

    (tmp_path / "a.txt").write_text("mutated-on-disk", encoding="utf-8")
    req2 = proto.fresh()
    assert await req2.load_text("a.txt") == "alpha"
    assert await req2.load_bytes("b.txt") == b"beta"
    assert req2.get_recorded_resources() == {"a.txt": b"alpha", "b.txt": b"beta"}

    req3 = proto.fresh()
    assert req3.get_recorded_resources() == {}
    assert await req3.load_bytes("b.txt") == b"beta"
    assert req3.get_recorded_resources() == {"b.txt": b"beta"}


@pytest.mark.asyncio
async def test_in_memory_server_resource_port_validation_and_isolation():
    port = InMemoryServerResourcePort(
        resources={
            "templates/a.html": b"<p>A</p>",
            "bin/data.bin": b"\xff\xfe",
        },
        allow_list=frozenset({"templates/a.html", "bin/data.bin"}),
    )
    clone1 = port.fresh()
    clone2 = port.fresh()

    assert await clone1.load_text("templates/a.html") == "<p>A</p>"
    assert clone1.get_recorded_resources() == {"templates/a.html": b"<p>A</p>"}
    assert clone2.get_recorded_resources() == {}

    assert await clone2.load_bytes("bin/data.bin") == b"\xff\xfe"
    assert clone2.get_recorded_resources() == {"bin/data.bin": b"\xff\xfe"}

    with pytest.raises(ResourceNotFoundError):
        await clone2.load_text("bin/data.bin")
    assert "bin/data.bin" in clone2.get_recorded_resources()

    for bad_path in ("", "/etc/passwd", "../secret.txt", "templates\\a.html", "not/allowed.txt"):
        with pytest.raises(ResourceNotFoundError):
            await clone1.load_text(bad_path)
        assert bad_path not in clone1.get_recorded_resources()


@pytest.mark.asyncio
async def test_custom_resource_port_without_fresh_is_isolated_via_adapter():
    class MinimalCustomPort(ResourcePort):
        def __init__(self, store: dict[str, bytes]) -> None:
            self.store = store

        async def load_text(self, path: str) -> str:
            if path not in self.store:
                raise ResourceNotFoundError(path, "custom")
            return self.store[path].decode("utf-8")

        async def load_bytes(self, path: str) -> bytes:
            if path not in self.store:
                raise ResourceNotFoundError(path, "custom")
            return self.store[path]

    @define_component()
    async def ResourcePage(_ctx: ComponentContext[None]):
        a = await load_text("a.txt")
        return html.DIV({}, a)

    @define_component()
    async def SecondResourcePage(_ctx: ComponentContext[None]):
        b = await load_text("b.txt")
        return html.DIV({}, b)

    custom = MinimalCustomPort({"a.txt": b"one", "b.txt": b"two"})

    app1 = WebComPyApp(root_component=ResourcePage, config=WebComPyAppConfig())
    configure_server_context(app1, resource_port=custom)
    ctx1 = app1.create_render_context("/")
    try:
        assert isinstance(ctx1.di_scope.inject(RESOURCE_PORT_KEY), _RecordingResourcePortAdapter)
        html1 = await ctx1.render_html(app_package_name="demo", dev_mode=False, prerender=True, wheel_filename="d.whl")
    finally:
        ctx1.dispose()

    app2 = WebComPyApp(root_component=SecondResourcePage, config=WebComPyAppConfig())
    configure_server_context(app2, resource_port=custom)
    ctx2 = app2.create_render_context("/")
    try:
        html2 = await ctx2.render_html(app_package_name="demo", dev_mode=False, prerender=True, wheel_filename="d.whl")
    finally:
        ctx2.dispose()

    def _decode_payload(rendered: str) -> dict:
        marker = '<script type="application/json" id="__webcompy_data__">'
        raw = html_module.unescape(rendered.split(marker, 1)[1].split("</script>", 1)[0])
        parsed = json.loads(raw)
        if parsed.get("__webcompy_compressed__"):
            parsed = json.loads(zlib.decompress(base64.b64decode(parsed["data"])).decode("utf-8"))
        return parsed

    payload1 = _decode_payload(html1)
    payload2 = _decode_payload(html2)
    assert list(payload1["resources"].keys()) == ["a.txt"]
    assert list(payload2["resources"].keys()) == ["b.txt"]


@pytest.mark.asyncio
async def test_preloaded_loading_template_skips_disk_read(tmp_path: Path):
    @define_component()
    def HelloApp(_ctx: ComponentContext[None]):
        return html.DIV({}, "hi")

    app = WebComPyApp(
        root_component=HelloApp,
        config=WebComPyAppConfig(loading={"template": "missing_on_disk.html"}),
    )
    configure_server_context(app)
    ctx = app.create_render_context("/")
    try:
        html_out = await ctx.render_html(
            app_package_name="demo",
            dev_mode=False,
            prerender=True,
            wheel_filename="d.whl",
            app_package_path=tmp_path,
            preloaded_loading_template='<div id="webcompy-loading"><span data-wc-status="">Booting</span></div>',
        )
    finally:
        ctx.dispose()

    assert 'id="webcompy-loading"' in html_out
    assert "Booting" in html_out
    assert 'data-wc-mode="content"' in html_out
