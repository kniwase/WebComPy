"""CPython unit tests for webcompy._mpy_renderer modules."""

from __future__ import annotations

import asyncio
import json
import types
from typing import Any

import pytest

from webcompy._mpy_renderer._broker import (
    MainThreadWorkerBroker,
    WorkerBrokerError,
    resolve_worker_config,
    resolve_worker_script_url,
)
from webcompy._mpy_renderer._gate import JsError, JsGate, is_js_nullish, safe_call, safe_get, safe_new, safe_set
from webcompy._mpy_renderer._loading import STAGE_CEILINGS, LoadingController
from webcompy._mpy_renderer._patch import PatchApplier
from webcompy._mpy_renderer._phase1 import Phase1ManifestRuntime, build_plan_beta_snapshot
from webcompy._mpy_renderer._security import (
    ALLOWED_CALL_METHODS,
    ALLOWED_PROPS,
    BLOCKED_ATTRS,
    BLOCKED_TAGS,
    RESERVED_NODE_IDS,
    SecurityPolicyError,
    validate_patch_op,
)
from webcompy._mpy_renderer._sources import MPY_RENDERER_MODULES
from webcompy._mpy_renderer.boot import boot_hybrid_main
from webcompy.ports._remote._protocol import (
    EVENT_FLAG_CAPTURE,
    EVENT_FLAG_PREVENT_DEFAULT,
    EVENT_FLAG_STOP_PROPAGATION,
    encode_patch_jsonl,
)


class _FakeUndefined:
    def __bool__(self) -> bool:
        return True


class _FakeJsArray(list):
    pass


class _FakeArrayCtor:
    @staticmethod
    def new() -> _FakeJsArray:
        return _FakeJsArray()


_FakeJsArray.push = _FakeJsArray.append  # type: ignore[attr-defined]


class _FakeNoLenCollection:
    """Mock JS collection/NamedNodeMap whose __len__ raises like MicroPython JsProxy."""

    def __init__(self, items: list[Any]) -> None:
        self._items = items

    @property
    def length(self) -> int:
        return len(self._items)

    def __getitem__(self, idx: int) -> Any:
        return self._items[idx]

    def __len__(self) -> int:
        raise TypeError("'JsProxy' object has no len()")


class _FakeAttr:
    def __init__(self, name: str, value: str) -> None:
        self.name = name
        self.value = value


class _FakeStyle:
    def __init__(self) -> None:
        self.props: dict[str, str] = {}

    def setProperty(self, name: str, value: str) -> None:
        self.props[name] = str(value)


class _FakeEvent:
    def __init__(self, event_type: str, **fields: Any) -> None:
        self.type = event_type
        self.bubbles = True
        self.cancelable = True
        self.prevent_called = False
        self.stop_called = False
        for k, v in fields.items():
            setattr(self, k, v)

    def preventDefault(self) -> None:
        self.prevent_called = True

    def stopPropagation(self) -> None:
        self.stop_called = True


class _FakeDOMNode:
    def __init__(
        self,
        node_type: int,
        tag_or_name: str,
        *,
        data: str = "",
        attrs: dict[str, str] | None = None,
        owner_doc: Any = None,
        namespace_uri: str | None = None,
    ) -> None:
        self.nodeType = node_type
        self.namespaceURI = namespace_uri
        self.tagName = (
            tag_or_name
            if (node_type == 1 and namespace_uri is not None)
            else (tag_or_name.upper() if node_type == 1 else "")
        )
        self._data = data
        self._attrs: dict[str, str] = dict(attrs) if attrs else {}
        self._children: list[_FakeDOMNode] = []
        self.parentNode: _FakeDOMNode | None = None
        self.style = _FakeStyle()
        self.hidden = False
        self.isConnected = True
        self.value = self._attrs.get("value", "")
        self.checked = "checked" in self._attrs
        self.disabled = "disabled" in self._attrs
        self.selected = "selected" in self._attrs
        self.indeterminate = False
        self.selectedIndex = 0
        self.calls: list[tuple[str, tuple[Any, ...]]] = []
        self._listeners: list[tuple[str, Any, bool]] = []
        self._owner_doc = owner_doc

    @property
    def data(self) -> str:
        return self._data

    @data.setter
    def data(self, val: str) -> None:
        self._data = val

    @property
    def textContent(self) -> str:
        if self.nodeType in (3, 8):
            return self._data
        return "".join(c.textContent for c in self._children if c.nodeType != 8)

    @textContent.setter
    def textContent(self, val: str) -> None:
        if self.nodeType in (3, 8):
            self._data = str(val)
            return
        for c in self._children:
            c.parentNode = None
        self._children.clear()
        if val != "":
            tn = _FakeDOMNode(3, "#text", data=str(val), owner_doc=self._owner_doc)
            tn.parentNode = self
            self._children.append(tn)

    @property
    def firstChild(self) -> Any:
        return self._children[0] if self._children else None

    @property
    def attributes(self) -> _FakeNoLenCollection:
        return _FakeNoLenCollection([_FakeAttr(k, v) for k, v in self._attrs.items()])

    @property
    def childNodes(self) -> _FakeNoLenCollection:
        return _FakeNoLenCollection(list(self._children))

    def getAttribute(self, name: str) -> Any:
        if name in self._attrs:
            return self._attrs[name]
        return None

    def setAttribute(self, name: str, val: str) -> None:
        self._attrs[name] = str(val)
        if name == "value":
            self.value = str(val)

    def removeAttribute(self, name: str) -> None:
        self._attrs.pop(name, None)

    def hasAttribute(self, name: str) -> bool:
        return name in self._attrs

    def appendChild(self, child: _FakeDOMNode) -> _FakeDOMNode:
        if child.parentNode is not None and child in child.parentNode._children:
            child.parentNode._children.remove(child)
        child.parentNode = self
        self._children.append(child)
        return child

    def insertBefore(self, child: _FakeDOMNode, ref: _FakeDOMNode | None) -> _FakeDOMNode:
        if child.parentNode is not None and child in child.parentNode._children:
            child.parentNode._children.remove(child)
        child.parentNode = self
        if ref is None or ref not in self._children:
            self._children.append(child)
        else:
            idx = self._children.index(ref)
            self._children.insert(idx, child)
        return child

    def remove(self) -> None:
        if self.parentNode is not None and self in self.parentNode._children:
            self.parentNode._children.remove(self)
        self.parentNode = None
        self.isConnected = False

    def splitText(self, utf16_offset: int) -> _FakeDOMNode:
        encoded = self._data.encode("utf-16-le")
        byte_off = utf16_offset * 2
        if byte_off < 0 or byte_off > len(encoded):
            raise IndexError("splitText offset out of range")
        head_text = encoded[:byte_off].decode("utf-16-le")
        tail_text = encoded[byte_off:].decode("utf-16-le")
        self._data = head_text
        new_node = _FakeDOMNode(3, "#text", data=tail_text, owner_doc=self._owner_doc)
        if self.parentNode is not None:
            idx = self.parentNode._children.index(self)
            new_node.parentNode = self.parentNode
            self.parentNode._children.insert(idx + 1, new_node)
        return new_node

    def addEventListener(self, event_type: str, listener: Any, capture: bool = False) -> None:
        self._listeners.append((event_type, listener, bool(capture)))

    def removeEventListener(self, event_type: str, listener: Any, capture: bool = False) -> None:
        self._listeners = [
            item
            for item in self._listeners
            if not (item[0] == event_type and item[1] is listener and item[2] == bool(capture))
        ]

    def dispatch(self, event: _FakeEvent) -> None:
        if getattr(event, "target", None) is None:
            event.target = self  # type: ignore[attr-defined]
        for ev_type, fn, _cap in list(self._listeners):
            if ev_type == event.type:
                fn(event)

    def _matches_simple(self, selector: str) -> bool:
        if self.nodeType != 1:
            return False
        s = selector.strip()
        if s.startswith("#"):
            return self._attrs.get("id") == s[1:]
        if s.startswith("[") and s.endswith("]"):
            inner = s[1:-1]
            if "=" in inner:
                k, _, v = inner.partition("=")
                return self._attrs.get(k.strip()) == v.strip().strip("'\"")
            return inner.strip() in self._attrs
        if "[" in s and s.endswith("]"):
            tag, _, rest = s.partition("[")
            if tag and self.tagName.lower() != tag.lower():
                return False
            for clause in rest[:-1].split("]["):
                if "=" in clause:
                    k, _, v = clause.partition("=")
                    if self._attrs.get(k.strip()) != v.strip().strip("'\""):
                        return False
                elif clause.strip() not in self._attrs:
                    return False
            return True
        return self.tagName.lower() == s.lower()

    def querySelector(self, selector: str) -> Any:
        for child in self._children:
            if child._matches_simple(selector):
                return child
            found = child.querySelector(selector)
            if found is not None:
                return found
        return None

    def focus(self) -> None:
        self.calls.append(("focus", ()))

    def blur(self) -> None:
        self.calls.append(("blur", ()))

    def click(self) -> None:
        self.calls.append(("click", ()))

    def scrollIntoView(self, *args: Any) -> None:
        self.calls.append(("scrollIntoView", args))


class _FakeDocument:
    def __init__(self, undef: Any = None) -> None:
        self._undef = undef
        self.html = _FakeDOMNode(1, "html", owner_doc=self)
        self.head = _FakeDOMNode(1, "head", owner_doc=self)
        self.body = _FakeDOMNode(1, "body", owner_doc=self)
        self.html.appendChild(self.head)
        self.html.appendChild(self.body)
        self.title = ""
        self.cookie = ""
        self._listeners: list[tuple[str, Any, bool]] = []

    def createElement(self, tag: str) -> _FakeDOMNode:
        return _FakeDOMNode(1, tag, owner_doc=self)

    def createElementNS(self, namespace_uri: str, tag: str) -> _FakeDOMNode:
        return _FakeDOMNode(1, tag, namespace_uri=namespace_uri, owner_doc=self)

    def createTextNode(self, text: str) -> _FakeDOMNode:
        return _FakeDOMNode(3, "#text", data=str(text), owner_doc=self)

    def createComment(self, data: str) -> _FakeDOMNode:
        return _FakeDOMNode(8, "#comment", data=str(data), owner_doc=self)

    def getElementById(self, element_id: str) -> Any:
        found = self.querySelector(f"#{element_id}")
        return found if found is not None else self._undef

    def querySelector(self, selector: str) -> Any:
        s = selector.strip()
        if s == "head":
            return self.head
        if s == "body":
            return self.body
        found = self.html.querySelector(s)
        return found if found is not None else self._undef

    def addEventListener(self, event_type: str, listener: Any, capture: bool = False) -> None:
        self._listeners.append((event_type, listener, bool(capture)))

    def removeEventListener(self, event_type: str, listener: Any, capture: bool = False) -> None:
        self._listeners = [
            item
            for item in self._listeners
            if not (item[0] == event_type and item[1] is listener and item[2] == bool(capture))
        ]

    def dispatch(self, event: _FakeEvent) -> None:
        if getattr(event, "target", None) is None:
            event.target = self  # type: ignore[attr-defined]
        for ev_type, listener, _capture in list(self._listeners):
            if ev_type == event.type:
                listener(event)


class _FakeLocation:
    def __init__(self) -> None:
        self.origin = "https://example.test"
        self.href = "https://example.test/app/"
        self.pathname = "/app/"
        self.search = ""
        self.hash = ""
        self.reloaded = False

    def reload(self) -> None:
        self.reloaded = True


class _FakeHistory:
    def __init__(self) -> None:
        self.state: Any = None
        self.calls: list[tuple[str, Any, str, str]] = []

    def pushState(self, state: Any, title: str, url: str) -> None:
        self.state = state
        self.calls.append(("pushState", state, title, url))

    def replaceState(self, state: Any, title: str, url: str) -> None:
        self.state = state
        self.calls.append(("replaceState", state, title, url))


class _FakeWindow:
    def __init__(self, gate_obj: Any = None, reduced_motion: bool = False, doc: Any = None) -> None:
        if gate_obj is not None:
            self.__dict__["__wcp_js_gate"] = gate_obj
        self.listeners: list[tuple[str, Any]] = []
        self._reduced_motion = reduced_motion
        self.document = doc
        self.location = _FakeLocation()
        self.history = _FakeHistory()

    def matchMedia(self, query: str) -> types.SimpleNamespace:
        return types.SimpleNamespace(matches=self._reduced_motion if "reduce" in query else False)

    def addEventListener(self, event_type: str, listener: Any, _capture: bool = False) -> None:
        self.listeners.append((event_type, listener))

    def removeEventListener(self, event_type: str, listener: Any, _capture: bool = False) -> None:
        self.listeners = [(t, fn) for (t, fn) in self.listeners if not (t == event_type and fn is listener)]

    def dispatch(self, event: _FakeEvent) -> None:
        for ev_type, fn in list(self.listeners):
            if ev_type == event.type:
                fn(event)


class _SimulatedJsFunction:
    """Pure-Python simulator for the 4 dynamic Approach 1A wrappers in _gate.py."""

    def __init__(self, *args: str) -> None:
        self._body = args[-1]

    def __call__(self, *args: Any) -> list[Any]:
        body = self._body
        try:
            if "fn.apply" in body:
                obj, prop, call_args = args
                fn = obj[prop] if isinstance(obj, dict) else getattr(obj, prop)
                return [True, fn(*list(call_args or [])), "", ""]
            if "obj[prop] = val" in body:
                obj, prop, val = args
                if isinstance(obj, dict):
                    obj[prop] = val
                else:
                    setattr(obj, prop, val)
                return [True, None, "", ""]
            if "Reflect.construct" in body:
                ctor, call_args = args
                return [True, ctor(*list(call_args or [])), "", ""]
            obj, prop = args
            val = obj[prop] if isinstance(prop, int) or isinstance(obj, dict) else getattr(obj, prop)
            return [True, val, "", ""]
        except Exception as exc:
            err_name = getattr(exc, "js_name", type(exc).__name__)
            err_msg = getattr(exc, "js_message", str(exc))
            return [False, None, err_name, err_msg]


class _FakePreinstalledGate:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def call(self, obj: Any, prop: str, args: Any) -> list[Any]:
        self.calls.append(f"call:{prop}")
        try:
            fn = getattr(obj, prop)
            return [True, fn(*list(args or [])), "", ""]
        except Exception as exc:
            return [False, None, type(exc).__name__, str(exc)]

    def set(self, obj: Any, prop: str, val: Any) -> list[Any]:
        self.calls.append(f"set:{prop}")
        try:
            setattr(obj, prop, val)
            return [True, None, "", ""]
        except Exception as exc:
            return [False, None, type(exc).__name__, str(exc)]

    def get(self, obj: Any, prop: Any) -> list[Any]:
        self.calls.append(f"get:{prop}")
        try:
            val = obj[prop] if isinstance(prop, int) or isinstance(obj, dict) else getattr(obj, str(prop))
            return [True, val, "", ""]
        except Exception as exc:
            return [False, None, type(exc).__name__, str(exc)]

    def construct(self, ctor: Any, args: Any) -> list[Any]:
        self.calls.append("construct")
        try:
            return [True, ctor(*list(args or [])), "", ""]
        except Exception as exc:
            return [False, None, type(exc).__name__, str(exc)]


class _FakeJSON:
    @staticmethod
    def parse(raw: str) -> Any:
        return json.loads(raw)

    @staticmethod
    def stringify(val: Any) -> str:
        return json.dumps(val)


class _FakeProxy:
    def __init__(self, fn: Any) -> None:
        self.fn = fn
        self.destroyed = False

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self.fn(*args, **kwargs)

    def destroy(self) -> None:
        self.destroyed = True


class _FakeFFI:
    @staticmethod
    def create_proxy(fn: Any) -> _FakeProxy:
        return _FakeProxy(fn)


def _make_fake_js(preinstalled_gate: Any = None, *, reduced_motion: bool = False) -> types.SimpleNamespace:
    undef = _FakeUndefined()
    doc = _FakeDocument(undef=undef)
    win = _FakeWindow(gate_obj=preinstalled_gate, reduced_motion=reduced_motion, doc=doc)
    return types.SimpleNamespace(
        undefined=undef,
        window=win,
        document=doc,
        Function=_SimulatedJsFunction,
        Array=_FakeArrayCtor,
        JSON=_FakeJSON,
        pyscript=types.SimpleNamespace(ffi=_FakeFFI),
    )


def test_is_js_nullish_distinguishes_truthy_undefined() -> None:
    fake_js = _make_fake_js()
    assert bool(fake_js.undefined) is True
    assert is_js_nullish(None, fake_js) is True
    assert is_js_nullish(fake_js.undefined, fake_js) is True
    assert is_js_nullish("", fake_js) is False
    assert is_js_nullish(0, fake_js) is False
    assert is_js_nullish(False, fake_js) is False


def test_gate_uses_preinstalled_strict_csp_hook() -> None:
    pre = _FakePreinstalledGate()
    fake_js = _make_fake_js(preinstalled_gate=pre)
    gate = JsGate(js_mod=fake_js)
    assert gate._using_preinstalled is True

    class _Target:
        def greet(self, who: str) -> str:
            return f"hi {who}"

    target = _Target()
    assert safe_call(gate, target, "greet", ("world",)) == "hi world"
    safe_set(gate, target, "label", "ok")
    assert safe_get(gate, target, "label") == "ok"

    class _Box:
        def __init__(self, value: int) -> None:
            self.value = value

    box = safe_new(gate, _Box, (42,))
    assert box.value == 42
    assert pre.calls == ["call:greet", "set:label", "get:label", "construct"]


def test_gate_dynamic_function_fallback_and_exception_trapping() -> None:
    fake_js = _make_fake_js(preinstalled_gate=None)
    gate = JsGate(js_mod=fake_js)
    assert gate._using_preinstalled is False

    class _ThrowingDOM:
        def setAttribute(self, name: str, _val: str) -> None:
            exc = ValueError(f"Failed to execute 'setAttribute': '{name}' is not a valid attribute name.")
            exc.js_name = "InvalidCharacterError"  # type: ignore[attr-defined]
            exc.js_message = str(exc)  # type: ignore[attr-defined]
            raise exc

    dom = _ThrowingDOM()
    with pytest.raises(JsError) as exc_info:
        safe_call(gate, dom, "setAttribute", ("<bad>", "1"))
    assert exc_info.value.name == "InvalidCharacterError"
    assert "not a valid attribute name" in exc_info.value.message

    raw_js = gate.to_js_json({"nested": [1, 2, {"ok": True}]})
    assert raw_js == {"nested": [1, 2, {"ok": True}]}
    assert gate.to_py_json(fake_js.undefined) is None


def test_gate_global_error_hooks_cleanup() -> None:
    fake_js = _make_fake_js()
    gate = JsGate(js_mod=fake_js)
    recorded: list[tuple[str, str]] = []
    cleanup = gate.install_global_error_hooks(lambda kind, msg: recorded.append((kind, msg)))
    assert len(fake_js.window.listeners) == 2

    err_proxy = fake_js.window.listeners[0][1]
    rej_proxy = fake_js.window.listeners[1][1]
    err_proxy({"message": "boom"})
    rej_proxy({"reason": "rejected"})
    assert recorded == [("error", "boom"), ("unhandledrejection", "rejected")]

    cleanup()
    assert fake_js.window.listeners == []
    assert err_proxy.destroyed is True
    assert rej_proxy.destroyed is True
    cleanup()


@pytest.mark.parametrize("tag", [*list(BLOCKED_TAGS), "SCRIPT", " ScRiPt "])
def test_security_blocks_dangerous_tags(tag: str) -> None:
    with pytest.raises(SecurityPolicyError) as exc_info:
        validate_patch_op(["cr", "w1", tag])
    assert exc_info.value.name == "SecurityError"


def test_security_allows_style_link_and_seo_meta() -> None:
    assert validate_patch_op(["cr", "w1", "div"]) == "cr"
    assert validate_patch_op(["cr", "w2", "style"]) == "cr"
    assert validate_patch_op(["cr", "w3", "link"]) == "cr"
    assert validate_patch_op(["cr", "w4", "meta"]) == "cr"
    assert validate_patch_op(["at", "w4", "name", "description"]) == "at"


@pytest.mark.parametrize(
    ("attr", "val"),
    [
        ("onclick", "alert(1)"),
        ("ONLOAD", "alert(1)"),
        ("on\x00click", "alert(1)"),
        ("srcdoc", "<p>x</p>"),
        ("http-equiv", "refresh"),
        ("HTTP-EQUIV", "content-security-policy"),
        ("href", "javascript:alert(1)"),
        ("href", "  java\tscript:alert(1)"),
        ("src", "\x01\r\nvbscript:msgbox(1)"),
        ("xlink:href", "DATA:text/html,<script>alert(1)</script>"),
        ("action", "JaVaScRiPt:void(0)"),
        ("formaction", "javascript:1"),
        ("poster", "javascript:1"),
        ("data", "javascript:1"),
        ("background", "javascript:1"),
    ],
)
def test_security_blocks_handlers_attrs_and_uris(attr: str, val: str) -> None:
    with pytest.raises(SecurityPolicyError) as exc_info:
        validate_patch_op(["at", "s1", attr, val])
    assert exc_info.value.name == "SecurityError"


def test_security_allows_safe_uris_and_attribute_removal() -> None:
    assert validate_patch_op(["at", "s1", "href", "/guide/getting-started"]) == "at"
    assert validate_patch_op(["at", "s1", "src", "https://example.com/a.png"]) == "at"
    assert validate_patch_op(["at", "s1", "data", "data:application/json;base64,e30="]) == "at"
    assert validate_patch_op(["at", "s1", "href", None]) == "at"
    for blocked in BLOCKED_ATTRS:
        with pytest.raises(SecurityPolicyError):
            validate_patch_op(["at", "s1", blocked, None])


def test_security_prop_call_nav_and_opcode_rules() -> None:
    for prop in ALLOWED_PROPS:
        assert validate_patch_op(["pr", "s1", prop, True]) == "pr"
    for bad_prop in ("innerHTML", "outerHTML", "onclick", "srcdoc", "textContent"):
        with pytest.raises(SecurityPolicyError):
            validate_patch_op(["pr", "s1", bad_prop, "x"])

    for method in ALLOWED_CALL_METHODS:
        assert validate_patch_op(["call", "s1", method, []]) == "call"
    for bad_method in ("insertAdjacentHTML", "eval", "removeAttribute"):
        with pytest.raises(SecurityPolicyError):
            validate_patch_op(["call", "s1", bad_method, []])

    assert validate_patch_op(["nav", "push", "/about", None]) == "nav"
    assert validate_patch_op(["nav", "replace", "#/items", {"a": 1}]) == "nav"
    with pytest.raises(SecurityPolicyError):
        validate_patch_op(["nav", "assign", "/about", None])
    with pytest.raises(SecurityPolicyError):
        validate_patch_op(["nav", "push", " javascript:alert(1)", None])
    with pytest.raises(SecurityPolicyError):
        validate_patch_op(["innerHTML", "s1", "<script>"])


def test_sources_manifest_lists_expected_order() -> None:
    assert MPY_RENDERER_MODULES == (
        "_gate.py",
        "_security.py",
        "_loading.py",
        "_phase1.py",
        "_patch.py",
        "_broker.py",
        "boot.py",
    )


def test_phase1_snapshot_walks_head_mount_and_extracts_hydration() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    gate = JsGate(js_mod=fake_js)

    style_el = doc.createElement("style")
    style_el.setAttribute("data-wc-css", "Hero")
    style_el.appendChild(doc.createTextNode(".hero { color: red; }"))
    doc.head.appendChild(style_el)

    app_root = doc.createElement("div")
    app_root.setAttribute("id", "webcompy-app")
    p_el = doc.createElement("p")
    p_el.setAttribute("data-wc-id", "hero-title")
    p_el.appendChild(doc.createTextNode("Hello SSR"))
    comment = doc.createComment("anchor")
    loading_div = doc.createElement("div")
    loading_div.setAttribute("id", "webcompy-loading")
    manifest_script = doc.createElement("script")
    manifest_script.setAttribute("id", "wc-manifest")
    app_root.appendChild(p_el)
    app_root.appendChild(comment)
    app_root.appendChild(loading_div)
    app_root.appendChild(manifest_script)
    doc.body.appendChild(app_root)

    data_script = doc.createElement("script")
    data_script.setAttribute("id", "__webcompy_data__")
    data_script.appendChild(doc.createTextNode('{"signals":{"count":3}}'))
    doc.body.appendChild(data_script)

    snap_info = build_plan_beta_snapshot(doc, mount_selector="#webcompy-app", gate=gate)
    nodes = snap_info["nodes"]
    assert nodes["__doc__"] is doc
    assert nodes["__win__"] is fake_js.window
    assert nodes["__head__"] is doc.head
    assert nodes["__body__"] is doc.body
    assert "hero-title" in nodes
    assert nodes["hero-title"] is p_el
    assert snap_info["hydration_data"] == '{"signals":{"count":3}}'
    assert len(snap_info["head_snapshot"]) == 1
    assert snap_info["head_snapshot"][0]["tag"] == "style"

    mount_snap = snap_info["snapshot"]
    assert mount_snap["tag"] == "div"
    child_tags = [c.get("tag", f"t{c['t']}") for c in mount_snap["children"]]
    assert child_tags == ["p", "t8"]
    assert mount_snap["children"][0]["id"] == "hero-title"


def test_phase1_manifest_local_bindings_security_and_event_replay() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    gate = JsGate(js_mod=fake_js)

    root = doc.createElement("div")
    root.setAttribute("id", "webcompy-app")
    toggle_btn = doc.createElement("button")
    toggle_btn.setAttribute("id", "menu-btn")
    toggle_btn.setAttribute("data-wc-id", "btn-toggle")
    panel = doc.createElement("div")
    panel.setAttribute("id", "panel")
    panel.setAttribute("data-wc-id", "panel-box")
    action_btn = doc.createElement("button")
    action_btn.setAttribute("id", "act-btn")
    action_btn.setAttribute("data-wc-id", "btn-action")
    action_btn.value = "typed-value"

    root.appendChild(toggle_btn)
    root.appendChild(panel)
    root.appendChild(action_btn)
    doc.body.appendChild(root)

    manifest_script = doc.createElement("script")
    manifest_script.setAttribute("id", "wc-manifest")
    manifest_script.setAttribute("type", "application/json")
    manifest_payload = {
        "v": 1,
        "states": [["open", False]],
        "bindings": [
            {"node_id": "panel-box", "state": "open", "kind": "bool_attr", "target": "data-open"},
            {"node_id": "panel-box", "state": "open", "kind": "class", "target": "is-open"},
            {"node_id": "panel-box", "state": "open", "kind": "attr", "target": "onclick", "true_val": "alert(1)"},
            {
                "node_id": "btn-toggle",
                "state": "open",
                "kind": "text",
                "target": "",
                "true_val": "Close",
                "false_val": "Open",
            },
        ],
        "listeners": [
            {
                "node_id": "btn-toggle",
                "event": "click",
                "mode": "local",
                "action": ["toggle", "open"],
                "prevent_default": True,
            },
            {
                "node_id": "btn-action",
                "event": "click",
                "mode": "replay",
                "prevent_default": True,
                "stop_propagation": True,
            },
        ],
    }
    manifest_script.appendChild(doc.createTextNode(json.dumps(manifest_payload)))
    doc.body.appendChild(manifest_script)

    snap_info = build_plan_beta_snapshot(doc, mount_selector="#webcompy-app", gate=gate)
    rt = Phase1ManifestRuntime(doc, gate, snap_info["nodes"], max_replay_events=3)
    rt.start()

    assert panel.getAttribute("data-open") is None
    assert toggle_btn.textContent == "Open"
    assert panel.getAttribute("onclick") is None

    ev_toggle = _FakeEvent("click")
    toggle_btn.dispatch(ev_toggle)
    assert ev_toggle.prevent_called is True
    assert rt.get_local_states()["open"] is True
    assert panel.getAttribute("data-open") == ""
    assert "is-open" in (panel.getAttribute("class") or "")
    assert toggle_btn.textContent == "Close"

    ev_act_1 = _FakeEvent("click", clientX=10)
    ev_act_2 = _FakeEvent("click", clientX=20)
    ev_act_3 = _FakeEvent("click", clientX=30)
    ev_act_4 = _FakeEvent("click", clientX=40)
    action_btn.dispatch(ev_act_1)
    action_btn.dispatch(ev_act_2)
    action_btn.dispatch(ev_act_3)
    action_btn.dispatch(ev_act_4)
    assert ev_act_1.stop_called is True

    proxies = [entry[3] for entry in rt._attached]
    rt.detach_all()
    assert all(p.destroyed for p in proxies)

    queued = rt.drain_replay_queue()
    assert len(queued) == 3
    assert [item[2]["clientX"] for item in queued] == [10, 20, 30]
    assert queued[0][0] == "btn-action"
    assert queued[0][2]["value"] == "typed-value"
    assert rt.drain_replay_queue() == []


def test_loading_controller_stages_watchdog_and_completion() -> None:
    async def _run() -> None:
        fake_js = _make_fake_js(reduced_motion=False)
        doc = fake_js.document
        gate = JsGate(js_mod=fake_js)

        doc.body.setAttribute("class", "wc-booting other")
        mount = doc.createElement("div")
        mount.setAttribute("id", "webcompy-app")
        doc.body.appendChild(mount)

        loading = doc.createElement("div")
        loading.setAttribute("id", "webcompy-loading")
        loading.setAttribute("data-wc-fade", "20")
        status = doc.createElement("span")
        status.setAttribute("data-wc-status", "")
        sub = doc.createElement("span")
        sub.setAttribute("data-wc-substatus", "")
        bar = doc.createElement("div")
        bar.setAttribute("data-wc-bar", "")
        timeout_el = doc.createElement("div")
        timeout_el.setAttribute("data-wc-timeout", "")
        reload_btn = doc.createElement("button")
        reload_btn.setAttribute("data-wc-reload", "")
        timeout_el.appendChild(reload_btn)
        loading.appendChild(status)
        loading.appendChild(sub)
        loading.appendChild(bar)
        loading.appendChild(timeout_el)
        mount.appendChild(loading)

        now = [0.0]
        ctrl = LoadingController(
            doc,
            gate,
            config={
                "stages": True,
                "interaction": "inert",
                "timeout_seconds": 0.04,
                "messages": {"runtime_prepare": "Prep...", "packages": "Pkgs..."},
            },
            clock_fn=lambda: now[0],
        )
        ctrl.start()

        assert mount.getAttribute("aria-busy") == "true"
        assert mount.getAttribute("inert") == ""
        assert timeout_el.hidden is True
        assert status.textContent == "Prep..."

        now[0] = 0.01
        fake_js.window.dispatch(_FakeEvent("py:progress", detail="Loaded interpreter"))
        assert status.textContent == "Pkgs..."
        assert float(bar.style.props["--wc-progress"]) >= STAGE_CEILINGS[1][1] / 100.0

        fake_js.window.dispatch(_FakeEvent("py:progress", detail="Installing numpy"))
        assert sub.textContent == "Installing numpy"

        now[0] = 0.1
        await asyncio.sleep(0.06)
        assert timeout_el.hidden is False

        reload_btn.dispatch(_FakeEvent("click"))
        assert fake_js.window.location.reloaded is True

        await ctrl.complete()
        await ctrl.complete()
        assert loading.hasAttribute("data-wc-complete")
        assert "wc-fading" in (loading.getAttribute("class") or "")
        assert mount.getAttribute("aria-busy") is None
        assert mount.getAttribute("inert") is None
        assert loading.isConnected is False
        assert doc.body.getAttribute("class") == "other"
        assert bar.style.props["--wc-progress"] == "1.0"

    asyncio.run(_run())


def test_loading_controller_reduced_motion_and_stages_disabled() -> None:
    async def _run() -> None:
        fake_js = _make_fake_js(reduced_motion=True)
        doc = fake_js.document
        gate = JsGate(js_mod=fake_js)

        mount = doc.createElement("div")
        mount.setAttribute("id", "webcompy-app")
        loading = doc.createElement("div")
        loading.setAttribute("id", "webcompy-loading")
        bar = doc.createElement("div")
        bar.setAttribute("data-wc-bar", "")
        status = doc.createElement("span")
        status.setAttribute("data-wc-status", "")
        loading.appendChild(bar)
        loading.appendChild(status)
        mount.appendChild(loading)
        doc.body.appendChild(mount)

        with pytest.raises(ValueError, match="Unknown loading stage"):
            LoadingController(doc, gate, config={"messages": {"bad_stage": "x"}})

        ctrl = LoadingController(doc, gate, config={"stages": False, "timeout_seconds": 0})
        ctrl.start()
        assert ctrl._trickle_task is None
        assert ctrl._watchdog_task is None
        ctrl.set_stage("packages")
        fake_js.window.dispatch(_FakeEvent("py:ready"))
        assert status.textContent == ""
        assert "--wc-progress" not in bar.style.props
        await ctrl.complete()
        assert bar.style.props["--wc-progress"] == "1.0"
        assert loading.isConnected is False

    asyncio.run(_run())


class _FakeJsPromise:
    def __init__(self, should_fail: Exception | None = None) -> None:
        self._should_fail = should_fail

    def then(self, ok_cb: Any, err_cb: Any) -> None:
        loop = asyncio.get_running_loop()
        if self._should_fail is not None:
            loop.call_soon(err_cb, self._should_fail)
        else:
            loop.call_soon(ok_cb, None)


class _FakeMessagePort:
    def __init__(self) -> None:
        self.peer: _FakeMessagePort | None = None
        self.onmessage: Any = None
        self.onmessageerror: Any = None
        self.started = False
        self.closed = False
        self._queued: list[tuple[Any, list[Any]]] = []

    def start(self) -> None:
        self.started = True
        if self._queued and self.onmessage is not None:
            queued = self._queued[:]
            self._queued.clear()
            for data, ports in queued:
                self._dispatch_inbound(data, ports)

    def close(self) -> None:
        self.closed = True

    def postMessage(self, data: Any, transfer: list[Any] | None = None) -> None:
        if self.closed or self.peer is None or self.peer.closed:
            return
        ports = list(transfer) if transfer else []
        target = self.peer
        loop = asyncio.get_running_loop()
        loop.call_soon(target._receive, data, ports)

    def _receive(self, data: Any, ports: list[Any]) -> None:
        if self.closed:
            return
        if self.started and self.onmessage is not None:
            self._dispatch_inbound(data, ports)
        else:
            self._queued.append((data, ports))

    def _dispatch_inbound(self, data: Any, ports: list[Any]) -> None:
        ev = types.SimpleNamespace(data=data, ports=_FakeNoLenCollection(ports))
        self.onmessage(ev)


class _FakeMessageChannel:
    def __init__(self) -> None:
        self.port1 = _FakeMessagePort()
        self.port2 = _FakeMessagePort()
        self.port1.peer = self.port2
        self.port2.peer = self.port1


class _FakeURL:
    def __init__(self, raw: str, base: str) -> None:
        if raw.startswith(("http://", "https://", "blob:")):
            self.href = raw
        elif raw.startswith("/"):
            scheme, _, rest = base.partition("://")
            host = rest.split("/", 1)[0]
            self.href = f"{scheme}://{host}{raw}"
        else:
            base_dir = base.rsplit("/", 1)[0]
            self.href = f"{base_dir}/{raw}"


class _FakePyWorkerHandle:
    def __init__(self, script_url: str, cfg: dict[str, Any], on_init: Any) -> None:
        self.script_url = script_url
        self.config = cfg
        self.onerror: Any = None
        self.ready = _FakeJsPromise()
        self.terminated = False
        self._on_init = on_init

    def postMessage(self, data: Any, transfer: list[Any] | None = None) -> None:
        if self.terminated:
            return
        ports = list(transfer) if transfer else []
        ev = types.SimpleNamespace(data=data, ports=_FakeNoLenCollection(ports))
        loop = asyncio.get_running_loop()
        loop.call_soon(self._on_init, ev)

    def terminate(self) -> None:
        self.terminated = True


def _enable_channels_and_urls(fake_js: types.SimpleNamespace) -> None:
    fake_js.MessageChannel = _FakeMessageChannel
    fake_js.URL = _FakeURL
    fake_js.window.MessageChannel = _FakeMessageChannel
    fake_js.window.URL = _FakeURL


def test_is_js_nullish_detects_pyscript_ffi_is_none_sentinel() -> None:
    jsnull = object()

    class _SentinelFFI:
        @staticmethod
        def is_none(val: Any) -> bool:
            return val is jsnull

        @staticmethod
        def create_proxy(fn: Any) -> Any:
            return _FakeProxy(fn)

    fake_js = _make_fake_js()
    fake_js.pyscript = types.SimpleNamespace(ffi=_SentinelFFI)
    assert is_js_nullish(jsnull, fake_js) is True
    assert is_js_nullish("not-null", fake_js) is False


def test_patch_applier_executes_all_15_opcodes_and_cleans_subtree_listeners() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    gate = JsGate(js_mod=fake_js)
    snap = build_plan_beta_snapshot(doc, mount_selector="#webcompy-app", gate=gate)
    sent: list[dict[str, Any]] = []
    applier = PatchApplier(
        snap["nodes"],
        doc,
        fake_js.window,
        gate,
        sent.append,
        children_ids=snap["children_ids"],
        parent_of=snap["parent_of"],
    )

    ops = [
        ["cr", "w1", "div"],
        ["cr", "w2", "input"],
        ["cr", "w3", "span"],
        ["ct", "w4", "😀tail"],
        ["cc", "w5", "marker"],
        ["ins", "__body__", "w1", None],
        ["ins", "w1", "w3", None],
        ["ins", "w1", "w2", "w3"],
        ["ins", "w1", "w5", None],
        ["ins", "w3", "w4", None],
        ["sp", "w4", "w6", 2],
        ["at", "w1", "data-role", "card"],
        ["at", "w2", "type", "text"],
        ["pr", "w2", "value", "initial"],
        ["tx", "w6", "replaced-tail"],
        [
            "on",
            "w2",
            "input",
            EVENT_FLAG_PREVENT_DEFAULT | EVENT_FLAG_STOP_PROPAGATION | EVENT_FLAG_CAPTURE,
            "h_in",
            ["value"],
        ],
        ["on", "w3", "click", 0, "h_span", []],
        ["call", "w2", "focus", []],
        ["title", "Updated Title"],
        ["nav", "push", "/next", {"step": 1}],
        ["nav", "replace", "/final", None],
    ]
    applied = applier.apply_batch(1, encode_patch_jsonl(ops))
    assert applied == len(ops)
    assert applier.errors == []

    div_el = snap["nodes"]["w1"]
    inp_el = snap["nodes"]["w2"]
    span_el = snap["nodes"]["w3"]
    tx_head = snap["nodes"]["w4"]
    tx_tail = snap["nodes"]["w6"]
    assert div_el.getAttribute("data-role") == "card"
    assert [c for c in div_el._children] == [inp_el, span_el, snap["nodes"]["w5"]]
    assert tx_head.data == "😀"
    assert tx_tail.data == "replaced-tail"
    assert inp_el.calls == [("focus", ())]
    assert doc.title == "Updated Title"
    assert fake_js.window.history.calls == [
        ("pushState", {"step": 1}, "", "/next"),
        ("replaceState", None, "", "/final"),
    ]

    inp_el.value = "hello"
    ev = _FakeEvent("input", key="o")
    inp_el.dispatch(ev)
    assert ev.prevent_called is True
    assert ev.stop_called is True
    assert len(sent) == 1
    assert sent[0] == {
        "type": "ev",
        "hid": "h_in",
        "nid": "w2",
        "target_id": "w2",
        "ev": {"type": "input", "bubbles": True, "cancelable": True, "key": "o", "value": "hello", "input_seq": 1},
    }

    span_proxy = applier._listeners_by_hid["h_span"][3]
    in_proxy = applier._listeners_by_hid["h_in"][3]
    assert applier.apply_batch(2, json.dumps(["rm", "w3"])) == 1
    assert span_proxy.destroyed is True
    assert "h_span" not in applier._listeners_by_hid
    assert "w3" not in snap["nodes"]

    assert applier.apply_batch(3, json.dumps(["at", "w1", "data-role", None])) == 1
    assert div_el.getAttribute("data-role") is None

    assert applier.apply_batch(4, json.dumps(["off", "w2", "input", "h_in"])) == 1
    assert in_proxy.destroyed is True
    assert "h_in" not in applier._listeners_by_hid

    assert applier.apply_batch(5, json.dumps(["on", "w1", "click", 0, "h_root", []])) == 1
    assert applier.apply_batch(6, json.dumps(["cr", "w7", "b"]) + "\n" + json.dumps(["ins", "w1", "w7", None])) == 2
    assert applier.apply_batch(7, json.dumps(["on", "w7", "click", 0, "h_child", []])) == 1
    child_proxy = applier._listeners_by_hid["h_child"][3]
    root_proxy = applier._listeners_by_hid["h_root"][3]

    assert applier.apply_batch(8, json.dumps(["clr", "w1"])) == 1
    assert child_proxy.destroyed is True
    assert root_proxy.destroyed is False
    assert div_el._children == []

    applier.dispose()
    assert root_proxy.destroyed is True


def test_patch_applier_isolates_security_and_dom_errors() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    gate = JsGate(js_mod=fake_js)
    snap = build_plan_beta_snapshot(doc, mount_selector="#webcompy-app", gate=gate)
    sent: list[dict[str, Any]] = []
    applier = PatchApplier(snap["nodes"], doc, fake_js.window, gate, sent.append)

    class _RejectAttrNode(_FakeDOMNode):
        def setAttribute(self, name: str, val: str) -> None:
            if name == "<invalid>":
                err = ValueError("Invalid attribute name")
                err.js_name = "InvalidCharacterError"  # type: ignore[attr-defined]
                err.js_message = "Invalid attribute name"  # type: ignore[attr-defined]
                raise err
            super().setAttribute(name, val)

    target = _RejectAttrNode(1, "div", owner_doc=doc)
    snap["nodes"]["s1"] = target

    batch = "\n".join(
        [
            json.dumps(["cr", "w1", "script"]),
            json.dumps(["at", "s1", "onclick", "alert(1)"]),
            json.dumps(["at", "s1", "href", "  java\tscript:alert(1)"]),
            json.dumps(["pr", "s1", "innerHTML", "<img>"]),
            json.dumps(["at", "s1", "<invalid>", "1"]),
            json.dumps(["tx", "s1", "Safe text"]),
        ]
    )
    applied = applier.apply_batch(10, batch)
    assert applied == 1
    assert target.textContent == "Safe text"
    assert len(sent) == 5
    assert [msg["op_index"] for msg in sent] == [0, 1, 2, 3, 4]
    assert [msg["name"] for msg in sent] == [
        "SecurityError",
        "SecurityError",
        "SecurityError",
        "SecurityError",
        "InvalidCharacterError",
    ]


def test_broker_3layer_config_merge_and_script_resolution() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    win = fake_js.window
    gate = JsGate(js_mod=fake_js)

    meta_workers = doc.createElement("meta")
    meta_workers.setAttribute("name", "webcompy-workers")
    meta_workers.setAttribute("content", json.dumps({"db": "/workers/db.py"}))
    meta_cfgs = doc.createElement("meta")
    meta_cfgs.setAttribute("name", "webcompy-worker-configs")
    meta_cfgs.setAttribute(
        "content",
        json.dumps(
            {
                "db": {
                    "packages": ["/wheels/db.whl"],
                    "files": {"/assets/seed.sql": "./seed.sql"},
                    "version": "2026.7.3",
                }
            }
        ),
    )
    doc.head.appendChild(meta_workers)
    doc.head.appendChild(meta_cfgs)

    assert resolve_worker_script_url(doc, gate, "db", None) == "/workers/db.py"
    with pytest.raises(WorkerBrokerError, match="not found"):
        resolve_worker_script_url(doc, gate, "missing", None)

    cfg_no_py = resolve_worker_config(
        doc,
        win,
        gate,
        "db",
        {"packages": ["/wheels/db.whl", "/wheels/extra.whl"], "files": {"/assets/seed.sql": None}},
        inherit_config=True,
    )
    assert cfg_no_py["packages"] == [
        "https://example.test/wheels/db.whl",
        "https://example.test/wheels/extra.whl",
    ]
    assert "files" not in cfg_no_py
    assert cfg_no_py["version"] == "2026.7.3"
    assert cfg_no_py["sync_main_only"] is True
    assert cfg_no_py["experimental_create_proxy"] == "auto"

    cfg_isolated = resolve_worker_config(
        doc,
        win,
        gate,
        "db",
        {"packages": [], "interpreter": "/runtime/pyodide.mjs"},
        inherit_config=False,
    )
    assert "packages" not in cfg_isolated
    assert cfg_isolated["interpreter"] == "https://example.test/runtime/pyodide.mjs"
    assert "version" not in cfg_isolated


def test_broker_shared_dedicated_and_multihop_peer_channels() -> None:
    async def _run() -> None:
        fake_js = _make_fake_js()
        _enable_channels_and_urls(fake_js)
        doc = fake_js.document
        win = fake_js.window
        gate = JsGate(js_mod=fake_js)

        meta_workers = doc.createElement("meta")
        meta_workers.setAttribute("name", "webcompy-workers")
        meta_workers.setAttribute("content", json.dumps({"worker_a": "/a.py", "worker_b": "/b.py", "ded": "/d.py"}))
        doc.head.appendChild(meta_workers)

        spawned: list[tuple[str, _FakePyWorkerHandle]] = []

        def _spawn_mock(script_url: str, cfg: dict[str, Any]) -> _FakePyWorkerHandle:
            state: dict[str, Any] = {"ctrl": None, "peers": [], "messages": []}

            def _on_worker_init(event: Any) -> None:
                if event.data.get("type") == "wc_init":
                    ctrl = event.ports[0]
                    state["ctrl"] = ctrl

                    def _on_ctrl(ev: Any) -> None:
                        if ev.data.get("type") == "wc_peer_attach":
                            peer_port = ev.ports[0]
                            state["peers"].append(peer_port)

                            def _on_peer(pev: Any) -> None:
                                state["messages"].append(pev.data)
                                if pev.data.get("kind") == "hop_request":
                                    ctrl.postMessage(
                                        {
                                            "type": "wc_peer_request",
                                            "req_id": 99,
                                            "target": "worker_b",
                                            "shared": True,
                                        }
                                    )
                                elif pev.data.get("kind") == "ping":
                                    peer_port.postMessage({"kind": "pong", "echo": pev.data["msg"]})

                            peer_port.onmessage = _on_peer
                            peer_port.start()
                        elif ev.data.get("type") == "wc_peer_ready":
                            b_port = ev.ports[0]
                            state["peers"].append(b_port)
                            b_port.start()
                            b_port.postMessage({"kind": "ping", "msg": "via-a"})

                    ctrl.onmessage = _on_ctrl
                    ctrl.start()
                    ctrl.postMessage({"type": "__webcompy_ready__"})

            handle = _FakePyWorkerHandle(script_url, cfg, _on_worker_init)
            handle._state = state  # type: ignore[attr-defined]
            spawned.append((script_url, handle))
            return handle

        broker = MainThreadWorkerBroker(doc, win, gate, worker_factory=_spawn_mock)

        app_replies: list[tuple[dict[str, Any], list[Any]]] = []

        def _reply(msg: dict[str, Any], transfer: Any = None) -> None:
            app_replies.append((msg, list(transfer) if transfer else []))

        await broker.handle_peer_request("__app__", "__app__", _reply, {"req_id": 1, "target": "__app__"})
        assert app_replies[-1][0]["type"] == "wc_peer_error"

        r1 = asyncio.create_task(
            broker.handle_peer_request(
                "__app__", "__app__", _reply, {"req_id": 2, "target": "worker_a", "shared": True}
            )
        )
        r2 = asyncio.create_task(
            broker.handle_peer_request("other", "other", _reply, {"req_id": 3, "target": "worker_a", "shared": True})
        )
        await asyncio.gather(r1, r2)

        assert len([s for s in spawned if s[0].endswith("/a.py")]) == 1
        p_app_to_a = app_replies[-2][1][0]
        p_app_to_a.start()
        p_app_to_a.postMessage({"kind": "hop_request"})
        await asyncio.sleep(0.05)

        b_handles = [h for url, h in spawned if url.endswith("/b.py")]
        assert len(b_handles) == 1
        assert b_handles[0]._state["messages"] == [{"kind": "ping", "msg": "via-a"}]  # type: ignore[attr-defined]
        assert broker.rpc_relay_count == 0

        await broker.handle_peer_request("__app__", "__app__", _reply, {"req_id": 4, "target": "ded", "shared": False})
        ded_ready = app_replies[-1][0]
        assert ded_ready["type"] == "wc_peer_ready"
        lease_id = ded_ready["lease_id"]
        assert lease_id in broker.dedicated_leases
        ded_handle = broker.dedicated_leases[lease_id]["worker"]
        broker.handle_peer_release(lease_id)
        assert ded_handle.terminated is True
        assert lease_id not in broker.dedicated_leases

        broker.release_owner("__app__")
        assert "worker_a" in broker.shared_workers
        broker.release_owner("other")
        assert "worker_a" not in broker.shared_workers
        assert "worker_b" not in broker.shared_workers

        broker.dispose()

    asyncio.run(_run())


def test_boot_hybrid_main_end_to_end_phase1_to_phase2_and_replay() -> None:
    async def _run() -> None:
        fake_js = _make_fake_js()
        _enable_channels_and_urls(fake_js)
        doc = fake_js.document
        win = fake_js.window
        win.location.origin = "https://example.test"
        win.location.href = "https://example.test/docs/?q=1"
        win.location.pathname = "/docs/"
        win.location.search = "?q=1"
        doc.cookie = "wc_theme=dark"

        mount = doc.createElement("div")
        mount.setAttribute("id", "webcompy-app")
        toggle_btn = doc.createElement("button")
        toggle_btn.setAttribute("data-wc-id", "nav-btn")
        replay_btn = doc.createElement("button")
        replay_btn.setAttribute("data-wc-id", "inc-btn")
        mount.appendChild(toggle_btn)
        mount.appendChild(replay_btn)
        doc.body.appendChild(mount)

        loading = doc.createElement("div")
        loading.setAttribute("id", "webcompy-loading")
        loading.setAttribute("data-wc-fade", "0")
        doc.body.appendChild(loading)

        manifest = doc.createElement("script")
        manifest.setAttribute("id", "wc-manifest")
        manifest.setAttribute("type", "application/json")
        manifest.appendChild(
            doc.createTextNode(
                json.dumps(
                    {
                        "v": 1,
                        "app_worker": {"script": "/app_worker.py", "config": {"version": "2026.7.3"}},
                        "loading": {"stages": True, "timeout_seconds": 0},
                        "states": [["menu", False]],
                        "bindings": [
                            {"node_id": "nav-btn", "state": "menu", "kind": "bool_attr", "target": "data-open"}
                        ],
                        "listeners": [
                            {"node_id": "nav-btn", "event": "click", "mode": "local", "action": ["toggle", "menu"]},
                            {"node_id": "inc-btn", "event": "click", "mode": "replay"},
                        ],
                    }
                )
            )
        )
        doc.body.appendChild(manifest)

        app_inbox: list[dict[str, Any]] = []
        app_worker_handles: list[_FakePyWorkerHandle] = []

        def _spawn_app(script_url: str, cfg: dict[str, Any]) -> _FakePyWorkerHandle:
            assert script_url == "https://example.test/app_worker.py"
            assert cfg["sync_main_only"] is True

            def _on_init(event: Any) -> None:
                if event.data.get("type") == "wc_init":
                    ctrl = event.ports[0]

                    def _on_msg(ev: Any) -> None:
                        msg = ev.data
                        app_inbox.append(msg)
                        if msg.get("type") == "boot_app":
                            toggle_btn.dispatch(_FakeEvent("click"))
                            replay_btn.dispatch(_FakeEvent("click", clientX=5))
                            replay_btn.dispatch(_FakeEvent("click", clientX=9))

                            ctrl.postMessage(
                                {
                                    "type": "patch",
                                    "batch_id": 1,
                                    "jsonl": encode_patch_jsonl(
                                        [
                                            ["on", "inc-btn", "click", 0, "h_inc", []],
                                            ["tx", "inc-btn", "Hydrated"],
                                        ]
                                    ),
                                }
                            )
                            ctrl.postMessage({"type": "hydrated", "mismatches": 0})

                    ctrl.onmessage = _on_msg
                    ctrl.start()
                    ctrl.postMessage({"type": "__webcompy_ready__"})

            handle = _FakePyWorkerHandle(script_url, cfg, _on_init)
            app_worker_handles.append(handle)
            return handle

        runtime = await boot_hybrid_main(js_mod=fake_js, worker_factory=_spawn_app)
        main_port = runtime._app_port
        assert isinstance(main_port, _FakeMessagePort)
        await runtime.hydrated_event.wait()
        await asyncio.sleep(0.02)

        boot_msg = next(m for m in app_inbox if m.get("type") == "boot_app")
        assert boot_msg["v"] == 1
        assert boot_msg["cookie_header"] == "wc_theme=dark"
        assert boot_msg["location"]["pathname"] == "/docs/"
        assert boot_msg["location"]["search"] == "?q=1"
        assert boot_msg["location"]["origin"] == "https://example.test"
        assert boot_msg["location"]["href"] == "https://example.test/docs/?q=1"

        replayed = [m for m in app_inbox if m.get("type") == "ev" and m.get("hid") == "h_inc"]
        assert len(replayed) == 2
        assert [m["ev"]["clientX"] for m in replayed] == [5, 9]
        assert toggle_btn.getAttribute("data-open") == ""
        assert replay_btn.textContent == "Hydrated"
        assert loading.isConnected is False

        fake_js.window.location.pathname = "/about/"
        fake_js.window.dispatch(_FakeEvent("popstate", state={"from": "back"}))
        await asyncio.sleep(0.02)
        pop_msgs = [m for m in app_inbox if m.get("type") == "popstate"]
        assert pop_msgs[-1]["pathname"] == "/about/"
        assert pop_msgs[-1]["state"] == {"from": "back"}

        pop_proxy = runtime._popstate_proxy
        assert isinstance(pop_proxy, _FakeProxy)
        runtime.dispose()
        assert main_port.closed is True
        assert app_worker_handles[0].terminated is True
        assert pop_proxy.destroyed is True

    asyncio.run(_run())


def test_snapshot_reserves_explicit_wc_id_over_head_auto_ids() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    head_link = doc.createElement("link")
    head_style = doc.createElement("style")
    doc.head.appendChild(head_link)
    doc.head.appendChild(head_style)

    mount = doc.createElement("div")
    mount.setAttribute("id", "webcompy-app")
    target = doc.createElement("a")
    target.setAttribute("data-wc-id", "s1")
    target.setAttribute("href", "/ok")
    mount.appendChild(target)
    doc.body.appendChild(mount)

    snap = build_plan_beta_snapshot(doc, mount_selector="#webcompy-app", js_mod=fake_js)
    assert snap["nodes"]["s1"] is target
    assert target.__wcp_id == "s1"
    assert head_link.__wcp_id != "s1"
    assert head_style.__wcp_id != "s1"


def test_broker_rolls_back_shared_ref_when_bridge_channel_fails() -> None:
    async def _run() -> None:
        fake_js = _make_fake_js()
        _enable_channels_and_urls(fake_js)
        doc = fake_js.document
        win = fake_js.window
        gate = JsGate(js_mod=fake_js)

        meta = doc.createElement("meta")
        meta.setAttribute("name", "webcompy-workers")
        meta.setAttribute("content", json.dumps({"db": "/db.py"}))
        doc.head.appendChild(meta)

        spawned_handles: list[Any] = []

        def _spawn(script_url: str, cfg: dict[str, Any]) -> Any:
            def _on_init(event: Any) -> None:
                if event.data.get("type") == "wc_init":
                    ctrl = event.ports[0]
                    ctrl.onmessage = lambda _ev: None
                    ctrl.start()
                    ctrl.postMessage({"type": "__webcompy_ready__"})

            h = _FakePyWorkerHandle(script_url, cfg, _on_init)
            spawned_handles.append(h)
            return h

        broker = MainThreadWorkerBroker(doc, win, gate, worker_factory=_spawn)

        def _fail_bridge(*_args: Any) -> None:
            raise RuntimeError("bridge transfer failed")

        broker._bridge_channel = _fail_bridge  # type: ignore[method-assign]

        replies: list[tuple[dict[str, Any], Any]] = []
        await broker.handle_peer_request(
            "__app__",
            "__app__",
            lambda msg, tr: replies.append((msg, tr)),
            {"req_id": 7, "target": "db", "shared": True},
        )
        assert replies[-1][0]["type"] == "wc_peer_error"
        assert "bridge transfer failed" in replies[-1][0]["error"]
        assert "db" not in broker.shared_workers
        assert len(spawned_handles) == 1
        assert spawned_handles[0].terminated is True
        broker.dispose()

    asyncio.run(_run())


def test_event_payload_coerces_non_json_and_nonfinite_properties() -> None:
    fake_js = _make_fake_js()
    gate = JsGate(js_mod=fake_js)
    doc = fake_js.document
    btn = doc.createElement("button")
    btn.setAttribute("data-wc-id", "btn1")
    doc.body.appendChild(btn)

    class _WeirdObj:
        def __str__(self) -> str:
            return "<weird>"

    assert gate.to_json_safe(float("nan")) is None
    assert gate.to_json_safe(float("inf")) is None
    assert gate.to_json_safe(1.5) == 1.5
    assert gate.to_json_safe(_WeirdObj()) == "<weird>"

    sent: list[dict[str, Any]] = []
    applier = PatchApplier(
        {"__doc__": doc, "__win__": fake_js.window, "btn1": btn}, doc, fake_js.window, gate, sent.append
    )
    applier.apply_batch(1, encode_patch_jsonl([["on", "btn1", "click", 0, "h1", ["custom_prop"]]]))
    ev = _FakeEvent("click", timeStamp=float("nan"))
    btn.custom_prop = _WeirdObj()
    btn.dispatch(ev)
    assert len(sent) == 1
    json.dumps(sent[0])
    assert "timeStamp" not in sent[0]["ev"]
    assert sent[0]["ev"]["custom_prop"] == "<weird>"
    applier.dispose()


def test_phase1_text_binding_preserves_snapshot_text_node_for_phase2_tx() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    gate = JsGate(js_mod=fake_js)
    mount = doc.createElement("div")
    mount.setAttribute("id", "webcompy-app")
    span = doc.createElement("span")
    span.setAttribute("data-wc-id", "s1")
    text_node = doc.createTextNode("Initial")
    span.appendChild(text_node)
    btn = doc.createElement("button")
    btn.setAttribute("data-wc-id", "btn1")
    mount.appendChild(span)
    mount.appendChild(btn)
    doc.body.appendChild(mount)

    snap = build_plan_beta_snapshot(doc, mount_selector="#webcompy-app", gate=gate)
    text_nid = next(nid for nid, node in snap["nodes"].items() if node is text_node)

    manifest = {
        "v": 1,
        "states": [["active", False]],
        "bindings": [
            {
                "node_id": "s1",
                "state": "active",
                "kind": "text",
                "target": "",
                "true_val": "Active",
                "false_val": "Initial",
            }
        ],
        "listeners": [
            {"node_id": "btn1", "event": "click", "mode": "local", "action": ["toggle", "active"]},
        ],
    }
    p1 = Phase1ManifestRuntime(doc, gate, snap["nodes"], manifest=manifest)
    p1.start()
    assert span._children == [text_node]
    assert text_node.data == "Initial"

    btn.dispatch(_FakeEvent("click"))
    assert span._children == [text_node]
    assert text_node.data == "Active"
    p1.detach_all()

    sent: list[dict[str, Any]] = []
    applier = PatchApplier(snap["nodes"], doc, fake_js.window, gate, sent.append)
    applied = applier.apply_batch(1, encode_patch_jsonl([["tx", text_nid, "Hydrated"]]))
    assert applied == 1
    assert span._children == [text_node]
    assert text_node.data == "Hydrated"
    assert span.textContent == "Hydrated"
    applier.dispose()


def test_patch_applier_tx_on_element_cleans_up_descendant_nodes_and_listeners() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    gate = JsGate(js_mod=fake_js)
    snap = build_plan_beta_snapshot(doc, mount_selector="#webcompy-app", gate=gate)
    parent = doc.createElement("div")
    parent.setAttribute("data-wc-id", "p1")
    doc.body.appendChild(parent)
    snap["nodes"]["p1"] = parent

    sent: list[dict[str, Any]] = []
    applier = PatchApplier(snap["nodes"], doc, fake_js.window, gate, sent.append)
    assert (
        applier.apply_batch(
            1,
            encode_patch_jsonl(
                [
                    ["cr", "c1", "button"],
                    ["ins", "p1", "c1", None],
                    ["on", "c1", "click", 0, "h_c1", []],
                ]
            ),
        )
        == 3
    )
    child_proxy = applier._listeners_by_hid["h_c1"][3]

    assert applier.apply_batch(2, encode_patch_jsonl([["tx", "p1", "Replaced Text"]])) == 1
    assert parent.textContent == "Replaced Text"
    assert child_proxy.destroyed is True
    assert "h_c1" not in applier._listeners_by_hid
    assert "c1" not in snap["nodes"]
    assert "c1" not in applier._parent_of
    applier.dispose()


def test_patch_applier_call_converts_container_args_via_to_js_json() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    gate = JsGate(js_mod=fake_js)
    converted_inputs: list[Any] = []
    orig_to_js_json = gate.to_js_json

    def _spy_to_js_json(obj: Any) -> Any:
        converted_inputs.append(obj)
        return {"__js_converted__": obj}

    gate.to_js_json = _spy_to_js_json  # type: ignore[method-assign]
    btn = doc.createElement("button")
    btn.setAttribute("data-wc-id", "b1")
    doc.body.appendChild(btn)

    sent: list[dict[str, Any]] = []
    applier = PatchApplier(
        {"__doc__": doc, "__win__": fake_js.window, "b1": btn}, doc, fake_js.window, gate, sent.append
    )
    opts = {"behavior": "smooth", "block": "nearest"}
    assert applier.apply_batch(1, encode_patch_jsonl([["call", "b1", "scrollIntoView", [opts, "ignored"]]])) == 1
    assert converted_inputs == [opts]
    assert btn.calls == [("scrollIntoView", ({"__js_converted__": opts}, "ignored"))]
    gate.to_js_json = orig_to_js_json  # type: ignore[method-assign]
    applier.dispose()


def test_patch_applier_ins_failure_preserves_shadow_parent_child_maps() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    gate = JsGate(js_mod=fake_js)
    sent: list[dict[str, Any]] = []
    applier = PatchApplier({"__doc__": doc, "__win__": fake_js.window}, doc, fake_js.window, gate, sent.append)
    applier.apply_batch(
        1,
        encode_patch_jsonl(
            [
                ["cr", "pa", "div"],
                ["cr", "pb", "div"],
                ["cr", "ch", "span"],
                ["ins", "pa", "ch", None],
                ["on", "ch", "click", 0, "h_ch", []],
            ]
        ),
    )
    child_proxy = applier._listeners_by_hid["h_ch"][3]

    assert applier.apply_batch(2, encode_patch_jsonl([["ins", "pb", "ch", "missing_ref"]])) == 0
    assert sent[-1]["type"] == "dom_err"
    assert applier._parent_of["ch"] == "pa"
    assert "ch" in applier._children_ids["pa"]
    assert "ch" not in applier._children_ids.get("pb", [])

    assert applier.apply_batch(3, encode_patch_jsonl([["rm", "pa"]])) == 1
    assert child_proxy.destroyed is True
    assert "ch" not in applier._nodes
    applier.dispose()


def test_broker_acquire_shared_waiter_handles_cancellation_and_rollback() -> None:
    async def _run_cancel() -> None:
        fake_js = _make_fake_js()
        _enable_channels_and_urls(fake_js)
        doc = fake_js.document
        win = fake_js.window
        gate = JsGate(js_mod=fake_js)

        meta = doc.createElement("meta")
        meta.setAttribute("name", "webcompy-workers")
        meta.setAttribute("content", json.dumps({"db": "/db.py"}))
        doc.head.appendChild(meta)

        started = asyncio.Event()
        release = asyncio.Event()

        def _spawn(script_url: str, cfg: dict[str, Any]) -> Any:
            return _FakePyWorkerHandle(script_url, cfg, lambda _ev: None)

        broker = MainThreadWorkerBroker(doc, win, gate, worker_factory=_spawn)

        async def _slow_boot(_worker_name: str, _key: str, _req: dict[str, Any]) -> dict[str, Any]:
            started.set()
            await release.wait()
            raise AssertionError("unreachable")

        broker._boot_pyworker = _slow_boot  # type: ignore[method-assign]
        t1 = asyncio.create_task(broker._acquire_shared("db", "c1", {}))
        await started.wait()

        replies2: list[tuple[dict[str, Any], Any]] = []
        t2 = asyncio.create_task(
            broker.handle_peer_request(
                "__app__",
                "__app__",
                lambda msg, tr: replies2.append((msg, tr)),
                {"req_id": 11, "target": "db", "shared": True},
            )
        )
        await asyncio.sleep(0)
        t1.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t1
        await t2
        assert replies2[-1][0]["type"] == "wc_peer_error"
        assert "CancelledError" in replies2[-1][0]["error"]
        broker.dispose()

    async def _run_rollback() -> None:
        fake_js = _make_fake_js()
        _enable_channels_and_urls(fake_js)
        doc = fake_js.document
        win = fake_js.window
        gate = JsGate(js_mod=fake_js)

        meta = doc.createElement("meta")
        meta.setAttribute("name", "webcompy-workers")
        meta.setAttribute("content", json.dumps({"db": "/db.py"}))
        doc.head.appendChild(meta)

        started = asyncio.Event()
        gate_boot = asyncio.Event()
        handles: list[Any] = []

        def _spawn(script_url: str, cfg: dict[str, Any]) -> Any:
            def _on_init(event: Any) -> None:
                if event.data.get("type") == "wc_init":
                    ctrl = event.ports[0]
                    ctrl.onmessage = lambda _ev: None
                    ctrl.start()
                    ctrl.postMessage({"type": "__webcompy_ready__"})

            h = _FakePyWorkerHandle(script_url, cfg, _on_init)
            handles.append(h)
            return h

        broker = MainThreadWorkerBroker(doc, win, gate, worker_factory=_spawn)
        orig_boot = broker._boot_pyworker

        async def _gated_boot(worker_name: str, key: str, req: dict[str, Any]) -> dict[str, Any]:
            started.set()
            await gate_boot.wait()
            return await orig_boot(worker_name, key, req)

        broker._boot_pyworker = _gated_boot  # type: ignore[method-assign]
        orig_bridge = broker._bridge_channel

        def _fail_first_bridge(entry: dict[str, Any], reply_fn: Any, req_id: int, lease_id: Any) -> None:
            raise RuntimeError("bridge failed for first caller")

        broker._bridge_channel = _fail_first_bridge  # type: ignore[method-assign]

        replies1: list[tuple[dict[str, Any], Any]] = []
        replies2: list[tuple[dict[str, Any], Any]] = []
        t1 = asyncio.create_task(
            broker.handle_peer_request(
                "caller1",
                "caller1",
                lambda msg, tr: replies1.append((msg, tr)),
                {"req_id": 1, "target": "db", "shared": True},
            )
        )
        await started.wait()
        t2 = asyncio.create_task(
            broker.handle_peer_request(
                "caller2",
                "caller2",
                lambda msg, tr: replies2.append((msg, tr)),
                {"req_id": 2, "target": "db", "shared": True},
            )
        )
        await asyncio.sleep(0)
        gate_boot.set()
        await asyncio.gather(t1, t2)
        broker._bridge_channel = orig_bridge  # type: ignore[method-assign]
        assert replies1[-1][0]["type"] == "wc_peer_error"
        assert replies2[-1][0]["type"] == "wc_peer_error"
        assert "no longer available" in replies2[-1][0]["error"]
        broker.dispose()

    asyncio.run(_run_cancel())
    asyncio.run(_run_rollback())


def test_broker_malformed_meta_json_includes_worker_name() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    win = fake_js.window
    gate = JsGate(js_mod=fake_js)

    py_script = doc.createElement("script")
    py_script.setAttribute("type", "py")
    py_script.setAttribute("config", "{bad json")
    doc.head.appendChild(py_script)
    with pytest.raises(WorkerBrokerError, match='Invalid page <script type="py" config> JSON'):
        resolve_worker_config(doc, win, gate, "db", None, inherit_config=True)
    py_script.setAttribute("config", "{}")

    meta_cfg = doc.createElement("meta")
    meta_cfg.setAttribute("name", "webcompy-worker-configs")
    meta_cfg.setAttribute("content", "{bad json")
    doc.head.appendChild(meta_cfg)
    with pytest.raises(WorkerBrokerError, match="'db'"):
        resolve_worker_config(doc, win, gate, "db", None, inherit_config=True)

    meta_cfg.setAttribute("content", "[]")
    with pytest.raises(WorkerBrokerError, match="'db'"):
        resolve_worker_config(doc, win, gate, "db", None, inherit_config=True)

    meta_workers = doc.createElement("meta")
    meta_workers.setAttribute("name", "webcompy-workers")
    meta_workers.setAttribute("content", "{bad json")
    doc.head.appendChild(meta_workers)
    with pytest.raises(WorkerBrokerError, match="'db'"):
        resolve_worker_script_url(doc, gate, "db", None)

    meta_workers.setAttribute("content", "[]")
    with pytest.raises(WorkerBrokerError, match="'db'"):
        resolve_worker_script_url(doc, gate, "db", None)


def test_loading_controller_watchdog_reveals_immediately_when_remaining_nonpositive() -> None:
    async def _run() -> None:
        fake_js = _make_fake_js()
        doc = fake_js.document
        root = doc.createElement("div")
        root.setAttribute("id", "webcompy-loading")
        timeout_el = doc.createElement("div")
        timeout_el.setAttribute("data-wc-timeout", "")
        timeout_el.hidden = True
        root.appendChild(timeout_el)
        doc.body.appendChild(root)

        now = [0.0]
        gate = JsGate(js_mod=fake_js)
        ctrl = LoadingController(
            doc,
            gate,
            {"stages": False, "timeout_seconds": 5.0},
            clock_fn=lambda: now[0],
        )
        ctrl._root = root
        ctrl._timeout_el = timeout_el
        now[0] = 6.0
        await asyncio.wait_for(ctrl._watchdog_loop(), timeout=0.2)
        assert timeout_el.hidden is False

    asyncio.run(_run())


def test_broker_bridge_channel_posts_wc_peer_close_on_reply_failure() -> None:
    async def _run() -> None:
        fake_js = _make_fake_js()
        _enable_channels_and_urls(fake_js)
        doc = fake_js.document
        win = fake_js.window
        gate = JsGate(js_mod=fake_js)

        meta = doc.createElement("meta")
        meta.setAttribute("name", "webcompy-workers")
        meta.setAttribute("content", json.dumps({"db": "/db.py"}))
        doc.head.appendChild(meta)

        target_peer_msgs: list[dict[str, Any]] = []

        def _spawn(script_url: str, cfg: dict[str, Any]) -> Any:
            def _on_init(event: Any) -> None:
                if event.data.get("type") == "wc_init":
                    ctrl = event.ports[0]

                    def _on_ctrl(ev: Any) -> None:
                        if ev.data.get("type") == "wc_peer_attach":
                            peer_port = ev.ports[0]
                            peer_port.onmessage = lambda pev: target_peer_msgs.append(pev.data)
                            peer_port.start()

                    ctrl.onmessage = _on_ctrl
                    ctrl.start()
                    ctrl.postMessage({"type": "__webcompy_ready__"})

            return _FakePyWorkerHandle(script_url, cfg, _on_init)

        broker = MainThreadWorkerBroker(doc, win, gate, worker_factory=_spawn)

        def _reply_with_fail_ready(msg: dict[str, Any], tr: Any) -> None:
            if msg.get("type") == "wc_peer_ready":
                raise RuntimeError("caller port transfer failed")
            target_peer_msgs.append(msg)

        await broker.handle_peer_request(
            "caller1",
            "caller1",
            _reply_with_fail_ready,
            {"req_id": 9, "target": "db", "shared": True},
        )
        await asyncio.sleep(0.01)
        assert {"type": "wc_peer_close"} in target_peer_msgs
        assert any(m.get("type") == "wc_peer_error" for m in target_peer_msgs)
        broker.dispose()

    asyncio.run(_run())


def test_boot_hybrid_main_preserves_selector_when_loading_selector_empty() -> None:
    async def _run() -> None:
        fake_js = _make_fake_js()
        _enable_channels_and_urls(fake_js)
        doc = fake_js.document

        custom_mount = doc.createElement("div")
        custom_mount.setAttribute("id", "custom-app")
        doc.body.appendChild(custom_mount)

        loading = doc.createElement("div")
        loading.setAttribute("id", "webcompy-loading")
        loading.setAttribute("data-wc-fade", "0")
        doc.body.appendChild(loading)

        manifest = doc.createElement("script")
        manifest.setAttribute("id", "wc-manifest")
        manifest.setAttribute("type", "application/json")
        manifest.appendChild(
            doc.createTextNode(
                json.dumps(
                    {
                        "v": 1,
                        "app_worker": {
                            "script": "/app_worker.py",
                            "selector": "#custom-app",
                            "config": {"version": "2026.7.3"},
                        },
                        "loading": {"selector": "", "stages": False, "timeout_seconds": 0},
                        "states": [],
                        "bindings": [],
                        "listeners": [],
                    }
                )
            )
        )
        doc.body.appendChild(manifest)

        observed_busy_during_boot: list[Any] = []

        def _spawn_app(script_url: str, cfg: dict[str, Any]) -> _FakePyWorkerHandle:
            def _on_init(event: Any) -> None:
                if event.data.get("type") == "wc_init":
                    ctrl = event.ports[0]

                    def _on_msg(ev: Any) -> None:
                        if ev.data.get("type") == "boot_app":
                            observed_busy_during_boot.append(custom_mount.getAttribute("aria-busy"))
                            ctrl.postMessage({"type": "hydrated", "mismatches": 0})

                    ctrl.onmessage = _on_msg
                    ctrl.start()
                    ctrl.postMessage({"type": "__webcompy_ready__"})

            return _FakePyWorkerHandle(script_url, cfg, _on_init)

        runtime = await boot_hybrid_main(js_mod=fake_js, worker_factory=_spawn_app)
        await runtime.hydrated_event.wait()
        await asyncio.sleep(0.01)

        assert runtime.loading._selector == "#custom-app"
        assert observed_busy_during_boot == ["true"]
        assert custom_mount.getAttribute("aria-busy") is None
        runtime.dispose()

    asyncio.run(_run())


def test_gate_forwards_standalone_pyscript_mod_to_nullish_checks() -> None:
    class _JsNullToken:
        def __bool__(self) -> bool:
            return True

    null_tok = _JsNullToken()
    fake_js = _make_fake_js()
    del fake_js.pyscript
    fake_js.window.__dict__["__wcp_js_gate"] = null_tok

    standalone_pyscript = types.SimpleNamespace(
        ffi=types.SimpleNamespace(
            jsnull=null_tok,
            is_none=lambda v: v is null_tok,
            create_proxy=lambda fn: _FakeProxy(fn),
        )
    )
    gate = JsGate(js_mod=fake_js, pyscript_mod=standalone_pyscript)
    assert gate._using_preinstalled is False
    assert gate.to_py_json(null_tok) is None
    assert gate.to_json_safe(null_tok) is None
    assert gate.js_length(null_tok) == 0


def test_security_rejects_reserved_node_ids_and_applier_preserves_globals() -> None:
    for rid in RESERVED_NODE_IDS:
        with pytest.raises(SecurityPolicyError, match="Reserved node ID"):
            validate_patch_op(["cr", rid, "div"])
        with pytest.raises(SecurityPolicyError, match="Reserved node ID"):
            validate_patch_op(["ct", rid, "text"])
        with pytest.raises(SecurityPolicyError, match="Reserved node ID"):
            validate_patch_op(["cc", rid, "comment"])
        with pytest.raises(SecurityPolicyError, match="Reserved node ID"):
            validate_patch_op(["sp", "t1", rid, 1])

    for malformed in (["ct", "x"], ["cc", "x"], ["sp", "t1", "t2"]):
        with pytest.raises(SecurityPolicyError, match="Malformed"):
            validate_patch_op(malformed)

    fake_js = _make_fake_js()
    doc = fake_js.document
    win = fake_js.window
    gate = JsGate(js_mod=fake_js)
    nodes: dict[str, Any] = {"__doc__": doc, "__win__": win, "__head__": doc.head, "__body__": doc.body}
    sent: list[dict[str, Any]] = []
    applier = PatchApplier(nodes, doc, win, gate, sent.append)
    applied = applier.apply_batch(
        1,
        encode_patch_jsonl(
            [
                ["cr", "__doc__", "div"],
                ["ct", "__win__", "fake"],
                ["cc", "__head__", "fake"],
            ]
        ),
    )
    assert applied == 0
    assert len(sent) == 3
    assert all(msg["name"] == "SecurityError" for msg in sent)
    assert nodes["__doc__"] is doc
    assert nodes["__win__"] is win
    assert nodes["__head__"] is doc.head
    applier.dispose()


def test_security_validates_phase4_opcodes() -> None:
    assert validate_patch_op(["ck", "a=b"]) == "ck"
    assert validate_patch_op(["st_set", "local", "k", "v"]) == "st_set"
    assert validate_patch_op(["st_rm", "session", "k"]) == "st_rm"
    assert validate_patch_op(["scroll_mode", "manual"]) == "scroll_mode"
    assert validate_patch_op(["scroll_to", 0, 120, 3, 1]) == "scroll_to"
    assert validate_patch_op(["ce_def", "x-card", ["tone"]]) == "ce_def"
    assert validate_patch_op(["ce_bind", "s1", 1, ["tone"]]) == "ce_bind"
    assert validate_patch_op(["ce_unbind", "s1", 1]) == "ce_unbind"

    for bad_op in (
        ["ck"],
        ["st_set", "cookie", "k", "v"],
        ["st_rm", "other", "k"],
        ["scroll_mode", "auto"],
        ["scroll_to", 0, 10],
        ["ce_def", "div", []],
        ["ce_def", "script", []],
        ["ce_bind", "s1"],
        ["ce_unbind", "s1"],
    ):
        with pytest.raises(SecurityPolicyError):
            validate_patch_op(bad_op)


def test_phase1_body_snapshot_and_inert_script_template_protection() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    win = fake_js.window

    app_div = _FakeDOMNode(1, "div", attrs={"id": "webcompy-app"})
    child_p = _FakeDOMNode(1, "p", attrs={})
    child_p.appendChild(_FakeDOMNode(3, "", data="hi"))
    app_div.appendChild(child_p)
    mpy_script = _FakeDOMNode(1, "script", attrs={"type": "mpy", "id": "mpy-script"})
    mpy_script.textContent = "print(1)"
    tpl = _FakeDOMNode(1, "template", attrs={"id": "tpl-host"})
    tpl.appendChild(_FakeDOMNode(1, "span"))
    data_script = _FakeDOMNode(1, "script", attrs={"id": "__webcompy_data__", "type": "application/json"})
    data_script.textContent = '{"v":1,"signals":{}}'

    doc.body.setAttribute("class", "site-body")
    doc.body.appendChild(app_div)
    doc.body.appendChild(mpy_script)
    doc.body.appendChild(tpl)
    doc.body.appendChild(data_script)

    gate = JsGate(js_mod=fake_js)
    snap = build_plan_beta_snapshot(doc, mount_selector="#webcompy-app", gate=gate, win=win)

    assert snap["body"]["tag"] == "body"
    assert snap["body"]["attrs"]["class"] == "site-body"
    assert snap["hydration_data"] == '{"v":1,"signals":{}}'
    body_children = snap["body"]["children"]
    assert body_children[0]["id"] == snap["mount_id"]
    mpy_id = mpy_script.__wcp_id
    tpl_id = tpl.__wcp_id
    data_id = data_script.__wcp_id
    assert snap["inert_ids"][mpy_id] is True
    assert snap["inert_ids"][tpl_id] is True
    assert data_id not in snap["inert_ids"]
    assert next(c for c in body_children if c["id"] == tpl_id)["children"] == []

    sent: list[dict[str, Any]] = []
    applier = PatchApplier(
        snap["nodes"],
        doc,
        win,
        gate,
        sent.append,
        children_ids=snap["children_ids"],
        parent_of=snap["parent_of"],
        inert_ids=snap["inert_ids"],
    )
    applied = applier.apply_batch(
        1,
        encode_patch_jsonl(
            [
                ["rm", mpy_id],
                ["at", tpl_id, "data-x", "1"],
                ["tx", mpy_id, "evil"],
                ["clr", "__body__"],
                ["cr", "portal-1", "div"],
                ["ins", "__body__", "portal-1", mpy_id],
                ["rm", data_id],
            ]
        ),
    )
    assert applied == 3
    assert [msg["name"] for msg in sent] == ["SecurityError", "SecurityError", "SecurityError", "SecurityError"]
    assert doc.body._children.index(snap["nodes"]["portal-1"]) < doc.body._children.index(mpy_script)
    assert data_script not in doc.body._children
    applier.dispose()


def test_patch_at_target_only_files_has_files_and_scroll() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    win = fake_js.window
    gate = JsGate(js_mod=fake_js)
    host = _FakeDOMNode(1, "div", attrs={"id": "host"})
    inner = _FakeDOMNode(1, "span", attrs={"id": "inner"})
    doc.body.appendChild(host)
    host.appendChild(inner)
    nodes = {"__doc__": doc, "__win__": win, "__head__": doc.head, "__body__": doc.body, "h1": host, "i1": inner}

    posted: list[tuple[dict[str, Any], Any]] = []
    sent: list[dict[str, Any]] = []
    applier = PatchApplier(
        nodes,
        doc,
        win,
        gate,
        sent.append,
        scroll_getter=lambda: [12, 345],
        post_with_files=lambda msg, files: posted.append((msg, files)),
    )
    assert (
        applier.apply_batch(
            1,
            encode_patch_jsonl(
                [
                    ["on", "h1", "transitionend", 8, "hid-tr", []],
                    ["on", "h1", "dragover", 0, "hid-drag", []],
                    ["on", "h1", "change", 0, "hid-chg", []],
                    ["on", "h1", "click", 0, "hid-clk", []],
                ]
            ),
        )
        == 4
    )

    tr_cb = next(cb for et, cb, _ in host._listeners if et == "transitionend")
    tr_cb(_FakeEvent("transitionend", target=inner, currentTarget=host))
    assert sent == []
    tr_cb(_FakeEvent("transitionend", target=host, currentTarget=host))
    assert len(sent) == 1 and sent[-1]["hid"] == "hid-tr"

    dt = types.SimpleNamespace(types=["Files"], files=[])
    drag_cb = next(cb for et, cb, _ in host._listeners if et == "dragover")
    drag_cb(_FakeEvent("dragover", target=host, dataTransfer=dt))
    assert sent[-1]["ev"]["has_files"] is True

    click_cb = next(cb for et, cb, _ in host._listeners if et == "click")
    click_cb(_FakeEvent("click", target=host))
    assert sent[-1]["scroll"] == [12, 345]

    file_handle = object()
    host.files = _FakeJsArray([file_handle])
    chg_cb = next(cb for et, cb, _ in host._listeners if et == "change")
    chg_cb(_FakeEvent("change", target=host))
    assert len(posted) == 1
    assert posted[0][0]["hid"] == "hid-chg"
    assert posted[0][1][0] is file_handle

    host.files = _FakeJsArray([])
    chg_cb(_FakeEvent("change", target=host))
    assert len(posted) == 1
    assert sent[-1]["hid"] == "hid-chg"
    assert sent[-1]["ev"]["files"] == []

    chg_cb(_FakeEvent("change", target=inner))
    assert "files" not in sent[-1]["ev"]
    applier.dispose()


def test_patch_ck_storage_scroll_to_retry_supersession_and_ce_lifecycle() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    win = fake_js.window

    local_store: dict[str, str] = {}
    session_store: dict[str, str] = {}

    def _make_store(backing: dict[str, str]) -> Any:
        return types.SimpleNamespace(
            setItem=lambda k, v: backing.__setitem__(k, v),
            removeItem=lambda k: backing.pop(k, None),
        )

    win.localStorage = _make_store(local_store)
    win.sessionStorage = _make_store(session_store)
    scroll_calls: list[tuple[int, int]] = []
    win.scrollTo = lambda x, y: scroll_calls.append((x, y))
    win.innerHeight = 100
    doc.documentElement = types.SimpleNamespace(scrollHeight=300)

    timers: list[tuple[int, Any]] = []
    microtasks: list[Any] = []
    next_tid = [1]
    win.setTimeout = lambda cb, _ms=0: (
        timers.append((next_tid[0], cb)),
        next_tid.__setitem__(0, next_tid[0] + 1),
        next_tid[0] - 1,
    )[2]

    def _clear_timeout(tid: int) -> None:
        timers[:] = [(i, fn) for (i, fn) in timers if i != tid]

    win.clearTimeout = _clear_timeout
    win.queueMicrotask = lambda cb: microtasks.append(cb)

    gate = JsGate(js_mod=fake_js)
    nodes = {"__doc__": doc, "__win__": win, "__head__": doc.head, "__body__": doc.body}
    sent: list[dict[str, Any]] = []
    applier = PatchApplier(nodes, doc, win, gate, sent.append)

    applied = applier.apply_batch(
        1,
        encode_patch_jsonl(
            [
                ["ck", "theme=dark"],
                ["st_set", "local", "k1", "v1"],
                ["st_set", "session", "s1", "sv1"],
                ["st_rm", "session", "s1"],
                ["scroll_mode", "manual"],
                ["scroll_to", 0, 600, 3, 1],
                ["ce_def", "x-panel", ["tone"]],
                ["cr", "p1", "x-panel"],
                ["ce_bind", "p1", 10, ["tone"]],
                ["ins", "__body__", "p1"],
            ]
        ),
    )
    assert applied == 10
    assert doc.cookie == "theme=dark"
    assert local_store == {"k1": "v1"}
    assert session_store == {}
    assert win.history.scrollRestoration == "manual"

    _, cb1 = timers.pop(0)
    cb1()
    assert scroll_calls == []
    assert len(timers) == 1
    doc.documentElement.scrollHeight = 900
    _, cb2 = timers.pop(0)
    cb2()
    assert scroll_calls == [(0, 600)]

    applier.apply_batch(2, encode_patch_jsonl([["scroll_to", 0, 400, 3, 2], ["scroll_to", 0, 50, 3, 3]]))
    applier.apply_batch(3, encode_patch_jsonl([["scroll_to", 0, 999, 3, 1]]))
    while timers:
        _, cb = timers.pop(0)
        cb()
    assert scroll_calls[-1] == (0, 50)

    el = nodes["p1"]
    el.__wcp_cb__(el.__wcp_bid__, 2, None, None)
    el.__wcp_cb__(el.__wcp_bid__, 1, None, None)
    while microtasks:
        microtasks.pop(0)()
    assert not [m for m in sent if m.get("type") == "ce_ev"]

    el.isConnected = False
    el.__wcp_cb__(el.__wcp_bid__, 2, None, None)
    while microtasks:
        microtasks.pop(0)()
    assert {"type": "ce_ev", "bid": 10, "kind": "unmount"} in sent

    el.isConnected = True
    el.__wcp_cb__(el.__wcp_bid__, 1, None, None)
    while microtasks:
        microtasks.pop(0)()
    assert {"type": "ce_ev", "bid": 10, "kind": "mount"} in sent

    applier._applying_attr_nid = "p1"
    el.__wcp_cb__(10, 3, "tone", "ignored-echo")
    applier._applying_attr_nid = None
    el.__wcp_cb__(10, 3, "tone", "amber")
    assert {"type": "ce_ev", "bid": 10, "kind": "attr", "name": "tone", "value": "amber"} in sent
    assert not [m for m in sent if m.get("value") == "ignored-echo"]

    assert applier.apply_batch(4, encode_patch_jsonl([["ce_unbind", "p1", 10]])) == 1
    assert el.__wcp_cb__ is None
    applier.dispose()


@pytest.mark.asyncio
async def test_boot_hybrid_captures_storage_media_ce_scroll_and_handlers() -> None:
    created_proxies: list[_FakeProxy] = []

    class _TrackingFFI:
        @staticmethod
        def create_proxy(fn: Any) -> _FakeProxy:
            p = _FakeProxy(fn)
            created_proxies.append(p)
            return p

    downloads: list[tuple[Any, str, str]] = []
    pre_gate = _FakePreinstalledGate()
    pre_gate.same = lambda a, b: a is b
    pre_gate.getDefinedCustomElements = lambda _d: [True, {"ext-el": None}, "", ""]
    pre_gate.triggerDownload = lambda buf, fn, mt: (downloads.append((buf, fn, mt)), [True, None, "", ""])[1]
    clip_fail = [False]
    pre_gate.writeClipboard = lambda text, cb: (
        [False, None, "SecurityError", "clipboard blocked"]
        if clip_fail[0]
        else (cb(True, None), [True, None, "", ""])[1]
    )

    fake_js = _make_fake_js(preinstalled_gate=pre_gate, reduced_motion=True)
    fake_js.pyscript = types.SimpleNamespace(ffi=_TrackingFFI)
    doc = fake_js.document
    win = fake_js.window

    doc.cookie = "wc_theme=dark; session=ok"
    win.scrollX = 15
    win.scrollY = 260
    win.localStorage = types.SimpleNamespace(
        length=1,
        key=lambda i: "wc_accent" if i == 0 else None,
        getItem=lambda k: '"emerald"' if k == "wc_accent" else None,
    )

    class _BlockedStore:
        @property
        def length(self):
            raise RuntimeError("SecurityError")

    win.sessionStorage = _BlockedStore()

    mql_listeners: dict[str, list[Any]] = {}

    def _match_media(query: str) -> Any:
        mql = types.SimpleNamespace(
            matches=("reduced-motion" in query),
            addEventListener=lambda ev, cb: mql_listeners.setdefault(f"{query}:{ev}", []).append(cb),
            removeEventListener=lambda ev, cb: (
                mql_listeners[f"{query}:{ev}"].remove(cb) if cb in mql_listeners.get(f"{query}:{ev}", []) else None
            ),
        )
        return mql

    win.matchMedia = _match_media
    doc_listeners: dict[str, list[Any]] = {}
    doc.visibilityState = "visible"
    doc.addEventListener = lambda ev, cb, *_args: doc_listeners.setdefault(ev, []).append(cb)
    doc.removeEventListener = lambda ev, cb, *_args: (
        doc_listeners[ev].remove(cb) if cb in doc_listeners.get(ev, []) else None
    )

    win_listeners: dict[str, list[Any]] = {}
    win.addEventListener = lambda ev, cb, *_args: win_listeners.setdefault(ev, []).append(cb)
    win.removeEventListener = lambda ev, cb, *_args: (
        win_listeners[ev].remove(cb) if cb in win_listeners.get(ev, []) else None
    )

    raf_cbs: list[Any] = []
    win.requestAnimationFrame = lambda cb: raf_cbs.append(cb) or len(raf_cbs)

    box = _FakeDOMNode(1, "div", attrs={"id": "measure-box"})
    box.getBoundingClientRect = lambda: types.SimpleNamespace(
        x=10.0, y=20.0, width=100.0, height=40.0, top=20.0, right=110.0, bottom=60.0, left=10.0
    )
    app_el = _FakeDOMNode(1, "div", attrs={"id": "webcompy-app"})
    app_el.appendChild(box)
    doc.body.appendChild(app_el)
    _style_map = {
        "transition-duration": "0.2s",
        "animation-iteration-count": "infinite",
        "display": "block",
    }
    win.getComputedStyle = lambda _el: types.SimpleNamespace(getPropertyValue=lambda name: _style_map.get(name, ""))

    posted_to_worker: list[Any] = []
    app_port = types.SimpleNamespace(
        postMessage=lambda msg, *_args: posted_to_worker.append(msg),
        onmessage=None,
        start=lambda: None,
        close=lambda: None,
    )

    runtime = await boot_hybrid_main(
        app_port=app_port,
        js_mod=fake_js,
        pyscript_mod=fake_js.pyscript,
    )
    boot_msg = posted_to_worker[0]
    assert boot_msg["type"] == "boot_app"
    assert boot_msg["cookie"] == "wc_theme=dark; session=ok"
    assert boot_msg["local_storage"] == {"wc_accent": '"emerald"'}
    assert boot_msg["session_storage"] == {}
    assert boot_msg["storage_unavailable"] == {"local": False, "session": True}
    assert boot_msg["media"] == {"prefers_dark": False, "prefers_reduced_motion": True}
    assert boot_msg["defined_custom_elements"] == {"ext-el": None}
    assert boot_msg["scroll"] == [15, 260]
    assert boot_msg["body"]["tag"] == "body"

    box_id = box.__wcp_id
    posted_to_worker.clear()
    app_port.onmessage(types.SimpleNamespace(data={"type": "storage_listen", "enabled": True}))
    win_listeners["storage"][0](
        types.SimpleNamespace(storageArea=win.localStorage, key="wc_accent", newValue='"ocean"')
    )
    win_listeners["storage"][0](types.SimpleNamespace(storageArea=object(), key="ignored", newValue="x"))
    assert posted_to_worker[-1] == {"type": "storage_ev", "area": "local", "key": "wc_accent", "new_value": '"ocean"'}

    app_port.onmessage(types.SimpleNamespace(data={"type": "raf2", "req_id": 7}))
    raf_cbs.pop(0)(1.0)
    raf_cbs.pop(0)(2.0)
    assert {"type": "raf2_done", "req_id": 7} in posted_to_worker

    app_port.onmessage(types.SimpleNamespace(data={"type": "q_style", "req_id": 8, "nid": box_id}))
    style_msg = next(m for m in posted_to_worker if m.get("type") == "q_style_res")
    assert style_msg["req_id"] == 8
    assert style_msg["style"]["transition-duration"] == "0.2s"
    assert style_msg["style"]["animation-iteration-count"] == "infinite"
    assert style_msg["style"]["display"] == "block"
    assert "scroll" not in win_listeners

    app_port.onmessage(types.SimpleNamespace(data={"type": "q_rect", "req_id": 9, "nid": box_id}))
    rect_msg = next(m for m in posted_to_worker if m.get("type") == "q_rect_res")
    assert rect_msg == {
        "type": "q_rect_res",
        "req_id": 9,
        "rect": {
            "x": 10.0,
            "y": 20.0,
            "width": 100.0,
            "height": 40.0,
            "top": 20.0,
            "right": 110.0,
            "bottom": 60.0,
            "left": 10.0,
        },
    }

    app_port.onmessage(types.SimpleNamespace(data={"type": "clipboard_write", "req_id": 10, "text": "hello"}))
    assert {"type": "clipboard_ack", "req_id": 10, "ok": True, "error": None} in posted_to_worker

    clip_fail[0] = True
    proxies_before = len(created_proxies)
    app_port.onmessage(types.SimpleNamespace(data={"type": "clipboard_write", "req_id": 11, "text": "denied"}))
    fail_ack = next(m for m in posted_to_worker if m.get("type") == "clipboard_ack" and m.get("req_id") == 11)
    assert fail_ack["ok"] is False
    assert "clipboard blocked" in str(fail_ack["error"])
    assert len(created_proxies) == proxies_before + 1
    assert created_proxies[-1].destroyed is True
    assert runtime._oneshot_proxies == []

    raw_buf = bytearray(b"hello-bin")
    app_port.onmessage(
        types.SimpleNamespace(
            data={
                "type": "download",
                "filename": "report.bin",
                "mime_type": "application/octet-stream",
                "buffer": raw_buf,
            }
        )
    )
    assert downloads == [(raw_buf, "report.bin", "application/octet-stream")]

    doc.cookie = "updated=1"
    win_listeners["focus"][0]()
    assert {"type": "cookie_sync", "cookie": "updated=1"} in posted_to_worker

    win_listeners["popstate"][0](types.SimpleNamespace(state=None))
    assert any(m.get("type") == "popstate" and m.get("scroll") == [15, 260] for m in posted_to_worker)

    runtime.dispose()
    assert created_proxies and all(p.destroyed for p in created_proxies)


def test_security_and_patch_applier_support_svg_and_math_namespaces() -> None:
    assert validate_patch_op(["cr", "w1", "svg", "svg"]) == "cr"
    assert validate_patch_op(["cr", "w2", "linearGradient", "svg"]) == "cr"
    assert validate_patch_op(["cr", "w3", "math", "math"]) == "cr"
    assert validate_patch_op(["cr", "w4", "div", None]) == "cr"

    with pytest.raises(SecurityPolicyError, match="Unsupported element namespace"):
        validate_patch_op(["cr", "w5", "svg", "xlink"])
    with pytest.raises(SecurityPolicyError, match="Blocked element tag"):
        validate_patch_op(["cr", "w6", "script", "svg"])

    fake_js = _make_fake_js()
    doc = fake_js.document
    win = fake_js.window
    gate = JsGate(js_mod=fake_js)
    nodes = {"__doc__": doc, "__win__": win, "__head__": doc.head, "__body__": doc.body}
    sent: list[dict[str, Any]] = []
    applier = PatchApplier(nodes, doc, win, gate, sent.append)

    applied = applier.apply_batch(
        1,
        encode_patch_jsonl(
            [
                ["cr", "w1", "svg", "svg"],
                ["cr", "w2", "linearGradient", "svg"],
                ["cr", "w3", "math", "math"],
                ["ins", "w1", "w2"],
                ["ins", "__body__", "w1"],
                ["ins", "__body__", "w3"],
            ]
        ),
    )
    assert applied == 6
    assert sent == []
    assert nodes["w1"].namespaceURI == "http://www.w3.org/2000/svg"
    assert nodes["w1"].tagName == "svg"
    assert nodes["w2"].namespaceURI == "http://www.w3.org/2000/svg"
    assert nodes["w2"].tagName == "linearGradient"
    assert nodes["w3"].namespaceURI == "http://www.w3.org/1998/Math/MathML"
    assert nodes["w3"].tagName == "math"
    applier.dispose()


def test_is_js_nullish_detects_jsnull_object_and_preserves_literal_string() -> None:
    class _FakeJsNull:
        def __str__(self) -> str:
            return "jsnull"

    class JsNull:
        pass

    sentinel = _FakeJsNull()
    typed_null = JsNull()
    fake_js = _make_fake_js()

    assert is_js_nullish(sentinel, fake_js) is True
    assert is_js_nullish(typed_null, fake_js) is True
    assert is_js_nullish("jsnull", fake_js) is False


def test_boot_hybrid_main_logs_worker_error_to_console() -> None:
    async def _run() -> None:
        fake_js = _make_fake_js()
        _enable_channels_and_urls(fake_js)
        console_errors: list[Any] = []
        fake_js.console = types.SimpleNamespace(error=lambda msg: console_errors.append(msg))
        doc = fake_js.document
        mount = doc.createElement("div")
        mount.setAttribute("id", "webcompy-app")
        doc.body.appendChild(mount)
        loading = doc.createElement("div")
        loading.setAttribute("id", "webcompy-loading")
        doc.body.appendChild(loading)

        def _spawn_failing(script_url: str, cfg: dict[str, Any]) -> _FakePyWorkerHandle:
            def _on_init(event: Any) -> None:
                if event.data.get("type") == "wc_init":
                    ctrl = event.ports[0]

                    def _on_msg(ev: Any) -> None:
                        if ev.data.get("type") == "boot_app":
                            ctrl.postMessage(
                                {
                                    "type": "worker_error",
                                    "error": "Custom element 'e2e-card' is already defined with incompatible metadata",
                                }
                            )

                    ctrl.onmessage = _on_msg
                    ctrl.start()
                    ctrl.postMessage({"type": "__webcompy_ready__"})

            return _FakePyWorkerHandle(script_url, cfg, _on_init)

        runtime = await boot_hybrid_main(
            app_worker_script="https://example.test/app_worker.py",
            js_mod=fake_js,
            worker_factory=_spawn_failing,
        )
        await asyncio.sleep(0.02)
        assert runtime.worker_errors == ["Custom element 'e2e-card' is already defined with incompatible metadata"]
        assert console_errors == ["Custom element 'e2e-card' is already defined with incompatible metadata"]
        assert runtime.hydrated_event.is_set() is False
        runtime.dispose()

    asyncio.run(_run())


def test_patch_applier_rejects_on_and_call_on_inert_nodes() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    win = fake_js.window
    mount = doc.createElement("div")
    mount.setAttribute("id", "webcompy-app")
    doc.body.appendChild(mount)
    inert_script = doc.createElement("script")
    inert_script.setAttribute("id", "inert-sc")
    doc.body.appendChild(inert_script)

    gate = JsGate(js_mod=fake_js)
    snap = build_plan_beta_snapshot(doc, mount_selector="#webcompy-app", gate=gate)
    inert_id = inert_script.__wcp_id
    assert inert_id in snap["inert_ids"]

    sent: list[dict[str, Any]] = []
    applier = PatchApplier(
        snap["nodes"],
        doc,
        win,
        gate,
        sent.append,
        children_ids=snap["children_ids"],
        parent_of=snap["parent_of"],
        inert_ids=snap["inert_ids"],
    )
    applied = applier.apply_batch(
        1,
        encode_patch_jsonl(
            [
                ["on", inert_id, "click", 0, "h_inert", []],
                ["call", inert_id, "click", []],
            ]
        ),
    )
    assert applied == 0
    dom_errs = [m for m in sent if m.get("type") == "dom_err"]
    assert len(dom_errs) == 2
    assert all(m.get("name") == "SecurityError" for m in dom_errs)
    assert "h_inert" not in applier._listeners_by_hid
    assert inert_script.calls == []
    applier.dispose()


def test_broker_resolves_builtin_executor_from_app_worker_manifest_and_releases_slot() -> None:
    async def _run() -> None:
        fake_js = _make_fake_js()
        _enable_channels_and_urls(fake_js)
        doc = fake_js.document
        win = fake_js.window
        gate = JsGate(js_mod=fake_js)

        meta_workers = doc.createElement("meta")
        meta_workers.setAttribute("name", "webcompy-workers")
        meta_workers.setAttribute(
            "content",
            json.dumps({"__webcompy_executor__": "/_webcompy-worker/_wc_executor-abcd1234.py"}),
        )
        doc.head.appendChild(meta_workers)

        app_worker_cfg = {
            "packages": ["/wheels/webcompy.whl", "/wheels/my_app.whl"],
            "interpreter": "/_webcompy-assets/2026.7.3/pyodide/pyodide.mjs",
            "lockFileURL": "/_webcompy-assets/2026.7.3/pyodide/pyodide-lock.json",
        }

        spawned: list[tuple[str, dict[str, Any], Any]] = []

        def _spawn_mock(script_url: str, cfg: dict[str, Any]) -> Any:
            attached_ports: list[Any] = []

            def _on_init(event: Any) -> None:
                if event.data.get("type") == "wc_init":
                    ctrl = event.ports[0]

                    def _on_ctrl(ev: Any) -> None:
                        if ev.data.get("type") == "wc_peer_attach":
                            attached_ports.append(ev.ports[0])

                    ctrl.onmessage = _on_ctrl
                    ctrl.start()
                    ctrl.postMessage({"type": "__webcompy_ready__"})

            handle = _FakePyWorkerHandle(script_url, cfg, _on_init)
            spawned.append((script_url, cfg, handle))
            return handle

        broker = MainThreadWorkerBroker(doc, win, gate, worker_factory=_spawn_mock, base_config=app_worker_cfg)
        replies: list[tuple[dict[str, Any], Any]] = []

        await broker.handle_peer_request(
            "__app__",
            "__app__",
            lambda payload, tr=None: replies.append((payload, tr)),
            {
                "type": "wc_peer_request",
                "req_id": 1,
                "target": "__webcompy_executor__",
                "shared": False,
                "inherit_config": True,
                "config": None,
            },
        )

        assert len(spawned) == 1
        script_url, spawned_cfg, handle = spawned[0]
        assert script_url == "https://example.test/_webcompy-worker/_wc_executor-abcd1234.py"
        assert spawned_cfg["packages"] == [
            "https://example.test/wheels/webcompy.whl",
            "https://example.test/wheels/my_app.whl",
        ]
        assert spawned_cfg["interpreter"] == "https://example.test/_webcompy-assets/2026.7.3/pyodide/pyodide.mjs"
        assert spawned_cfg["lockFileURL"] == "https://example.test/_webcompy-assets/2026.7.3/pyodide/pyodide-lock.json"
        assert spawned_cfg["sync_main_only"] is True
        assert broker.rpc_relay_count == 0

        ready_msg, transfer = next((m, tr) for m, tr in replies if m.get("type") == "wc_peer_ready")
        assert len(transfer) == 1
        lease_id = ready_msg["lease_id"]
        assert not handle.terminated

        broker.handle_peer_release(lease_id)
        assert handle.terminated is True

    asyncio.run(_run())


def test_build_plan_beta_snapshot_fast_gate_and_csp_clean_script() -> None:
    from types import SimpleNamespace

    from webcompy_server._html import _WCP_JS_GATE_SCRIPT

    assert "snapshotDom:" in _WCP_JS_GATE_SCRIPT
    assert "postBootWithSnap:" in _WCP_JS_GATE_SCRIPT
    assert "eval(" not in _WCP_JS_GATE_SCRIPT
    assert "new Function" not in _WCP_JS_GATE_SCRIPT

    mount = SimpleNamespace(tagName="DIV", nodeType=1)
    head = SimpleNamespace(tagName="HEAD", nodeType=1)
    body = SimpleNamespace(tagName="BODY", nodeType=1)
    doc = SimpleNamespace(head=head, body=body)
    win = SimpleNamespace()
    fake_js = SimpleNamespace(window=win, document=doc, undefined=object(), null=object())

    js_snap = SimpleNamespace(
        snapshot={"t": 1, "id": "m1", "tag": "div", "attrs": {"id": "webcompy-app"}, "children": []},
        body={"t": 1, "id": "__body__", "tag": "body", "attrs": {}, "children": []},
        head_snapshot=[],
        hydration_data='{"signals":{}}',
        mount_id="m1",
        ids_json=json.dumps(["m1"]),
        refs=[mount],
        parent_of_json=json.dumps({"m1": "__body__"}),
        children_ids_json=json.dumps({"__head__": [], "__body__": ["m1"], "m1": []}),
        inert_ids_json=json.dumps({}),
    )
    win.__wcp_js_gate = SimpleNamespace(
        isNullish=lambda v: v is None,
        call=lambda obj, prop, args=(): [True, getattr(obj, prop)(*(args or ())), "", ""],
        set=lambda obj, prop, val: [True, setattr(obj, prop, val), "", ""],
        get=lambda obj, prop: [True, getattr(obj, prop, None), "", ""],
        construct=lambda ctor, args=(): [True, ctor(*(args or ())), "", ""],
        same=lambda a, b: a is b,
        snapshotDom=lambda _d, _ms: [True, js_snap, "", ""],
    )
    snap = build_plan_beta_snapshot(doc, mount_selector="#webcompy-app", js_mod=fake_js, win=win)
    assert snap["mount_id"] == "m1"
    assert snap["nodes"]["m1"] is mount
    assert snap["hydration_data"] == '{"signals":{}}'
    assert snap["_js_snap"] is js_snap


def test_boot_shows_loading_error_ui_on_worker_connect_failure_and_keeps_reload_active() -> None:
    async def _run() -> None:
        fake_js = _make_fake_js()
        doc = fake_js.document
        win = fake_js.window
        reload_calls: list[str] = []
        win.location = types.SimpleNamespace(
            href="http://127.0.0.1:8080/",
            origin="http://127.0.0.1:8080",
            pathname="/",
            search="",
            hash="",
            reload=lambda: reload_calls.append("reloaded"),
        )

        loading_root = _FakeDOMNode(1, "div", attrs={"id": "webcompy-loading"}, owner_doc=doc)
        substatus_el = _FakeDOMNode(1, "div", attrs={"data-wc-substatus": ""}, owner_doc=doc)
        timeout_el = _FakeDOMNode(1, "div", attrs={"data-wc-timeout": ""}, owner_doc=doc)
        reload_el = _FakeDOMNode(1, "button", attrs={"data-wc-reload": ""}, owner_doc=doc)
        timeout_el.appendChild(reload_el)
        loading_root.appendChild(substatus_el)
        loading_root.appendChild(timeout_el)
        doc.body.appendChild(loading_root)

        manifest = {"v": 1, "app_worker": {"script": "/missing_worker.py", "config": {}}}
        manifest_script = _FakeDOMNode(
            1, "script", attrs={"id": "wc-manifest", "type": "application/json"}, owner_doc=doc
        )
        manifest_script.textContent = json.dumps(manifest)
        doc.body.appendChild(manifest_script)

        fake_js.MessageChannel = _FakeMessageChannel
        fake_js.URL = _FakeURL
        win.MessageChannel = _FakeMessageChannel
        win.URL = _FakeURL

        def _failing_factory(_url: str, _opts: Any) -> Any:
            raise RuntimeError("Worker 404 failed")

        with pytest.raises(RuntimeError, match="Worker 404 failed"):
            await boot_hybrid_main(
                js_mod=fake_js,
                worker_factory=_failing_factory,
            )

        assert timeout_el.hidden is False
        assert "Worker 404 failed" in substatus_el.textContent
        reload_el.dispatch(_FakeEvent("click"))
        assert reload_calls == ["reloaded"]

    asyncio.run(_run())


def test_boot_shows_loading_error_ui_immediately_on_pre_hydration_worker_error_and_pagehide_disposes() -> None:
    async def _run() -> None:
        fake_js = _make_fake_js()
        doc = fake_js.document
        win = fake_js.window
        reload_calls: list[str] = []
        win.location = types.SimpleNamespace(
            href="http://127.0.0.1:8080/",
            origin="http://127.0.0.1:8080",
            pathname="/",
            search="",
            hash="",
            reload=lambda: reload_calls.append("reloaded"),
        )

        loading_root = _FakeDOMNode(1, "div", attrs={"id": "webcompy-loading"}, owner_doc=doc)
        timeout_el = _FakeDOMNode(1, "div", attrs={"data-wc-timeout": ""}, owner_doc=doc)
        reload_el = _FakeDOMNode(1, "button", attrs={"data-wc-reload": ""}, owner_doc=doc)
        timeout_el.appendChild(reload_el)
        loading_root.appendChild(timeout_el)
        doc.body.appendChild(loading_root)

        ch = _FakeMessageChannel()
        port1, port2 = ch.port1, ch.port2
        rt = await boot_hybrid_main(js_mod=fake_js, app_port=port1)
        assert timeout_el.hidden is True

        port2.postMessage({"type": "worker_error", "error": "ImportError: broken app"})
        await asyncio.sleep(0)
        assert timeout_el.hidden is False
        assert "ImportError: broken app" in rt.worker_errors
        reload_el.dispatch(_FakeEvent("click"))
        assert reload_calls == ["reloaded"]

        persisted_ev = _FakeEvent("pagehide")
        persisted_ev.persisted = True  # type: ignore[attr-defined]
        win.dispatch(persisted_ev)
        assert rt._disposed is False

        unload_ev = _FakeEvent("pagehide")
        unload_ev.persisted = False  # type: ignore[attr-defined]
        win.dispatch(unload_ev)
        assert rt._disposed is True

    asyncio.run(_run())


def test_patch_applier_key_conditional_prevent_default_and_active_element() -> None:
    from webcompy.ports._remote._dom import RemoteDOMPort
    from webcompy.ports._remote._host import RemoteHostPort
    from webcompy.ports._remote._protocol import op_add_listener
    from webcompy.ports._remote._transport import RemoteTransport

    fake_js = _make_fake_js()
    doc = fake_js.document
    gate = JsGate(js_mod=fake_js)
    snap = build_plan_beta_snapshot(doc, mount_selector="#webcompy-app", gate=gate)
    sent: list[dict[str, Any]] = []
    applier = PatchApplier(
        snap["nodes"],
        doc,
        fake_js.window,
        gate,
        sent.append,
        children_ids=snap["children_ids"],
        parent_of=snap["parent_of"],
    )

    ops = [
        ["cr", "w1", "div"],
        ["cr", "w2", "input"],
        ["cr", "w3", "button"],
        ["ins", "__body__", "w1", None],
        ["ins", "w1", "w2", None],
        ["ins", "w1", "w3", None],
        op_add_listener(
            "__doc__",
            "keydown",
            0,
            "h_doc",
            (),
            prevent_keys=[
                {"key": "k", "ctrl_or_meta": True},
                {"key": "/", "ignore_editable": True},
            ],
        ),
        op_add_listener(
            "w1",
            "keydown",
            0,
            "h_trap",
            (),
            prevent_keys=[{"key": "Tab", "trap_container": True}],
        ),
    ]
    assert applier.apply_batch(1, encode_patch_jsonl(ops)) == len(ops)
    assert applier.errors == []

    modal = snap["nodes"]["w1"]
    inp = snap["nodes"]["w2"]
    btn = snap["nodes"]["w3"]
    modal.querySelectorAll = lambda _sel: [inp, btn]

    # Ctrl+k prevented, plain k not prevented
    ev_ctrl_k = _FakeEvent("keydown", key="k")
    ev_ctrl_k.ctrlKey = True  # type: ignore[attr-defined]
    doc.activeElement = btn
    doc.dispatch(ev_ctrl_k)
    assert ev_ctrl_k.prevent_called is True
    assert sent[-1]["ev"]["active_element_id"] == "w3"
    assert sent[-1]["ev"]["active_editable"] is False

    ev_plain_k = _FakeEvent("keydown", key="k")
    doc.dispatch(ev_plain_k)
    assert ev_plain_k.prevent_called is False

    # '/' prevented when non-editable, NOT prevented when input is focused
    ev_slash_ok = _FakeEvent("keydown", key="/")
    doc.activeElement = btn
    doc.dispatch(ev_slash_ok)
    assert ev_slash_ok.prevent_called is True

    ev_slash_inp = _FakeEvent("keydown", key="/")
    ev_slash_inp.target = inp
    doc.activeElement = inp
    doc.dispatch(ev_slash_inp)
    assert ev_slash_inp.prevent_called is False
    assert sent[-1]["ev"]["target_editable"] is True
    assert sent[-1]["ev"]["active_editable"] is True

    # Tab trap_container: not prevented on inp (forward), prevented on btn (forward), prevented on inp (shift)
    doc.activeElement = inp
    ev_tab_mid = _FakeEvent("keydown", key="Tab")
    modal.dispatch(ev_tab_mid)
    assert ev_tab_mid.prevent_called is False

    doc.activeElement = btn
    ev_tab_last = _FakeEvent("keydown", key="Tab")
    modal.dispatch(ev_tab_last)
    assert ev_tab_last.prevent_called is True

    doc.activeElement = inp
    ev_shift_tab_first = _FakeEvent("keydown", key="Tab")
    ev_shift_tab_first.shiftKey = True  # type: ignore[attr-defined]
    modal.dispatch(ev_shift_tab_first)
    assert ev_shift_tab_first.prevent_called is True

    # RemoteDOMPort + RemoteHostPort document.activeElement sync
    class _NoopTransport(RemoteTransport):
        def send_patch(self, batch_id: int, jsonl: str) -> None:
            pass

        def send_control(self, message: dict[str, Any], *, transfer: list[Any] | None = None) -> None:
            pass

        def close(self) -> None:
            pass

    dom_port = RemoteDOMPort(_NoopTransport())
    host_port = RemoteHostPort(dom_port)
    r_btn = dom_port.create_element("button")
    seen_active: list[Any] = []
    dom_port.add_document_event_listener(
        "keydown",
        lambda _ev: seen_active.append(host_port.create_js_global_getter("document")().activeElement),
    )
    hid = next(iter(dom_port._listeners_by_hid))
    dom_port.dispatch_event(hid, "__doc__", {"type": "keydown", "key": "Tab", "active_element_id": r_btn._id})
    assert seen_active == [r_btn]
    applier.dispose()


def test_patch_applier_ime_composition_and_rapid_typing_guard() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    gate = JsGate(js_mod=fake_js)
    snap = build_plan_beta_snapshot(doc, mount_selector="#webcompy-app", gate=gate)
    sent: list[dict[str, Any]] = []
    applier = PatchApplier(
        snap["nodes"],
        doc,
        fake_js.window,
        gate,
        sent.append,
        children_ids=snap["children_ids"],
        parent_of=snap["parent_of"],
    )

    ops = [
        ["cr", "w1", "input"],
        ["ins", "__body__", "w1", None],
        ["on", "w1", "input", 0, "h_in", ["value"]],
    ]
    assert applier.apply_batch(1, encode_patch_jsonl(ops)) == len(ops)
    inp = snap["nodes"]["w1"]
    doc.activeElement = inp

    # Rapid typing: user types 'a' (seq=1), 'ab' (seq=2), 'abc' (seq=3);
    # stale echo with seq=1 must not rewind 'abc', while fresh programmatic reset with seq=3 MUST apply while focused.
    for typed in ("a", "ab", "abc"):
        inp.value = typed
        inp.dispatch(_FakeEvent("input"))
    assert sent[-1]["ev"]["input_seq"] == 3
    assert applier.apply_batch(2, json.dumps(["pr", "w1", "value", "a", 1])) == 1
    assert inp.value == "abc"
    assert applier.apply_batch(3, json.dumps(["pr", "w1", "value", "", 3])) == 1
    assert inp.value == ""

    # IME composition: pr(value) ignored while composing, allowed after compositionend + blur
    comp_start = _FakeEvent("compositionstart")
    comp_start.target = inp
    doc.dispatch(comp_start)
    inp.value = "にほん"
    assert applier.apply_batch(4, json.dumps(["pr", "w1", "value", "reset-during-ime", 3])) == 1
    assert inp.value == "にほん"

    comp_end = _FakeEvent("compositionend")
    comp_end.target = inp
    doc.dispatch(comp_end)
    inp.value = "日本"
    blur_ev = _FakeEvent("blur")
    blur_ev.target = inp
    doc.dispatch(blur_ev)
    doc.activeElement = None

    assert applier.apply_batch(5, json.dumps(["pr", "w1", "value", "cleared", 3])) == 1
    assert inp.value == "cleared"
    applier.dispose()


def test_snapshot_large_dom_20k_skips_json_loads_and_initializes_lazily(monkeypatch: pytest.MonkeyPatch) -> None:
    import time as time_mod

    fake_js = _make_fake_js()
    doc = fake_js.document
    mount = doc.createElement("div")
    mount.setAttribute("id", "webcompy-app")
    doc.body.appendChild(mount)

    node_count = 20_000
    node_map: dict[str, Any] = {"__body__": doc.body, "s0": mount}
    parent_of: dict[str, str] = {"s0": "__body__"}
    children_ids: dict[str, list[str]] = {"__body__": ["s0"], "s0": []}
    inert_ids: dict[str, bool] = {}

    class _FastFakeNode:
        def __init__(self, nid: str) -> None:
            self.__wcp_id = nid
            self.textContent = ""
            self.attrs: dict[str, str] = {}

        def setAttribute(self, k: str, v: str) -> None:
            self.attrs[k] = v

    s0_children: list[str] = []
    for i in range(1, node_count + 1):
        nid = f"s{i}"
        node_map[nid] = _FastFakeNode(nid)
        parent_of[nid] = "s0"
        s0_children.append(nid)
    children_ids["s0"] = s0_children

    class _JsObjectMap:
        def __init__(self, backing: dict[str, Any]) -> None:
            self._backing = backing

        def __getattr__(self, key: str) -> Any:
            return self._backing.get(key)

        def __getitem__(self, key: str) -> Any:
            return self._backing[key]

        def __contains__(self, key: str) -> bool:
            return key in self._backing

    class _FakeJsSnap:
        def __init__(self) -> None:
            self.snapshot = {"id": "s0", "t": "e", "tag": "div"}
            self.body = {"id": "__body__", "t": "e", "tag": "body"}
            self.head_snapshot = {"id": "__head__", "t": "e", "tag": "head"}
            self.hydration_data: dict[str, Any] = {}
            self.mount_id = "s0"
            self.node_map = _JsObjectMap(node_map)
            self.parent_of = _JsObjectMap(parent_of)
            self.children_ids = _JsObjectMap(children_ids)
            self.inert_ids = _JsObjectMap(inert_ids)

    class _GateWithFastSnap:
        def snapshotDom(self, _doc: Any, _sel: str) -> list[Any]:
            return [True, _FakeJsSnap(), "", ""]

    gate = JsGate(js_mod=fake_js)
    fake_js.window.__wcp_js_gate = _GateWithFastSnap()

    def _forbid_json_loads(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("json.loads must not be called when JS-backed snapshot maps are present")

    monkeypatch.setattr(json, "loads", _forbid_json_loads)

    t0 = time_mod.perf_counter()
    snap = build_plan_beta_snapshot(doc, mount_selector="#webcompy-app", gate=gate, js_mod=fake_js)
    elapsed = time_mod.perf_counter() - t0

    assert elapsed < 0.25, f"Lazy 20k snapshot initialization took too long: {elapsed:.3f}s"
    assert snap["mount_id"] == "s0"
    assert snap["nodes"]["s19999"] is node_map["s19999"]
    assert snap["parent_of"]["s19999"] == "s0"
    assert len(snap["children_ids"]["s0"]) == node_count
    assert "s19999" not in snap["inert_ids"]

    monkeypatch.undo()
    applier = PatchApplier(
        snap["nodes"],
        doc,
        fake_js.window,
        gate,
        lambda _msg: None,
        children_ids=snap["children_ids"],
        parent_of=snap["parent_of"],
        inert_ids=snap["inert_ids"],
    )
    assert applier.apply_batch(1, json.dumps(["tx", "s19999", "updated"])) == 1
    assert node_map["s19999"].textContent == "updated"
    applier.dispose()


def test_loading_controller_show_error_removes_substatus_aria_hidden() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    loading = doc.createElement("div")
    loading.setAttribute("id", "webcompy-loading")
    substatus = doc.createElement("span")
    substatus.setAttribute("data-wc-substatus", "")
    substatus.setAttribute("aria-hidden", "true")
    timeout = doc.createElement("div")
    timeout.setAttribute("data-wc-timeout", "")
    timeout.hidden = True
    loading.appendChild(substatus)
    loading.appendChild(timeout)
    doc.body.appendChild(loading)

    gate = JsGate(js_mod=fake_js)
    controller = LoadingController(doc, gate, config={"stages": True, "timeout_seconds": 0})
    controller._root = loading
    controller._substatus_el = substatus
    controller._timeout_el = timeout

    controller.show_error("App Worker failed to boot")

    assert timeout.hidden is False
    assert substatus.textContent == "App Worker failed to boot"
    assert substatus.getAttribute("aria-hidden") is None


def test_lazy_js_map_discard_clears_backing_without_ffi_reads() -> None:
    from webcompy._mpy_renderer._phase1 import _LazyJsMap

    fake_js = _make_fake_js()
    gate = JsGate(js_mod=fake_js)
    backing: dict[str, Any] = {"s1": object(), "s2": object()}
    reads: list[str] = []
    writes: list[tuple[str, Any]] = []

    class _TrackingJsObj:
        def __getattr__(self, key: str) -> Any:
            reads.append(key)
            return backing.get(key)

        def __setattr__(self, key: str, value: Any) -> None:
            writes.append((key, value))
            backing[key] = value

    lazy = _LazyJsMap(_TrackingJsObj(), gate, fake_js)
    lazy.discard("s1")
    assert reads == []
    assert writes == [("s1", None)]
    assert backing["s1"] is None
    assert "s1" not in lazy
    assert lazy.get("s1") is None

    popped = lazy.pop("s2")
    assert popped is not None
    assert backing["s2"] is None
    assert "s2" not in lazy


def test_patch_scroll_to_zero_executes_immediately_and_supersedes_with_pop() -> None:
    fake_js = _make_fake_js()
    doc = fake_js.document
    win = fake_js.window
    doc.documentElement = types.SimpleNamespace(scrollHeight=5000)
    win.innerHeight = 900
    win.scrollY = 4000

    scroll_calls: list[tuple[int, int]] = []
    timers: list[tuple[int, Any]] = []

    def _scroll_to(x: int, y: int) -> None:
        scroll_calls.append((x, y))
        win.scrollY = y

    def _set_timeout(cb: Any, delay: int = 0) -> int:
        tid = len(timers) + 1
        timers.append((delay, cb))
        return tid

    win.scrollTo = _scroll_to
    win.setTimeout = _set_timeout
    win.clearTimeout = lambda _tid: None

    gate = JsGate(js_mod=fake_js)
    nodes = {"__doc__": doc, "__body__": doc.body, "__head__": doc.head, "__win__": win}
    applier = PatchApplier(nodes, doc, win, gate, lambda _msg: None)

    assert applier.apply_batch(1, encode_patch_jsonl([["scroll_to", 0, 0, 10, 1]])) == 1
    assert scroll_calls == [(0, 0)]
    assert win.scrollY == 0

    # Simulate browser scroll anchoring nudging scrollY before the 0ms guard fires
    win.scrollY = 350
    _, guard_cb = timers.pop(0)
    guard_cb()
    assert scroll_calls == [(0, 0), (0, 0)]
    assert win.scrollY == 0

    # Newer popstate scroll (seq=3) supersedes an older push guard (seq=2)
    assert applier.apply_batch(2, encode_patch_jsonl([["scroll_to", 0, 0, 10, 2]])) == 1
    assert applier.apply_batch(3, encode_patch_jsonl([["scroll_to", 0, 1500, 10, 3]])) == 1
    while timers:
        _, cb = timers.pop(0)
        cb()
    assert scroll_calls[-1] == (0, 1500)
    assert win.scrollY == 1500
    applier.dispose()
