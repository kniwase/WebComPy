"""Unit tests for the fixed six-layer CSS cascade architecture."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar, cast

from webcompy.components import ComponentContext, define_component
from webcompy.css import GlobalStyleSheet, StyleSheet
from webcompy.elements import ClassValue, div
from webcompy.ui._styles import ui_style_asset_url
from webcompy_testing import create_test_app, render_app_html

STYLES_DIR = (
    Path(__file__).resolve().parent.parent.parent / "packages" / "webcompy" / "src" / "webcompy" / "ui" / "_styles"
)


def _css_text(name: str) -> str:
    return (STYLES_DIR / name).read_text(encoding="utf-8")


def _render_app(root_component: Any) -> str:
    app = create_test_app(root_component=root_component, base_url="/")
    return render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )


def test_fixed_six_layer_declaration_in_shipped_stylesheets() -> None:
    expected = r"@layer\s+reset,\s*tokens,\s*layout,\s*components,\s*prose,\s*app\s*;"
    for name in ("index.css", "prose.css"):
        css = _css_text(name)
        match = re.search(expected, css)
        assert match, f"{name} must declare the fixed six-layer order"
        assert match.start() == css.index("@layer")
        if name == "prose.css":
            assert css.find("@layer prose", match.end()) > match.end()
    assert "webcompy-scope" not in _css_text("index.css")
    assert "webcompy-scope" not in _css_text("prose.css")


def test_reset_stylesheet_uses_reset_layer_and_tokens() -> None:
    css = _css_text("reset.css")
    assert "@layer reset" in css
    assert "box-sizing: border-box" in css
    assert "background-color: var(--color-bg)" in css
    assert "color: var(--color-fg)" in css


def test_components_and_primitives_stylesheets_use_components_layer() -> None:
    for name in ("components.css", "primitives.css"):
        css = _css_text(name)
        assert "@layer components" in css, f"{name} must live in @layer components"
    primitives = _css_text("primitives.css")
    assert ".webcompy-sr-only" in primitives
    assert "@media (prefers-reduced-motion: reduce)" in primitives


def test_webcompy_css_rules_emit_in_app_layer_and_dynamic_styles_unlayered() -> None:
    class AppStyles(StyleSheet):
        box: ClassVar[dict[str, str]] = {"display": "grid"}

    app_css = cast("ClassValue", AppStyles.box)

    @define_component(custom_element_name="cssarch-root")
    def Root(context: ComponentContext[None]) -> Any:
        return div(cls=app_css, id="box")["box"]

    app = create_test_app(root_component=Root, base_url="/")
    app.append_style("body { color: red; }")
    html_str = render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )
    critical_match = re.search(r'<style data-webcompy-css(?:="")?>(.*?)</style>', html_str, re.DOTALL)
    assert critical_match is not None
    critical = critical_match.group(1)
    assert critical.startswith("@layer app")
    assert str(app_css) in critical
    assert "display: grid;" in critical

    dynamic_match = re.search(
        r'<style data-webcompy-dynamic="\d+"[^>]*>(.*?)</style>',
        html_str,
        re.DOTALL,
    )
    assert dynamic_match is not None
    dynamic_texts = re.findall(r'<style data-webcompy-dynamic="\d+"[^>]*>(.*?)</style>', html_str, re.DOTALL)
    assert "body { color: red; }" in dynamic_texts
    body_style = next(text for text in dynamic_texts if text == "body { color: red; }")
    assert "@layer" not in body_style

    link_pos = html_str.index(ui_style_asset_url("/", "index.css"))
    critical_pos = html_str.index("<style data-webcompy-css")
    defaults_pos = html_str.index('id="webcompy-component-defaults"')
    assert link_pos < defaults_pos < critical_pos


def test_global_stylesheet_app_append_emits_in_app_layer_without_dynamic_slot() -> None:
    from webcompy.css import css as make_css

    class GlobalStyles(GlobalStyleSheet):
        styles: ClassVar[dict[str, dict[str, str]]] = {
            "body": {"margin": "0"},
            ":root": {"--brand": "#123456"},
        }

    box_cls = cast("ClassValue", make_css(display="flex"))

    @define_component(custom_element_name="cssarch-global-root")
    def Root(context: ComponentContext[None]) -> Any:
        return div(cls=box_cls, id="gbox")["box"]

    app = create_test_app(root_component=Root, base_url="/")
    app.append_style(GlobalStyles)
    app.append_style(GlobalStyles())
    app.append_style(".custom { color: blue; }")
    html_str = render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )
    critical = re.search(r'<style data-webcompy-css(?:="")?>(.*?)</style>', html_str, re.DOTALL)
    assert critical is not None
    critical_text = critical.group(1)
    assert "@layer app" in critical_text
    assert critical_text.count("body { margin: 0; }") == 1
    assert ":root {" in critical_text
    dynamic_texts = re.findall(r'<style data-webcompy-dynamic="\d+"[^>]*>(.*?)</style>', html_str, re.DOTALL)
    assert ".custom { color: blue; }" in dynamic_texts
    custom_style = re.search(r'<style data-webcompy-dynamic="(\d+)"[^>]*>\.custom \{ color: blue; \}</style>', html_str)
    assert custom_style is not None
    assert not any("body { margin: 0; }" in text for text in dynamic_texts)
