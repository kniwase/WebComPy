from __future__ import annotations

from webcompy.components._generator import define_component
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
    assert 'href="/_webcompy-ui/index.css"' in html_str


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
    assert 'href="/myapp/_webcompy-ui/index.css"' in html_str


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
    framework_idx = html_str.find("/_webcompy-ui/index.css")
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
    link_pos = html_str.find("/_webcompy-ui/index.css")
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
    from webcompy.components import reactive_scoped_style
    from webcompy.elements import raw as html_module

    @define_component()
    def StyledRoot(context):
        context.use_reactive_scoped_style(reactive_scoped_style(lambda: {".styled-box-rx": {"color": "blue"}}))
        return html_module.DIV({"class": "styled-box"}, "styled")

    StyledRoot.scoped_style = {".styled-box": {"color": "red"}}

    app = create_test_app(root_component=StyledRoot)
    html_str = _generate_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        runtime_serving="cdn",
    )
    link_pos = html_str.find("/_webcompy-ui/index.css")
    cid_pos = html_str.find('data-webcompy-cid="')
    rx_pos = html_str.find('data-webcompy-cid-rx="')
    assert link_pos != -1, "Framework UI CSS link must be present"
    assert cid_pos != -1, "Scoped style element must be present"
    assert rx_pos != -1, "Reactive scoped style element must be present"
    assert link_pos < cid_pos, "Scoped styles must be emitted after the index.css layer-order declaration"
    assert link_pos < rx_pos, "Reactive scoped styles must be emitted after the index.css layer-order declaration"
    from webcompy_server._runtime_assets import runtime_asset_url

    main_src = runtime_asset_url("/", "main.js")
    assert "core.css" not in html_str
    assert html_str.find('data-webcompy-cid="') < html_str.find(main_src), (
        "Scoped styles must be emitted before runtime main.js"
    )
    assert rx_pos < html_str.find(main_src), "Reactive scoped styles must be emitted before runtime main.js"


def test_scoped_styles_follow_index_css_link_with_escapable_base_url() -> None:
    from webcompy.elements import raw as html_module

    @define_component()
    def StyledRoot(context):
        return html_module.DIV({}, "styled")

    StyledRoot.scoped_style = {".styled-box": {"color": "red"}}

    app = create_test_app(root_component=StyledRoot, base_url="/a&b/")
    html_str = _generate_html(
        app,
        app_package_name="test_pkg",
        dev_mode=False,
        prerender=True,
        wheel_filename="test_pkg-0.0.0-py3-none-any.whl",
        runtime_serving="cdn",
    )
    link_pos = html_str.find('href="/a&amp;b/_webcompy-ui/index.css"')
    cid_pos = html_str.find('data-webcompy-cid="')
    assert link_pos != -1, "Framework UI CSS link must be present"
    assert cid_pos != -1, "Scoped style element must be present"
    assert link_pos < cid_pos, "Scoped styles must be emitted after the index.css layer-order declaration"
