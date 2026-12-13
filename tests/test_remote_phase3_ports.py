"""CPython loopback integration tests for Phase 3 remote ports and DOM extensions."""

from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace
from typing import Any

import pytest

from tests.test_remote_advanced_ports import _html_to_snapshot
from webcompy.app._app import WebComPyApp
from webcompy.app._config import WebComPyAppConfig
from webcompy.app._worker_context import WorkerAppRenderContext
from webcompy.components import ComponentContext, define_component
from webcompy.components._libs import WebComPyComponentException
from webcompy.di import inject
from webcompy.elements import (
    DomNodeRef,
    Teleport,
    Transition,
    create_element,
    html,
    switch,
)
from webcompy.exception import WebComPyException
from webcompy.hydration._payload import TransferPayload, serialize_payload
from webcompy.ports._browser._dom import BrowserDOMPort
from webcompy.ports._keys import CUSTOM_ELEMENT_PORT_KEY, DOM_PORT_KEY
from webcompy.ports._remote._custom_element import RemoteCustomElementPort
from webcompy.ports._remote._dom import RemoteDOMNode, RemoteDOMPort
from webcompy.ports._remote._host import RemoteHostPort
from webcompy.ports._remote._protocol import EVENT_FLAG_AT_TARGET_ONLY
from webcompy.ports._remote._transition import RemoteTransitionPort
from webcompy.ports._remote._transport import InMemoryRemoteTransport
from webcompy.router import Router, RouterContext, RouterView, use_router
from webcompy.signal import Computed, Signal
from webcompy_server import ServerRenderContext
from webcompy_server.ports._dom import ServerDOMPort
from webcompy_testing import FakeBrowserDOMPort, TestRenderer


@pytest.mark.asyncio
async def test_remote_scroll_manager_push_pop_async_view_and_supersede(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("webcompy.aio._aio.IS_EMSCRIPTEN", True)
    swap_gate = asyncio.Event()

    @define_component()
    def RootShell(context: ComponentContext[None]):
        return html.DIV({"id": "shell"}, RouterView())

    @define_component()
    def PageA(context: ComponentContext[RouterContext]):
        router = use_router()
        return html.DIV(
            {"id": "page-a"},
            html.BUTTON(
                {"id": "go-b", "@click": lambda _ev: router.__set_path__("/b", None)},
                "Go B",
            ),
        )

    @define_component()
    async def AsyncPageB(context: ComponentContext[RouterContext]):
        await swap_gate.wait()
        return html.DIV({"id": "page-b"}, "Page B")

    pages = [
        {"path": "/a", "component": PageA},
        {"path": "/b", "component": AsyncPageB},
    ]
    ssr_app = WebComPyApp(
        root_component=RootShell,
        router=Router(*pages, mode="history", preload=False),
        config=WebComPyAppConfig(scroll_restoration=True),
    )
    ssr_ctx = ServerRenderContext(ssr_app, path="/a")
    ssr_html = await ssr_ctx.render_html(app_package_name="demo", dev_mode=True, prerender=True, wheel_filename="")
    head_snapshot, body_snapshot = _html_to_snapshot(ssr_html)
    ssr_ctx.dispose()

    app = WebComPyApp(
        root_component=RootShell,
        router=Router(*pages, mode="history", preload=False),
        config=WebComPyAppConfig(scroll_restoration=True),
    )
    boot_payload: dict[str, Any] = {
        "type": "boot_app",
        "v": 1,
        "cookie": "",
        "local_storage": {},
        "session_storage": {},
        "media": {"prefers_dark": False, "prefers_reduced_motion": False},
        "scroll": [5, 120],
        "head_snapshot": head_snapshot,
        "body": body_snapshot,
        "hydration_data": None,
        "location": {"pathname": "/a/", "search": "", "hash": "", "state": None},
    }
    transport = InMemoryRemoteTransport()
    ctx = WorkerAppRenderContext(app, transport, boot_payload=boot_payload)
    try:
        await ctx.render()
        assert ["scroll_mode", "manual"] in transport.applied_ops

        btn = ctx.dom_port.get_element_by_id("go-b")
        assert btn is not None
        click_hid = next(e.handler_id for e in btn._listeners if e.event_type == "click")

        transport.applied_ops.clear()
        transport.deliver(
            {
                "type": "ev",
                "hid": click_hid,
                "nid": btn._id,
                "scroll": [18, 420],
                "ev": {"type": "click"},
            }
        )
        await asyncio.sleep(0)
        await asyncio.sleep(0)

        assert not [op for op in transport.applied_ops if op[0] == "scroll_to"]

        swap_gate.set()
        await asyncio.sleep(0.02)

        scroll_ops = [op for op in transport.applied_ops if op[0] == "scroll_to"]
        assert scroll_ops == [["scroll_to", 0, 0, 10, 1]]

        transport.applied_ops.clear()
        transport.deliver(
            {
                "type": "popstate",
                "pathname": "/a/",
                "search": "",
                "hash": "",
                "state": None,
                "scroll": [0, 30],
            }
        )
        await asyncio.sleep(0.01)

        pop_scroll_ops = [op for op in transport.applied_ops if op[0] == "scroll_to"]
        assert pop_scroll_ops == [["scroll_to", 18, 420, 10, 2]]

        assert ctx._scroll_manager is not None
        ctx._scroll_manager.on_push("/a/", "/b/")
        ctx._scroll_manager.on_push("/b/", "/c/")
        ctx.dom_port.flush()
        seq_ops = [op for op in transport.applied_ops if op[0] == "scroll_to"]
        assert seq_ops[-1][4] == 4
    finally:
        ctx.dispose()


@pytest.mark.asyncio
async def test_remote_transition_port_async_style_layers_contents_interrupt_and_reduced_motion(
    caplog: pytest.LogCaptureFixture,
) -> None:
    show_signals: list[Signal[bool]] = []

    @define_component()
    def TransitionHost(context: ComponentContext[None]):
        sig = Signal(False)
        show_signals.append(sig)
        return html.DIV(
            {"id": "tr-host"},
            Transition(
                {"name": "fade"},
                lambda: html.DIV({"id": "tr-box"}, "Animated") if sig.value else None,
            ),
        )

    app = WebComPyApp(root_component=TransitionHost)
    ssr_ctx = ServerRenderContext(app)
    ssr_html = await ssr_ctx.render_html(app_package_name="demo", dev_mode=True, prerender=True, wheel_filename="")
    head_snapshot, body_snapshot = _html_to_snapshot(ssr_html)
    ssr_ctx.dispose()

    boot_payload: dict[str, Any] = {
        "type": "boot_app",
        "v": 1,
        "cookie": "",
        "media": {"prefers_dark": False, "prefers_reduced_motion": False},
        "head_snapshot": head_snapshot,
        "body": body_snapshot,
        "location": {"pathname": "/", "search": "", "hash": "", "state": None},
    }
    transport = InMemoryRemoteTransport()
    ctx = WorkerAppRenderContext(app, transport, boot_payload=boot_payload)
    try:
        await ctx.render()
        show = show_signals[-1]

        with ctx._activate():
            show.value = True
            await asyncio.sleep(0.01)
            raf_reqs = [m for m in transport.sent_messages if m.get("type") == "raf2"]
            assert len(raf_reqs) == 1
            req1 = raf_reqs[0]["req_id"]

            box = ctx.dom_port.get_element_by_id("tr-box")
            assert box is not None
            assert "fade-enter-from" in (box.getAttribute("class") or "")

            transport.deliver({"type": "raf2_done", "req_id": req1})
            await asyncio.sleep(0.01)

            cls_after_swap = box.getAttribute("class") or ""
            assert "fade-enter-from" not in cls_after_swap
            assert "fade-enter-active" in cls_after_swap
            assert "fade-enter-to" in cls_after_swap

            style_reqs = [m for m in transport.sent_messages if m.get("type") == "q_style"]
            assert len(style_reqs) == 1
            assert style_reqs[0]["nid"] == box._id

            caplog.clear()
            with caplog.at_level(logging.WARNING):
                transport.deliver(
                    {
                        "type": "q_style_res",
                        "req_id": style_reqs[0]["req_id"],
                        "style": {
                            "transition-duration": "400ms, 1000ms",
                            "transition-delay": "0s",
                            "animation-duration": "0s",
                            "animation-delay": "0s",
                            "animation-iteration-count": "1",
                            "display": "contents",
                        },
                    }
                )
                await asyncio.sleep(0.01)

            assert any("display 'contents'" in rec.message for rec in caplog.records)

            tr_end_ops = [
                op for op in transport.applied_ops if op[0] == "on" and op[1] == box._id and op[2] == "transitionend"
            ]
            assert len(tr_end_ops) == 1
            assert bool(tr_end_ops[0][3] & EVENT_FLAG_AT_TARGET_ONLY)
            end_hid = tr_end_ops[0][4]

            transport.deliver(
                {"type": "ev", "hid": end_hid, "nid": box._id, "target_id": box._id, "ev": {"type": "transitionend"}}
            )
            assert "fade-enter-active" in (box.getAttribute("class") or "")

            transport.deliver(
                {"type": "ev", "hid": end_hid, "nid": box._id, "target_id": box._id, "ev": {"type": "transitionend"}}
            )
            assert "fade-enter-active" not in (box.getAttribute("class") or "")
            assert "fade-enter-to" not in (box.getAttribute("class") or "")

            show.value = False
            await asyncio.sleep(0.01)
            raf_leave = [m for m in transport.sent_messages if m.get("type") == "raf2"][-1]
            transport.deliver({"type": "raf2_done", "req_id": raf_leave["req_id"]})
            await asyncio.sleep(0.01)
            style_leave = [m for m in transport.sent_messages if m.get("type") == "q_style"][-1]
            transport.deliver(
                {
                    "type": "q_style_res",
                    "req_id": style_leave["req_id"],
                    "style": {"transition-duration": "0s", "display": "block"},
                }
            )
            await asyncio.sleep(0.01)
            assert ctx.dom_port.get_element_by_id("tr-box") is None

            show.value = True
            await asyncio.sleep(0.01)
            raf_enter_mid = [m for m in transport.sent_messages if m.get("type") == "raf2"][-1]
            transport.deliver({"type": "raf2_done", "req_id": raf_enter_mid["req_id"]})
            await asyncio.sleep(0.01)
            stale_style_req = [m for m in transport.sent_messages if m.get("type") == "q_style"][-1]
            enter_box = ctx.dom_port.get_element_by_id("tr-box")
            assert enter_box is not None

            show.value = False
            await asyncio.sleep(0.01)
            transport.deliver(
                {
                    "type": "q_style_res",
                    "req_id": stale_style_req["req_id"],
                    "style": {"transition-duration": "500ms", "display": "block"},
                }
            )
            await asyncio.sleep(0.01)
            raf_leave2 = [m for m in transport.sent_messages if m.get("type") == "raf2"][-1]
            transport.deliver({"type": "raf2_done", "req_id": raf_leave2["req_id"]})
            await asyncio.sleep(0.01)
            style_leave2 = [m for m in transport.sent_messages if m.get("type") == "q_style"][-1]
            transport.deliver(
                {
                    "type": "q_style_res",
                    "req_id": style_leave2["req_id"],
                    "style": {"transition-duration": "0s", "display": "block"},
                }
            )
            await asyncio.sleep(0.01)
            assert ctx.dom_port.get_element_by_id("tr-box") is None

            transport.deliver({"type": "media_ev", "prefers_dark": False, "prefers_reduced_motion": True})
            raf_count_before = len([m for m in transport.sent_messages if m.get("type") == "raf2"])
            show.value = True
            await asyncio.sleep(0.01)
            box_reduced = ctx.dom_port.get_element_by_id("tr-box")
            assert box_reduced is not None
            assert (box_reduced.getAttribute("class") or "") == ""
            show.value = False
            await asyncio.sleep(0.01)
            assert ctx.dom_port.get_element_by_id("tr-box") is None
            assert len([m for m in transport.sent_messages if m.get("type") == "raf2"]) == raf_count_before
    finally:
        ctx.dispose()


@pytest.mark.asyncio
async def test_remote_transition_explicit_duration_skips_q_style_and_times_out() -> None:
    show_signals: list[Signal[bool]] = []

    @define_component()
    def ExplicitDurationHost(context: ComponentContext[None]):
        sig = Signal(True)
        show_signals.append(sig)
        return html.DIV(
            {"id": "exp-host"},
            Transition(
                {"name": "slide", "duration": 30},
                lambda: html.DIV({"id": "exp-box"}, "Box") if sig.value else None,
            ),
        )

    app = WebComPyApp(root_component=ExplicitDurationHost)
    ssr_ctx = ServerRenderContext(app)
    ssr_html = await ssr_ctx.render_html(app_package_name="demo", dev_mode=True, prerender=True, wheel_filename="")
    head_snapshot, body_snapshot = _html_to_snapshot(ssr_html)
    ssr_ctx.dispose()

    transport = InMemoryRemoteTransport()
    ctx = WorkerAppRenderContext(
        app,
        transport,
        boot_payload={
            "type": "boot_app",
            "v": 1,
            "media": {"prefers_dark": False, "prefers_reduced_motion": False},
            "head_snapshot": head_snapshot,
            "body": body_snapshot,
            "location": {"pathname": "/", "search": "", "hash": "", "state": None},
        },
    )
    try:
        await ctx.render()
        show = show_signals[-1]
        with ctx._activate():
            show.value = False
            await asyncio.sleep(0.01)
            raf_msg = [m for m in transport.sent_messages if m.get("type") == "raf2"][-1]
            transport.deliver({"type": "raf2_done", "req_id": raf_msg["req_id"]})
            await asyncio.sleep(0.01)
            assert not [m for m in transport.sent_messages if m.get("type") == "q_style"]
            assert ctx.dom_port.get_element_by_id("exp-box") is not None
            await asyncio.sleep(0.06)
            assert ctx.dom_port.get_element_by_id("exp-box") is None
    finally:
        ctx.dispose()


@pytest.mark.asyncio
async def test_body_snapshot_inert_scripts_teleport_hydration_and_payload_loading() -> None:
    modal_signals: list[Signal[bool]] = []

    @define_component()
    def TeleportHost(context: ComponentContext[None]):
        sig = Signal(True)
        modal_signals.append(sig)
        return html.DIV(
            {"id": "tp-host"},
            html.P({}, "main"),
            Teleport(
                {"to": "body"},
                switch(
                    {"case": sig, "generator": lambda: html.DIV({"id": "teleported-modal"}, "Modal Body")}, default=None
                ),
            ),
        )

    app = WebComPyApp(root_component=TeleportHost)
    ssr_ctx = ServerRenderContext(app)
    ssr_html = await ssr_ctx.render_html(app_package_name="demo", dev_mode=True, prerender=True, wheel_filename="")
    head_snapshot, body_snapshot = _html_to_snapshot(ssr_html)
    ssr_ctx.dispose()

    hydration_json = serialize_payload(TransferPayload(signals={"root": {"prefill": "ok"}}))
    body_snapshot["children"].extend(
        [
            {
                "t": 1,
                "id": "s_data",
                "tag": "script",
                "attrs": {"id": "__webcompy_data__", "type": "application/json"},
                "children": [],
            },
            {
                "t": 1,
                "id": "s_manifest",
                "tag": "script",
                "attrs": {"id": "wc-manifest", "type": "application/json"},
                "children": [],
                "inert": True,
            },
            {
                "t": 1,
                "id": "s_mpy",
                "tag": "script",
                "attrs": {"type": "mpy"},
                "children": [],
                "inert": True,
            },
            {
                "t": 1,
                "id": "s_tpl",
                "tag": "template",
                "attrs": {"id": "host-tpl"},
                "children": [],
                "inert": True,
            },
        ]
    )

    transport = InMemoryRemoteTransport()
    ctx = WorkerAppRenderContext(
        app,
        transport,
        boot_payload={
            "type": "boot_app",
            "v": 1,
            "head_snapshot": head_snapshot,
            "body": body_snapshot,
            "hydration_data": hydration_json,
            "location": {"pathname": "/", "search": "", "hash": "", "state": None},
        },
    )
    try:
        await ctx.render()
        show_modal = modal_signals[-1]
        assert [m for m in transport.sent_messages if m.get("type") == "hydrated"] == [
            {"type": "hydrated", "mismatches": 0}
        ]

        mpy_script = ctx.dom_port.get_element_by_id("wc-manifest")
        tpl_node = ctx.dom_port.get_element_by_id("host-tpl")
        assert isinstance(mpy_script, RemoteDOMNode) and mpy_script._inert is True
        assert isinstance(tpl_node, RemoteDOMNode) and tpl_node._inert is True

        with pytest.raises(WebComPyException):
            mpy_script.remove()
        with pytest.raises(WebComPyException):
            mpy_script.setAttribute("data-x", "1")
        with pytest.raises(WebComPyException):
            mpy_script.removeAttribute("id")
        with pytest.raises(WebComPyException):
            mpy_script.textContent = "bad"
        with pytest.raises(WebComPyException):
            ctx.dom_port._body.removeChild(mpy_script)
        with pytest.raises(WebComPyException):
            ctx.dom_port._body.appendChild(tpl_node)
        with pytest.raises(WebComPyException):
            mpy_script.appendChild(ctx.dom_port.create_element("span"))
        with pytest.raises(WebComPyException):
            mpy_script.addEventListener("click", lambda _ev: None)
        with pytest.raises(WebComPyException):
            mpy_script.focus()
        with pytest.raises(WebComPyException):
            mpy_script.blur()
        with pytest.raises(WebComPyException):
            mpy_script.click()
        with pytest.raises(WebComPyException):
            mpy_script.scrollIntoView()
        with pytest.raises(WebComPyException):
            ctx.dom_port._body.textContent = "wipe"

        probe = ctx.dom_port.create_element("div")
        ctx.dom_port._body.insertBefore(probe, mpy_script)
        assert probe in ctx.dom_port._body._children
        probe.remove()

        modals = [c for c in ctx.dom_port._body._children if c.getAttribute("id") == "teleported-modal"]
        assert len(modals) == 1
        assert not any(
            c._node_type == 8 and "wc-teleport-block" in (c.textContent or "") for c in ctx.dom_port._body._children
        )
        assert mpy_script.parentNode is ctx.dom_port._body

        with ctx._activate():
            show_modal.value = False
            await asyncio.sleep(0.01)
        assert ctx.dom_port.get_element_by_id("teleported-modal") is None
        assert ctx.dom_port.get_element_by_id("wc-manifest") is mpy_script
    finally:
        ctx.dispose()


@pytest.mark.asyncio
async def test_remote_custom_element_port_predefined_define_front_bind_and_events() -> None:
    transport_unit = InMemoryRemoteTransport()
    dom_unit = RemoteDOMPort(transport_unit)
    ce_unit = RemoteCustomElementPort(
        dom_unit,
        predefined={"ext-el": None, "pre-card": ["tone"]},
    )
    with pytest.raises(WebComPyComponentException):
        ce_unit.ensure_defined("ext-el", (), "k1")
    with pytest.raises(WebComPyComponentException):
        ce_unit.ensure_defined("pre-card", ("size",), "k2")
    ce_unit.ensure_defined("pre-card", ("tone",), "k1")
    dom_unit.flush()
    assert not [op for op in transport_unit.applied_ops if op[0] == "ce_def"]
    ce_unit.dispose()
    dom_unit.dispose()

    lifecycle: list[tuple[str, Any]] = []
    show_signals: list[Signal[bool]] = []

    @define_component("ce-card", observed_attributes=("tone",))
    def CeCard(context: ComponentContext[Any]):
        tone = Computed(lambda: context.props.get("tone"))
        context.on_mounted(lambda: lifecycle.append(("mounted", context.props.get("tone"))))
        context.on_unmounted(lambda: lifecycle.append(("unmounted", None)))
        return create_element("span", {"class": "ce-inner"}, tone)

    @define_component()
    def CeHost(context: ComponentContext[None]):
        sig = Signal(True)
        show_signals.append(sig)
        return html.DIV(
            {"id": "ce-host"},
            switch({"case": sig, "generator": lambda: CeCard({"tone": "amber"})}, default=None),
        )

    app = WebComPyApp(root_component=CeHost)
    ssr_ctx = ServerRenderContext(app)
    ssr_html = await ssr_ctx.render_html(app_package_name="demo", dev_mode=True, prerender=True, wheel_filename="")
    head_snapshot, body_snapshot = _html_to_snapshot(ssr_html)
    ssr_ctx.dispose()

    lifecycle.clear()
    transport = InMemoryRemoteTransport()
    ctx = WorkerAppRenderContext(
        app,
        transport,
        boot_payload={
            "type": "boot_app",
            "v": 1,
            "defined_custom_elements": {},
            "head_snapshot": head_snapshot,
            "body": body_snapshot,
            "location": {"pathname": "/", "search": "", "hash": "", "state": None},
        },
    )
    try:
        await ctx.render()
        show_card = show_signals[-1]
        await asyncio.sleep(0.01)

        patch_msgs = [m for m in transport.sent_messages if m.get("type") == "patch"]
        assert patch_msgs
        first_batch = [line for line in patch_msgs[0]["jsonl"].split("\n") if line]
        assert '"ce_def"' in first_batch[0]

        bind_ops = [op for op in transport.applied_ops if op[0] == "ce_bind"]
        assert len(bind_ops) == 1
        card_nid, bid, obs = bind_ops[0][1], bind_ops[0][2], bind_ops[0][3]
        assert obs == ["tone"]

        assert [x for x in lifecycle if x[0] == "mounted"] == [("mounted", "amber")]

        transport.deliver({"type": "ce_ev", "bid": bid, "kind": "mount"})
        assert [x for x in lifecycle if x[0] == "mounted"] == [("mounted", "amber")]

        transport.applied_ops.clear()
        transport.deliver({"type": "ce_ev", "bid": bid, "kind": "attr", "name": "tone", "value": "emerald"})
        card_host = ctx.dom_port.get_element_by_id("ce-host")
        assert card_host is not None
        card_el = ctx.dom_port.query_selector("ce-card")
        assert card_el is not None
        assert card_el.getAttribute("tone") == "emerald"
        inner = ctx.dom_port.query_selector(".ce-inner")
        assert inner is not None
        assert inner.textContent == "emerald"
        assert not [op for op in transport.applied_ops if op[0] == "at" and op[2] == "tone"]

        with ctx._activate():
            ce_port = inject(CUSTOM_ELEMENT_PORT_KEY)
            card_node = ctx.dom_port._nodes[card_nid]
            assert ce_port.is_document_connected(card_node) is True
            transport.deliver({"type": "ce_ev", "bid": bid, "kind": "unmount"})
            assert ce_port.is_document_connected(card_node) is False
            await asyncio.sleep(0.01)
            assert ("unmounted", None) in lifecycle

            show_card.value = False
            await asyncio.sleep(0.01)
        assert ["ce_unbind", card_nid, bid] in transport.applied_ops
    finally:
        ctx.dispose()


@pytest.mark.asyncio
async def test_bounding_client_rect_across_ports_and_dom_node_ref() -> None:
    unbound = DomNodeRef()
    with pytest.raises(WebComPyException, match="not initialized"):
        await unbound.get_bounding_client_rect()

    ref = DomNodeRef()

    @define_component()
    def RectHost(context: ComponentContext[None]):
        return html.DIV({"id": "rect-box", ":ref": ref}, "Measure me")

    app = WebComPyApp(root_component=RectHost)
    ssr_ctx = ServerRenderContext(app)
    ssr_html = await ssr_ctx.render_html(app_package_name="demo", dev_mode=True, prerender=True, wheel_filename="")
    head_snapshot, body_snapshot = _html_to_snapshot(ssr_html)
    ssr_ctx.dispose()

    transport = InMemoryRemoteTransport()
    ctx = WorkerAppRenderContext(
        app,
        transport,
        boot_payload={
            "type": "boot_app",
            "v": 1,
            "head_snapshot": head_snapshot,
            "body": body_snapshot,
            "location": {"pathname": "/", "search": "", "hash": "", "state": None},
        },
    )
    try:
        await ctx.render()
        assert ref._node is not None
        with ctx._activate():
            ref._node.setAttribute("data-pending", "yes")
            task = asyncio.create_task(ref.get_bounding_client_rect())
            await asyncio.sleep(0)

            assert any(op[:3] == ["at", ref._node._id, "data-pending"] for op in transport.applied_ops)
            q_rect_msgs = [m for m in transport.sent_messages if m.get("type") == "q_rect"]
            assert len(q_rect_msgs) == 1
            transport.deliver(
                {
                    "type": "q_rect_res",
                    "req_id": q_rect_msgs[0]["req_id"],
                    "rect": {
                        "x": 12.5,
                        "y": 24.0,
                        "width": 120.0,
                        "height": 48.5,
                        "top": 24.0,
                        "right": 132.5,
                        "bottom": 72.5,
                        "left": 12.5,
                    },
                }
            )
            rect = await task
            assert rect == {
                "x": 12.5,
                "y": 24.0,
                "width": 120.0,
                "height": 48.5,
                "top": 24.0,
                "right": 132.5,
                "bottom": 72.5,
                "left": 12.5,
            }
    finally:
        ctx.dispose()

    with TestRenderer.render(RectHost) as res:
        fake_dom = res._scope.inject(DOM_PORT_KEY)
        assert isinstance(fake_dom, FakeBrowserDOMPort)
        node = res.find_by_attribute("id", "rect-box")
        assert node is not None
        fake_dom.set_bounding_client_rect(
            node,
            {
                "x": 1.0,
                "y": 2.0,
                "width": 30.0,
                "height": 40.0,
                "top": 2.0,
                "right": 31.0,
                "bottom": 42.0,
                "left": 1.0,
            },
        )
        fake_rect = await fake_dom.query_bounding_client_rect(node)
        assert fake_rect["width"] == 30.0

    browser_port = object.__new__(BrowserDOMPort)
    raw_node = SimpleNamespace(
        getBoundingClientRect=lambda: SimpleNamespace(
            x=3,
            y=4,
            width=50,
            height=60,
            top=4,
            right=53,
            bottom=64,
            left=3,
        )
    )
    assert await browser_port.query_bounding_client_rect(SimpleNamespace(_raw=raw_node)) == {  # type: ignore[arg-type]
        "x": 3.0,
        "y": 4.0,
        "width": 50.0,
        "height": 60.0,
        "top": 4.0,
        "right": 53.0,
        "bottom": 64.0,
        "left": 3.0,
    }

    server_dom = ServerDOMPort()
    server_div = server_dom.create_element("div")
    assert await server_dom.query_bounding_client_rect(server_div) == {
        "x": 0.0,
        "y": 0.0,
        "width": 0.0,
        "height": 0.0,
        "top": 0.0,
        "right": 0.0,
        "bottom": 0.0,
        "left": 0.0,
    }


@pytest.mark.asyncio
async def test_async_query_cancellation_cleans_up_pending_maps() -> None:
    transport = InMemoryRemoteTransport()
    dom_port = RemoteDOMPort(transport)
    transition_port = RemoteTransitionPort(dom_port, transport)
    host_port = RemoteHostPort(dom_port, transport)
    div = dom_port.create_element("div")

    style_task = asyncio.create_task(transition_port.resolve_computed_style(div))
    await asyncio.sleep(0)
    assert len(transition_port._style_queries) == 1
    style_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await style_task
    assert transition_port._style_queries == {}

    rect_task = asyncio.create_task(dom_port.query_bounding_client_rect(div))
    await asyncio.sleep(0)
    assert len(dom_port._rect_queries) == 1
    rect_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await rect_task
    assert dom_port._rect_queries == {}

    nav = host_port.create_js_global_getter("navigator")()
    clip_fut = nav.clipboard.writeText("cancelled-copy")
    assert len(host_port._pending_clipboard) == 1
    clip_fut.cancel()
    with pytest.raises(asyncio.CancelledError):
        await clip_fut
    await asyncio.sleep(0)
    assert host_port._pending_clipboard == {}

    transition_port.dispose()
    host_port.dispose()
    dom_port.dispose()


def test_remote_dom_dispatch_event_resets_cleared_file_input() -> None:
    transport = InMemoryRemoteTransport()
    dom_port = RemoteDOMPort(transport)
    input_node = dom_port.create_element("input")
    input_node.setAttribute("type", "file")
    observed: list[Any] = []
    input_node.addEventListener("change", lambda ev: observed.append(ev))
    dom_port.flush()

    hid = input_node._listeners[0].handler_id
    f1 = object()
    dom_port.dispatch_event(hid, input_node._id, {"type": "change", "files": [f1]})
    assert input_node.files == (f1,)
    assert observed[-1].target is input_node
    assert observed[-1].target.files == (f1,)
    assert observed[-1].files == (f1,)

    dom_port.dispatch_event(hid, input_node._id, {"type": "change", "files": []})
    assert input_node.files == ()
    assert observed[-1].target is input_node
    assert observed[-1].target.files == ()
    assert observed[-1].files == ()

    dom_port.dispose()


def test_remote_scroll_manager_updates_current_scroll_after_scroll_to() -> None:
    from webcompy.router._scroll import RemoteScrollManager

    transport = InMemoryRemoteTransport()
    dom_port = RemoteDOMPort(transport)
    mgr = RemoteScrollManager(dom_port, initial_scroll=(10, 400))
    mgr.on_push("/a", "/b")
    assert mgr._positions["/a"] == (10, 400)
    assert mgr._current_scroll == (0, 0)

    mgr.on_push("/b", "/c")
    assert mgr._positions["/b"] == (0, 0)

    mgr.on_pop("/c", "/a")
    assert mgr._current_scroll == (10, 400)

    dom_port.dispose()


def test_remote_transition_handle_raf2_done_flushes_dom_port() -> None:
    from webcompy.ports._remote._transition import RemoteTransitionPort

    transport = InMemoryRemoteTransport()
    dom_port = RemoteDOMPort(transport)
    body = dom_port.query_selector("body")
    assert body is not None
    box = dom_port.create_element("div")
    body.appendChild(box)
    dom_port.flush()

    tr = RemoteTransitionPort(dom_port, transport)
    transport.applied_ops.clear()
    tr.schedule_next_frame(lambda: body.removeChild(box))
    raf_msg = [m for m in transport.sent_messages if m.get("type") == "raf2"][-1]
    assert not any(op and op[0] == "rm" for op in transport.applied_ops)

    tr.handle_raf2_done(raf_msg["req_id"])
    assert any(op == ["rm", box._id] for op in transport.applied_ops)

    tr.dispose()
    dom_port.dispose()
