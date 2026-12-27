from __future__ import annotations

from typing import Any, cast

import pytest

from webcompy.app.styles import reactive_block, reactive_style
from webcompy.signal import Signal


class TestReactiveStyleHelper:
    def test_static_string_value(self):
        result = reactive_style(":root", {"--x": "red"}).value
        assert result == ":root {\n  --x: red;\n}"

    def test_multiple_vars(self):
        result = reactive_style(":root", {"--x": "red", "--y": "blue"}).value
        assert result == ":root {\n  --x: red;\n  --y: blue;\n}"

    def test_signal_value(self):
        sig = Signal("red")
        result = reactive_style(":root", {"--x": sig}).value
        assert "--x: red" in result
        sig.value = "blue"
        result = reactive_style(":root", {"--x": sig}).value
        assert "--x: blue" in result

    def test_callable_value(self):
        def _get():
            return "from_callable"

        result = reactive_style(":root", {"--x": _get}).value
        assert "--x: from_callable" in result

    def test_mixed_value_types(self):
        sig = Signal("dynamic")
        result = reactive_style(
            ":root",
            {"--a": "static", "--b": sig, "--c": lambda: "callable"},
        ).value
        assert "--a: static" in result
        assert "--b: dynamic" in result
        assert "--c: callable" in result

    def test_signal_change_triggers_recompute(self):
        sig = Signal("first")
        cs = reactive_style(":root", {"--x": sig})
        assert "--x: first" in cs.value
        sig.value = "second"
        assert "--x: second" in cs.value

    def test_empty_vars_returns_empty_string(self):
        assert reactive_style(":root", {}).value == ""

    def test_callable_returning_empty_string(self):
        def _get():
            return ""

        result = reactive_style(":root", {"--x": _get}).value
        assert "--x" in result
        assert ";" in result


class TestReactiveBlockHelper:
    def test_static_string(self):
        result = reactive_block("body", "color: red;").value
        assert result == "body {\ncolor: red;\n}"

    def test_signal_value_is_wrapped_verbatim(self):
        sig = Signal("red")
        result = reactive_block("body", sig).value
        assert "color:" not in result
        assert result == "body {\nred\n}"

    def test_callable_value(self):
        result = reactive_block("body", lambda: "color: blue;").value
        assert result == "body {\ncolor: blue;\n}"

    def test_signal_change_triggers_recompute(self):
        sig = Signal("first")
        cb = reactive_block("body", sig)
        assert "first" in cb.value
        sig.value = "second"
        assert "second" in cb.value

    def test_empty_string_content(self):
        result = reactive_block("body", "").value
        assert result == "body {\n\n}"


class TestHeadElementAppStyle:
    def test_append_style_static_string(self):
        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.elements._head import HeadElement
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_server.ports._dom import ServerDOMPort

        port = ServerDOMPort()
        head_props = HeadPropsStore()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        scope.provide(_COMPONENT_STORE_KEY, ComponentStore())
        token = _active_di_scope.set(scope)
        try:
            head_element = HeadElement(head_props)
            head_element.append_style(".my-class { color: red; }")
            html = head_element.get_head_content_html()
            assert 'data-webcompy-dynamic="0"' in html
            assert ".my-class { color: red; }" in html
        finally:
            _active_di_scope.reset(token)

    def test_append_style_computed_ssr_value(self):
        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.elements._head import HeadElement
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_server.ports._dom import ServerDOMPort

        port = ServerDOMPort()
        head_props = HeadPropsStore()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        scope.provide(_COMPONENT_STORE_KEY, ComponentStore())
        token = _active_di_scope.set(scope)
        try:
            head_element = HeadElement(head_props)
            sig = Signal("blue")
            cs = reactive_style(":root", {"--color": sig})
            head_element.append_style(cs)
            html = head_element.get_head_content_html()
            assert "--color: blue" in html

            sig.value = "red"
            html = head_element.get_head_content_html()
            assert "--color: red" in html
        finally:
            _active_di_scope.reset(token)

    def test_multiple_appends_separate_elements(self):
        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.elements._head import HeadElement
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_server.ports._dom import ServerDOMPort

        port = ServerDOMPort()
        head_props = HeadPropsStore()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        scope.provide(_COMPONENT_STORE_KEY, ComponentStore())
        token = _active_di_scope.set(scope)
        try:
            head_element = HeadElement(head_props)
            head_element.append_style(".a { color: red; }")
            head_element.append_style(".b { color: blue; }")
            head_element.append_style(".c { color: green; }")
            html = head_element.get_head_content_html()
            assert 'data-webcompy-dynamic="0"' in html
            assert 'data-webcompy-dynamic="1"' in html
            assert 'data-webcompy-dynamic="2"' in html
            assert ".a" in html
            assert ".b" in html
            assert ".c" in html
        finally:
            _active_di_scope.reset(token)

    @pytest.mark.asyncio
    async def test_browser_path_injects_dynamic_style(self, monkeypatch):
        monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", True)

        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.elements._head import HeadElement
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        head_props = HeadPropsStore()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        scope.provide(_COMPONENT_STORE_KEY, ComponentStore())
        token = _active_di_scope.set(scope)
        try:
            head_element = HeadElement(head_props)
            head_element.append_style(".dyn { color: red; }")
            await head_element._render()

            head_el = port.query_selector("head")
            assert head_el is not None
            dyn_el = _find_child_by_tag_attr(head_el, "style", "data-webcompy-dynamic", "0")
            assert dyn_el is not None
            assert ".dyn" in (dyn_el.textContent or "")
        finally:
            _active_di_scope.reset(token)

    @pytest.mark.asyncio
    async def test_signal_change_updates_dynamic_style(self, monkeypatch):
        monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", True)

        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.elements._head import HeadElement
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        head_props = HeadPropsStore()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        scope.provide(_COMPONENT_STORE_KEY, ComponentStore())
        token = _active_di_scope.set(scope)
        try:
            head_element = HeadElement(head_props)
            sig = Signal("blue")
            cs = reactive_style(":root", {"--x": sig})
            head_element.append_style(cs)
            await head_element._render()

            head_el = port.query_selector("head")
            dyn_el = _find_child_by_tag_attr(head_el, "style", "data-webcompy-dynamic", "0")
            assert dyn_el is not None
            assert "--x: blue" in (dyn_el.textContent or "")

            sig.value = "red"
            assert "--x: red" in (dyn_el.textContent or "")
        finally:
            _active_di_scope.reset(token)

    def test_cleanup_disposes_style_subscriptions(self, monkeypatch):
        monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", True)

        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.elements._head import HeadElement
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        head_props = HeadPropsStore()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        scope.provide(_COMPONENT_STORE_KEY, ComponentStore())
        token = _active_di_scope.set(scope)
        try:
            head_element = HeadElement(head_props)
            sig = Signal("blue")
            cs = reactive_style(":root", {"--x": sig})
            head_element.append_style(cs)

            consumer_count_before = _count_consumers(cs)
            assert consumer_count_before == 1
            assert len(head_element._style_callbacks) == 1

            head_element._cleanup_consumers()

            assert len(head_element._style_callbacks) == 0
            consumer_count_after = _count_consumers(cs)
            assert consumer_count_after == 0

            sig.value = "red"
            assert _count_consumers(cs) == 0
        finally:
            _active_di_scope.reset(token)

    def test_cleanup_removes_orphaned_style_elements(self, monkeypatch):
        """Regression test for PR #178 sixth-round review: when the render
        context is disposed, ``_cleanup_consumers`` MUST also remove any
        ``<style data-webcompy-cid>`` and ``<style data-webcompy-cid-rx>``
        elements that the head element emitted. Without this, the elements
        accumulate in the document <head> across app lifecycle events
        (re-renders, navigation, theme toggles that trigger re-renders)."""
        monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", True)

        import asyncio

        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import (
            ComponentGenerator,
            ComponentStore,
        )
        from webcompy.components._reactive_scoped_style import (
            reactive_scoped_style,
        )
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.elements._head import HeadElement
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        head_props = HeadPropsStore()
        store = ComponentStore()

        def _noop(_: object) -> None:
            pass

        gen_static = ComponentGenerator("StaticCid", _noop, custom_element_name="static-cid")
        gen_static._style = {".x": {"color": "red"}}
        store.add_component("StaticCid", gen_static)

        gen_rx = ComponentGenerator("ReactiveCid", _noop, custom_element_name="reactive-cid")
        rx_style = reactive_scoped_style(lambda: {".y": {"color": "blue"}})
        rx_style._bind(gen_rx._id, host_tag="test-component")
        gen_rx._reactive_styles.append(rx_style)
        store.add_component("ReactiveCid", gen_rx)

        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        scope.provide(_COMPONENT_STORE_KEY, store)
        token = _active_di_scope.set(scope)
        try:
            head_element = HeadElement(head_props)
            asyncio.run(head_element._render())

            head_el = port.query_selector("head")
            assert head_el is not None
            cid_static_el = _find_child_by_tag_attr(head_el, "style", "data-webcompy-cid", gen_static._id)
            assert cid_static_el is not None
            cid_rx_attr = f"{gen_rx._id}-0"
            cid_rx_el = _find_child_by_tag_attr(head_el, "style", "data-webcompy-cid-rx", cid_rx_attr)
            assert cid_rx_el is not None

            head_element._cleanup_consumers()

            head_el = port.query_selector("head")
            assert head_el is not None
            cid_static_after = _find_child_by_tag_attr(head_el, "style", "data-webcompy-cid", gen_static._id)
            assert cid_static_after is None
            cid_rx_after = _find_child_by_tag_attr(head_el, "style", "data-webcompy-cid-rx", cid_rx_attr)
            assert cid_rx_after is None
        finally:
            _active_di_scope.reset(token)

    def test_dynamic_style_callback_resolves_dom_at_registration(self, monkeypatch):
        """Regression test for PR #178 review: the _subscribe_callback
        registered by ``append_style`` MUST resolve the DOM port once at
        registration time (not on every signal update) so that a late
        callback firing after the render context is disposed does not
        raise ``InjectionError``."""
        monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", True)

        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.elements._head import HeadElement
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        head_props = HeadPropsStore()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        scope.provide(_COMPONENT_STORE_KEY, ComponentStore())
        token = _active_di_scope.set(scope)
        try:
            head_element = HeadElement(head_props)
            sig = Signal("blue")
            cs = reactive_style(":root", {"--x": sig})
            head_element.append_style(cs)
        finally:
            _active_di_scope.reset(token)

        assert len(head_element._style_callbacks) == 1
        sig.value = "red"

    def test_append_script_pre_paint_routes_to_pre_paint_list(self):
        from webcompy.app import WebComPyApp
        from webcompy.components._generator import define_component
        from webcompy.elements import raw as html
        from webcompy_testing import create_test_app

        @define_component()
        def PrePaintScriptRoot(_):
            return html.DIV({}, "ok")

        app = create_test_app(root_component=PrePaintScriptRoot)
        assert isinstance(app, WebComPyApp)
        app.append_script({"type": "text/javascript"}, "window.__deferred = 1;", pre_paint=True)

        ctx = app.create_render_context()
        try:
            ctx.append_script({"type": "text/javascript"}, "window.__direct = 2;", pre_paint=True)
            ctx.append_script({"type": "text/javascript"}, "window.__normal = 3;", in_head=True)
            assert ctx._root is not None
            head_el = ctx._root._head_element
            assert len(head_el._pre_paint_scripts) == 2
            assert head_el._pre_paint_scripts[0][1] == "window.__deferred = 1;"
            assert head_el._pre_paint_scripts[1][1] == "window.__direct = 2;"
            assert len(head_el._scripts_head) == 1
            assert head_el._scripts_head[0][1] == "window.__normal = 3;"
            assert ctx.scripts == []
        finally:
            ctx.dispose()

    @pytest.mark.asyncio
    async def test_head_render_and_subscriber_skip_redundant_text_content_writes(self, monkeypatch):
        monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", True)

        from webcompy.components._component import HeadPropsStore
        from webcompy.components._generator import ComponentStore
        from webcompy.di._keys import _COMPONENT_STORE_KEY
        from webcompy.di._scope import DIScope, _active_di_scope
        from webcompy.elements._head import HeadElement
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_testing._ports import FakeBrowserDOMPort

        port = FakeBrowserDOMPort()
        head_el = port.query_selector("head")
        assert head_el is not None
        pre_el = port.create_element("style")
        pre_el.setAttribute("data-webcompy-dynamic", "0")
        pre_el.textContent = ":root {\n  --x: dark;\n}"
        head_el.appendChild(pre_el)
        writes_before_render = pre_el.textContent_write_count

        head_props = HeadPropsStore()
        scope = DIScope()
        scope.provide(DOM_PORT_KEY, port)
        scope.provide(_COMPONENT_STORE_KEY, ComponentStore())
        token = _active_di_scope.set(scope)
        try:
            head_element = HeadElement(head_props)
            sig = Signal("dark")
            head_element.append_style(reactive_style(":root", {"--x": sig}))
            await head_element._render()
            assert pre_el.textContent_write_count == writes_before_render

            sig.value = "light"
            assert pre_el.textContent_write_count == writes_before_render + 1
            assert "--x: light" in (pre_el.textContent or "")

            # Simulate pre-paint having already set target CSS before subscriber fires
            pre_el.textContent = ":root {\n  --x: solarized;\n}"
            writes_after_prepaint = pre_el.textContent_write_count
            sig.value = "solarized"
            assert pre_el.textContent_write_count == writes_after_prepaint
        finally:
            _active_di_scope.reset(token)


class TestPrePaintStyleDefinition:
    def test_pre_paint_vars_builds_frozen_hashable_spec(self):
        from dataclasses import FrozenInstanceError

        from webcompy.app import PrePaintStyle, pre_paint_vars, use_pre_paint_style
        from webcompy.app.styles import PrePaintStyle as StylesPrePaintStyle

        assert PrePaintStyle is StylesPrePaintStyle
        assert callable(use_pre_paint_style)

        spec = pre_paint_vars(
            key="ui-density",
            storage="local_storage",
            default="comfortable",
            variants={
                "comfortable": {"--row-py": "0.75rem"},
                "compact": {"--row-py": "0.35rem"},
            },
        )
        assert spec.key == "ui-density"
        assert spec.storage == "local_storage"
        assert spec.default == "comfortable"
        assert spec.variants["comfortable"] == ":root {\n  --row-py: 0.75rem;\n}"
        assert spec.variants["compact"] == ":root {\n  --row-py: 0.35rem;\n}"

        with pytest.raises(FrozenInstanceError):
            cast("Any", spec).key = "other"
        with pytest.raises(TypeError):
            cast("Any", spec.variants)["compact"] = "mutated"

        other = pre_paint_vars(
            key="ui-density",
            storage="local_storage",
            default="comfortable",
            variants={
                "compact": {"--row-py": "0.35rem"},
                "comfortable": {"--row-py": "0.75rem"},
            },
        )
        assert spec == other
        assert hash(spec) == hash(other)
        assert {spec: 1}[other] == 1

    def test_pre_paint_style_validation_errors(self):
        from webcompy.app import PrePaintStyle, pre_paint_vars

        with pytest.raises(ValueError, match="storage"):
            PrePaintStyle(key="k", variants={"a": ""}, default="a", storage=cast("Any", "indexeddb"))

        with pytest.raises(ValueError, match="default"):
            PrePaintStyle(key="k", variants={"a": ""}, default="missing")

        with pytest.raises(ValueError, match="variants"):
            PrePaintStyle(key="k", variants={}, default="a")

        with pytest.raises(ValueError, match="key"):
            PrePaintStyle(key="", variants={"a": ""}, default="a")

        with pytest.raises(ValueError, match="default"):
            pre_paint_vars(
                key="k",
                variants={"a": {"--x": "1"}},
                default="b",
            )

        with pytest.raises(ValueError, match="selector"):
            pre_paint_vars(key="k", variants={"a": {"--x": "1"}}, default="a", selector="  ")


class _FakeStorage:
    def __init__(self, initial: dict[str, str] | None = None) -> None:
        self.data: dict[str, str] = dict(initial or {})
        self.writes: list[tuple[str, str]] = []

    def getItem(self, key: str) -> str | None:
        return self.data.get(key)

    def setItem(self, key: str, value: str) -> None:
        self.data[key] = value
        self.writes.append((key, value))


class TestPrePaintStyleRuntime:
    def test_shared_runner_emitted_once_and_ordered_before_pre_paint_scripts_and_links(self):
        from webcompy.app import PrePaintStyle, pre_paint_vars
        from webcompy.components._generator import define_component
        from webcompy.elements import raw as html
        from webcompy_testing import create_test_app

        @define_component()
        def PrePaintRoot(_):
            return html.DIV({}, "hello")

        spec_a = PrePaintStyle(
            key="spec_a",
            variants={"a1": ":root { --a: 1; }", "a2": ":root { --a: 2; }"},
            default="a1",
            storage="cookie",
        )
        spec_b = pre_paint_vars(
            key="spec_b",
            variants={"b1": {"--b": "10px"}, "b2": {"--b": "20px"}},
            default="b1",
            storage="local_storage",
        )
        app = create_test_app(root_component=PrePaintRoot)
        app.set_head({"link": [{"rel": "stylesheet", "href": "/app.css"}]})
        app.append_script({"id": "user-pre-paint"}, "window.__p = 1;", in_head=True, pre_paint=True)
        app.append_style(spec_a)
        app.append_style(spec_b)

        ctx = app.create_render_context("/", cookie_header="spec_a=a2")
        try:
            assert ctx._root is not None
            head_html = ctx._root._head_element.get_head_content_html()
        finally:
            ctx.dispose()

        assert head_html.count('id="wc-pre-paint"') == 1
        assert 'data-webcompy-ssr-variant="a2"' in head_html
        assert 'data-webcompy-ssr-variant="b1"' in head_html

        style_a_pos = head_html.index('data-webcompy-ssr-variant="a2"')
        style_b_pos = head_html.index('data-webcompy-ssr-variant="b1"')
        runner_pos = head_html.index('id="wc-pre-paint"')
        user_script_pos = head_html.index('id="user-pre-paint"')
        link_pos = head_html.index('href="/app.css"')
        assert style_a_pos < style_b_pos < runner_pos < user_script_pos < link_pos

    def test_runner_script_omitted_when_no_pre_paint_bindings(self):
        from webcompy.components._component import HeadPropsStore
        from webcompy.di import DIScope
        from webcompy.elements._head import HeadElement
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_server.ports._dom import ServerDOMPort

        port = ServerDOMPort()
        head = HeadElement(HeadPropsStore())
        head.append_style(":root { --plain: 1; }")

        with DIScope() as scope:
            scope.provide(DOM_PORT_KEY, port)
            html_out = head.get_head_content_html()

        assert 'id="wc-pre-paint"' not in html_out
        assert "data-webcompy-ssr-variant" not in html_out

    def test_runner_escaping_and_prototype_pollution_immunity(self):
        import json
        import re

        from webcompy.app import PrePaintStyle
        from webcompy.components._component import HeadPropsStore
        from webcompy.di import DIScope
        from webcompy.elements._head import HeadElement
        from webcompy.ports._keys import DOM_PORT_KEY
        from webcompy_server.ports._dom import ServerDOMPort

        evil_spec = PrePaintStyle(
            key="theme</script><img onerror=alert(1)>",
            variants={
                "safe": ":root { --x: '<!--x--></script>'; }",
                "__proto__": ":root { --polluted: 1; }",
            },
            default="safe",
            storage="cookie",
        )
        port = ServerDOMPort()
        head = HeadElement(HeadPropsStore())
        head.append_style(evil_spec)

        with DIScope() as scope:
            scope.provide(DOM_PORT_KEY, port)
            html_out = head.get_head_content_html()

        match = re.search(
            r'<script type="application/json" id="wc-pre-paint">(.*?)</script>',
            html_out,
            re.DOTALL,
        )
        assert match is not None
        script_body = match.group(1)
        assert "</script><img" not in script_body
        assert "<!--" not in script_body
        assert "<\\/script>" in script_body
        assert "\\u003c!--" in script_body

        decoded_json = script_body.replace("<\\/", "</").replace("\\u003c!--", "<!--")
        entries = json.loads(decoded_json)
        assert len(entries) == 1
        assert entries[0]["k"] == "theme</script><img onerror=alert(1)>"
        assert isinstance(entries[0]["v"], list)
        assert entries[0]["v"][0] == ["safe", ":root { --x: '<!--x--></script>'; }"]

    @pytest.mark.asyncio
    async def test_ssr_cookie_parity_case_insensitive_and_fallback(self):
        from webcompy.app import pre_paint_vars, use_pre_paint_style
        from webcompy.components._generator import define_component
        from webcompy.elements import raw as html
        from webcompy_testing import create_test_app

        spec = pre_paint_vars(
            key="accent",
            variants={"Ocean": {"--a": "blue"}, "Amber": {"--a": "gold"}},
            default="Ocean",
            storage="cookie",
            case_insensitive=True,
        )

        @define_component()
        def PrePaintRoot(_):
            sig = use_pre_paint_style(spec)
            return html.DIV({"id": "variant"}, sig)

        app = create_test_app(root_component=PrePaintRoot)
        app.append_style(spec)

        ctx = app.create_render_context("/", cookie_header="accent=amber")
        try:
            html_amber = await ctx.render_html(
                app_package_name="app",
                dev_mode=False,
                prerender=True,
                wheel_filename="",
            )
        finally:
            ctx.dispose()

        assert 'data-webcompy-ssr-variant="Amber"' in html_amber
        assert "--a: gold;" in html_amber
        assert "Amber" in html_amber

        ctx = app.create_render_context("/", cookie_header="accent=__proto__")
        try:
            html_fallback = await ctx.render_html(
                app_package_name="app",
                dev_mode=False,
                prerender=True,
                wheel_filename="",
            )
        finally:
            ctx.dispose()

        assert 'data-webcompy-ssr-variant="Ocean"' in html_fallback
        assert "--a: blue;" in html_fallback
        assert "Ocean" in html_fallback

    def test_local_and_session_storage_json_unwrap_write_and_invalid_variant_guard(self):
        from webcompy.app import pre_paint_vars, use_pre_paint_style
        from webcompy.components._generator import define_component
        from webcompy.elements import raw as html
        from webcompy.ports._keys import DOM_PORT_KEY, STORAGE_PORT_KEY
        from webcompy_server import ServerRenderContext
        from webcompy_testing import FakeBrowserDOMPort, FakeStoragePort, create_test_app

        storage_port = FakeStoragePort(
            local_initial={"accent": '"amber"'},
            session_initial={"density": "compact"},
        )

        class _LiveStorageCtx(ServerRenderContext):
            _is_live_client = True

            def _register_ports(self) -> None:
                super()._register_ports()
                assert self._di_scope is not None
                self._di_scope.provide(DOM_PORT_KEY, FakeBrowserDOMPort())
                self._di_scope.provide(STORAGE_PORT_KEY, storage_port)

        local_spec = pre_paint_vars(
            key="accent",
            variants={"ocean": {"--a": "blue"}, "amber": {"--a": "gold"}, "crimson": {"--a": "red"}},
            default="ocean",
            storage="local_storage",
        )
        session_spec = pre_paint_vars(
            key="density",
            variants={"normal": {"--gap": "8px"}, "compact": {"--gap": "4px"}},
            default="normal",
            storage="session_storage",
        )

        @define_component()
        def PrePaintRoot(_):
            return html.DIV({}, "ok")

        app = create_test_app(root_component=PrePaintRoot)
        app._render_context_class = _LiveStorageCtx
        app.append_style(local_spec)
        app.append_style(session_spec)

        ctx = app.create_render_context("/")
        try:
            local_sig = use_pre_paint_style(local_spec)
            session_sig = use_pre_paint_style(session_spec)

            assert local_sig.value == "amber"
            assert session_sig.value == "compact"
            assert storage_port.set_calls == []

            local_sig.set_value("crimson")
            assert storage_port.set_calls == [("local", "accent", '"crimson"')]

            local_sig.set_value("unknown-variant")
            assert len(storage_port.set_calls) == 1
            assert ctx._root is not None
            head_html = ctx._root._head_element.get_head_content_html()
            assert "--a: blue;" in head_html
        finally:
            ctx.dispose()

    def test_storage_getter_security_error_degrades_to_default_and_skips_write(self, caplog):
        import logging

        from webcompy.app import pre_paint_vars, use_pre_paint_style
        from webcompy.components._generator import define_component
        from webcompy.elements import raw as html
        from webcompy.ports._keys import DOM_PORT_KEY, STORAGE_PORT_KEY
        from webcompy_server import ServerRenderContext
        from webcompy_testing import FakeBrowserDOMPort, FakeStoragePort, create_test_app

        storage_port = FakeStoragePort(fail_on_read=True, fail_on_write=True)

        class _DeniedStorageCtx(ServerRenderContext):
            _is_live_client = True

            def _register_ports(self) -> None:
                super()._register_ports()
                assert self._di_scope is not None
                self._di_scope.provide(DOM_PORT_KEY, FakeBrowserDOMPort())
                self._di_scope.provide(STORAGE_PORT_KEY, storage_port)

        spec = pre_paint_vars(
            key="restricted",
            variants={"default": {"--c": "black"}, "alt": {"--c": "white"}},
            default="default",
            storage="local_storage",
        )

        @define_component()
        def RestrictedStorageRoot(_):
            return html.DIV({}, "ok")

        app = create_test_app(root_component=RestrictedStorageRoot)
        app._render_context_class = _DeniedStorageCtx
        app.append_style(spec)

        ctx = app.create_render_context("/")
        try:
            sig = use_pre_paint_style(spec)
            assert sig.value == "default"
            with caplog.at_level(logging.WARNING):
                sig.set_value("alt")
            assert any("failed to write key 'restricted'" in rec.message for rec in caplog.records)
        finally:
            ctx.dispose()

    def test_use_pre_paint_style_errors_and_multi_context_isolation(self):
        from webcompy.app import PrePaintStyle, pre_paint_vars, use_pre_paint_style
        from webcompy.components._generator import define_component
        from webcompy.elements import raw as html
        from webcompy.ports._keys import COOKIE_PORT_KEY
        from webcompy_testing import create_test_app

        with pytest.raises(TypeError, match="PrePaintStyle"):
            use_pre_paint_style(cast("Any", "not-a-spec"))

        registered = pre_paint_vars("theme", {"light": {"--bg": "#fff"}, "dark": {"--bg": "#000"}}, default="light")
        unregistered = PrePaintStyle(key="other", variants={"a": ""}, default="a")

        with pytest.raises(LookupError, match="not registered"):
            use_pre_paint_style(registered)

        @define_component()
        def PrePaintRoot(_):
            return html.DIV({}, "ok")

        app = create_test_app(root_component=PrePaintRoot)
        app.append_style(registered)

        ctx1 = app.create_render_context("/", cookie_header="theme=dark")
        try:
            sig1 = use_pre_paint_style(registered)
            cookie_port1 = ctx1.di_scope.inject(COOKIE_PORT_KEY)
            assert sig1.value == "dark"

            ctx2 = app.create_render_context("/", cookie_header="theme=light")
            try:
                sig2 = use_pre_paint_style(registered)
                cookie_port2 = ctx2.di_scope.inject(COOKIE_PORT_KEY)
                with pytest.raises(LookupError, match="not registered"):
                    use_pre_paint_style(unregistered)

                assert sig2.value == "light"
                sig1.set_value("light")
                assert sig1.value == "light"
                assert sig2.value == "light"
                assert cookie_port1._pending != {}  # type: ignore[attr-defined]
                assert cookie_port2._pending == {}  # type: ignore[attr-defined]
            finally:
                ctx2.dispose()
        finally:
            ctx1.dispose()

    def test_hydration_deferral_no_revert_and_cleanup(self):
        from webcompy.app import pre_paint_vars, use_pre_paint_style
        from webcompy.components._generator import define_component
        from webcompy.elements import raw as html
        from webcompy.ports._keys import DOM_PORT_KEY, STORAGE_PORT_KEY
        from webcompy_server import ServerRenderContext
        from webcompy_testing import FakeStoragePort, create_test_app
        from webcompy_testing._ports import FakeBrowserDOMPort

        fake_dom = FakeBrowserDOMPort()
        storage_port = FakeStoragePort(local_initial={"accent": '"dark"'})

        class _LiveClientCtx(ServerRenderContext):
            _is_live_client = True

            def _register_ports(self) -> None:
                super()._register_ports()
                assert self._di_scope is not None
                self._di_scope.provide(DOM_PORT_KEY, fake_dom)
                self._di_scope.provide(STORAGE_PORT_KEY, storage_port)

        spec = pre_paint_vars(
            key="accent",
            variants={"light": {"--a": "1"}, "dark": {"--a": "2"}},
            default="light",
            storage="local_storage",
        )

        head_node = fake_dom.query_selector("head")
        assert head_node is not None
        pre_painted_style = fake_dom.create_element("style")
        pre_painted_style.setAttribute("data-webcompy-dynamic", "1")
        pre_painted_style.setAttribute("data-webcompy-ssr-variant", "light")
        pre_painted_style.textContent = spec.variants["dark"]
        head_node.appendChild(pre_painted_style)
        writes_after_pre_paint = pre_painted_style.textContent_write_count

        @define_component()
        def PrePaintRoot(_):
            return html.DIV({}, "ok")

        app = create_test_app(root_component=PrePaintRoot)
        app._render_context_class = _LiveClientCtx
        app._hydrate = True

        ctx = app.create_render_context("/")
        try:
            assert ctx._root is not None
            ctx.append_style(spec)

            sig = use_pre_paint_style(spec)
            assert sig.value == "light"
            assert pre_painted_style.textContent == spec.variants["dark"]
            assert pre_painted_style.textContent_write_count == writes_after_pre_paint
            assert storage_port.set_calls == []
            assert len(ctx._post_hydration_callbacks) == 1

            ctx._hydration_in_progress = False
            ctx._hydration_payload_closed = True
            ctx._flush_post_hydration_callbacks()

            assert sig.value == "dark"
            assert pre_painted_style.textContent == spec.variants["dark"]
            assert pre_painted_style.textContent_write_count == writes_after_pre_paint
            assert storage_port.set_calls == []
            assert _count_consumers(sig) >= 2
        finally:
            ctx.dispose()

        assert _count_consumers(sig) == 0
        sig.set_value("light")
        assert storage_port.set_calls == []


def _find_child_by_tag_attr(node, tag, attr_name, attr_value):
    for i in range(node.childNodes.length):
        child = node.childNodes[i]
        if child.nodeName == tag.upper() and child.getAttribute(attr_name) == attr_value:
            return child
    return None


def _count_consumers(producer: object) -> int:
    count = 0
    edge = getattr(producer, "consumers", None)
    while edge is not None:
        count += 1
        edge = edge.next_consumer
    return count


def test_append_style_accepts_four_types_dedups_global_sheet_and_preserves_ids() -> None:
    from typing import ClassVar, cast

    from webcompy.components import define_component
    from webcompy.css import GlobalStyleSheet
    from webcompy.elements import div
    from webcompy.signal import Computed
    from webcompy_testing import create_test_app, render_app_html

    class AppGlobalStyles(GlobalStyleSheet):
        styles: ClassVar[dict[str, dict[str, str]]] = {
            "body": {"margin": "0"},
            "a:focus-visible": {"outline": "2px solid var(--color-accent)"},
        }

    @define_component(custom_element_name="app-style-test-root")
    def AppStyleRoot(context: Any) -> Any:
        return div(cls="app-style-root")["styled"]

    @define_component(custom_element_name="app-style-other-root")
    def OtherRoot(context: Any) -> Any:
        return div(cls="other-root")["other"]

    app = create_test_app(root_component=AppStyleRoot, base_url="/")
    app.append_style(AppGlobalStyles)
    app.append_style(AppGlobalStyles())
    app.append_style(".dyn-a { color: red; }")
    app.append_style(Computed(lambda: ".dyn-b { color: blue; }"))
    app.append_style(".dyn-c { color: green; }")
    with pytest.raises(TypeError):
        app.append_style(cast("Any", 123))

    def _html(target_app: Any) -> str:
        return render_app_html(
            target_app,
            "/",
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=True,
            wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        )

    html_one = _html(app)
    html_two = _html(app)
    for html_str in (html_one, html_two):
        match = __import__("re").search(
            r'<style data-webcompy-css(?:="")?>(.*?)</style>', html_str, __import__("re").DOTALL
        )
        assert match is not None
        style_text = match.group(1)
        assert style_text.count("body { margin: 0; }") == 1
        assert style_text.count("a:focus-visible {") == 1
        assert "@layer app" in style_text
        assert ".dyn-a { color: red; }" in html_str
        assert ".dyn-b { color: blue; }" in html_str
        assert ".dyn-c { color: green; }" in html_str
        assert 'data-webcompy-dynamic="0"' in html_str

    other_app = create_test_app(root_component=OtherRoot, base_url="/")
    other_html = _html(other_app)
    assert "a:focus-visible" not in other_html
    assert "body { margin: 0; }" not in other_html
