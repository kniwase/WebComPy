"""CPython unit tests for webcompy._mpy_renderer modules."""

from __future__ import annotations

import asyncio
import json
import types
from typing import Any

import pytest

from webcompy._mpy_renderer._gate import JsError, JsGate, is_js_nullish, safe_call, safe_get, safe_new, safe_set
from webcompy._mpy_renderer._loading import STAGE_CEILINGS, LoadingController
from webcompy._mpy_renderer._phase1 import Phase1ManifestRuntime, build_plan_beta_snapshot
from webcompy._mpy_renderer._security import (
    ALLOWED_CALL_METHODS,
    ALLOWED_PROPS,
    BLOCKED_ATTRS,
    BLOCKED_TAGS,
    SecurityPolicyError,
    validate_patch_op,
)
from webcompy._mpy_renderer._sources import MPY_RENDERER_MODULES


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
    ) -> None:
        self.nodeType = node_type
        self.tagName = tag_or_name.upper() if node_type == 1 else ""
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
            attr_expr = rest[:-1]
            if tag and self.tagName.lower() != tag.lower():
                return False
            if "=" in attr_expr:
                k, _, v = attr_expr.partition("=")
                return self._attrs.get(k.strip()) == v.strip().strip("'\"")
            return attr_expr.strip() in self._attrs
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
            val = obj[prop] if isinstance(obj, dict) else getattr(obj, str(prop))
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
