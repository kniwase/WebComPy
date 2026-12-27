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
