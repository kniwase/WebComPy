# browser-dualrun: skip
"""Unit tests for Pyodide 314.0.3 FFI fixes, SVG/MathML foreign_ns, host custom element bridge, and prebuild v2."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from webcompy.components._libs import WebComPyComponentException
from webcompy.di import DIScope
from webcompy.exception import WebComPyException
from webcompy.ports._keys import FFI_PORT_KEY
from webcompy.template._parser import TemplateElement, parse_template
from webcompy.ui.headless._overlay_utils import trap_focus
from webcompy_server._prebuild import load_prebuild_manifest


def _install_fake_js_and_pyodide(
    monkeypatch: pytest.MonkeyPatch,
    *,
    create_proxy: Any = None,
    to_js: Any = None,
    jsnull: Any = None,
    from_entries: Any = None,
) -> tuple[list[tuple[Any, dict[str, Any]]], list[Any]]:
    to_js_calls: list[tuple[Any, dict[str, Any]]] = []
    proxy_calls: list[Any] = []

    class _FakeProxy:
        def __init__(self, fn: Any) -> None:
            self.fn = fn
            self.destroyed = False

        def __call__(self, *args: Any, **kwargs: Any) -> Any:
            return self.fn(*args, **kwargs)

        def destroy(self) -> None:
            self.destroyed = True

    def _default_to_js(value: Any, **kwargs: Any) -> Any:
        to_js_calls.append((value, kwargs))
        converter = kwargs.get("dict_converter")
        if converter is not None and isinstance(value, dict):
            return converter(value.items())
        return value

    def _default_create_proxy(fn: Any) -> _FakeProxy:
        proxy = _FakeProxy(fn)
        proxy_calls.append(proxy)
        return proxy

    js_mod = ModuleType("js")
    object_from_entries = from_entries or (lambda items: {"__plain_js_object__": dict(items)})
    js_mod.Object = SimpleNamespace(  # type: ignore[attr-defined]
        fromEntries=object_from_entries,
        assign=lambda target, src: target.update(src),
    )

    pyodide_mod = ModuleType("pyodide")
    ffi_mod = ModuleType("pyodide.ffi")
    ffi_mod.create_proxy = create_proxy or _default_create_proxy  # type: ignore[attr-defined]
    ffi_mod.to_js = to_js or _default_to_js  # type: ignore[attr-defined]
    ffi_mod.jsnull = jsnull  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "js", js_mod)
    monkeypatch.setitem(sys.modules, "pyodide", pyodide_mod)
    monkeypatch.setitem(sys.modules, "pyodide.ffi", ffi_mod)
    return to_js_calls, proxy_calls


def test_trap_focus_retains_proxy_and_destroys_on_cleanup() -> None:
    created: list[Any] = []
    destroyed: list[Any] = []
    added: list[tuple[str, Any]] = []
    removed: list[tuple[str, Any]] = []

    class _Proxy:
        def __init__(self, fn: Any) -> None:
            self.fn = fn

    class _FakeFFI:
        def create_proxy(self, obj: Any) -> Any:
            p = _Proxy(obj)
            created.append(p)
            return p

        def destroy_proxy(self, proxy: Any) -> None:
            destroyed.append(proxy)

    class _FakeRoot:
        def addEventListener(self, event: str, listener: Any) -> None:
            added.append((event, listener))

        def removeEventListener(self, event: str, listener: Any) -> None:
            removed.append((event, listener))

    scope = DIScope({FFI_PORT_KEY: _FakeFFI()})
    with scope:
        cleanup = trap_focus(_FakeRoot())  # type: ignore[arg-type]

    assert len(created) == 1
    assert added == [("keydown", created[0])]
    assert destroyed == []

    cleanup()
    cleanup()
    assert removed == [("keydown", created[0])]
    assert destroyed == [created[0]]


def test_history_port_push_and_replace_use_to_js_object(monkeypatch: pytest.MonkeyPatch) -> None:
    import webcompy.ports._browser._history as hist_mod

    to_js_calls, _ = _install_fake_js_and_pyodide(monkeypatch)
    pushed: list[tuple[Any, Any, str]] = []
    replaced: list[tuple[Any, Any, str]] = []

    fake_history = SimpleNamespace(
        pushState=lambda state, title, url: pushed.append((state, title, url)),
        replaceState=lambda state, title, url: replaced.append((state, title, url)),
        state=None,
    )
    fake_browser = SimpleNamespace(
        window=SimpleNamespace(
            history=fake_history,
            location=SimpleNamespace(pathname="/", search="", hash=""),
            addEventListener=lambda *_a: None,
            removeEventListener=lambda *_a: None,
        )
    )
    monkeypatch.setattr(hist_mod, "IS_BROWSER_MAIN", True)
    monkeypatch.setattr(hist_mod, "_raw_browser", fake_browser)

    port = hist_mod.BrowserHistoryPort(mode="history")
    port.push_url("/next", {"scroll": 42})
    port.replace_url("/done", None)

    assert len(to_js_calls) == 1
    assert to_js_calls[0][0] == {"scroll": 42}
    assert to_js_calls[0][1]["dict_converter"] is sys.modules["js"].Object.fromEntries
    assert pushed == [({"__plain_js_object__": {"scroll": 42}}, None, "/next/")]
    assert replaced == [(None, None, "/done/")]


def test_browser_ffi_and_custom_element_use_plain_js_object_conversion(monkeypatch: pytest.MonkeyPatch) -> None:
    import webcompy.ports._browser._custom_element as ce_mod
    import webcompy.ports._browser._ffi as ffi_mod

    to_js_calls, proxy_calls = _install_fake_js_and_pyodide(monkeypatch)
    fake_browser = SimpleNamespace(
        Object=sys.modules["js"].Object,
        globalThis=SimpleNamespace(),
        window=SimpleNamespace(
            customElements=SimpleNamespace(get=lambda _n: None, define=lambda *_a: None),
            eval=lambda _s: SimpleNamespace(),
        ),
    )
    monkeypatch.setattr(ffi_mod, "IS_BROWSER_MAIN", True)
    monkeypatch.setattr(ffi_mod, "_raw_browser", fake_browser)
    monkeypatch.setattr(ce_mod, "IS_BROWSER_MAIN", True)
    monkeypatch.setattr(ce_mod, "_raw_browser", fake_browser)

    ffi_port = ffi_mod.BrowserFFIPort()
    converted = ffi_port.to_js({"a": 1})
    assert converted == {"__plain_js_object__": {"a": 1}}
    assert to_js_calls[0][1]["dict_converter"] is sys.modules["js"].Object.fromEntries

    ce_port = ce_mod.BrowserCustomElementPort()
    node = SimpleNamespace()
    binding = ce_port.bind(
        node,  # type: ignore[arg-type]
        observed_attributes=("data-x",),
        on_connected=lambda: None,
        on_disconnected=lambda: None,
        on_attribute_changed=lambda _n, _v: None,
    )
    assert len(proxy_calls) == 1
    assert node.__webcompyBinding == {"__plain_js_object__": {"notify": proxy_calls[0]}}
    assert to_js_calls[-1][1]["dict_converter"] is sys.modules["js"].Object.fromEntries
    binding.dispose()
    assert proxy_calls[0].destroyed is True


@pytest.mark.asyncio
async def test_ajax_fetch_form_element_uses_to_js_for_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    import webcompy.ajax._fetch as ajax_mod
    import webcompy.ports._browser._raw as raw_mod

    recorded_headers: list[Any] = []
    create_proxy_called = False
    to_js_called_with: list[Any] = []

    class _FakeFFI:
        def to_js(self, obj: Any) -> Any:
            to_js_called_with.append(obj)
            return {"__js_headers__": dict(obj)}

        def create_proxy(self, _obj: Any) -> Any:
            nonlocal create_proxy_called
            create_proxy_called = True
            raise AssertionError("form_element headers must use to_js, not create_proxy")

    class _FakeResponse:
        status = 200
        statusText = "OK"
        ok = True

        def __init__(self) -> None:
            self.headers = {"content-type": "text/plain"}

        async def text(self) -> str:
            return "ok"

    async def _fake_fetch(_url: str, *, method: str, headers: Any, body: Any) -> _FakeResponse:
        recorded_headers.append(headers)
        return _FakeResponse()

    fake_browser = SimpleNamespace(
        FormData=SimpleNamespace(new=lambda node: ("form-data", node)),
        fetch=_fake_fetch,
    )
    monkeypatch.setattr(raw_mod, "browser", fake_browser)

    form_ref = SimpleNamespace(node="<form>")
    scope = DIScope({FFI_PORT_KEY: _FakeFFI()})
    with scope:
        res = await ajax_mod.HttpClient.request(
            "POST",
            "/submit",
            headers={"X-Custom": "1"},
            form_element=form_ref,  # type: ignore[arg-type]
        )

    assert res.text == "ok"
    assert create_proxy_called is False
    assert to_js_called_with == [{"X-Custom": "1"}]
    assert recorded_headers == [{"__js_headers__": {"X-Custom": "1"}}]


def _find_elements(nodes: list[Any], tag: str) -> list[TemplateElement]:
    found: list[TemplateElement] = []
    for node in nodes:
        if isinstance(node, TemplateElement):
            if node.tag_name.lower() == tag.lower():
                found.append(node)
            found.extend(_find_elements(node.children, tag))
    return found


def test_template_parser_foreign_ns_svg_foreignobject_and_mathml() -> None:
    svg_nodes = parse_template('<svg><g><circle r="5"></circle></g></svg>')
    svg_el = _find_elements(svg_nodes, "svg")[0]
    g_el = _find_elements(svg_nodes, "g")[0]
    circle_el = _find_elements(svg_nodes, "circle")[0]
    assert svg_el._static_children is None
    assert g_el._static_children is None
    assert circle_el._static_children is None

    fo_nodes = parse_template("<svg><foreignObject><div><span>hi</span></div></foreignObject></svg>")
    fo_el = _find_elements(fo_nodes, "foreignObject")[0]
    div_el = _find_elements(fo_nodes, "div")[0]
    assert fo_el._static_children is None
    assert div_el._static_children is not None

    math_nodes = parse_template("<math><mrow><mi>x</mi></mrow></math>")
    math_el = _find_elements(math_nodes, "math")[0]
    mrow_el = _find_elements(math_nodes, "mrow")[0]
    assert math_el._static_children is None
    assert mrow_el._static_children is None


def test_custom_element_port_delegates_to_host_bridge_and_falls_back_to_eval(monkeypatch: pytest.MonkeyPatch) -> None:
    import webcompy.ports._browser._custom_element as ce_mod

    _install_fake_js_and_pyodide(monkeypatch)
    host_calls: list[tuple[str, Any, str]] = []
    eval_calls: list[str] = []
    registry_define_calls: list[tuple[str, Any]] = []

    host = SimpleNamespace(defineCustomElement=lambda name, obs, key: host_calls.append((name, obs, key)))
    fake_browser = SimpleNamespace(
        globalThis=SimpleNamespace(__webcompy_host__=host),
        window=SimpleNamespace(
            customElements=SimpleNamespace(
                get=lambda _n: None,
                define=lambda name, cls: registry_define_calls.append((name, cls)),
            ),
            eval=lambda src: eval_calls.append(src) or SimpleNamespace(),
        ),
    )
    monkeypatch.setattr(ce_mod, "IS_BROWSER_MAIN", True)
    monkeypatch.setattr(ce_mod, "_raw_browser", fake_browser)

    port = ce_mod.BrowserCustomElementPort()
    port.ensure_defined("my-el", ("label",), "key-1")
    port.ensure_defined("my-el", ("label",), "key-1")
    assert host_calls == [("my-el", ["label"], "key-1")]
    assert eval_calls == []
    assert registry_define_calls == []

    def _reject_host(_name: str, _obs: Any, _key: str) -> None:
        raise RuntimeError("already defined")

    host.defineCustomElement = _reject_host
    with pytest.raises(WebComPyComponentException, match="incompatible metadata"):
        port.ensure_defined("my-el", ("other",), "key-2")

    monkeypatch.setattr(fake_browser, "globalThis", SimpleNamespace())
    fallback_port = ce_mod.BrowserCustomElementPort()
    fallback_port.ensure_defined("fallback-el", ("value",), "key-f")
    assert len(eval_calls) == 1
    assert len(registry_define_calls) == 1
    assert registry_define_calls[0][0] == "fallback-el"


def test_load_prebuild_manifest_rejects_schema_version_1(tmp_path: Path) -> None:
    manifest_path = tmp_path / "prebuild.json"
    manifest_path.write_text(json.dumps({"schema_version": 1}), encoding="utf-8")

    with pytest.raises(WebComPyException, match="schema_version=1"):
        load_prebuild_manifest(tmp_path)
