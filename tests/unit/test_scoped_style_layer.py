from __future__ import annotations

from typing import Any, ClassVar, cast

from webcompy.css import StyleSheet


def test_stylesheet_compiles_deterministic_hashed_class() -> None:
    class Styles(StyleSheet):
        btn: ClassVar[dict[str, str]] = {"color": "red"}

    rule = cast("Any", Styles.btn)
    css = str(rule)
    assert css.startswith("wc-")
    assert len(css) == 11
    assert rule._rule_css == f".{css} {{ color: red; }}"


def test_stylesheet_applies_inside_app_layer() -> None:
    from webcompy.components import ComponentContext, define_component
    from webcompy.elements import div
    from webcompy_testing import create_test_app, render_app_html

    class AppLayerStyles(StyleSheet):
        root: ClassVar[dict[str, Any]] = {"color": "var(--color-fg)"}

    @define_component(custom_element_name="layer-test-root", cls=AppLayerStyles.root)
    def AppLayerRoot(context: ComponentContext[None]) -> Any:
        return div["layer"]

    app = create_test_app(root_component=AppLayerRoot, base_url="/")
    html_str = render_app_html(
        app,
        "/",
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
    )
    assert "@layer app" in html_str
    assert f".{AppLayerStyles.root} {{ color: var(--color-fg); }}" in html_str
