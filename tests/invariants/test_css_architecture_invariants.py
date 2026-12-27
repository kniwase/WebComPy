from __future__ import annotations

import re
from typing import Any, ClassVar, cast

import pytest

from webcompy.components import ComponentContext, define_component
from webcompy.css import GlobalStyleSheet, StyleSheet, css
from webcompy.elements import div
from webcompy_testing import create_test_app, render_app_html


def _critical_css(html: str) -> str:
    match = re.search(r"<style data-webcompy-css(?:=\"\")?>(.*?)</style>", html, re.DOTALL)
    assert match is not None
    return match.group(1)


@pytest.mark.spec("INV-CSSARCH-008")
def test_webcompy_css_rules_are_wrapped_in_app_layer_in_rendered_output() -> None:
    class RuleStyles(StyleSheet):
        card: ClassVar[dict[str, str]] = {"padding": "4px"}

    class GlobalStyles(GlobalStyleSheet):
        styles: ClassVar[dict[str, str | dict[str, str]]] = {
            "body": {"margin": "0"},
            "a:focus-visible": {"outline": "2px solid black"},
        }

    class_card = cast("Any", RuleStyles.card)
    utility = css(display="flex")

    @define_component(custom_element_name="app-layer-root")
    def Root(_context: ComponentContext[None]) -> Any:
        css.raw(".raw-rule { color: red; }")
        return div(cls=[class_card, utility])["content"]

    app = create_test_app(root_component=Root, base_url="/")
    app.append_style(GlobalStyles)
    html_str = render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )
    critical = _critical_css(html_str).strip()
    assert critical.startswith("@layer app {")
    assert critical.endswith("}")
    for expected in (
        f".{RuleStyles.card} {{ padding: 4px; }}",
        f".{utility} {{ display: flex; }}",
        ".raw-rule { color: red; }",
        "body { margin: 0; }",
        "a:focus-visible { outline: 2px solid black; }",
    ):
        assert expected in critical
    assert "webcompy-cid" not in html_str
