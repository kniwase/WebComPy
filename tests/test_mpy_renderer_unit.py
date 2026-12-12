"""CPython unit tests for webcompy._mpy_renderer modules."""

from __future__ import annotations

import json
import types
from typing import Any

import pytest

from webcompy._mpy_renderer._gate import JsError, JsGate, is_js_nullish, safe_call, safe_get, safe_new, safe_set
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


class _FakeWindow:
    def __init__(self, gate_obj: Any = None) -> None:
        if gate_obj is not None:
            self.__dict__["__wcp_js_gate"] = gate_obj
        self.listeners: list[tuple[str, Any]] = []

    def addEventListener(self, event_type: str, listener: Any, _capture: bool = False) -> None:
        self.listeners.append((event_type, listener))

    def removeEventListener(self, event_type: str, listener: Any, _capture: bool = False) -> None:
        self.listeners = [(t, fn) for (t, fn) in self.listeners if not (t == event_type and fn is listener)]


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
            val = obj[prop] if isinstance(obj, dict) else getattr(obj, prop)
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


def _make_fake_js(preinstalled_gate: Any = None) -> types.SimpleNamespace:
    undef = _FakeUndefined()
    win = _FakeWindow(gate_obj=preinstalled_gate)
    return types.SimpleNamespace(
        undefined=undef,
        window=win,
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
