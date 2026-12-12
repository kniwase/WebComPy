"""Unit tests for RemoteDOMPort and companion worker/remote ports."""

from __future__ import annotations

import asyncio
import base64
from typing import Any

import pytest

from webcompy.components._libs import WebComPyComponentException
from webcompy.di import DIScope
from webcompy.di._keys import RESOURCE_DATA_KEY
from webcompy.ports import Response
from webcompy.ports._keys import FETCH_PORT_KEY
from webcompy.ports._remote._async_scheduler import WorkerAsyncSchedulerPort
from webcompy.ports._remote._custom_element import RemoteCustomElementPort
from webcompy.ports._remote._dom import RemoteDOMNode, RemoteDOMPort
from webcompy.ports._remote._ffi import WorkerFFIPort
from webcompy.ports._remote._history import RemoteHistoryPort
from webcompy.ports._remote._host import WorkerHostPort
from webcompy.ports._remote._protocol import (
    EVENT_FLAG_CAPTURE,
    EVENT_FLAG_PREVENT_DEFAULT,
    TARGET_DOCUMENT,
    TARGET_WINDOW,
)
from webcompy.ports._remote._stubs import (
    RemoteCookiePort,
    RemoteMediaQueryPort,
    RemoteResourcePort,
    RemoteTransitionPort,
)
from webcompy.ports._remote._transport import InMemoryRemoteTransport
from webcompy.ports._resource import ResourceNotFoundError
from webcompy_testing import FakeFetchPort


@pytest.mark.asyncio
async def test_remote_dom_port_snapshot_split_text_reflected_props_and_batching() -> None:
    transport = InMemoryRemoteTransport()
    dom = RemoteDOMPort(transport)
    dom.load_snapshot(
        {
            "t": 1,
            "id": "s1",
            "tag": "div",
            "attrs": {"id": "webcompy-app"},
            "children": [
                {
                    "t": 1,
                    "id": "s2",
                    "tag": "p",
                    "attrs": {},
                    "children": [{"t": 3, "id": "s3", "text": "Count😀: 0!"}],
                },
                {"t": 8, "id": "s4", "text": "hydration-comment"},
            ],
        },
        head_snapshot=[
            {
                "t": 1,
                "id": "sh1",
                "tag": "style",
                "attrs": {"data-webcompy-dynamic": "0", "data-webcompy-ssr-variant": "light"},
                "text": ":root { color-scheme: light; }",
            }
        ],
        hydration_data='{"version":1}',
    )

    assert transport.sent_messages == []
    app_el = dom.get_element_by_id("webcompy-app")
    assert app_el is not None
    assert app_el.__webcompy_prerendered_node__ is True
    assert dom.query_selector('style[data-webcompy-dynamic="0"]') is not None

    data_el = dom.get_element_by_id("__webcompy_data__")
    assert data_el is not None
    assert data_el.textContent == '{"version":1}'
    data_el.remove()
    dom.flush()
    assert transport.sent_messages == []

    p_el = dom.query_selector("#webcompy-app > p")
    assert p_el is not None
    text_node = p_el.childNodes[0]
    assert isinstance(text_node, RemoteDOMNode)
    utf16_prefix = len("Count😀: ".encode("utf-16-le", "surrogatepass")) // 2
    assert utf16_prefix == 9
    mid = text_node.splitText(utf16_prefix)
    tail = mid.splitText(1)
    assert [c.textContent for c in p_el.childNodes] == ["Count😀: ", "0", "!"]
    assert mid.__webcompy_prerendered_node__ is True

    with pytest.raises(IndexError):
        text_node.splitText(99)
    with pytest.raises(TypeError):
        p_el.splitText(0)  # type: ignore[operator]

    inp = dom.create_element("input")
    inp.setAttribute("type", "text")
    inp.value = "hello"
    inp.disabled = True
    assert inp.value == "hello"
    assert inp.disabled is True
    assert inp.checked is False
    inp.focus()
    inp.blur()
    inp.click()
    inp.scrollIntoView({"block": "nearest"})
    dom.set_title("Updated Title")
    app_el.appendChild(inp)

    await asyncio.sleep(0)
    assert len(transport.sent_messages) == 1
    assert transport.sent_messages[0]["batch_id"] == 1
    assert ["sp", "s3", mid._id, 9] in transport.applied_ops
    assert ["sp", mid._id, tail._id, 1] in transport.applied_ops
    assert ["pr", inp._id, "value", "hello"] in transport.applied_ops
    assert ["pr", inp._id, "disabled", True] in transport.applied_ops
    assert ["call", inp._id, "focus", []] in transport.applied_ops
    assert ["call", inp._id, "scrollIntoView", [{"block": "nearest"}]] in transport.applied_ops
    assert ["title", "Updated Title"] in transport.applied_ops
    assert ["ins", "s1", inp._id, None] in transport.applied_ops
    dom.dispose()


def test_remote_dom_listeners_routerlink_flags_dispatch_and_moves() -> None:
    transport = InMemoryRemoteTransport()
    dom = RemoteDOMPort(transport)
    assert dom._create_static_element("div", {}, static_spec=None) is None

    container = dom.create_element("div")
    link = dom.create_element("a")
    link.setAttribute("webcompy-routerlink", "true")
    clicks: list[Any] = []
    link.addEventListener("click", clicks.append, False)

    inp = dom.create_element("input")
    inputs: list[tuple[Any, Any]] = []

    def on_inp(ev: Any) -> None:
        inputs.append((ev.target.value, ev.target.checked))

    inp.addEventListener("input", on_inp, False)

    doc_keys: list[str] = []
    unsub_doc = dom.add_document_event_listener("click", lambda ev: doc_keys.append(ev.type), capture=True)

    container.appendChild(link)
    container.appendChild(inp)
    dom._body.appendChild(container)
    dom.flush()

    on_ops = [op for op in transport.applied_ops if op[0] == "on"]
    assert on_ops[0][1:] == [link._id, "click", EVENT_FLAG_PREVENT_DEFAULT, "h1", []]
    assert on_ops[1][1:] == [inp._id, "input", 0, "h2", ["value", "checked"]]
    assert on_ops[2][1:] == [TARGET_DOCUMENT, "click", EVENT_FLAG_CAPTURE, "h3", []]

    batch_before = len(transport.sent_messages)
    dom.dispatch_event("h2", inp._id, {"type": "input", "value": "alice", "checked": False})
    assert inputs == [("alice", False)]
    assert inp.value == "alice"
    assert len(transport.sent_messages) == batch_before

    parent_log: list[str] = []
    container.addEventListener("custom", lambda ev: parent_log.append(f"bubble:{ev.target is link}"))
    ev = dom.create_event("custom", bubbles=True, cancelable=True)
    link.addEventListener("custom", lambda e: (parent_log.append("target"), e.preventDefault()))
    assert link.dispatchEvent(ev) is False
    assert parent_log == ["target", "bubble:True"]

    container.insertBefore(inp, link)
    assert [c._id for c in container.childNodes] == [inp._id, link._id]
    inp.removeEventListener("input", on_inp, False)
    unsub_doc()
    container.textContent = ""
    dom.flush()
    assert ["clr", container._id] in transport.applied_ops
    assert ["off", inp._id, "input", "h2"] in transport.applied_ops
    assert any(op == ["off", TARGET_DOCUMENT, "click", "h3"] for op in transport.applied_ops)
    assert "h1" not in dom._listeners_by_hid
    assert "h5" not in dom._listeners_by_hid
    dom.dispose()


def test_remote_history_custom_element_host_ffi_and_stubs() -> None:
    transport = InMemoryRemoteTransport()
    dom = RemoteDOMPort(transport)

    hist = RemoteHistoryPort(
        dom,
        mode="history",
        base_url="app",
        location={"pathname": "/app/docs", "search": "?q=1", "state": {"tab": "api"}},
    )
    assert hist.value == "/docs/?q=1"
    assert hist.current_search() == "?q=1"
    assert hist.history_state() == {"tab": "api"}

    pop_seen: list[tuple[str, Any]] = []
    pop_flags: list[bool] = []
    hist.set_navigation_callback(lambda p, st: (pop_seen.append((p, st)), pop_flags.append(hist._is_pop_dispatch)))

    class _ScrollSpy:
        def __init__(self) -> None:
            self.pushes: list[tuple[str, str]] = []
            self.pops: list[tuple[str, str]] = []

        def on_push(self, a: str, b: str) -> None:
            self.pushes.append((a, b))

        def on_pop(self, a: str, b: str) -> None:
            self.pops.append((a, b))

    scroll = _ScrollSpy()
    hist.set_scroll_manager(scroll)
    hist.push_url("/guide", {"page": 2})
    hist.replace_url("/guide", {"non_serial": object()})
    hist.apply_popstate(pathname="/app/about", search="", state={"back": True})
    dom.flush()

    assert ["nav", "push", "/app/guide/", {"page": 2}] in transport.applied_ops
    assert ["nav", "replace", "/app/guide/", None] in transport.applied_ops
    assert pop_seen == [("/about/", {"back": True})]
    assert pop_flags == [True]
    assert scroll.pops == [("/docs/?q=1", "/about/")]

    ce = RemoteCustomElementPort(dom)
    ce.ensure_defined("x-card", ("tone",), "k1")
    ce.ensure_defined("x-card", ("tone",), "k1")
    with pytest.raises(WebComPyComponentException):
        ce.ensure_defined("x-card", ("tone",), "k2")

    wrapper = dom.create_element("x-card")
    holder = dom.create_element("section")
    events: list[tuple[str, Any]] = []
    binding = ce.bind(
        wrapper,
        observed_attributes=("tone",),
        on_connected=lambda: events.append(("conn", None)),
        on_disconnected=lambda: events.append(("disc", None)),
        on_attribute_changed=lambda k, v: events.append(("attr", (k, v))),
    )
    assert ce.is_document_connected(wrapper) is False
    dom._body.appendChild(holder)
    holder.appendChild(wrapper)
    assert ce.is_document_connected(wrapper) is True
    holder2 = dom.create_element("aside")
    dom._body.appendChild(holder2)
    holder2.appendChild(wrapper)
    wrapper.setAttribute("tone", "dark")
    wrapper.remove()
    assert events == [("conn", None), ("attr", ("tone", "dark")), ("disc", None)]
    binding.dispose()

    host = WorkerHostPort(dom)
    ran: list[str] = []
    host.schedule_macro_task(lambda: ran.append("macro"))
    assert ran == ["macro"]
    getter_default = host.create_js_global_getter("document", default="fallback")
    getter_wrapped = host.create_js_global_getter("window", wrapper=lambda v: v is None)
    assert getter_default() == "fallback"
    assert getter_wrapped() is True
    unsub_win = host.add_window_event_listener("resize", lambda ev: ran.append(ev.type))
    dom.flush()
    assert any(op[1:3] == [TARGET_WINDOW, "resize"] for op in transport.applied_ops if op[0] == "on")
    unsub_win()

    ffi = WorkerFFIPort()
    fn = lambda x: x
    assert ffi.create_proxy(fn) is fn
    assert ffi.is_none(None) is True
    assert ffi.is_none(0) is False
    d = {"a": 1}
    ffi.assign(d, {"b": 2})
    assert d == {"a": 1, "b": 2}

    cookies = RemoteCookiePort("webcompy-theme=dark; foo=bar")
    assert cookies.get("webcompy-theme") == "dark"
    cookies.set("session", "abc")
    assert cookies.get_all()["session"] == "abc"
    cookies.delete("foo")
    assert cookies.get("foo") is None

    mq = RemoteMediaQueryPort(dark=True, reduced_motion=True)
    assert mq.prefers_dark() is True
    assert mq.prefers_reduced_motion() is True

    tr = RemoteTransitionPort()
    assert tr.enabled is False
    assert tr.get_computed_style(wrapper).get_property_value("transition-duration") == ""
    dom.dispose()


@pytest.mark.asyncio
async def test_worker_async_scheduler_and_remote_resource_port() -> None:
    scheduler = WorkerAsyncSchedulerPort()
    bg_stopped = asyncio.Event()
    render_done = False

    async def _pump() -> None:
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            bg_stopped.set()
            raise

    async def _render() -> None:
        nonlocal render_done
        await asyncio.sleep(0.01)
        render_done = True

    bg_task = scheduler.schedule(_pump(), render=False)
    scheduler.schedule(_render(), render=True)
    await asyncio.wait_for(scheduler.await_pending(only_render=True), timeout=1.0)
    assert render_done is True
    assert not bg_task.done()
    bg_task.cancel()
    await bg_stopped.wait()

    fetch_port = FakeFetchPort(
        responses={
            ("GET", "/_webcompy-resource/msg.txt?v=v2"): Response(
                text="from-fetch",
                content=b"from-fetch",
                headers={},
                status_code=200,
                status_text="OK",
                ok=True,
            )
        }
    )
    payload = {"embedded.bin": base64.b64encode(b"\x01\x02").decode("ascii")}
    scope = DIScope({RESOURCE_DATA_KEY: payload, FETCH_PORT_KEY: fetch_port})
    with scope:
        res = RemoteResourcePort("", resource_version="v2")
        assert await res.load_bytes("embedded.bin") == b"\x01\x02"
        assert await res.load_text("msg.txt") == "from-fetch"
        with pytest.raises(ResourceNotFoundError):
            await res.load_text("../secret.txt")
    scope.dispose()
