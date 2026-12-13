"""CPython loopback integration tests for Phase 2 remote ports."""

from __future__ import annotations

import asyncio
import base64
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from typing import Any

import pytest

from webcompy.app._app import WebComPyApp
from webcompy.app._config import WebComPyAppConfig
from webcompy.app._worker_context import WorkerAppRenderContext
from webcompy.app.styles import PrePaintStyle
from webcompy.components import ComponentContext, define_component
from webcompy.di import inject
from webcompy.di._keys import RESOURCE_DATA_KEY
from webcompy.elements import create_element
from webcompy.exception import WebComPyException
from webcompy.i18n import I18nManager, use_i18n
from webcompy.i18n._types import I18N_COOKIE_NAME, I18N_KEY
from webcompy.ports._browser._resource import BrowserResourcePort
from webcompy.ports._fetch import Response
from webcompy.ports._keys import (
    COOKIE_PORT_KEY,
    FETCH_PORT_KEY,
    HOST_PORT_KEY,
    MEDIA_QUERY_PORT_KEY,
    RESOURCE_PORT_KEY,
    STORAGE_PORT_KEY,
)
from webcompy.ports._remote._cookie import RemoteCookiePort
from webcompy.ports._remote._dom import RemoteDOMPort
from webcompy.ports._remote._host import RemoteHostPort
from webcompy.ports._remote._media_query import RemoteMediaQueryPort
from webcompy.ports._remote._storage import RemoteStoragePort
from webcompy.ports._remote._transport import InMemoryRemoteTransport
from webcompy.signal import Computed
from webcompy.storage import use_local_storage, use_session_storage
from webcompy.ui.code_block._component import CodeBlock
from webcompy.ui.composables import use_theme
from webcompy_server import ServerRenderContext


class _FakeFetchPort:
    def __init__(self, payloads: dict[str, bytes]) -> None:
        self._payloads = payloads
        self.requested_urls: list[str] = []

    async def fetch(self, url: str, **_kwargs: Any) -> Response:
        self.requested_urls.append(url)
        clean_path = url.split("?", 1)[0]
        body = self._payloads[clean_path]
        return Response(
            text=body.decode("utf-8"),
            content=body,
            headers={"content-type": "text/plain"},
            status_code=200,
            status_text="OK",
            ok=True,
        )


_VOID_HTML_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
)


class _SnapshotHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._counter = 0
        self._stack: list[dict[str, Any]] = []
        self.head_nodes: list[dict[str, Any]] = []
        self.body_node: dict[str, Any] | None = None

    def _next_id(self) -> str:
        self._counter += 1
        return f"s{self._counter}"

    def _append_child(self, node: dict[str, Any]) -> None:
        if not self._stack:
            return
        parent = self._stack[-1]
        tag = parent.get("tag", "")
        if tag == "head":
            self.head_nodes.append(node)
        elif tag in ("html",):
            pass
        else:
            parent["children"].append(node)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        attr_map = {k: ("" if v is None else v) for k, v in attrs}
        node: dict[str, Any] = {
            "t": 1,
            "id": self._next_id(),
            "tag": tag_l,
            "attrs": attr_map,
            "children": [],
        }
        if tag_l in ("script", "template"):
            node["inert"] = True
        self._append_child(node)
        if tag_l == "body":
            self.body_node = node
        if tag_l not in _VOID_HTML_TAGS:
            self._stack.append(node)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        for idx in range(len(self._stack) - 1, -1, -1):
            if self._stack[idx]["tag"] == tag_l:
                del self._stack[idx:]
                break

    def handle_data(self, data: str) -> None:
        if not self._stack or not data:
            return
        parent = self._stack[-1]
        if parent.get("tag") in ("html", "head") or parent.get("inert"):
            return
        parent["children"].append({"t": 3, "id": self._next_id(), "text": data})

    def handle_comment(self, data: str) -> None:
        self._append_child({"t": 8, "id": self._next_id(), "text": data})


def _html_to_snapshot(html_text: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    parser = _SnapshotHTMLParser()
    parser.feed(html_text)
    parser.close()
    assert parser.body_node is not None
    return parser.head_nodes, parser.body_node


def test_remote_storage_port_sync_mirror_clear_and_unavailable() -> None:
    transport = InMemoryRemoteTransport()
    dom = RemoteDOMPort(transport)
    storage = RemoteStoragePort(
        dom,
        transport,
        initial_local={"theme": '"dark"'},
        initial_session={"draft": '"hello"'},
    )

    assert storage.get_item("local", "theme") == '"dark"'
    assert storage.get_item("session", "draft") == '"hello"'

    storage.set_item("local", "density", '"compact"')
    assert storage.get_item("local", "density") == '"compact"'
    storage.remove_item("session", "draft")
    assert storage.get_item("session", "draft") is None
    dom.flush()
    assert ["st_set", "local", "density", '"compact"'] in transport.applied_ops
    assert ["st_rm", "session", "draft"] in transport.applied_ops

    events_a: list[str | None] = []
    events_b: list[str | None] = []
    unsub_a = storage.subscribe_storage("theme", events_a.append)
    unsub_b = storage.subscribe_storage("density", events_b.append)
    assert [m for m in transport.sent_messages if m.get("type") == "storage_listen"] == [
        {"type": "storage_listen", "enabled": True}
    ]

    storage.apply_storage_event("theme", '"light"')
    assert events_a == ['"light"']
    assert storage.get_item("local", "theme") == '"light"'
    assert events_b == []

    storage.apply_storage_event(None, None)
    assert events_a == ['"light"', None]
    assert events_b == [None]
    assert storage.get_item("local", "theme") is None
    assert storage.get_item("local", "density") is None

    unsub_a()
    assert [m for m in transport.sent_messages if m.get("type") == "storage_listen"] == [
        {"type": "storage_listen", "enabled": True}
    ]
    unsub_b()
    unsub_b()
    assert [m for m in transport.sent_messages if m.get("type") == "storage_listen"] == [
        {"type": "storage_listen", "enabled": True},
        {"type": "storage_listen", "enabled": False},
    ]

    blocked = RemoteStoragePort(dom, transport, initial_local={"k": "v"}, storage_unavailable=True)
    assert blocked.get_item("local", "k") is None
    transport.applied_ops.clear()
    blocked.set_item("local", "k", "x")
    blocked.remove_item("local", "k")
    dom.flush()
    assert transport.applied_ops == []


def test_remote_cookie_and_media_query_ports() -> None:
    transport = InMemoryRemoteTransport()
    dom = RemoteDOMPort(transport)
    cookies = RemoteCookiePort("webcompy-theme=dark; locale=ja", dom_port=dom)
    assert cookies.get("webcompy-theme") == "dark"
    assert cookies.get("locale") == "ja"

    cookies.set("density", "compact", path="/", samesite="Lax", secure=True)
    assert cookies.get("density") == "compact"
    cookies.set("secret", "hidden", httponly=True)
    assert cookies.get("secret") is None
    cookies.set("expired", "bye", expires=datetime.now(UTC) - timedelta(seconds=10))
    assert cookies.get("expired") is None
    cookies.delete("locale")
    assert cookies.get("locale") is None
    dom.flush()

    ck_ops = [op for op in transport.applied_ops if op and op[0] == "ck"]
    assert len(ck_ops) == 4
    assert any("density=compact" in op[1] and "; secure" in op[1] and "; samesite=Lax" in op[1] for op in ck_ops)
    assert any(op[1].startswith("locale=; max-age=0") for op in ck_ops)

    cookies.sync_cookie_header("webcompy-theme=light; fresh=1")
    assert cookies.get_all() == {"webcompy-theme": "light", "fresh": "1"}

    mq = RemoteMediaQueryPort(dark=False, reduced_motion=False)
    is_dark = Computed(lambda: mq.prefers_dark())
    is_reduced = Computed(lambda: mq.prefers_reduced_motion())
    assert is_dark.value is False
    assert is_reduced.value is False
    mq.update(prefers_dark=True, prefers_reduced_motion=True)
    assert is_dark.value is True
    assert is_reduced.value is True


@pytest.mark.asyncio
async def test_remote_host_port_timers_clipboard_and_download() -> None:
    transport = InMemoryRemoteTransport()
    dom = RemoteDOMPort(transport)
    host = RemoteHostPort(dom, transport)

    fired: list[str] = []
    t_cancel = host.set_timeout(lambda: fired.append("cancelled"), 5)
    host.clear_timeout(t_cancel)
    host.set_timeout(lambda: fired.append("one-shot"), 5)
    ticks = 0

    def _tick() -> None:
        nonlocal ticks
        ticks += 1
        if ticks >= 2:
            host.clear_interval(iv_id)

    iv_id = host.set_interval(_tick, 5)
    await asyncio.sleep(0.05)
    assert fired == ["one-shot"]
    assert ticks == 2

    nav = host.create_js_global_getter("navigator")()
    fut_ok = nav.clipboard.writeText("print('hi')")
    cb_reqs = [m for m in transport.sent_messages if m.get("type") == "clipboard_write"]
    assert cb_reqs == [{"type": "clipboard_write", "req_id": 1, "text": "print('hi')"}]
    host.resolve_clipboard_ack(1, True)
    await fut_ok

    fut_err = nav.clipboard.writeText("fail")
    host.resolve_clipboard_ack(2, False, "Permission denied")
    with pytest.raises(WebComPyException, match="Permission denied"):
        await fut_err

    host.trigger_download(b"\x89PNG\r\n", "chart.png", "image/png")
    dl_msg = transport.sent_messages[-1]
    assert dl_msg["type"] == "download"
    assert dl_msg["filename"] == "chart.png"
    assert dl_msg["mime_type"] == "image/png"
    assert dl_msg["buffer"] == b"\x89PNG\r\n"
    assert transport.sent_transfers[-1] == [b"\x89PNG\r\n"]

    pending = nav.clipboard.writeText("pending")
    host.dispose()
    assert pending.cancelled()


@pytest.mark.asyncio
async def test_worker_context_hydrates_theme_i18n_prepaint_storage_codeblock_and_resources() -> None:
    encoded_readme = base64.b64encode(b"cached readme bytes").decode("ascii")

    @define_component()
    def AdvancedHost(context: ComponentContext[None]):
        theme_sig, _theme_ctrl = use_theme()
        _locale, t, _ctrl = use_i18n()
        density = use_local_storage("ui-density", "compact", sync_tabs=True)
        draft = use_session_storage("draft-note", "saved-note")
        return create_element(
            "div",
            {"id": "adv-root"},
            create_element("span", {"id": "theme-val"}, Computed(lambda: theme_sig.value.value)),
            create_element("span", {"id": "i18n-val"}, Computed(lambda: t("greeting"))),
            create_element("span", {"id": "local-val"}, density),
            create_element("span", {"id": "session-val"}, draft),
            CodeBlock({"code": "x = 42", "lang": "python", "copyable": True}),
        )

    fetch_fake = _FakeFetchPort({"/_webcompy-resource/extra.txt": b"fetched extra text"})

    class _LoopbackPlugin:
        def on_render_context_init(self, render_ctx: Any) -> None:
            i18n = I18nManager(
                {"en": {"greeting": "Hello"}, "ja": {"greeting": "こんにちは"}},
                default_locale="en",
                supported_locales={"en", "ja"},
            )
            render_ctx.di_scope.provide(I18N_KEY, i18n)
            render_ctx.di_scope.provide(FETCH_PORT_KEY, fetch_fake)

    app = WebComPyApp(
        root_component=AdvancedHost,
        config=WebComPyAppConfig(theme={"default": "system"}),
    )
    app.append_style(
        PrePaintStyle(
            key="ui-accent",
            variants={"indigo": ":root { --accent: indigo; }", "teal": ":root { --accent: teal; }"},
            default="indigo",
            storage="local_storage",
        )
    )
    app._plugin_manager._plugin_instances.append(_LoopbackPlugin())  # type: ignore[arg-type]

    ssr_ctx = ServerRenderContext(app, cookie_header=f"webcompy-theme=dark; {I18N_COOKIE_NAME}=ja")
    ssr_html = await ssr_ctx.render_html(
        app_package_name="demo",
        dev_mode=True,
        prerender=True,
        wheel_filename="",
    )
    assert "dark" in ssr_html
    assert "こんにちは" in ssr_html
    head_snapshot, body_snapshot = _html_to_snapshot(ssr_html)
    ssr_ctx.dispose()

    boot_payload: dict[str, Any] = {
        "type": "boot_app",
        "v": 1,
        "cookie": f"webcompy-theme=dark; {I18N_COOKIE_NAME}=ja",
        "local_storage": {"ui-density": '"compact"', "ui-accent": '"teal"'},
        "session_storage": {"draft-note": '"saved-note"'},
        "media": {"prefers_dark": False, "prefers_reduced_motion": True},
        "head_snapshot": [
            *head_snapshot,
            {
                "t": 1,
                "id": "sh_ver",
                "tag": "meta",
                "attrs": {"name": "webcompy-resource-version", "content": "r99"},
                "children": [],
            },
        ],
        "body": body_snapshot,
        "hydration_data": None,
        "location": {"pathname": "/", "search": "", "hash": "", "state": None},
    }

    transport = InMemoryRemoteTransport()
    ctx = WorkerAppRenderContext(app, transport, boot_payload=boot_payload)
    try:
        await ctx.render()

        hydrated_msgs = [m for m in transport.sent_messages if m.get("type") == "hydrated"]
        assert hydrated_msgs == [{"type": "hydrated", "mismatches": 0}]
        storage_port = ctx._di_scope.inject(STORAGE_PORT_KEY)  # type: ignore[union-attr]
        assert isinstance(storage_port, RemoteStoragePort)
        assert isinstance(ctx._di_scope.inject(COOKIE_PORT_KEY), RemoteCookiePort)  # type: ignore[union-attr]
        assert isinstance(ctx._di_scope.inject(MEDIA_QUERY_PORT_KEY), RemoteMediaQueryPort)  # type: ignore[union-attr]
        assert isinstance(ctx._di_scope.inject(HOST_PORT_KEY), RemoteHostPort)  # type: ignore[union-attr]
        assert storage_port.get_item("local", "ui-density") == '"compact"'
        assert ctx.dom_port.get_element_by_id("local-val").textContent == "compact"  # type: ignore[union-attr]
        assert ctx.dom_port.get_element_by_id("session-val").textContent == "saved-note"  # type: ignore[union-attr]
        assert ctx.dom_port.get_element_by_id("i18n-val").textContent == "こんにちは"  # type: ignore[union-attr]
        assert ctx.dom_port.get_element_by_id("theme-val").textContent == "dark"  # type: ignore[union-attr]

        with ctx._activate():
            res_port = inject(RESOURCE_PORT_KEY)
            assert isinstance(res_port, BrowserResourcePort)
            ctx._di_scope.provide(RESOURCE_DATA_KEY, {"readme.txt": encoded_readme})  # type: ignore[union-attr]
            assert await res_port.load_text("readme.txt") == "cached readme bytes"
            await res_port.preload(["extra.txt"])
            assert await res_port.load_text("extra.txt") == "fetched extra text"
            assert fetch_fake.requested_urls == ["/_webcompy-resource/extra.txt?v=r99"]

        transport.deliver({"type": "storage_ev", "key": "ui-density", "new_value": '"spacious"'})
        assert ctx.dom_port.get_element_by_id("local-val").textContent == "spacious"  # type: ignore[union-attr]

        copy_btn = ctx.dom_port.query_selector("button.code-block-copy")
        assert copy_btn is not None
        click_hids = [entry.handler_id for entry in copy_btn._listeners if entry.event_type == "click"]
        assert click_hids
        copy_hid = click_hids[0]
        transport.deliver({"type": "ev", "hid": copy_hid, "nid": copy_btn._id, "ev": {"type": "click"}})
        cb_msgs = [m for m in transport.sent_messages if m.get("type") == "clipboard_write"]
        assert cb_msgs == [{"type": "clipboard_write", "req_id": 1, "text": "x = 42"}]
        assert copy_btn.getAttribute("data-copied") == "true"
        transport.deliver({"type": "clipboard_ack", "req_id": 1, "ok": True})
        await asyncio.sleep(0.01)
    finally:
        ctx.dispose()
    assert any(m == {"type": "storage_listen", "enabled": False} for m in transport.sent_messages)


@pytest.mark.asyncio
async def test_dropdown_anchors_asynchronously_via_remote_query_bounding_client_rect() -> None:
    from webcompy.elements import html
    from webcompy.signal import Signal
    from webcompy.ui.headless import Dropdown

    is_open: Signal[bool] = Signal(False)

    @define_component()
    def DropdownHost(_ctx: ComponentContext[None]):
        return html.DIV(
            {"id": "dd-host"},
            Dropdown(
                {"open": is_open, "on_close": lambda: setattr(is_open, "value", False), "render_closed": True},
                slots={
                    "trigger": lambda: "Menu",
                    "default": lambda: html.A({"role": "menuitem", "href": "/x"}, "Item"),
                },
            ),
        )

    app = WebComPyApp(root_component=DropdownHost)
    transport = InMemoryRemoteTransport()
    ctx = WorkerAppRenderContext(
        app,
        transport,
        boot_payload={
            "type": "boot_app",
            "v": 1,
            "head_snapshot": [],
            "body": {
                "t": 1,
                "id": "__body__",
                "tag": "body",
                "attrs": {},
                "children": [{"t": 1, "id": "s1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []}],
            },
            "snapshot": {"t": 1, "id": "s1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []},
            "location": {"pathname": "/", "search": "", "hash": "", "state": None},
        },
    )
    try:
        await ctx.render()
        with ctx._activate():
            is_open.value = True
            await asyncio.sleep(0.02)
            q_rects = [m for m in transport.sent_messages if m.get("type") == "q_rect"]
            assert len(q_rects) >= 1
            req_id = q_rects[-1]["req_id"]
            transport.deliver(
                {
                    "type": "q_rect_res",
                    "req_id": req_id,
                    "rect": {
                        "x": 20.0,
                        "y": 10.0,
                        "width": 80.0,
                        "height": 32.0,
                        "top": 10.0,
                        "right": 100.0,
                        "bottom": 42.0,
                        "left": 20.0,
                    },
                }
            )
            await asyncio.sleep(0.02)
            menu = ctx.dom_port.query_selector("ul.webcompy-headless-dropdown-menu")
            assert menu is not None
            style = menu.getAttribute("style") or ""
            assert "top: 42.0px;" in style
            assert "left: 20.0px;" in style
    finally:
        ctx.dispose()
