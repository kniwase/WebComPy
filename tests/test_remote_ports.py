"""Unit tests for RemoteDOMPort and companion worker/remote ports."""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest

from webcompy.components._libs import WebComPyComponentException
from webcompy.di import DIScope
from webcompy.di._keys import RESOURCE_DATA_KEY
from webcompy.exception import WebComPyException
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
    EVENT_FLAG_STOP_PROPAGATION,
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
from webcompy.ports._remote._worker import BrokeredWorkerConnection, BrokeredWorkerPort
from webcompy.ports._resource import ResourceNotFoundError
from webcompy.ports._worker import PeerChannelRequest, WorkerConnection, WorkerDescriptor, WorkerPort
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
    getter_default = host.create_js_global_getter("unknown_global", default="fallback")
    getter_doc = host.create_js_global_getter("document")
    getter_wrapped = host.create_js_global_getter("window", wrapper=lambda v: v is None)
    assert getter_default() == "fallback"
    assert getter_doc().activeElement is None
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


@dataclass(frozen=True)
class _WorkerDesc:
    name: str
    script: str
    entrypoint: str
    config: dict[str, Any] | None = None
    inherit_config: bool = True


class _FakeMemoryConnection(WorkerConnection):
    def __init__(self) -> None:
        self._ready = True
        self.closed = False
        self.sent: list[tuple[str, tuple[bytes, ...]]] = []
        self._on_msg: Callable[[str, tuple[bytes, ...]], None] | None = None
        self._on_err: Callable[[Exception], None] | None = None

    @property
    def ready(self) -> bool:
        return self._ready and not self.closed

    def send(self, payload: str, buffers: Sequence[bytes] = ()) -> None:
        self.sent.append((payload, tuple(buffers)))

    def on_message(self, callback: Callable[[str, tuple[bytes, ...]], None]) -> None:
        self._on_msg = callback

    def on_error(self, callback: Callable[[Exception], None]) -> None:
        self._on_err = callback

    def on_peer_request(self, handler: Callable[[PeerChannelRequest], None]) -> None:
        return None

    def on_peer_release(self, handler: Callable[[str], None]) -> None:
        return None

    def reject_peer_request(self, req_id: int, error: str) -> None:
        return None

    def emit_message(self, payload: str, buffers: tuple[bytes, ...] = ()) -> None:
        if self._on_msg is not None:
            self._on_msg(payload, buffers)

    def _close_sync(self) -> None:
        self.closed = True
        self._ready = False

    async def close(self) -> None:
        self._close_sync()


class _FakeHostWorkerPort(WorkerPort):
    def __init__(self) -> None:
        self.shared_conns: list[_FakeMemoryConnection] = []
        self.dedicated_conns: list[_FakeMemoryConnection] = []
        self.descriptors: list[tuple[bool, WorkerDescriptor]] = []

    async def spawn(self, worker: WorkerDescriptor) -> WorkerConnection:
        self.descriptors.append((True, worker))
        conn = _FakeMemoryConnection()
        self.shared_conns.append(conn)
        return conn

    async def _spawn_dedicated(self, worker: WorkerDescriptor) -> WorkerConnection:
        self.descriptors.append((False, worker))
        conn = _FakeMemoryConnection()
        self.dedicated_conns.append(conn)
        return conn


class _FakeJSMessagePort:
    def __init__(self) -> None:
        self.onmessage: Any = None
        self.onmessageerror: Any = None
        self.started = False
        self.closed = False
        self.posted: list[tuple[Any, Any]] = []

    def start(self) -> None:
        self.started = True

    def postMessage(self, msg: Any, transfer: Any = None) -> None:
        self.posted.append((msg, transfer))

    def close(self) -> None:
        self.closed = True


@pytest.mark.asyncio
async def test_brokered_worker_port_shared_and_dedicated_with_inmemory_broker() -> None:
    transport = InMemoryRemoteTransport()
    host_worker_port = _FakeHostWorkerPort()
    cleanup_broker = transport.attach_worker_broker(host_worker_port)
    brokered = BrokeredWorkerPort(transport)
    desc = _WorkerDesc(
        name="calc",
        script="calc.py",
        entrypoint="calc:CalcWorker",
        config={"packages": ["numpy"]},
        inherit_config=False,
    )

    shared_conn = await brokered.spawn(desc)
    assert shared_conn.ready is True
    assert host_worker_port.descriptors[-1][0] is True
    assert host_worker_port.descriptors[-1][1].name == "calc"

    received: list[tuple[str, tuple[bytes, ...]]] = []
    shared_conn.on_message(lambda payload, buffers: received.append((payload, buffers)))
    shared_conn.send("ping", (b"b1",))
    assert host_worker_port.shared_conns[0].sent == [("ping", (b"b1",))]
    host_worker_port.shared_conns[0].emit_message("pong", (b"b2",))
    assert received == [("pong", (b"b2",))]

    await shared_conn.close()
    assert [m for m in transport.sent_messages if m.get("type") == "wc_peer_release"] == []

    dedicated_conn = await brokered._spawn_dedicated(desc)
    assert host_worker_port.descriptors[-1][0] is False
    assert host_worker_port.dedicated_conns[0].closed is False

    await dedicated_conn.close()
    release_msgs = [m for m in transport.sent_messages if m.get("type") == "wc_peer_release"]
    assert len(release_msgs) == 1
    assert host_worker_port.dedicated_conns[0].closed is True

    brokered.close_sync()
    cleanup_broker()


@pytest.mark.asyncio
async def test_brokered_worker_port_browser_message_port_handshake_rpc_buffers_and_close() -> None:
    class _FakeUint8Array:
        def __init__(self, raw: bytes) -> None:
            self.buffer = self
            self.byteOffset = 0
            self.byteLength = len(raw)
            self._raw = raw

        @classmethod
        def new(cls, buf: Any) -> _FakeUint8Array:
            if isinstance(buf, _FakeUint8Array):
                return buf
            return cls(bytes(buf))

        def to_bytes(self) -> bytes:
            return self._raw

    js_mod = SimpleNamespace(
        Uint8Array=_FakeUint8Array,
        Object=SimpleNamespace(fromEntries=lambda d: dict(d)),
        undefined=object(),
    )

    def _to_js(value: Any, dict_converter: Any = None, **_kwargs: Any) -> Any:
        if dict_converter is not None and isinstance(value, dict):
            return dict_converter(value)
        return value

    proxies: list[Any] = []

    def _create_proxy(fn: Any) -> Any:
        proxy = SimpleNamespace(fn=fn, destroyed=False)

        def _destroy() -> None:
            proxy.destroyed = True

        proxy.destroy = _destroy
        proxies.append(proxy)
        return proxy

    transport = InMemoryRemoteTransport()
    brokered = BrokeredWorkerPort(transport, js_mod=js_mod, to_js=_to_js, create_proxy=_create_proxy)
    desc = _WorkerDesc(name="peer", script="peer.py", entrypoint="peer:Peer")
    fake_port = _FakeJSMessagePort()

    async def _deliver_ready_port() -> None:
        await asyncio.sleep(0)
        req_id = transport.sent_messages[-1]["req_id"]
        transport.deliver({"type": "wc_peer_ready", "req_id": req_id, "lease_id": "lease-js-1"}, fake_port)
        await asyncio.sleep(0)
        assert fake_port.started is True
        fake_port.onmessage.fn(SimpleNamespace(data={"type": "__webcompy_ready__"}))

    driver = asyncio.create_task(_deliver_ready_port())
    conn = await brokered._spawn_dedicated(desc)
    await driver
    assert isinstance(conn, BrokeredWorkerConnection)
    assert conn.ready is True

    messages: list[tuple[str, tuple[bytes, ...]]] = []
    errors: list[Exception] = []
    conn.on_message(lambda p, b: messages.append((p, b)))
    conn.on_error(lambda err: errors.append(err))

    fake_port.onmessage.fn(
        SimpleNamespace(
            data={
                "type": "wc_rpc",
                "payload": '{"id":1}',
                "buffers": [_FakeUint8Array(b"abc")],
            }
        )
    )
    assert messages == [('{"id":1}', (b"abc",))]

    conn.send('{"ok":true}', (b"xyz",))
    sent_msg, sent_transfer = fake_port.posted[-1]
    assert sent_msg["type"] == "wc_rpc"
    assert sent_msg["payload"] == '{"ok":true}'
    assert len(sent_transfer) == 1
    assert sent_transfer[0].to_bytes() == b"xyz"

    fake_port.onmessage.fn(SimpleNamespace(data={"type": "wc_error", "error": "boom"}))
    assert len(errors) == 1
    assert "boom" in str(errors[0])
    assert conn.ready is False

    await conn.close()
    assert fake_port.closed is True
    assert fake_port.posted[-1][0] == {"type": "wc_peer_close"}
    assert any(p.destroyed for p in proxies)
    assert transport.sent_messages[-1] == {"type": "wc_peer_release", "lease_id": "lease-js-1"}
    brokered.close_sync()


@pytest.mark.asyncio
async def test_brokered_worker_port_errors_cancellation_and_close_sync() -> None:
    transport = InMemoryRemoteTransport()
    brokered = BrokeredWorkerPort(transport)
    desc = _WorkerDesc(name="peer", script="peer.py", entrypoint="peer:Peer")

    async def _fail_with_error() -> None:
        await asyncio.sleep(0)
        req_id = transport.sent_messages[-1]["req_id"]
        transport.deliver({"type": "wc_peer_error", "req_id": req_id, "error": "spawn denied"})

    t1 = asyncio.create_task(_fail_with_error())
    with pytest.raises(WebComPyException, match="spawn denied"):
        await brokered.spawn(desc)
    await t1

    async def _deliver_missing_endpoint() -> None:
        await asyncio.sleep(0)
        req_id = transport.sent_messages[-1]["req_id"]
        transport.deliver({"type": "wc_peer_ready", "req_id": req_id, "lease_id": "lease-missing"}, None)

    t2 = asyncio.create_task(_deliver_missing_endpoint())
    with pytest.raises(WebComPyException, match="Missing endpoint"):
        await brokered.spawn(desc)
    await t2
    assert {"type": "wc_peer_release", "lease_id": "lease-missing"} in transport.sent_messages

    spawn_task = asyncio.create_task(brokered.spawn(desc))
    await asyncio.sleep(0)
    req_id = transport.sent_messages[-1]["req_id"]
    spawn_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await spawn_task

    late_port = _FakeJSMessagePort()
    transport.deliver({"type": "wc_peer_ready", "req_id": req_id, "lease_id": "lease-late"}, late_port)
    assert late_port.closed is True
    assert late_port.posted == [({"type": "wc_peer_close"}, None)]
    assert {"type": "wc_peer_release", "lease_id": "lease-late"} in transport.sent_messages

    pending_task = asyncio.create_task(brokered.spawn(desc))
    await asyncio.sleep(0)
    brokered.close_sync()
    with pytest.raises(WebComPyException, match="closed"):
        await pending_task
    with pytest.raises(WebComPyException, match="closed"):
        await brokered.spawn(desc)


@pytest.mark.asyncio
async def test_remote_history_sync_dom_replace_child_and_resource_edge_cases() -> None:
    transport = InMemoryRemoteTransport()
    dom = RemoteDOMPort(transport)
    body = dom.query_selector("body")
    assert body is not None

    parent = dom.create_element("div")
    old_child = dom.create_element("span")
    new_child = dom.create_element("b")
    old_clicks: list[Any] = []
    old_child.addEventListener(
        "click", old_clicks.append, {"capture": True, "preventDefault": True, "stopPropagation": True}
    )
    parent.appendChild(old_child)
    body.appendChild(parent)
    dom.flush()
    on_op = [op for op in transport.applied_ops if op[0] == "on"][-1]
    assert on_op[3] == (EVENT_FLAG_CAPTURE | EVENT_FLAG_PREVENT_DEFAULT | EVENT_FLAG_STOP_PROPAGATION)

    parent.replaceChild(new_child, old_child)
    dom.flush()
    assert list(parent.childNodes) == [new_child]
    assert any(op == ["rm", old_child._id] for op in transport.applied_ops)
    dom.dispatch_event(on_op[4], old_child._id, {"type": "click"})
    assert old_clicks == []

    # History push/replace syncs current_search() and history_state() as well as popstate
    hist = RemoteHistoryPort(
        dom,
        mode="history",
        base_url="app",
        location={"pathname": "/app/", "search": "", "hash": "", "state": None},
    )
    hist.push_url("/items?page=2", {"p": 2})
    assert hist.current_search() == "?page=2"
    assert hist.history_state() == {"p": 2}
    hist.replace_url("/items?page=3", {"p": 3})
    assert hist.current_search() == "?page=3"
    assert hist.history_state() == {"p": 3}
    hist.apply_popstate(pathname="/app/home", search="?q=ok", state={"back": True})
    assert hist.current_search() == "?q=ok"
    assert hist.history_state() == {"back": True}

    # ResourcePort error & preload handling
    scope = DIScope()
    fake_fetch = FakeFetchPort(responses={})
    with scope:
        scope.provide(FETCH_PORT_KEY, fake_fetch)
        scope.provide(RESOURCE_DATA_KEY, {})
        res_port = RemoteResourcePort("/sub/", resource_version="v1")
        with pytest.raises(ResourceNotFoundError):
            await res_port.load_text("../secret.txt")
        with pytest.raises(ResourceNotFoundError):
            await res_port.load_bytes("/abs.txt")
        with pytest.raises(ResourceNotFoundError):
            await res_port.load_bytes("missing.bin")
        await res_port.preload(["missing.bin", "good.txt"])


@pytest.mark.asyncio
async def test_brokered_worker_port_post_resolution_cancellation_releases_lease() -> None:
    transport = InMemoryRemoteTransport()
    brokered = BrokeredWorkerPort(transport)
    desc = _WorkerDesc(name="peer", script="peer.py", entrypoint="peer:Peer")

    task = asyncio.create_task(brokered.spawn(desc))
    await asyncio.sleep(0)
    req_id = transport.sent_messages[-1]["req_id"]

    resolved_port = _FakeJSMessagePort()
    # Resolve future and cancel task before it resumes -> must discard port & release lease
    transport.deliver({"type": "wc_peer_ready", "req_id": req_id, "lease_id": "lease-race"}, resolved_port)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert resolved_port.closed is True
    assert resolved_port.posted == [({"type": "wc_peer_close"}, None)]
    assert {"type": "wc_peer_release", "lease_id": "lease-race"} in transport.sent_messages
    brokered.close_sync()


def test_remote_dom_synthetic_split_text_and_event_timestamp() -> None:
    from webcompy.ports._remote._dom import RemoteDOMEvent

    transport = InMemoryRemoteTransport()
    dom = RemoteDOMPort(transport)
    dom.load_snapshot(
        {
            "t": 1,
            "id": "s1",
            "tag": "div",
            "attrs": {"id": "webcompy-app"},
            "children": [
                {"t": 1, "id": "s2", "tag": "p", "attrs": {}, "text": "hello world"},
            ],
        }
    )
    p = dom.query_selector("p")
    assert p is not None
    inline_text = p.childNodes[0]
    assert isinstance(inline_text, RemoteDOMNode)
    assert inline_text._synthetic is True

    trailing = inline_text.splitText(5)
    assert trailing._synthetic is True
    assert trailing._id not in dom._nodes
    assert inline_text.textContent == "hello"
    assert trailing.textContent == " world"

    trailing.textContent = " mutated"
    trailing.remove()
    dom.flush()
    assert transport.applied_ops == []

    # textContent assignment also produces synthetic text nodes whose split stays silent
    p.textContent = "abcdef"
    dom.flush()
    transport.applied_ops.clear()
    syn_child = p.childNodes[0]
    assert isinstance(syn_child, RemoteDOMNode)
    syn_tail = syn_child.splitText(3)
    assert syn_tail._synthetic is True
    assert syn_tail._id not in dom._nodes
    syn_tail.textContent = "xyz"
    syn_tail.remove()
    dom.flush()
    assert transport.applied_ops == []

    # Event timeStamp extraction from payload with bool/missing fallback
    captured_ts: list[int] = []
    p.addEventListener("click", lambda ev: captured_ts.append(ev.timeStamp))
    dom.flush()
    hid = transport.applied_ops[-1][4]
    dom.dispatch_event(hid, p._id, {"type": "click", "timeStamp": 4250.9})
    assert captured_ts == [4250]

    assert RemoteDOMEvent("click").timeStamp == 0
    assert RemoteDOMEvent("click", payload={"timeStamp": True}).timeStamp == 0
    assert RemoteDOMEvent("click", payload={"timeStamp": "bad"}).timeStamp == 0
    assert RemoteDOMEvent("click", payload={"timeStamp": 987}).timeStamp == 987


@pytest.mark.asyncio
async def test_dynamic_element_remove_propagates_remove_node_flag() -> None:
    from webcompy.app import WebComPyApp, WebComPyAppConfig, boot_worker_app
    from webcompy.components import ComponentContext, define_component
    from webcompy.elements import html, repeat
    from webcompy.router import Router, RouterView
    from webcompy.signal import use_reactive_list

    @define_component()
    def ListPage(_context: ComponentContext[None]):
        items = use_reactive_list(lambda: ["alpha", "beta"])
        return html.DIV(
            {"id": "box"},
            html.UL({}, repeat(items, lambda it: html.LI({}, it))),
        )

    @define_component()
    def OtherPage(_context: ComponentContext[None]):
        return html.DIV({"id": "other"}, "done")

    @define_component()
    def AppRoot(_context: ComponentContext[None]):
        return html.DIV({}, RouterView())

    router = Router(
        {"path": "/", "component": ListPage},
        {"path": "/other", "component": OtherPage},
        mode="history",
    )
    app = WebComPyApp(root_component=AppRoot, router=router, config=WebComPyAppConfig(hydrate=False))
    transport = InMemoryRemoteTransport()
    ctx = await boot_worker_app(
        app,
        transport,
        boot_payload={
            "type": "boot_app",
            "v": 1,
            "head_snapshot": [],
            "snapshot": {"t": 1, "id": "s1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []},
            "hydration_data": None,
            "cookie_header": "",
            "location": {"pathname": "/", "search": "", "hash": "", "state": None},
            "local_states": {},
        },
    )
    li_ids = [el._id for el in ctx.dom_port.query_selector_all("li")]
    assert len(li_ids) == 2

    transport.applied_ops.clear()
    router.__set_path__("/other", None)
    await asyncio.sleep(0.05)
    ctx.dom_port.flush()

    rm_ops = [op for op in transport.applied_ops if op and op[0] == "rm"]
    assert len(rm_ops) == 1
    assert all(op[1] not in li_ids for op in rm_ops)
    ctx.dispose()


def test_remote_dom_add_event_listener_honors_handler_stop_propagation_attribute() -> None:
    transport = InMemoryRemoteTransport()
    dom = RemoteDOMPort(transport)
    body = dom.query_selector("body")
    assert body is not None

    button = dom.create_element("button")

    def on_click(_event: Any) -> None:
        pass

    on_click.__webcompy_stop_propagation__ = True  # type: ignore[attr-defined]
    button.addEventListener("click", on_click)
    body.appendChild(button)
    dom.flush()

    on_ops = [op for op in transport.applied_ops if op and op[0] == "on"]
    assert len(on_ops) == 1
    assert on_ops[0][3] & EVENT_FLAG_STOP_PROPAGATION

    from webcompy.elements import html
    from webcompy.elements.types._element import _generate_event_handler
    from webcompy.ports import FFI_PORT_KEY
    from webcompy.ports._remote._ffi import WorkerFFIPort

    with DIScope() as scope:
        scope.provide(FFI_PORT_KEY, WorkerFFIPort())
        wrapped = _generate_event_handler(on_click, html.BUTTON({}))
    assert getattr(wrapped, "__webcompy_stop_propagation__", False) is True


def test_remote_dom_skips_redundant_reflected_prop_echo_on_input() -> None:
    transport = InMemoryRemoteTransport()
    dom = RemoteDOMPort(transport)
    body = dom.query_selector("body")
    assert body is not None

    inp = dom.create_element("input")
    seen: list[str] = []

    def on_input(ev: Any) -> None:
        val = ev.target.value
        seen.append(val)
        inp.value = val

    inp.addEventListener("input", on_input)
    body.appendChild(inp)
    dom.flush()
    hid = [op for op in transport.applied_ops if op and op[0] == "on"][-1][4]
    transport.applied_ops.clear()

    dom.dispatch_event(hid, inp._id, {"type": "input", "value": "worker"})
    assert seen == ["worker"]
    assert [op for op in transport.applied_ops if op and op[0] == "pr"] == []

    inp.value = ""
    dom.flush()
    prop_ops = [op for op in transport.applied_ops if op and op[0] == "pr"]
    assert prop_ops == [["pr", inp._id, "value", ""]]
