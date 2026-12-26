from __future__ import annotations

import pytest

from webcompy.app._config import PluginScript, WebComPyAppConfig
from webcompy_server._html import generate_html
from webcompy_testing._utils import run_sync


def _make_app(**config_kwargs):
    from webcompy.app import WebComPyApp
    from webcompy.components._generator import define_component
    from webcompy.elements import raw as html
    from webcompy_server import configure_server_context

    @define_component()
    def TestRoot(context):
        return html.DIV({}, "test")

    app = WebComPyApp(
        root_component=TestRoot,
        config=WebComPyAppConfig(**config_kwargs),
    )
    configure_server_context(app)
    return app


def _generate_html(app, **kwargs):
    ctx = app.create_render_context()
    try:
        return run_sync(generate_html(ctx, **kwargs))
    finally:
        ctx.dispose()


class TestPluginScript:
    def test_defaults(self):
        ps = PluginScript(attrs={"type": "text/javascript"})
        assert ps.attrs == {"type": "text/javascript"}
        assert ps.script is None
        assert ps.condition is None
        assert ps.in_head is False
        assert ps.pre_paint is False

    def test_with_all_fields(self):
        ps = PluginScript(
            attrs={"src": "https://example.com/lib.js"},
            script="init();",
            condition="location.search.includes('debug')",
            in_head=True,
            pre_paint=True,
        )
        assert ps.script == "init();"
        assert ps.condition == "location.search.includes('debug')"
        assert ps.in_head is True
        assert ps.pre_paint is True

    def test_pre_paint_without_in_head(self):
        ps = PluginScript(attrs={}, script="window.__early = 1;", pre_paint=True)
        assert ps.pre_paint is True
        assert ps.in_head is False

    def test_default_scripts_field(self):
        config = WebComPyAppConfig()
        assert config.scripts == []

    def test_scripts_with_plugin_scripts(self):
        ps = PluginScript(attrs={"src": "https://example.com/lib.js"})
        config = WebComPyAppConfig(scripts=[ps])
        assert len(config.scripts) == 1
        assert config.scripts[0] is ps


class TestGenerateHtmlWithPluginScripts:
    def test_unconditional_plugin_script_renders_as_static_tag(self):
        app = _make_app(
            scripts=[
                PluginScript(
                    attrs={"type": "text/javascript", "src": "https://example.com/lib.js"},
                    in_head=True,
                )
            ]
        )
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert '<script type="text/javascript" src="https://example.com/lib.js"></script>' in html_str
        assert "URLSearchParams" not in html_str

    def test_unconditional_inline_plugin_script(self):
        app = _make_app(
            scripts=[
                PluginScript(
                    attrs={"type": "text/javascript"},
                    script="console.log('hello')",
                )
            ]
        )
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "console.log('hello')" in html_str

    def test_conditional_plugin_script_generates_wrapper(self):
        app = _make_app(
            scripts=[
                PluginScript(
                    attrs={"type": "text/javascript", "src": "https://example.com/eruda.min.js"},
                    condition="new URLSearchParams(location.search).get('debug') === 'True'",
                    in_head=True,
                )
            ]
        )
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "URLSearchParams(location.search).get('debug')" in html_str
        assert "https://example.com/eruda.min.js" in html_str
        assert "(function(){" in html_str

    def test_conditional_plugin_script_with_inline_code(self):
        app = _make_app(
            scripts=[
                PluginScript(
                    attrs={"type": "text/javascript", "src": "https://example.com/debug.js"},
                    condition="location.hash === '#debug'",
                    script="initDebug()",
                )
            ]
        )
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "initDebug()" in html_str
        assert "onload" in html_str

    def test_conditional_plugin_script_inline_only_no_src(self):
        app = _make_app(
            scripts=[
                PluginScript(
                    attrs={},
                    condition="location.search.includes('debug')",
                    script="console.log('debug mode')",
                )
            ]
        )
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "console.log('debug mode')" in html_str
        assert "createElement" not in html_str
        assert "onload" not in html_str

    @pytest.mark.asyncio
    async def test_existing_append_script_still_works(self):
        app = _make_app()
        ctx = app.create_render_context()
        ctx.append_script({"type": "text/javascript", "src": "https://example.com/analytics.js"})
        html_str = await generate_html(
            ctx,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        ctx.dispose()
        assert "https://example.com/analytics.js" in html_str

    def test_conditional_head_script_placed_in_head(self):
        app = _make_app(
            scripts=[
                PluginScript(
                    attrs={"src": "https://example.com/lib.js"},
                    condition="true",
                    in_head=True,
                )
            ]
        )
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        head_section = html_str.split("<body>")[0]
        assert "document.head.appendChild" in head_section

    def test_conditional_body_script_placed_in_body(self):
        app = _make_app(
            scripts=[
                PluginScript(
                    attrs={"src": "https://example.com/lib.js"},
                    condition="true",
                    in_head=False,
                )
            ]
        )
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        body_section = html_str.split("<body>")[1]
        assert "document.body.appendChild" in body_section

    def test_multiple_conditional_scripts(self):
        app = _make_app(
            scripts=[
                PluginScript(
                    attrs={"src": "https://example.com/script1.js"},
                    condition="cond1",
                ),
                PluginScript(
                    attrs={"src": "https://example.com/script2.js"},
                    condition="cond2",
                ),
            ]
        )
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert html_str.count("(function(){") == 2
        assert "cond1" in html_str
        assert "cond2" in html_str

    def test_unconditional_head_script_placement(self):
        app = _make_app(
            scripts=[
                PluginScript(
                    attrs={"type": "text/javascript", "src": "https://example.com/head.js"},
                    in_head=True,
                )
            ]
        )
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        head_section = html_str.split("<body>")[0]
        assert "https://example.com/head.js" in head_section

    def test_unconditional_body_script_placement(self):
        app = _make_app(
            scripts=[
                PluginScript(
                    attrs={"type": "text/javascript", "src": "https://example.com/body.js"},
                    in_head=False,
                )
            ]
        )
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        body_section = html_str.split("<body>")[1]
        assert "https://example.com/body.js" in body_section

    def test_inline_only_script_with_condition_and_none_script(self):
        app = _make_app(
            scripts=[
                PluginScript(
                    attrs={},
                    condition="true",
                )
            ]
        )
        html_str = _generate_html(
            app,
            app_package_name="test_pkg",
            dev_mode=False,
            prerender=False,
            wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
        )
        assert "onload" not in html_str
        assert "createElement" not in html_str

    @pytest.mark.asyncio
    async def test_pre_paint_script_placed_after_dynamic_styles_and_before_links(self):
        app = _make_app(
            scripts=[
                PluginScript(
                    attrs={"type": "text/javascript"},
                    script="window.__cfgPre = 1;",
                    pre_paint=True,
                ),
                PluginScript(
                    attrs={"src": "/js/normal-head.js"},
                    in_head=True,
                ),
            ]
        )
        app.append_style(":root { --x: 1; }")
        app.set_head({"link": [{"rel": "stylesheet", "href": "/styles/app.css"}]})
        app.append_script({"type": "text/javascript"}, "window.__appPre = 1;", pre_paint=True)

        ctx = app.create_render_context()
        try:
            html_str = await generate_html(
                ctx,
                app_package_name="test_pkg",
                dev_mode=False,
                prerender=False,
                wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
                asset_hashes={"js/normal-head.js": "abcd"},
            )
        finally:
            ctx.dispose()

        dyn_pos = html_str.find('data-webcompy-dynamic="0"')
        app_pre_pos = html_str.find("window.__appPre = 1;")
        cfg_pre_pos = html_str.find("window.__cfgPre = 1;")
        app_link_pos = html_str.find('href="/styles/app.css"')
        index_link_pos = html_str.find("_webcompy-ui/index.css")
        normal_head_pos = html_str.find("/js/normal-head.js?v=abcd")
        assert -1 not in (dyn_pos, app_pre_pos, cfg_pre_pos, app_link_pos, index_link_pos, normal_head_pos)
        assert dyn_pos < app_pre_pos < cfg_pre_pos < app_link_pos < index_link_pos < normal_head_pos

    @pytest.mark.asyncio
    async def test_conditional_pre_paint_plugin_script_targets_head_and_rewrites_src(self):
        app = _make_app(
            scripts=[
                PluginScript(
                    attrs={"src": "/js/early.js"},
                    condition="true",
                    pre_paint=True,
                )
            ]
        )
        app.set_head({"link": [{"rel": "stylesheet", "href": "/styles/app.css"}]})
        ctx = app.create_render_context()
        try:
            html_str = await generate_html(
                ctx,
                app_package_name="test_pkg",
                dev_mode=False,
                prerender=False,
                wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
                asset_hashes={"js/early.js": "9999"},
            )
        finally:
            ctx.dispose()

        head_section = html_str.split("<body>")[0]
        assert "document.head.appendChild" in head_section
        assert "/js/early.js?v=9999" in head_section
        assert head_section.find("/js/early.js?v=9999") < head_section.find('href="/styles/app.css"')
