"""Unit tests for ``webcompy.css`` and unified ``ClassValue`` styling hooks."""

from __future__ import annotations

import re
from typing import Any, ClassVar, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.elements import ClassValue, div
from webcompy.signal import Signal
from webcompy_testing import TestRenderer, create_test_app, render_app_html


def _render_app(root_component: Any, path: str = "/") -> str:
    app = create_test_app(root_component=root_component, base_url="/")
    return render_app_html(
        app,
        path,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )


def _critical_style_text(html_str: str) -> str:
    match = re.search(
        r'<style data-webcompy-css(?:="")?>(.*?)</style>',
        html_str,
        re.DOTALL,
    )
    assert match is not None, f"missing <style data-webcompy-css> in HTML: {html_str[:500]}"
    return match.group(1)


def test_css_hashes_declarations_into_deterministic_class_and_emits_in_app_layer() -> None:
    from webcompy import elements
    from webcompy.css import CssClass, css

    assert "ClassValue" in elements.__all__
    assert ClassValue is not None

    first = css({"display": "flex", "gap": "8px"})
    second = css(gap="8px", display="flex")
    assert isinstance(first, CssClass)
    assert first == second
    assert re.fullmatch(r"wc-[0-9a-f]{8}", str(first))
    import copy
    import pickle

    assert copy.copy(first) == first
    assert copy.deepcopy(first) == first
    assert pickle.loads(pickle.dumps(first)) == first

    empty = css()
    assert empty == ""
    assert isinstance(empty, CssClass)

    overridden = css({"display": "flex"}, display="grid")
    assert overridden != css(display="flex")
    assert overridden == css(display="grid")

    custom = css({"--my_var": "1"}, display="block")
    assert re.fullmatch(r"wc-[0-9a-f]{8}", str(custom))

    with pytest.raises(TypeError):
        css(cast("Any", 123))
    with pytest.raises(TypeError):
        css(cast("Any", {"display": "flex"}.keys()))
    with pytest.raises(TypeError):
        css(cast("Any", {1: "flex"}))

    @define_component()
    def StylingRoot(context: ComponentContext[None]) -> Any:
        return div[
            div(id="a", cls=first),
            div(id="b", cls=first),
            div(id="c", cls=custom),
            div(id="d", cls=overridden),
        ]

    html_str = _render_app(StylingRoot)
    style_text = _critical_style_text(html_str)
    assert "@layer app" in style_text
    assert style_text.count(f".{first} {{") == 1
    assert ".wc-" in style_text
    assert "display: flex;" in style_text
    assert "gap: 8px;" in style_text
    assert "display: grid;" in style_text
    assert "--my_var: 1;" in style_text


def test_css_raw_registers_layer_wrapped_deduplicated_and_escaped() -> None:
    from webcompy.css import css

    css.raw(".outside-context { color: red; }")

    @define_component()
    def StylingRoot(context: ComponentContext[None]) -> Any:
        css.raw(".custom-grid > :nth-child(2n) { opacity: 0.9; }")
        css.raw(".custom-grid > :nth-child(2n) { opacity: 0.9; }")
        css.raw("   \n\t  ")
        css.raw(".raw-end { content: '</style>'; }")
        return div(cls="custom-grid", id="grid")

    html_str = _render_app(StylingRoot)
    style_text = _critical_style_text(html_str)
    assert "@layer app" in style_text
    assert style_text.count(".custom-grid > :nth-child(2n) { opacity: 0.9; }") == 1
    assert ".outside-context" not in style_text
    assert "</style>" not in style_text
    assert "<\\/style>" in style_text

    with pytest.raises(TypeError):
        css.raw(cast("Any", 123))


def test_stylesheet_compiles_inherited_nested_pseudo_and_at_rules() -> None:
    from webcompy.css import CssClass, StyleSheet

    class BaseStyles(StyleSheet):
        """Base rules."""

        base: ClassVar[dict[str, str]] = {"margin": "0"}

        def helper(self) -> str:
            return "ignored"

    class Styles(BaseStyles):
        """Styles docs."""

        _ignored: ClassVar[dict[str, dict[str, str]]] = {"bad": {"color": "red"}}

        card: ClassVar[dict[str, Any]] = {
            "padding": "var(--space-4)",
            "&:hover": {"color": "var(--color-link)"},
            ":focus-visible": {"outline": "2px solid var(--color-accent)"},
            "@media (max-width: 640px)": {"padding": "var(--space-2)"},
            "@container (min-width: 400px)": {"gap": "var(--space-2)"},
            "@supports (display: grid)": {"display": "grid"},
        }

        @classmethod
        def ignored_method(cls) -> None:
            pass

    class EmptyStyles(StyleSheet):
        pass

    assert isinstance(Styles.base, CssClass)
    assert isinstance(Styles.card, CssClass)
    assert re.fullmatch(r"wc-[0-9a-f]{8}", str(Styles.card))
    assert Styles.base is BaseStyles.base
    assert not hasattr(EmptyStyles, "card")

    base_cls = cast("ClassValue", Styles.base)
    card_cls = cast("ClassValue", Styles.card)

    @define_component()
    def StylingRoot(context: ComponentContext[None]) -> Any:
        return div(cls=[base_cls, card_cls], id="card")

    style_text = _critical_style_text(_render_app(StylingRoot))
    assert "@layer app" in style_text
    assert f".{Styles.base} {{" in style_text
    assert "margin: 0;" in style_text
    assert f".{Styles.card} {{" in style_text
    assert "padding: var(--space-4);" in style_text
    assert f".{Styles.card}:hover" in style_text
    assert f".{Styles.card}:focus-visible" in style_text
    assert "@media (max-width: 640px)" in style_text
    assert "@container (min-width: 400px)" in style_text
    assert "@supports (display: grid)" in style_text
    assert "ignored" not in style_text and "bad:" not in style_text


def test_global_stylesheet_emits_verbatim_selectors_in_app_layer() -> None:
    from webcompy.css import GlobalStyleSheet

    class AppGlobalStyles(GlobalStyleSheet):
        styles: ClassVar[dict[str, dict[str, str]]] = {
            "body": {"margin": "0"},
            "a:focus-visible": {"outline": "2px solid var(--color-accent)"},
            "@font-face": {"font-family": "'Test'", "src": "url(test.woff2)"},
        }

    @define_component()
    def StylingRoot(context: ComponentContext[None]) -> Any:
        return div(id="root", cls="plain")

    app = create_test_app(root_component=StylingRoot, base_url="/")
    append_style = cast("Any", app.append_style)
    append_style(AppGlobalStyles)
    append_style(AppGlobalStyles())
    html_str = render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )
    style_text = _critical_style_text(html_str)
    assert "@layer app" in style_text
    assert "body {" in style_text and "margin: 0;" in style_text
    assert "a:focus-visible {" in style_text
    assert "@font-face {" in style_text
    assert style_text.count("body {") == 1
    assert ".wc-" not in style_text


def test_keyframes_registers_deterministically_and_collects_when_referenced() -> None:
    from webcompy.css import css, keyframes

    fade = keyframes({"from": {"opacity": "0"}, "to": {"opacity": "1"}})
    assert re.fullmatch(r"wc-kf-[0-9a-f]{8}", fade)
    assert fade == keyframes({"to": {"opacity": "1"}, "from": {"opacity": "0"}})

    with pytest.raises(ValueError):
        keyframes({})
    with pytest.raises(TypeError):
        keyframes(cast("Any", []))

    spin_style = css(animation=f"{fade} 0.2s linear")

    @define_component()
    def StylingRoot(context: ComponentContext[None]) -> Any:
        return div(id="spin", cls=spin_style)

    style_text = _critical_style_text(_render_app(StylingRoot))
    assert "@layer app" in style_text
    assert f"@keyframes {fade}" in style_text
    assert "from {" in style_text or "from{" in style_text
    assert "opacity: 0;" in style_text
    assert "opacity: 1;" in style_text

    @define_component()
    def UnreferencedStylingRoot(context: ComponentContext[None]) -> Any:
        css(animation=f"{fade} 0.2s linear")
        return div(id="plain")

    unreferenced_html = _render_app(UnreferencedStylingRoot)
    assert "data-webcompy-css" not in unreferenced_html


def test_critical_css_omitted_when_no_rules_collected() -> None:
    @define_component()
    def PlainStylingRoot(context: ComponentContext[None]) -> Any:
        return div(id="plain", cls="plain")

    html_str = _render_app(PlainStylingRoot)
    assert "data-webcompy-css" not in html_str


def test_class_value_accepts_recursive_static_and_reactive_values() -> None:
    from webcompy.css import StyleSheet

    class CardStyles(StyleSheet):
        accent: ClassVar[dict[str, str]] = {"color": "red"}
        base: ClassVar[dict[str, str]] = {"padding": "1rem"}

    accent_cls = cast("ClassValue", CardStyles.accent)
    active = Signal(False)
    extra = Signal("tone-a")

    @define_component()
    def StylingRoot(context: ComponentContext[None]) -> Any:
        return div(
            id="target",
            cls=["card primary", [accent_cls, None, False, ""], "card", {"active": active}, extra],
        )

    with TestRenderer.render(StylingRoot) as result:
        el = result.find_by_attribute("id", "target")
        assert el is not None
        assert el.getAttribute("class") == f"card primary {CardStyles.accent} tone-a"
        active.value = True
        extra.value = "tone-b"
        assert el.getAttribute("class") == f"card primary {CardStyles.accent} active tone-b"
        active.value = False
        assert el.getAttribute("class") == f"card primary {CardStyles.accent} tone-b"


def test_class_value_static_fold_deduplicates_and_omits_empty_class() -> None:
    @define_component()
    def StylingRoot(context: ComponentContext[None]) -> Any:
        return div[
            div(id="folded", cls=["a", ["b", ("a", None)], {"c": True, "d": False}, ""]),
            div(id="empty", cls=[None, False, "", "   "]),
        ]

    with TestRenderer.render(StylingRoot) as result:
        folded = result.find_by_attribute("id", "folded")
        empty = result.find_by_attribute("id", "empty")
        assert folded is not None and empty is not None
        assert folded.getAttribute("class") == "a b c"
        assert empty.getAttribute("class") is None


@pytest.mark.parametrize("bad_cls", [True, 123, [True], {123: True}, {"x": "yes"}])
def test_class_value_rejects_invalid_values(bad_cls: Any) -> None:
    from webcompy.elements import div as div_factory

    with pytest.raises(TypeError):
        _ = div_factory(cls=bad_cls)


def test_class_value_non_str_dict_key_reports_key_type() -> None:
    from webcompy.elements import div as div_factory

    bad_cls: Any = {123: True}
    with pytest.raises(TypeError, match=r"got int"):
        _ = div_factory(cls=bad_cls)


def test_static_false_cls_mapping_does_not_collect_unused_css_class() -> None:
    from webcompy.css import StyleSheet

    class RuleStyles(StyleSheet):
        used: ClassVar[dict[str, str]] = {"color": "red"}
        unused: ClassVar[dict[str, str]] = {"background": "blue"}

    used_cls = cast("ClassValue", RuleStyles.used)
    unused_key: Any = RuleStyles.unused

    @define_component()
    def StylingRoot(context: ComponentContext[None]) -> Any:
        return div(id="target", cls=[used_cls, {unused_key: False}])

    html_str = _render_app(StylingRoot)
    style_text = _critical_style_text(html_str)
    assert f".{RuleStyles.used} {{" in style_text
    assert f".{RuleStyles.unused}" not in style_text
    assert str(RuleStyles.unused) not in html_str


def test_define_component_cls_and_display_emit_where_rule_without_cid() -> None:
    from webcompy.css import StyleSheet, css
    from webcompy.elements import Teleport
    from webcompy.elements.types import FragmentElement

    class CardStyles(StyleSheet):
        root: ClassVar[dict[str, str]] = {"color": "var(--color-accent)"}

    root_cls = cast("ClassValue", CardStyles.root)
    flex_rule = css(display="flex")
    flex_cls = cast("ClassValue", flex_rule)

    @define_component(custom_element_name="card-host", display="block", cls=flex_cls)
    def CardHost(context: ComponentContext[None]) -> Any:
        return div(cls="inner")["card"]

    @define_component(custom_element_name="fragment-host", display="inline-flex", cls=root_cls)
    def FragmentHost(context: ComponentContext[None]) -> Any:
        return FragmentElement([div(id="frag")["fragment"]])

    @define_component(custom_element_name="text-host", display="grid", cls=root_cls)
    def TextHost(context: ComponentContext[None]) -> Any:
        return "text-root"

    @define_component(custom_element_name="teleport-host", display="flex", cls=root_cls)
    def TeleportHost(context: ComponentContext[None]) -> Any:
        return Teleport({"to": "body"}, div(id="teleported")["teleported"])

    @define_component(custom_element_name="styling-shell")
    def StylingShell(context: ComponentContext[None]) -> Any:
        return div[CardHost()]

    html_str = _render_app(StylingShell)
    style_text = _critical_style_text(html_str)
    assert "@layer app" in style_text
    assert re.search(r":where\(\.wc-[0-9a-f]{8}\) \{ display: block; \}", style_text)
    assert f".{flex_cls} {{ display: flex; }}" in style_text
    assert "webcompy-cid-" not in html_str
    assert "card-host" in html_str
    assert str(flex_cls) in html_str

    for component, tag in ((FragmentHost, "fragment-host"), (TextHost, "text-host"), (TeleportHost, "teleport-host")):
        with TestRenderer.render(component) as result:
            host = result.query_selector(tag)
            assert host is not None, f"missing host wrapper for {tag}"
            classes = (host.getAttribute("class") or "").split()
            assert str(root_cls) in classes
            assert any(re.fullmatch(r"wc-[0-9a-f]{8}", token) for token in classes)
            assert all(not name.startswith("webcompy-cid-") for name in host.getAttributeNames())

    with pytest.raises(TypeError):
        define_component(cls=Signal("bad"))

    with pytest.raises(TypeError):
        define_component(cls=[root_cls, Signal(False)])


def test_critical_css_isolated_per_render_context_and_first_seen_ordered() -> None:
    from webcompy.css import StyleSheet

    class RuleA(StyleSheet):
        a: ClassVar[dict[str, str]] = {"color": "red"}

    class RuleB(StyleSheet):
        b: ClassVar[dict[str, str]] = {"color": "blue"}

    class RuleC(StyleSheet):
        c: ClassVar[dict[str, str]] = {"color": "green"}

    a_cls = cast("ClassValue", RuleA.a)
    b_cls = cast("ClassValue", RuleB.b)
    c_cls = cast("ClassValue", RuleC.c)

    @define_component(custom_element_name="isolated-a-root")
    def IsolatedA(context: ComponentContext[None]) -> Any:
        return div[div(cls=[a_cls, b_cls]), div(cls=c_cls)]

    @define_component(custom_element_name="isolated-b-root")
    def IsolatedB(context: ComponentContext[None]) -> Any:
        return div[div(cls=[c_cls, a_cls]), div(cls=b_cls)]

    @define_component(custom_element_name="isolated-empty-root")
    def IsolatedEmpty(context: ComponentContext[None]) -> Any:
        return div(cls="plain")["empty"]

    html_a = _render_app(IsolatedA)
    html_b = _render_app(IsolatedB)
    html_empty = _render_app(IsolatedEmpty)
    style_a = _critical_style_text(html_a)
    style_b = _critical_style_text(html_b)
    assert style_a.count(".wc-") == 3
    assert str(a_cls) in style_a and str(b_cls) in style_a and str(c_cls) in style_a
    assert style_a.index(f".{a_cls}") < style_a.index(f".{b_cls}") < style_a.index(f".{c_cls}")
    assert style_b.index(f".{c_cls}") < style_b.index(f".{a_cls}") < style_b.index(f".{b_cls}")
    assert "data-webcompy-css" not in html_empty


def test_critical_css_escapes_style_close() -> None:
    from webcompy.css import css

    raw = css({"content": "'</style>'"})

    @define_component(custom_element_name="escape-style-root")
    def EscapeRoot(context: ComponentContext[None]) -> Any:
        return div(cls=raw)

    html_str = _render_app(EscapeRoot)
    style_text = _critical_style_text(html_str)
    assert "</style>" not in style_text
    assert "<\\/style>" in style_text


def test_live_head_adopts_and_deduplicates_critical_css_and_orders_defaults_first(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import asyncio

    from webcompy.components._component import HeadPropsStore
    from webcompy.css import StyleSheet
    from webcompy.css._collector import CriticalCssCollector
    from webcompy.di._keys import _COMPONENT_STORE_KEY, _CRITICAL_CSS_KEY
    from webcompy.di._scope import DIScope, _active_di_scope
    from webcompy.elements._head import HeadElement
    from webcompy.ports._keys import DOM_PORT_KEY
    from webcompy_testing._ports import FakeBrowserDOMPort

    class LiveRule(StyleSheet):
        base: ClassVar[dict[str, str]] = {"color": "red"}

    collector = CriticalCssCollector()
    collector.collect_css_class(cast("Any", LiveRule.base))
    rule_css = collector.render_css()

    monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", True)
    port = FakeBrowserDOMPort()
    head_el = port.query_selector("head")
    assert head_el is not None
    existing = port.create_element("style")
    existing.setAttribute("data-webcompy-css", "")
    existing.textContent = rule_css
    head_el.appendChild(existing)
    writes_before = getattr(existing, "textContent_write_count", 0)

    scope = DIScope()
    scope.provide(DOM_PORT_KEY, port)
    scope.provide(_COMPONENT_STORE_KEY, cast("Any", None) or _empty_component_store())
    scope.provide(_CRITICAL_CSS_KEY, collector)
    token = _active_di_scope.set(scope)
    try:
        head = HeadElement(HeadPropsStore())
        asyncio.run(head._render())

        styles = [
            head_el.childNodes[i] for i in range(head_el.childNodes.length) if head_el.childNodes[i].nodeName == "STYLE"
        ]
        critical_styles = [el for el in styles if el.getAttribute("data-webcompy-css") is not None]
        defaults = [el for el in styles if el.getAttribute("id") == "webcompy-component-defaults"]
        assert len(critical_styles) == 1
        assert len(defaults) == 1
        assert styles.index(defaults[0]) < styles.index(critical_styles[0])
        assert critical_styles[0].textContent == rule_css
        assert getattr(existing, "textContent_write_count", 0) == writes_before

        from webcompy.css import css

        collector.collect_css_class(css(gap="4px"))
        asyncio.run(head._render())
        styles_after = [
            head_el.childNodes[i] for i in range(head_el.childNodes.length) if head_el.childNodes[i].nodeName == "STYLE"
        ]
        critical_after = [el for el in styles_after if el.getAttribute("data-webcompy-css") is not None]
        assert len(critical_after) == 1
        text_after = critical_after[0].textContent or ""
        assert text_after.count(str(LiveRule.base)) == 1
        assert "gap: 4px;" in text_after
    finally:
        _active_di_scope.reset(token)


def _empty_component_store() -> Any:
    from webcompy.components._generator import ComponentStore

    return ComponentStore()


def test_live_head_injects_new_critical_css_rules_without_rerender(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import asyncio

    from webcompy.components._component import HeadPropsStore
    from webcompy.css import css
    from webcompy.css._collector import CriticalCssCollector
    from webcompy.di._keys import _COMPONENT_STORE_KEY, _CRITICAL_CSS_KEY
    from webcompy.di._scope import DIScope, _active_di_scope
    from webcompy.elements._head import HeadElement
    from webcompy.ports._keys import DOM_PORT_KEY
    from webcompy_testing._ports import FakeBrowserDOMPort

    monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", True)
    port = FakeBrowserDOMPort()
    head_el = port.query_selector("head")
    assert head_el is not None
    head_node: Any = head_el
    collector = CriticalCssCollector()
    scope = DIScope()
    scope.provide(DOM_PORT_KEY, port)
    scope.provide(_COMPONENT_STORE_KEY, _empty_component_store())
    scope.provide(_CRITICAL_CSS_KEY, collector)
    token = _active_di_scope.set(scope)

    def critical_styles() -> list[Any]:
        return [
            head_node.childNodes[i]
            for i in range(head_node.childNodes.length)
            if head_node.childNodes[i].nodeName == "STYLE"
            and head_node.childNodes[i].getAttribute("data-webcompy-css") is not None
        ]

    try:
        head = HeadElement(HeadPropsStore())
        asyncio.run(head._render())
        assert critical_styles() == []

        first = css(gap="4px")
        collector.collect_css_class(first)
        styles = critical_styles()
        assert len(styles) == 1
        first_text = styles[0].textContent or ""
        assert "@layer app" in first_text
        assert f".{first} {{ gap: 4px; }}" in first_text

        second = css(gap="8px")
        collector.collect_css_class(second)
        styles = critical_styles()
        assert len(styles) == 1
        second_text = styles[0].textContent or ""
        assert second_text.count(str(first)) == 1
        assert second_text.count(str(second)) == 1

        collector.collect_css_class(second)
        assert (critical_styles()[0].textContent or "") == second_text

        head._cleanup_consumers()
        third = css(gap="12px")
        collector.collect_css_class(third)
        assert str(third) not in (critical_styles()[0].textContent or "")
    finally:
        _active_di_scope.reset(token)


def test_live_head_adopts_escaped_ssr_critical_css_without_duplication(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import asyncio

    from webcompy.components._component import HeadPropsStore
    from webcompy.css import css
    from webcompy.css._collector import CriticalCssCollector
    from webcompy.di._keys import _COMPONENT_STORE_KEY, _CRITICAL_CSS_KEY
    from webcompy.di._scope import DIScope, _active_di_scope
    from webcompy.elements._head import HeadElement
    from webcompy.ports._keys import DOM_PORT_KEY
    from webcompy_testing._ports import FakeBrowserDOMPort

    monkeypatch.setattr("webcompy.utils._environment.IS_BROWSER_MAIN", True)
    port = FakeBrowserDOMPort()
    head_el = port.query_selector("head")
    assert head_el is not None
    rule = css(content="'</style>'")
    collector = CriticalCssCollector()
    collector.collect_css_class(rule)
    existing = port.create_element("style")
    existing.setAttribute("data-webcompy-css", "")
    existing.textContent = collector.render_css().replace("</style>", "<\\/style>")
    head_el.appendChild(existing)
    expected = existing.textContent

    scope = DIScope()
    scope.provide(DOM_PORT_KEY, port)
    scope.provide(_COMPONENT_STORE_KEY, _empty_component_store())
    scope.provide(_CRITICAL_CSS_KEY, collector)
    token = _active_di_scope.set(scope)
    try:
        head = HeadElement(HeadPropsStore())
        asyncio.run(head._render())
        styles = [
            head_el.childNodes[i]
            for i in range(head_el.childNodes.length)
            if head_el.childNodes[i].nodeName == "STYLE"
            and head_el.childNodes[i].getAttribute("data-webcompy-css") is not None
        ]
        assert len(styles) == 1
        assert styles[0].textContent == expected
    finally:
        _active_di_scope.reset(token)


def test_reactive_custom_property_updates_inline_style_without_touching_critical_css() -> None:
    from webcompy.css import StyleSheet
    from webcompy_testing import create_test_app

    class BoxStyles(StyleSheet):
        box: ClassVar[dict[str, str]] = {"width": "var(--accent-width)"}

    box_cls = cast("ClassValue", BoxStyles.box)
    accent: Signal[Any] = Signal("#111")
    width = Signal("10px")

    @define_component(custom_element_name="custom-prop-root")
    def CustomPropRoot(context: ComponentContext[None]) -> Any:
        return div(id="accent-box", cls=box_cls, style={"--accent": accent, "--accent-width": width})

    app = create_test_app(root_component=CustomPropRoot, base_url="/")
    ctx = app.create_render_context("/")
    try:
        with TestRenderer.render(CustomPropRoot, parent_scope=ctx.di_scope) as result:
            el = result.find_by_attribute("id", "accent-box")
            assert el is not None
            assert "--accent: #111;" in (el.getAttribute("style") or "")
            css_before = ctx._critical_css.render_css()
            assert ".wc-" in css_before

            accent.value = "#222"
            assert "--accent: #222;" in (el.getAttribute("style") or "")
            assert ctx._critical_css.render_css() == css_before

            accent.value = None
            assert "--accent:" not in (el.getAttribute("style") or "")
            assert width.value == "10px"
            assert "--accent-width: 10px;" in (el.getAttribute("style") or "")

            accent.value = "#333"
            assert "--accent: #333;" in (el.getAttribute("style") or "")
            accent.value = False
            assert "--accent:" not in (el.getAttribute("style") or "")
            accent.value = "#444"
            accent.value = ""
            assert "--accent:" not in (el.getAttribute("style") or "")
            assert ctx._critical_css.render_css() == css_before
    finally:
        ctx.dispose()


def test_render_css_with_existing_does_not_skip_substring_raw_rule() -> None:
    from webcompy.css._collector import CriticalCssCollector

    initial = CriticalCssCollector()
    initial.collect_raw("/* .a{color:red} */ .wrap { display: block; }")
    existing_css = initial.render_css()

    subsequent = CriticalCssCollector()
    subsequent.collect_raw("/* .a{color:red} */ .wrap { display: block; }")
    subsequent.collect_raw(".a{color:red}")
    merged = subsequent.render_css_with_existing(existing_css)
    assert merged.count(".a{color:red}") == 2
    assert merged.count(".wrap { display: block; }") == 1


def test_stylesheet_empty_mapping_returns_empty_css_class() -> None:
    from webcompy.css import CssClass, StyleSheet

    class EmptyRuleStyles(StyleSheet):
        empty: ClassVar[dict[str, str]] = {}

    assert isinstance(EmptyRuleStyles.empty, CssClass)
    assert EmptyRuleStyles.empty == ""


def test_global_stylesheet_multi_level_and_diamond_inheritance_does_not_duplicate_ancestors() -> None:
    from webcompy.css import GlobalStyleSheet
    from webcompy.css._stylesheet import _compile_global_stylesheet

    class Parent(GlobalStyleSheet):
        styles: ClassVar[dict[str, dict[str, str]]] = {":root": {"--base": "1"}}

    class Child(Parent):
        styles: ClassVar[dict[str, dict[str, str]]] = {"body": {"margin": "0"}}

    class GrandChild(Child):
        styles: ClassVar[dict[str, dict[str, str]]] = {"a": {"color": "blue"}}

    grand_css = _compile_global_stylesheet(GrandChild)
    assert grand_css.count(":root { --base: 1; }") == 1
    assert grand_css.count("body { margin: 0; }") == 1
    assert grand_css.count("a { color: blue; }") == 1
    assert grand_css.index(":root {") < grand_css.index("body {") < grand_css.index("a {")

    class Left(Parent):
        styles: ClassVar[dict[str, dict[str, str]]] = {"main": {"display": "block"}}

    class Right(Parent):
        styles: ClassVar[dict[str, dict[str, str]]] = {"footer": {"display": "flex"}}

    class Diamond(Left, Right):
        styles: ClassVar[dict[str, dict[str, str]]] = {"header": {"display": "grid"}}

    diamond_css = _compile_global_stylesheet(Diamond)
    assert diamond_css.count(":root { --base: 1; }") == 1
    assert diamond_css.count("main { display: block; }") == 1
    assert diamond_css.count("footer { display: flex; }") == 1
    assert diamond_css.count("header { display: grid; }") == 1
