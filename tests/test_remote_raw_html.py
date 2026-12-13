"""Unit tests for structured RemoteDOMNode.innerHTML and RawHTMLElement worker hydration."""

from __future__ import annotations

import json
from typing import Any

import pytest

from tests.test_remote_advanced_ports import _html_to_snapshot
from webcompy.app._app import WebComPyApp
from webcompy.app._worker_context import WorkerAppRenderContext
from webcompy.components import ComponentContext, define_component
from webcompy.elements import html, raw_html
from webcompy.exception import WebComPyException
from webcompy.ports._remote._dom import RemoteDOMNode, RemoteDOMPort
from webcompy.ports._remote._transport import InMemoryRemoteTransport
from webcompy.signal import Signal
from webcompy_server import ServerRenderContext

_SVG_LIGHT = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24">'
    '<circle cx="12" cy="12" r="4"></circle><path d="M12 2v2"></path></svg>'
)
_SVG_DARK = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24">'
    '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"></path></svg>'
)


def _decoded_ops(transport: InMemoryRemoteTransport) -> list[list[object]]:
    ops: list[list[object]] = []
    for envelope in transport.sent_messages:
        if envelope.get("type") != "patch":
            continue
        for line in str(envelope.get("jsonl", "")).splitlines():
            if line:
                ops.append(json.loads(line))
    return ops


def test_remote_node_inner_html_parses_html_svg_and_round_trips() -> None:
    transport = InMemoryRemoteTransport()
    port = RemoteDOMPort(transport)
    wrapper: RemoteDOMNode = port.create_element("span")  # type: ignore[assignment]
    port._body.appendChild(wrapper)
    port.flush()
    transport.sent_messages.clear()

    wrapper.innerHTML = (
        '<br><p class="lead">Hi &amp; bye</p><!--note-->'
        '<svg viewBox="0 0 24 24"><linearGradient id="g"/><path d="M0 0h24"/></svg>'
    )
    port.flush()

    ops = _decoded_ops(transport)
    assert ops
    assert all(op[0] != "innerHTML" for op in ops)
    assert all(op[0] != "pr" or op[2] != "innerHTML" for op in ops)
    svg_node = wrapper._children[3]
    assert ["cr", svg_node._id, "svg", "svg"] in ops
    assert ["cr", svg_node._children[0]._id, "linearGradient", "svg"] in ops
    assert ["cr", svg_node._children[1]._id, "path", "svg"] in ops
    assert ["at", svg_node._id, "viewBox", "0 0 24 24"] in ops
    assert ["at", svg_node._children[1]._id, "d", "M0 0h24"] in ops

    assert wrapper.innerHTML == (
        '<br><p class="lead">Hi &amp; bye</p><!--note-->'
        '<svg viewBox="0 0 24 24"><linearGradient id="g"></linearGradient><path d="M0 0h24"></path></svg>'
    )


def test_remote_node_inner_html_foreignobject_switches_back_to_html_namespace() -> None:
    transport = InMemoryRemoteTransport()
    port = RemoteDOMPort(transport)
    wrapper: RemoteDOMNode = port.create_element("div")  # type: ignore[assignment]
    port._body.appendChild(wrapper)
    port.flush()
    transport.sent_messages.clear()

    wrapper.innerHTML = '<svg><foreignObject><div class="fo"><svg><rect/></svg></div></foreignObject></svg>'
    port.flush()

    ops = _decoded_ops(transport)
    cr_ops = [op for op in ops if op[0] == "cr"]
    tags_and_ns = [(op[2], op[3] if len(op) > 3 else None) for op in cr_ops]
    assert tags_and_ns == [
        ("svg", "svg"),
        ("foreignObject", "svg"),
        ("div", None),
        ("svg", "svg"),
        ("rect", "svg"),
    ]


def test_remote_node_inner_html_guards_inert_self_and_descendants() -> None:
    transport = InMemoryRemoteTransport()
    port = RemoteDOMPort(transport)
    port.load_snapshot(
        {
            "t": 1,
            "id": "mount",
            "tag": "div",
            "attrs": {"id": "webcompy-app"},
            "children": [
                {"t": 1, "id": "s-script", "tag": "script", "attrs": {}, "children": [], "inert": True},
            ],
        }
    )
    script_node = port._nodes["s-script"]
    mount = port._nodes["mount"]
    with pytest.raises(WebComPyException, match="inert"):
        script_node.innerHTML = "<p>nope</p>"
    with pytest.raises(WebComPyException, match="inert"):
        mount.innerHTML = "<p>wipe</p>"


@pytest.mark.asyncio
async def test_raw_html_element_hydrates_svg_without_mismatch_and_updates_via_structured_ops() -> None:
    icon_holder: list[Signal[str]] = []

    @define_component()
    def ToggleBtn(_ctx: ComponentContext[None]):
        sig = Signal(_SVG_LIGHT)
        icon_holder.append(sig)
        return html.BUTTON({"id": "theme-btn"}, raw_html(sig, wrapper="span"))

    ssr_app = WebComPyApp(root_component=ToggleBtn)
    ssr_ctx = ServerRenderContext(ssr_app, path="/")
    ssr_html = await ssr_ctx.render_html(app_package_name="demo", dev_mode=True, prerender=True, wheel_filename="")
    head_snapshot, body_snapshot = _html_to_snapshot(ssr_html)
    ssr_ctx.dispose()

    app = WebComPyApp(root_component=ToggleBtn)
    boot_payload: dict[str, Any] = {
        "type": "boot_app",
        "v": 1,
        "cookie": "",
        "local_storage": {},
        "session_storage": {},
        "media": {"prefers_dark": False, "prefers_reduced_motion": False},
        "scroll": [0, 0],
        "head_snapshot": head_snapshot,
        "body": body_snapshot,
        "hydration_data": None,
        "location": {"pathname": "/", "search": "", "hash": "", "state": None},
    }
    transport = InMemoryRemoteTransport()
    ctx = WorkerAppRenderContext(app, transport, boot_payload=boot_payload)
    try:
        await ctx.render()
        assert len(ctx.hydration_report) == 0

        init_ops = _decoded_ops(transport)
        assert all(op[0] not in ("clr", "tx") for op in init_ops)

        btn = ctx.dom_port.get_element_by_id("theme-btn")
        assert isinstance(btn, RemoteDOMNode)
        wrap = next(ch for ch in btn._children if ch._node_type == 1 and ch._tag == "span")
        assert len(wrap._children) == 1
        assert wrap._children[0]._tag == "svg"
        assert wrap._children[0]._namespace == "svg"

        transport.sent_messages.clear()
        with ctx._activate():
            icon_holder[-1].value = _SVG_DARK
            ctx.dom_port.flush()

        ops = _decoded_ops(transport)
        assert ["clr", wrap._id] in ops
        assert any(op[0] == "cr" and op[2] == "svg" and len(op) >= 4 and op[3] == "svg" for op in ops)
        assert any(op[0] == "cr" and op[2] == "path" and len(op) >= 4 and op[3] == "svg" for op in ops)
        assert all(op[0] != "innerHTML" for op in ops)
        assert all(op[0] != "tx" or op[1] != wrap._id for op in ops)
        assert len(wrap._children) == 1
        assert wrap._children[0]._children[0]._tag == "path"
        assert wrap._children[0]._children[0]._attrs["d"] == "M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"
    finally:
        ctx.dispose()


def test_convert_js_value_converts_jsnull_sentinels_to_none() -> None:
    from webcompy.ports._remote._transport import _convert_js_value

    class JsNull:
        pass

    class _StrJsNull:
        def __str__(self) -> str:
            return "jsnull"

    converted = _convert_js_value(
        {
            "kind": "attr",
            "value": JsNull(),
            "literal": "jsnull",
            "nested": [_StrJsNull(), "ok"],
        }
    )
    assert converted == {
        "kind": "attr",
        "value": None,
        "literal": "jsnull",
        "nested": [None, "ok"],
    }
