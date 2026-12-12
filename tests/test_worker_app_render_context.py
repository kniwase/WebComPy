"""Integration tests for WorkerAppRenderContext, boot_worker_app, and run_app_worker."""

from __future__ import annotations

import asyncio
import contextlib
import itertools
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any

import pytest

import webcompy.app._worker_context as worker_ctx_mod
import webcompy.ports._remote as remote_pkg
from webcompy.app import (
    WebComPyApp,
    WebComPyAppConfig,
    WorkerAppRenderContext,
    boot_worker_app,
    run_app_worker,
)
from webcompy.components import (
    ComponentContext,
    WebComPyComponentException,
    define_component,
    on_mounted,
    on_unmounted,
    use_async_result,
)
from webcompy.di import inject
from webcompy.elements import Teleport, html, repeat
from webcompy.exception import WebComPyException
from webcompy.hydration._payload import TransferFetchEntry, TransferPayload, serialize_payload
from webcompy.plugin import WebComPyPlugin
from webcompy.ports import (
    COOKIE_PORT_KEY,
    EVENT_SOURCE_PORT_KEY,
    FETCH_PORT_KEY,
    WEBSOCKET_PORT_KEY,
    InMemoryRemoteTransport,
    RemoteDOMError,
    RemoteTransport,
    Response,
)
from webcompy.ports._keys import CUSTOM_ELEMENT_PORT_KEY
from webcompy.ports._remote._dom import RemoteDOMNode
from webcompy.ports._remote._protocol import EVENT_FLAG_PREVENT_DEFAULT, TARGET_DOCUMENT
from webcompy.router import Router, RouterContext, RouterLink, RouterView
from webcompy.rpc import Procedure
from webcompy.signal import use_computed, use_state
from webcompy.ui.headless import Modal
from webcompy.ui.theme import THEME_KEY, Theme
from webcompy.utils import is_live_client
from webcompy.worker import WebWorker, inject_worker_peer, use_worker
from webcompy_server import ServerRenderContext
from webcompy_testing import FakeFetchPort, InProcessWorkerPort

_HTML_VOID_ELEMENTS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)


class _PlanBetaSnapshotParser(HTMLParser):
    """Minimal HTML5 -> Plan Beta JSON snapshot converter for SSR round-trip tests."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._id_counter = itertools.count(1)
        self._root: dict[str, Any] = {"t": 1, "id": "s0", "tag": "document", "attrs": {}, "children": []}
        self._stack: list[dict[str, Any]] = [self._root]

    def _next_id(self) -> str:
        return f"s{next(self._id_counter)}"

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        node: dict[str, Any] = {
            "t": 1,
            "id": self._next_id(),
            "tag": tag_lower,
            "attrs": {k: ("" if v is None else v) for k, v in attrs},
            "children": [],
        }
        self._stack[-1]["children"].append(node)
        if tag_lower not in _HTML_VOID_ELEMENTS:
            self._stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node: dict[str, Any] = {
            "t": 1,
            "id": self._next_id(),
            "tag": tag.lower(),
            "attrs": {k: ("" if v is None else v) for k, v in attrs},
            "children": [],
        }
        self._stack[-1]["children"].append(node)

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        for idx in range(len(self._stack) - 1, 0, -1):
            if self._stack[idx]["tag"] == tag_lower:
                del self._stack[idx:]
                return

    def handle_data(self, data: str) -> None:
        if not data:
            return
        children = self._stack[-1]["children"]
        if children and children[-1]["t"] == 3:
            children[-1]["text"] += data
            return
        children.append({"t": 3, "id": self._next_id(), "text": data})

    def handle_comment(self, data: str) -> None:
        self._stack[-1]["children"].append({"t": 8, "id": self._next_id(), "text": data})


def _find_first_tag(node: dict[str, Any], tag: str) -> dict[str, Any] | None:
    if node.get("t") == 1 and node.get("tag") == tag:
        return node
    for child in node.get("children", ()):
        if isinstance(child, dict):
            found = _find_first_tag(child, tag)
            if found is not None:
                return found
    return None


def _find_by_attr_id(node: dict[str, Any], attr_id: str) -> dict[str, Any] | None:
    if node.get("t") == 1 and node.get("attrs", {}).get("id") == attr_id:
        return node
    for child in node.get("children", ()):
        if isinstance(child, dict):
            found = _find_by_attr_id(child, attr_id)
            if found is not None:
                return found
    return None


def _ssr_html_to_boot_payload(
    html_str: str,
    *,
    pathname: str = "/",
    search: str = "",
    hash_str: str = "",
    cookie_header: str = "",
    externalize_hydration: bool = False,
) -> dict[str, Any]:
    parser = _PlanBetaSnapshotParser()
    parser.feed(html_str)
    parser.close()

    head_el = _find_first_tag(parser._root, "head")
    body_el = _find_first_tag(parser._root, "body")
    assert head_el is not None
    assert body_el is not None

    hydration_data: str | None = None
    if externalize_hydration:
        new_children: list[dict[str, Any]] = []
        for child in body_el.get("children", []):
            if child.get("t") == 1 and child.get("attrs", {}).get("id") == "__webcompy_data__":
                hydration_data = "".join(c.get("text", "") for c in child.get("children", []) if c.get("t") == 3)
            else:
                new_children.append(child)
        body_el["children"] = new_children

    return {
        "type": "boot_app",
        "v": 1,
        "head_snapshot": head_el.get("children", []),
        "snapshot": body_el,
        "hydration_data": hydration_data,
        "cookie_header": cookie_header,
        "location": {
            "pathname": pathname,
            "search": search,
            "hash": hash_str,
            "state": None,
        },
        "local_states": {},
    }


def _find_node_by_tag_and_text(root: RemoteDOMNode, tag: str, needle: str) -> RemoteDOMNode | None:
    for node in root._port.query_selector_all(tag, root=root):  # type: ignore[arg-type]
        if needle in (node.textContent or ""):
            return node
    return None


@pytest.mark.parametrize("externalize_hydration", [False, True])
@pytest.mark.asyncio
async def test_worker_app_ssr_hydration_split_text_scoped_styles_theme_and_transfer(
    externalize_hydration: bool,
) -> None:
    state_factory_calls: list[str] = []
    async_factory_calls: list[str] = []
    counter_ref: list[Any] = []
    async_ref: list[Any] = []

    @define_component("count-emoji-card")
    def CountEmojiCard(context: ComponentContext[Any]) -> Any:
        count = use_state("emoji-count", lambda: state_factory_calls.append("ran") or 42)
        counter_ref.append(count)

        async def _load_greeting() -> str:
            async_factory_calls.append("ran")
            return "hello-from-server"

        async_res = use_async_result(_load_greeting)
        async_ref.append(async_res)
        return html.DIV(
            {"class": "emoji-card"},
            html.P({"class": "counter-text"}, "Count😀: ", count, "!"),
            html.SPAN({"id": "async-msg"}, use_computed(lambda: str(async_res.data.value or "pending"))),
        )

    CountEmojiCard.scoped_style = {".emoji-card": {"color": "navy"}}  # type: ignore[attr-defined]

    app = WebComPyApp(
        root_component=CountEmojiCard,
        config=WebComPyAppConfig(theme={"default": "light"}, loading={"fade_out_ms": 0}),
    )

    ssr_ctx = ServerRenderContext(app, "/", cookie_header="")
    try:
        ssr_html = await ssr_ctx.render_html(
            app_package_name="test_app",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_app-0.1.0-py3-none-any.whl",
        )
    finally:
        ssr_ctx.dispose()

    assert len(state_factory_calls) == 1
    assert len(async_factory_calls) == 1
    assert "__webcompy_data__" in ssr_html

    boot_payload = _ssr_html_to_boot_payload(
        ssr_html,
        cookie_header="webcompy-theme=dark",
        externalize_hydration=externalize_hydration,
    )
    inline_data_node = _find_by_attr_id(boot_payload["snapshot"], "__webcompy_data__")
    inline_data_node_id = inline_data_node["id"] if inline_data_node is not None else None
    loading_node = _find_by_attr_id(boot_payload["snapshot"], "webcompy-loading")
    loading_node_id = loading_node["id"] if loading_node is not None else None

    state_factory_calls.clear()
    async_factory_calls.clear()
    counter_ref.clear()
    async_ref.clear()

    transport = InMemoryRemoteTransport()
    ctx = await boot_worker_app(app, transport, boot_payload=boot_payload)
    try:
        assert ctx.is_live_client is True
        assert is_live_client() is True
        assert len(ctx.hydration_report) == 0
        assert transport.sent_messages[-1] == {"type": "hydrated", "mismatches": 0}

        # State factory & async fetcher skipped because values came from #__webcompy_data__
        assert state_factory_calls == []
        assert async_factory_calls == []
        assert counter_ref[-1].value == 42
        assert async_ref[-1].data.value == "hello-from-server"

        # Cookie theme synced after hydration against SSR light variant without duplicate dynamic <style>
        with ctx._activate():
            theme_mgr: Any = inject(THEME_KEY)
            assert theme_mgr.value is Theme.DARK
            assert inject(COOKIE_PORT_KEY).get("webcompy-theme") == "dark"
        assert len(ctx.dom_port.query_selector_all('style[data-webcompy-dynamic="0"]')) == 1

        # Scoped head CSS preserved cleanly with no duplicate <style> creation ops
        scoped_styles = ctx.dom_port.query_selector_all("style[data-webcompy-cid]")
        assert len(scoped_styles) == 1
        head_style_cr_ops = [op for op in transport.applied_ops if op[0] == "cr" and op[2] == "style"]
        assert head_style_cr_ops == []

        # Multi-text splitText used UTF-16 code unit offset (9 for "Count😀: ")
        sp_ops = [op for op in transport.applied_ops if op[0] == "sp"]
        assert any(op[3] == 9 for op in sp_ops)

        # Inline snapshot removes real #__webcompy_data__ node; synthetic external hydration_data suppresses rm op
        rm_ops = [op for op in transport.applied_ops if op[0] == "rm"]
        loading_rm = [["rm", loading_node_id]] if loading_node_id is not None else []
        if externalize_hydration:
            assert rm_ops == loading_rm
        else:
            assert inline_data_node_id is not None
            assert ["rm", inline_data_node_id] in rm_ops

        # Reactive mutation after hydration emits tx patch
        prev_ops = len(transport.applied_ops)
        with ctx._activate():
            counter_ref[-1].value = 99
            ctx.dom_port.flush()
        assert len(transport.applied_ops) > prev_ops
        p_el = ctx.dom_port.query_selector("p.counter-text")
        assert p_el is not None
        assert p_el.textContent == "Count😀: 99!"
    finally:
        ctx.dispose()


@pytest.mark.asyncio
async def test_worker_app_bind_repeat_and_signal_computed() -> None:
    text_sig_ref: list[Any] = []
    check_sig_ref: list[Any] = []
    items_sig_ref: list[Any] = []

    @define_component("form-and-list")
    def FormAndList(context: ComponentContext[Any]) -> Any:
        name = use_state("name", lambda: "bob")
        agreed = use_state("agreed", lambda: False)
        items = use_state("items", lambda: ["a", "b"])
        text_sig_ref.append(name)
        check_sig_ref.append(agreed)
        items_sig_ref.append(items)
        summary = use_computed(lambda: f"{name.value}:{agreed.value}")
        return html.DIV(
            {"id": "panel"},
            html.INPUT({"id": "name-input", "type": "text", ":bind": name}),
            html.INPUT({"id": "agree-input", "type": "checkbox", ":bind": agreed}),
            html.P({"id": "summary"}, summary),
            html.UL({}, repeat(items, lambda item, _k: html.LI({"key": item}, item), key=lambda x: x)),
        )

    app = WebComPyApp(root_component=FormAndList)
    transport = InMemoryRemoteTransport()
    boot_payload = {
        "type": "boot_app",
        "v": 1,
        "head_snapshot": [],
        "snapshot": {"t": 1, "id": "s1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []},
        "location": {"pathname": "/", "search": "", "hash": "", "state": None},
    }
    ctx = await boot_worker_app(app, transport, boot_payload=boot_payload)
    try:
        text_input = ctx.dom_port.get_element_by_id("name-input")
        checkbox_input = ctx.dom_port.get_element_by_id("agree-input")
        assert isinstance(text_input, RemoteDOMNode)
        assert isinstance(checkbox_input, RemoteDOMNode)

        input_hid = next(
            hid for hid, entry in ctx.dom_port._listeners_by_hid.items() if entry.target_id == text_input._id
        )
        check_hid = next(
            hid
            for hid, entry in ctx.dom_port._listeners_by_hid.items()
            if entry.target_id == checkbox_input._id and entry.event_type == "change"
        )

        # Inbound host events drive two-way :bind and Computed update in same patch turn
        transport.deliver(
            {
                "type": "ev",
                "hid": input_hid,
                "nid": text_input._id,
                "target_id": text_input._id,
                "ev": {"type": "input", "value": "alice"},
            }
        )
        assert text_sig_ref[0].value == "alice"

        transport.deliver(
            {
                "type": "ev",
                "hid": check_hid,
                "nid": checkbox_input._id,
                "target_id": checkbox_input._id,
                "ev": {"type": "change", "checked": True},
            }
        )
        assert check_sig_ref[0].value is True
        summary_el = ctx.dom_port.get_element_by_id("summary")
        assert summary_el is not None and summary_el.textContent == "alice:True"

        # Programmatic Signal resets emit pr reflected-property ops
        pre_ops = len(transport.applied_ops)
        with ctx._activate():
            text_sig_ref[0].value = ""
            check_sig_ref[0].value = False
            ctx.dom_port.flush()
        new_ops = transport.applied_ops[pre_ops:]
        assert ["pr", text_input._id, "value", ""] in new_ops
        assert ["pr", checkbox_input._id, "checked", False] in new_ops

        # Keyed RepeatElement add/remove/reorder
        with ctx._activate():
            items_sig_ref[0].value = ["b", "c", "a"]
            ctx.dom_port.flush()
        lis = [node.textContent for node in ctx.dom_port.query_selector_all("ul > li")]
        assert lis == ["b", "c", "a"]

        with ctx._activate():
            items_sig_ref[0].value = ["c"]
            ctx.dom_port.flush()
        lis_after = [node.textContent for node in ctx.dom_port.query_selector_all("ul > li")]
        assert lis_after == ["c"]
    finally:
        ctx.dispose()


@pytest.mark.asyncio
async def test_worker_app_teleport_and_modal_document_listeners() -> None:
    open_sig_ref: list[Any] = []

    @define_component("modal-page")
    def ModalPage(context: ComponentContext[Any]) -> Any:
        is_open = use_state("open", lambda: True)
        open_sig_ref.append(is_open)

        def _close() -> None:
            is_open.value = False

        return html.DIV(
            {"id": "modal-host"},
            Teleport({"to": "body"}, html.DIV({"id": "portal-banner"}, "InBody")),
            Modal(
                {
                    "open": is_open,
                    "on_close": _close,
                    "aria_label": "Settings",
                    "close_on_backdrop": True,
                    "close_on_escape": True,
                },
                slots={"default": lambda: html.DIV({"id": "modal-body"}, "ModalContent")},
            ),
        )

    app = WebComPyApp(root_component=ModalPage)
    transport = InMemoryRemoteTransport()
    boot_payload = {
        "type": "boot_app",
        "v": 1,
        "head_snapshot": [],
        "snapshot": {"t": 1, "id": "s1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []},
        "location": {"pathname": "/", "search": "", "hash": "", "state": None},
    }
    ctx = await boot_worker_app(app, transport, boot_payload=boot_payload)
    try:
        portal = ctx.dom_port.get_element_by_id("portal-banner")
        assert portal is not None
        assert portal.parentNode is ctx.dom_port._body

        doc_keydown_hids = [
            hid
            for hid, entry in ctx.dom_port._listeners_by_hid.items()
            if entry.target_id == TARGET_DOCUMENT and entry.event_type == "keydown"
        ]
        assert len(doc_keydown_hids) >= 1

        for hid in doc_keydown_hids:
            transport.deliver(
                {
                    "type": "ev",
                    "hid": hid,
                    "nid": TARGET_DOCUMENT,
                    "target_id": ctx.dom_port._body._id,
                    "ev": {"type": "keydown", "key": "Escape"},
                }
            )
        assert open_sig_ref[0].value is False

        # Re-open and verify backdrop document click closes modal
        with ctx._activate():
            open_sig_ref[0].value = True
            ctx.dom_port.flush()

        backdrop_el = ctx.dom_port.query_selector(".webcompy-headless-modal-backdrop")
        assert isinstance(backdrop_el, RemoteDOMNode)
        outside_entries = [
            (hid, entry.event_type)
            for hid, entry in ctx.dom_port._listeners_by_hid.items()
            if entry.target_id == TARGET_DOCUMENT and entry.event_type in ("pointerdown", "click")
        ]
        assert outside_entries
        for hid, ev_type in outside_entries:
            transport.deliver(
                {
                    "type": "ev",
                    "hid": hid,
                    "nid": TARGET_DOCUMENT,
                    "target_id": backdrop_el._id,
                    "ev": {"type": ev_type},
                }
            )
        assert open_sig_ref[0].value is False
    finally:
        ctx.dispose()


@pytest.mark.asyncio
async def test_worker_app_router_link_and_popstate_roundtrip() -> None:
    @define_component("home-view")
    def HomeView(context: RouterContext) -> Any:
        return html.DIV(
            {"id": "home-page"},
            html.H1({}, "HomePage"),
            RouterLink(to="/about", text=["GoAbout"]),
        )

    @define_component("about-view")
    def AboutView(context: RouterContext) -> Any:
        return html.DIV({"id": "about-page"}, html.H1({}, "AboutPage"))

    @define_component("router-shell")
    def RouterShell(context: ComponentContext[Any]) -> Any:
        return html.MAIN({}, RouterView())

    router = Router(
        {"path": "/", "component": HomeView},
        {"path": "/about", "component": AboutView},
        mode="history",
    )
    app = WebComPyApp(root_component=RouterShell, router=router)
    transport = InMemoryRemoteTransport()
    boot_payload = {
        "type": "boot_app",
        "v": 1,
        "head_snapshot": [],
        "snapshot": {"t": 1, "id": "s1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []},
        "location": {"pathname": "/", "search": "", "hash": "", "state": None},
    }
    ctx = await boot_worker_app(app, transport, boot_payload=boot_payload)
    try:
        assert ctx.dom_port.get_element_by_id("home-page") is not None

        link_el = _find_node_by_tag_and_text(ctx.dom_port._body, "a", "GoAbout")
        assert link_el is not None
        assert link_el.hasAttribute("webcompy-routerlink")

        click_on_ops = [
            op for op in transport.applied_ops if op[0] == "on" and op[1] == link_el._id and op[2] == "click"
        ]
        assert len(click_on_ops) == 1
        assert click_on_ops[0][3] & EVENT_FLAG_PREVENT_DEFAULT == EVENT_FLAG_PREVENT_DEFAULT

        link_hid = click_on_ops[0][4]
        transport.deliver(
            {
                "type": "ev",
                "hid": link_hid,
                "nid": link_el._id,
                "target_id": link_el._id,
                "ev": {"type": "click"},
            }
        )
        assert ctx.dom_port.get_element_by_id("about-page") is not None
        nav_ops = [op for op in transport.applied_ops if op[0] == "nav"]
        assert nav_ops[-1][:3] == ["nav", "push", "/about/"]

        nav_count_before_pop = len(nav_ops)
        transport.deliver({"type": "popstate", "pathname": "/", "search": "", "hash": "", "state": None})
        assert ctx.dom_port.get_element_by_id("home-page") is not None
        nav_ops_after_pop = [op for op in transport.applied_ops if op[0] == "nav"]
        assert len(nav_ops_after_pop) == nav_count_before_pop
    finally:
        ctx.dispose()


@pytest.mark.asyncio
async def test_worker_app_custom_elements_and_dom_err_capture() -> None:
    events: list[str] = []

    @define_component("life-widget", observed_attributes=("status",))
    def LifeWidget(context: ComponentContext[Any]) -> Any:
        on_mounted(lambda: events.append("mounted"))
        on_unmounted(lambda: events.append("unmounted"))
        return html.DIV({"class": "widget"}, "widget-body")

    show_ref: list[Any] = []

    @define_component("host-shell")
    def HostShell(context: ComponentContext[Any]) -> Any:
        show = use_state("show", lambda: True)
        show_ref.append(show)
        return html.DIV(
            {"id": "host"},
            repeat(
                use_computed(lambda: ["x"] if show.value else []),
                lambda _v, _k: LifeWidget(None),
                key=lambda k: k,
            ),
        )

    app = WebComPyApp(root_component=HostShell)
    captured_errs: list[RemoteDOMError] = []
    transport = InMemoryRemoteTransport()
    boot_payload = {
        "type": "boot_app",
        "v": 1,
        "head_snapshot": [],
        "snapshot": {"t": 1, "id": "s1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []},
        "location": {"pathname": "/", "search": "", "hash": "", "state": None},
    }
    ctx = await boot_worker_app(
        app,
        transport,
        boot_payload=boot_payload,
        on_dom_error=captured_errs.append,
    )
    try:
        assert events == ["mounted"]

        # Conflicting custom element tag raises WebComPyComponentException
        with ctx._activate():
            ce_port = inject(CUSTOM_ELEMENT_PORT_KEY)
            with pytest.raises(WebComPyComponentException):
                ce_port.ensure_defined("life-widget", ("other",), "different-key")

        # Main-thread dom_err envelope is captured and does not crash subsequent reactive work
        transport.deliver(
            {
                "type": "dom_err",
                "batch_id": 2,
                "op_index": 0,
                "op": "cr",
                "name": "SecurityError",
                "message": "Blocked tag: script",
            }
        )
        assert len(ctx.dom_errors) == 1
        assert len(captured_errs) == 1
        assert ctx.dom_errors[0] == RemoteDOMError(
            batch_id=2,
            op_index=0,
            op="cr",
            name="SecurityError",
            message="Blocked tag: script",
        )

        with ctx._activate():
            show_ref[0].value = False
            ctx.dom_port.flush()
        assert events == ["mounted", "unmounted"]
    finally:
        ctx.dispose()


@dataclass
class _CounterWrite:
    source: str
    delta: int


@dataclass
class _EmptyParams:
    pass


@pytest.mark.asyncio
async def test_worker_app_worker_peer_single_writer_and_dispose_leases() -> None:
    state_log: list[str] = []
    db_worker = WebWorker("shared-db")
    compute_worker = WebWorker("compute-peer")

    inc_proc = Procedure("db.inc", _CounterWrite, int)
    get_total_proc = Procedure("db.total", _EmptyParams, int)
    compute_inc_proc = Procedure("compute.inc", _CounterWrite, int)

    db_state = {"total": 0}

    @db_worker.bind(inc_proc)
    def _db_inc(p: _CounterWrite) -> int:
        db_state["total"] += p.delta
        state_log.append(p.source)
        return db_state["total"]

    @db_worker.bind(get_total_proc)
    def _db_total(_p: _EmptyParams) -> int:
        return db_state["total"]

    @compute_worker.bind(compute_inc_proc)
    async def _compute_inc(p: _CounterWrite) -> int:
        peer = inject_worker_peer("shared-db", shared=True)
        return await inc_proc(peer, p)

    ui_clients: dict[str, Any] = {}

    @define_component("worker-host-page")
    def WorkerHostPage(context: ComponentContext[Any]) -> Any:
        ui_clients["shared_db"] = use_worker(db_worker, shared=True)
        ui_clients["dedicated_db"] = use_worker(db_worker, shared=False)
        ui_clients["compute"] = use_worker(compute_worker, shared=True)
        return html.DIV({"id": "worker-page"}, "workers-ready")

    app = WebComPyApp(root_component=WorkerHostPage)
    in_process_port = InProcessWorkerPort()
    in_process_port.register(db_worker)
    in_process_port.register(compute_worker)

    transport = InMemoryRemoteTransport()
    cleanup_broker = transport.attach_worker_broker(in_process_port)
    boot_payload = {
        "type": "boot_app",
        "v": 1,
        "head_snapshot": [],
        "snapshot": {"t": 1, "id": "s1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []},
        "location": {"pathname": "/", "search": "", "hash": "", "state": None},
    }

    assert is_live_client() is False
    ctx = await boot_worker_app(app, transport, boot_payload=boot_payload)
    try:
        assert is_live_client() is True
        r1 = await inc_proc(ui_clients["shared_db"], _CounterWrite(source="ui", delta=2))
        r2 = await compute_inc_proc(ui_clients["compute"], _CounterWrite(source="peer", delta=3))
        r3 = await inc_proc(ui_clients["dedicated_db"], _CounterWrite(source="dedicated", delta=5))
        assert (r1, r2, r3) == (2, 5, 10)
        assert await get_total_proc(ui_clients["shared_db"], _EmptyParams()) == 10
        assert state_log == ["ui", "peer", "dedicated"]

        # Both UI shared handle and peer handle share one shared-db WorkerServer entry
        shared_entry = in_process_port._shared_entries["shared-db"]
        assert len(shared_entry.channels) >= 2

        release_msgs_before = [m for m in transport.sent_messages if m.get("type") == "wc_peer_release"]
        assert release_msgs_before == []
    finally:
        ctx.dispose()
        await asyncio.sleep(0)

    # Fallback is_live_client() restored after dispose()
    assert is_live_client() is False
    # Dedicated worker lease released cleanly on dispose
    release_msgs_after = [m for m in transport.sent_messages if m.get("type") == "wc_peer_release"]
    assert len(release_msgs_after) >= 1

    # Transport listener detached on dispose (subsequent ev does not trigger mutations)
    batches_before_ev = len(transport.applied_ops)
    transport.deliver({"type": "ev", "hid": "h999", "nid": "w999", "ev": {"type": "click"}})
    assert len(transport.applied_ops) == batches_before_ev
    cleanup_broker()


class _TransferFakeFetchPort(FakeFetchPort):
    """FakeFetchPort supporting hydration payload cache transfer for worker tests."""

    def populate_from_transfer(self, data: dict[str, Any]) -> None:
        for key, entry in data.items():
            self._responses[("GET", key)] = Response(
                text=entry.body,
                headers=entry.headers,
                status_code=entry.status_code,
                status_text="OK" if entry.status_code < 400 else "Error",
                ok=entry.status_code < 400,
            )


@pytest.mark.asyncio
async def test_worker_app_isolation_lazy_network_ports_plugins_and_entrypoints() -> None:
    import inspect

    assert "webcompy_server" not in inspect.getsource(worker_ctx_mod)
    assert "webcompy_server" not in inspect.getsource(remote_pkg)

    transfer_json = serialize_payload(
        TransferPayload(fetches={"/api/prefetched": TransferFetchEntry(status_code=200, headers={}, body="cached-ok")})
    )

    class _FakeFetchPlugin(WebComPyPlugin):
        name = "fake-fetch"

        def on_render_context_init(self, ctx: Any) -> None:
            ctx.provide(FETCH_PORT_KEY, _TransferFakeFetchPort(responses={}))

    @define_component("simple-page")
    def SimplePage(context: ComponentContext[Any]) -> Any:
        return html.P({}, "ok")

    app = WebComPyApp(root_component=SimplePage)
    app._plugin_manager._plugin_instances.append(_FakeFetchPlugin())

    transport = InMemoryRemoteTransport()
    boot_payload = {
        "type": "boot_app",
        "v": 1,
        "head_snapshot": [],
        "snapshot": {"t": 1, "id": "s1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []},
        "hydration_data": transfer_json,
        "location": {"pathname": "/", "search": "", "hash": "", "state": None},
    }
    ctx = await boot_worker_app(app, transport, boot_payload=boot_payload)
    try:
        # Plugin FetchPort received transferred response without invoking real network globals
        with ctx._activate():
            fetch_port = inject(FETCH_PORT_KEY)
            cached_resp = await fetch_port.fetch("/api/prefetched")
            assert cached_resp.text == "cached-ok"

            # Uninvoked network ports raise WebComPyException only when resolved outside worker runtime
            with pytest.raises(WebComPyException):
                inject(WEBSOCKET_PORT_KEY)
            with pytest.raises(WebComPyException):
                inject(EVENT_SOURCE_PORT_KEY)

        with pytest.raises(WebComPyException, match="render_html"):
            await ctx.render_html()
    finally:
        ctx.dispose()

    # Double dispose is safe no-op
    ctx.dispose()

    # boot_worker_app rejects unsupported version and emits worker_error
    err_transport = InMemoryRemoteTransport()
    with pytest.raises(WebComPyException, match="version"):
        await boot_worker_app(
            WebComPyApp(root_component=SimplePage),
            err_transport,
            boot_payload={"type": "boot_app", "v": 99},
        )
    assert err_transport.sent_messages[-1]["type"] == "worker_error"

    # run_app_worker requires worker runtime unless transport or port is supplied
    with pytest.raises(WebComPyException, match="Web Worker"):
        run_app_worker(WebComPyApp(root_component=SimplePage))

    async_transport = InMemoryRemoteTransport()
    task = run_app_worker(WebComPyApp(root_component=SimplePage), transport=async_transport)
    await asyncio.sleep(0)
    async_transport.deliver(
        {
            "type": "boot_app",
            "v": 1,
            "head_snapshot": [],
            "snapshot": {"t": 1, "id": "s1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []},
            "location": {"pathname": "/", "search": "", "hash": "", "state": None},
        }
    )
    booted_ctx = await task
    try:
        assert isinstance(booted_ctx, WorkerAppRenderContext)
        transport_ref: RemoteTransport = booted_ctx.transport
        assert transport_ref is async_transport
    finally:
        booted_ctx.dispose()

    with contextlib.suppress(RuntimeError):
        async_transport.close()


@pytest.mark.asyncio
async def test_worker_app_malformed_hydration_boot_failure_and_lazy_fetch_transfer() -> None:
    @define_component("faulty-page")
    def FaultyPage(context: ComponentContext[Any]) -> Any:
        raise RuntimeError("setup exploded")

    @define_component("ok-page")
    def OkPage(context: ComponentContext[Any]) -> Any:
        return html.P({}, "ready")

    # 1. Corrupt hydration_data logs cleanly, removes synthetic #__webcompy_data__, and still mounts
    transport = InMemoryRemoteTransport()
    app = WebComPyApp(root_component=OkPage, config=WebComPyAppConfig(base_url="/app"))
    ctx = await boot_worker_app(
        app,
        transport,
        boot_payload={
            "type": "boot_app",
            "v": 1,
            "head_snapshot": [],
            "snapshot": {"t": 1, "id": "s1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []},
            "hydration_data": "{not-valid-json",
            "location": {"pathname": "/app/", "search": "?x=1", "hash": "", "state": {"k": 1}},
        },
    )
    try:
        assert ctx.dom_port.query_selector("#__webcompy_data__") is None
        assert ctx.history_port.current_search() == "?x=1"
        assert ctx.history_port.history_state() == {"k": 1}
    finally:
        ctx.dispose()

    # 2. Factory-based FETCH_PORT_KEY plugin receives hydration transfer lazily
    transfer_json = serialize_payload(
        TransferPayload(fetches={"/api/lazy": TransferFetchEntry(status_code=200, headers={}, body="lazy-ok")})
    )

    class _LazyFetchPlugin(WebComPyPlugin):
        name = "lazy-fetch"

        def on_render_context_init(self, render_ctx: Any) -> None:
            render_ctx._di_scope.provide(FETCH_PORT_KEY, lambda: _TransferFakeFetchPort(responses={}))

    app_lazy = WebComPyApp(root_component=OkPage)
    app_lazy._plugin_manager._plugin_instances.append(_LazyFetchPlugin())
    t_lazy = InMemoryRemoteTransport()
    ctx_lazy = await boot_worker_app(
        app_lazy,
        t_lazy,
        boot_payload={
            "type": "boot_app",
            "v": 1,
            "head_snapshot": [],
            "snapshot": {"t": 1, "id": "s1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []},
            "hydration_data": transfer_json,
            "location": {"pathname": "/", "search": "", "hash": "", "state": None},
        },
    )
    try:
        with ctx_lazy._activate():
            port = inject(FETCH_PORT_KEY)
            resp = await port.fetch("/api/lazy")
            assert resp.text == "lazy-ok"
    finally:
        ctx_lazy.dispose()

    # 3. Initial render failure emits worker_error and does not leak active context
    err_transport = InMemoryRemoteTransport()
    with pytest.raises(RuntimeError, match="setup exploded"):
        await boot_worker_app(
            WebComPyApp(root_component=FaultyPage),
            err_transport,
            boot_payload={
                "type": "boot_app",
                "v": 1,
                "head_snapshot": [],
                "snapshot": {"t": 1, "id": "s1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []},
                "location": {"pathname": "/", "search": "", "hash": "", "state": None},
            },
        )
    assert err_transport.sent_messages[-1] == {"type": "worker_error", "error": "setup exploded"}
    assert is_live_client() is False


def test_webcompy_app_lazy_worker_context_exports() -> None:
    import subprocess
    import sys

    script = """
import json, sys
import webcompy.app
before = {
    "worker_ctx": "webcompy.app._worker_context" in sys.modules,
    "remote_pkg": "webcompy.ports._remote" in sys.modules,
    "in_dir": all(n in dir(webcompy.app) for n in ("WorkerAppRenderContext", "boot_worker_app", "run_app_worker")),
}
cls = webcompy.app.WorkerAppRenderContext
fn1 = webcompy.app.boot_worker_app
fn2 = webcompy.app.run_app_worker
after = {
    "worker_ctx": "webcompy.app._worker_context" in sys.modules,
    "remote_pkg": "webcompy.ports._remote" in sys.modules,
    "callable_ok": callable(cls) and callable(fn1) and callable(fn2),
}
try:
    _ = webcompy.app.DoesNotExist
    missing_ok = False
except AttributeError:
    missing_ok = True
print(json.dumps({"before": before, "after": after, "missing_ok": missing_ok}))
"""
    import json

    proc = subprocess.run(
        [sys.executable, "-c", script],
        check=True,
        capture_output=True,
        text=True,
    )
    result = json.loads(proc.stdout.strip())
    assert result["before"] == {"worker_ctx": False, "remote_pkg": False, "in_dir": True}
    assert result["after"] == {"worker_ctx": True, "remote_pkg": True, "callable_ok": True}
    assert result["missing_ok"] is True
