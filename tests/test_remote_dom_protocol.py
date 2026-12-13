"""Unit tests for UI IR / JSONL v1 protocol, transports, and CSS selector matcher."""

from __future__ import annotations

import types
from dataclasses import dataclass
from typing import Any

import pytest

from webcompy.exception import WebComPyException
from webcompy.ports._dom import DOMNodeList
from webcompy.ports._remote._protocol import (
    EVENT_FLAG_AT_TARGET_ONLY,
    EVENT_FLAG_CAPTURE,
    EVENT_FLAG_PREVENT_DEFAULT,
    EVENT_FLAG_STOP_PROPAGATION,
    IMPERATIVE_METHODS,
    PROTOCOL_VERSION,
    REFLECTED_PROPS,
    RESERVED_TARGET_IDS,
    TARGET_BODY,
    TARGET_DOCUMENT,
    TARGET_HEAD,
    TARGET_WINDOW,
    VALID_OPCODES,
    RemoteDOMError,
    decode_patch_jsonl,
    encode_patch_jsonl,
    make_clipboard_write_message,
    make_download_message,
    make_patch_message,
    make_q_rect_message,
    make_q_style_message,
    make_raf2_message,
    make_storage_listen_message,
    op_add_listener,
    op_call,
    op_ce_bind,
    op_ce_define,
    op_ce_unbind,
    op_clear,
    op_cookie_set,
    op_create_comment,
    op_create_element,
    op_create_text,
    op_insert,
    op_nav,
    op_remove,
    op_remove_listener,
    op_scroll_mode,
    op_scroll_to,
    op_set_attr,
    op_set_prop,
    op_set_text,
    op_split_text,
    op_storage_remove,
    op_storage_set,
    op_title,
    parse_dom_error,
)
from webcompy.ports._remote._selector import parse_selector, resolve_all, resolve_first
from webcompy.ports._remote._transport import (
    InMemoryRemoteTransport,
    MessagePortRemoteTransport,
)
from webcompy.rpc import Procedure
from webcompy.worker import WebWorker
from webcompy_testing import InProcessWorkerPort


class _StubNode:
    def __init__(self, tag: str, attrs: dict[str, str] | None = None, *, node_type: int = 1) -> None:
        self._node_type = node_type
        self._node_name = tag.upper() if node_type == 1 else tag
        self._attrs = dict(attrs or {})
        self._children: list[_StubNode] = []
        self._parent: _StubNode | None = None

    @property
    def nodeType(self) -> int:
        return self._node_type

    @property
    def nodeName(self) -> str:
        return self._node_name

    @property
    def parentNode(self) -> Any:
        return self._parent

    @property
    def childNodes(self) -> DOMNodeList:
        return DOMNodeList(self._children)  # type: ignore[arg-type]

    def getAttribute(self, name: str) -> str | None:
        return self._attrs.get(name)

    def hasAttribute(self, name: str) -> bool:
        return name in self._attrs

    def appendChild(self, child: _StubNode) -> _StubNode:
        child._parent = self
        self._children.append(child)
        return child


def test_protocol_constants_and_opcode_builders_roundtrip() -> None:
    assert PROTOCOL_VERSION == 1
    assert {TARGET_HEAD, TARGET_BODY, TARGET_DOCUMENT, TARGET_WINDOW} == RESERVED_TARGET_IDS
    assert EVENT_FLAG_PREVENT_DEFAULT == 1
    assert EVENT_FLAG_STOP_PROPAGATION == 2
    assert EVENT_FLAG_CAPTURE == 4
    assert EVENT_FLAG_AT_TARGET_ONLY == 8
    assert "innerHTML" not in VALID_OPCODES
    assert {"value", "checked", "disabled", "selected", "indeterminate", "selectedIndex"} == REFLECTED_PROPS
    assert {"focus", "blur", "click", "scrollIntoView"} == IMPERATIVE_METHODS

    ops = [
        op_create_element("w1", "div"),
        op_create_text("w2", "hello world"),
        op_create_comment("w3", "marker"),
        op_split_text("w2", "w4", 5),
        op_insert(TARGET_BODY, "w1", None),
        op_insert("w1", "w2", None),
        op_insert("w1", "w4", None),
        op_set_attr("w1", "class", "card"),
        op_set_attr("w1", "data-tmp", None),
        op_set_prop("w1", "value", "abc"),
        op_set_text("w2", "hi"),
        op_add_listener("w1", "click", EVENT_FLAG_PREVENT_DEFAULT | EVENT_FLAG_CAPTURE, "h1", ["value"]),
        op_remove_listener("w1", "click", "h1"),
        op_call("w1", "focus"),
        op_clear("w1"),
        op_remove("w3"),
        op_title("My Page"),
        op_nav("push", "/docs/", {"step": 1}),
        op_nav("replace", "/next/", None),
        op_cookie_set("theme=dark; path=/"),
        op_storage_set("local", "k", '"v"'),
        op_storage_remove("session", "draft"),
        op_scroll_mode("manual"),
        op_scroll_to(10, 250, 3, 2),
        op_ce_define("my-card", ["tone", "label"]),
        op_ce_bind("w1", 5, ["tone", "label"]),
        op_ce_unbind("w1", 5),
    ]
    assert {op[0] for op in ops} == VALID_OPCODES
    msg = make_patch_message(7, ops)
    assert msg["type"] == "patch"
    assert msg["batch_id"] == 7
    decoded = decode_patch_jsonl(msg["jsonl"])
    assert decoded == ops

    assert make_storage_listen_message(True) == {"type": "storage_listen", "enabled": True}
    assert make_clipboard_write_message(42, "hello") == {"type": "clipboard_write", "req_id": 42, "text": "hello"}
    assert make_raf2_message(3) == {"type": "raf2", "req_id": 3}
    assert make_q_style_message(4, "w1") == {"type": "q_style", "req_id": 4, "nid": "w1"}
    assert make_q_rect_message(5, "w1") == {"type": "q_rect", "req_id": 5, "nid": "w1"}
    buf_sentinel = object()
    assert make_download_message("out.bin", "application/octet-stream", buf_sentinel) == {
        "type": "download",
        "filename": "out.bin",
        "mime_type": "application/octet-stream",
        "buffer": buf_sentinel,
    }
    with pytest.raises(ValueError, match="Unsupported storage area"):
        op_storage_set("indexeddb", "k", "v")
    with pytest.raises(ValueError, match="Unsupported storage area"):
        op_storage_remove("indexeddb", "k")
    with pytest.raises(ValueError, match="Unsupported scroll mode"):
        op_scroll_mode("auto")


def test_protocol_rejects_disallowed_opcodes_props_methods_and_malformed_jsonl() -> None:
    with pytest.raises(ValueError, match="Unsupported UI IR opcode"):
        encode_patch_jsonl([["innerHTML", "w1", "<script>alert(1)</script>"]])
    with pytest.raises(ValueError, match="Unsupported UI IR opcode"):
        decode_patch_jsonl('["innerHTML","w1","<b>x</b>"]')
    with pytest.raises(ValueError, match="cannot be empty"):
        encode_patch_jsonl([[]])
    with pytest.raises(ValueError, match="non-empty list"):
        decode_patch_jsonl("{}")
    with pytest.raises(ValueError, match="Malformed UI IR JSONL"):
        decode_patch_jsonl("{not-json")
    with pytest.raises(ValueError, match="Unsupported reflected property"):
        op_set_prop("w1", "innerHTML", "<b>x</b>")
    with pytest.raises(ValueError, match="Unsupported imperative method"):
        op_call("w1", "eval")
    with pytest.raises(ValueError, match="Unsupported navigation action"):
        op_nav("reload", "/")

    err = parse_dom_error(
        {
            "type": "dom_err",
            "batch_id": 2,
            "op_index": 0,
            "op": "cr",
            "name": "SecurityError",
            "message": "Blocked tag: script",
        }
    )
    assert err == RemoteDOMError(
        batch_id=2,
        op_index=0,
        op="cr",
        name="SecurityError",
        message="Blocked tag: script",
    )


def test_in_memory_and_message_port_remote_transports() -> None:
    transport = InMemoryRemoteTransport()
    seen: list[tuple[dict[str, Any], Any]] = []
    unsub = transport.on_control(lambda msg, tr: seen.append((msg, tr)))
    transport.deliver({"type": "ev", "hid": "h1"}, "ep1")
    assert seen == [({"type": "ev", "hid": "h1"}, "ep1")]
    unsub()
    unsub()
    transport.deliver({"type": "ev", "hid": "h2"}, None)
    assert len(seen) == 1

    msg = make_patch_message(1, [op_create_element("w1", "div"), op_title("Hi")])
    transport.send_control(msg)
    assert transport.sent_messages == [msg]
    assert transport.applied_ops == [["cr", "w1", "div"], ["title", "Hi"]]
    transport.close()
    with pytest.raises(WebComPyException, match="closed"):
        transport.send_control({"type": "hydrated", "mismatches": 0})

    class _FakeJsProxy:
        def __init__(self, fn: Any) -> None:
            self.fn = fn
            self.destroyed = False

        def __call__(self, *args: Any, **kwargs: Any) -> Any:
            return self.fn(*args, **kwargs)

        def destroy(self) -> None:
            self.destroyed = True

    class _FakePort:
        def __init__(self) -> None:
            self.onmessage: Any = None
            self.started = False
            self.closed = False
            self.posted: list[Any] = []
            self.posted_transfers: list[Any] = []

        def start(self) -> None:
            self.started = True

        def close(self) -> None:
            self.closed = True

        def postMessage(self, data: Any, transfer: Any = None) -> None:
            self.posted.append(data)
            if transfer is not None:
                self.posted_transfers.append(transfer)

    class _FakePyVal:
        def __init__(self, value: Any) -> None:
            self._value = value

        def to_py(self) -> Any:
            return self._value

    port = _FakePort()
    proxies: list[_FakeJsProxy] = []
    fake_js = types.SimpleNamespace(Object=types.SimpleNamespace(fromEntries=dict))

    def _create_proxy(fn: Any) -> _FakeJsProxy:
        p = _FakeJsProxy(fn)
        proxies.append(p)
        return p

    def _to_js(val: Any, dict_converter: Any = None) -> Any:
        return dict_converter(val.items()) if dict_converter and isinstance(val, dict) else val

    mp_transport = MessagePortRemoteTransport(port, js_mod=fake_js, to_js=_to_js, create_proxy=_create_proxy)
    assert port.started is True
    received: list[tuple[dict[str, Any], Any]] = []
    mp_unsub = mp_transport.on_control(lambda m, tr: received.append((m, tr)))
    port.onmessage(types.SimpleNamespace(data=_FakePyVal({"type": "wc_peer_ready", "req_id": 1}), ports=["peer-port"]))
    assert received == [({"type": "wc_peer_ready", "req_id": 1}, "peer-port")]

    raw_file = types.SimpleNamespace(name="report.csv", size=12)
    port.onmessage(
        types.SimpleNamespace(
            data=types.SimpleNamespace(
                ev=types.SimpleNamespace(files=[raw_file]),
                to_py=lambda: {"type": "ev", "hid": "h9", "ev": {"files": [{"broken": True}], "has_files": True}},
            ),
            ports=[],
        )
    )
    assert received[-1][0]["ev"]["files"] == (raw_file,)
    assert received[-1][0]["ev"]["files"][0] is raw_file
    assert received[-1][0]["ev"]["has_files"] is True
    mp_unsub()
    mp_transport.send_control({"type": "hydrated", "mismatches": 0})
    assert port.posted == [{"type": "hydrated", "mismatches": 0}]

    ab_sentinel = object()
    mp_transport.send_control(
        make_download_message("out.bin", "application/octet-stream", ab_sentinel), transfer=[ab_sentinel]
    )
    assert port.posted[-1]["buffer"] is ab_sentinel
    assert port.posted_transfers == [[ab_sentinel]]

    mp_transport.close()
    assert port.closed is True
    assert proxies[0].destroyed is True
    with pytest.raises(WebComPyException, match="closed"):
        mp_transport.send_control({"type": "hydrated", "mismatches": 0})


@dataclass
class _AddParams:
    a: int
    b: int


@pytest.mark.asyncio
async def test_in_memory_transport_attach_worker_broker() -> None:
    calc_proc = Procedure("calc.add", _AddParams, int)
    calc_worker = WebWorker("calc")

    @calc_worker.bind(calc_proc)
    async def _add(params: _AddParams) -> int:
        return params.a + params.b

    port = InProcessWorkerPort()
    port.register(calc_worker)
    transport = InMemoryRemoteTransport()
    delivered: list[tuple[dict[str, Any], Any]] = []
    transport.on_control(lambda msg, tr: delivered.append((msg, tr)))
    cleanup = transport.attach_worker_broker(port)

    transport.send_control({"type": "wc_peer_request", "req_id": 10, "target": "calc", "shared": False})
    import asyncio

    await asyncio.sleep(0.02)
    assert len(delivered) == 1
    msg, conn = delivered[0]
    assert msg["type"] == "wc_peer_ready"
    assert msg["req_id"] == 10
    assert msg["lease_id"] is not None
    assert conn.ready is True

    transport.send_control({"type": "wc_peer_release", "lease_id": msg["lease_id"]})
    assert conn.ready is False
    cleanup()


def test_selector_supports_core_subset_and_rejects_invalid_syntax() -> None:
    doc = _StubNode("#document", node_type=9)
    head = doc.appendChild(_StubNode("head"))
    dyn_style = head.appendChild(_StubNode("style", {"data-webcompy-dynamic": "0"}))
    cid_style = head.appendChild(_StubNode("style", {"data-webcompy-cid": "c-1"}))
    meta = head.appendChild(_StubNode("meta", {"name": "webcompy-resource-version", "content": "v1"}))

    body = doc.appendChild(_StubNode("body"))
    body.appendChild(_StubNode("#text", node_type=3))
    app_div = body.appendChild(_StubNode("div", {"id": "webcompy-app"}))
    loading = app_div.appendChild(_StubNode("div", {"id": "webcompy-loading", "class": "loader wc-active"}))
    menu = app_div.appendChild(_StubNode("ul", {"class": "menu open"}))
    item1 = menu.appendChild(_StubNode("li", {"role": "menuitem", "data-tag": "a,b"}))
    item2 = menu.appendChild(_StubNode("li", {"role": "menuitem", "class": "secondary"}))

    assert resolve_first(doc, "head") is head  # type: ignore[arg-type]
    assert resolve_first(doc, 'style[data-webcompy-dynamic="0"]') is dyn_style  # type: ignore[arg-type]
    assert resolve_first(doc, "style[data-webcompy-cid='c-1']") is cid_style  # type: ignore[arg-type]
    assert resolve_first(doc, 'meta[name="webcompy-resource-version"]') is meta  # type: ignore[arg-type]
    assert resolve_first(doc, "#webcompy-app > #webcompy-loading") is loading  # type: ignore[arg-type]
    assert resolve_first(doc, "div.loader.wc-active") is loading  # type: ignore[arg-type]
    assert resolve_first(doc, '[data-tag="a,b"]') is item1  # type: ignore[arg-type]
    assert resolve_all(doc, '[role="menuitem"]') == [item1, item2]  # type: ignore[arg-type]
    assert resolve_all(doc, '[role="menuitem"], meta[content=v1]') == [meta, item1, item2]  # type: ignore[arg-type]
    assert resolve_all(menu, "*") == [item1, item2]  # type: ignore[arg-type]
    assert resolve_first(doc, "HEAD > META") is meta  # type: ignore[arg-type]
    assert resolve_first(doc, "#webcompy-app#other-id") is None  # type: ignore[arg-type]
    assert resolve_first(doc, "#webcompy-app#webcompy-app") is app_div  # type: ignore[arg-type]

    assert parse_selector("div > .item")
    for bad in ("", "   ", "div >", "div,", ", div", "[unclosed", "[a*=b]", "div:hover", "a + b", "[a=]"):
        with pytest.raises(ValueError):
            parse_selector(bad)
