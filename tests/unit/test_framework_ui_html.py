from __future__ import annotations

from webcompy.components._generator import define_component
from webcompy.ui._styles import ui_style_asset_url
from webcompy_testing import create_test_app, render_app_html


@define_component()
def TestRoot(context):
    from webcompy.elements import raw as html

    return html.DIV({}, "test")


def _make_app(**config_kwargs):
    return create_test_app(root_component=TestRoot, **config_kwargs)


def _generate_html(app, **kwargs):
    return render_app_html(app, **kwargs)


def test_framework_ui_css_link_present_default_base_url() -> None:
    app = _make_app(base_url="/")
    html_str = _generate_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        runtime_serving="cdn",
    )
    assert f'href="{ui_style_asset_url("/", "index.css")}"' in html_str
    assert f'href="{ui_style_asset_url("/", "prose.css")}"' in html_str


def test_framework_ui_css_link_uses_base_url() -> None:
    app = _make_app(base_url="/myapp/")
    html_str = _generate_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        runtime_serving="cdn",
    )
    assert f'href="{ui_style_asset_url("/myapp/", "index.css")}"' in html_str
    assert f'href="{ui_style_asset_url("/myapp/", "prose.css")}"' in html_str


def test_framework_ui_prose_css_link_present_by_default() -> None:
    app = _make_app(base_url="/")
    html_str = _generate_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        runtime_serving="cdn",
    )
    assert f'href="{ui_style_asset_url("/", "index.css")}"' in html_str
    assert f'href="{ui_style_asset_url("/", "prose.css")}"' in html_str


def test_framework_ui_prose_css_link_omitted_when_use_prose_style_false() -> None:
    app = _make_app(base_url="/", use_prose_style=False)
    html_str = _generate_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        runtime_serving="cdn",
    )
    assert f'href="{ui_style_asset_url("/", "index.css")}"' in html_str
    assert ui_style_asset_url("/", "prose.css") not in html_str


def test_framework_ui_css_link_is_loaded_before_runtime_main() -> None:
    from webcompy_server._runtime_assets import runtime_asset_url

    app = _make_app()
    html_str = _generate_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        runtime_serving="cdn",
    )
    framework_idx = html_str.find(ui_style_asset_url("/", "index.css"))
    main_idx = html_str.find(runtime_asset_url("/", "main.js"))
    assert framework_idx != -1
    assert main_idx != -1
    assert "core.css" not in html_str
    assert framework_idx < main_idx, "Framework UI CSS must be loaded before runtime main.js"


def test_framework_ui_link_is_in_head() -> None:
    app = _make_app()
    html_str = _generate_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        runtime_serving="cdn",
    )
    head_end = html_str.find("</head>")
    link_pos = html_str.find(ui_style_asset_url("/", "index.css"))
    assert link_pos < head_end, "Framework UI CSS link must be inside <head>"


def test_color_scheme_meta_tag_present() -> None:
    app = _make_app()
    html_str = _generate_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        runtime_serving="cdn",
    )
    assert 'name="color-scheme"' in html_str
    assert 'content="light dark"' in html_str


def test_scoped_styles_appear_after_index_css_link() -> None:
    from typing import ClassVar, cast

    from webcompy.css import StyleSheet
    from webcompy.elements import ClassValue
    from webcompy.elements import raw as html_module

    class StyledStyles(StyleSheet):
        root: ClassVar[dict[str, str]] = {"color": "red"}

    @define_component(
        custom_element_name="framework-ui-styled-root",
        cls=cast("ClassValue", StyledStyles.root),
    )
    def StyledRoot(context):
        return html_module.DIV({"class": "styled-box"}, "styled")

    app = create_test_app(root_component=StyledRoot)
    html_str = _generate_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        runtime_serving="cdn",
    )
    link_pos = html_str.find(ui_style_asset_url("/", "index.css"))
    critical_pos = html_str.find("<style data-webcompy-css")
    assert link_pos != -1, "Framework UI CSS link must be present"
    assert critical_pos != -1, "Critical CSS style must be present"
    assert link_pos < critical_pos, "Critical styles must follow the index.css layer-order declaration"
    assert 'data-webcompy-cid="' not in html_str
    from webcompy_server._runtime_assets import runtime_asset_url

    main_src = runtime_asset_url("/", "main.js")
    assert critical_pos < html_str.find(main_src), "Critical styles must be emitted before runtime main.js"


def test_scoped_styles_follow_index_css_link_with_escapable_base_url() -> None:
    from typing import ClassVar, cast

    from webcompy.css import StyleSheet
    from webcompy.elements import ClassValue
    from webcompy.elements import raw as html_module

    class StyledEscStyles(StyleSheet):
        root: ClassVar[dict[str, str]] = {"color": "red"}

    @define_component(
        custom_element_name="framework-ui-escaped-root",
        cls=cast("ClassValue", StyledEscStyles.root),
    )
    def StyledRoot(context):
        return html_module.DIV({}, "styled")

    app = create_test_app(root_component=StyledRoot, base_url="/a&b/")
    html_str = _generate_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        runtime_serving="cdn",
    )
    escaped_index_url = ui_style_asset_url("/a&b/", "index.css").replace("&", "&amp;")
    link_pos = html_str.find(f'href="{escaped_index_url}"')
    critical_pos = html_str.find("<style data-webcompy-css")
    assert link_pos != -1, "Framework UI CSS link must be present"
    assert critical_pos != -1, "Critical CSS style must be present"
    assert link_pos < critical_pos, "Critical styles must be emitted after the index.css layer-order declaration"
