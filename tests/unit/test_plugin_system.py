from __future__ import annotations

from typing import Any, cast

import pytest

from tests.unit.conftest import MockHistoryPort
from webcompy.app._app import WebComPyApp
from webcompy.app._config import PluginScript, WebComPyAppConfig
from webcompy.plugin._manager import PluginManager
from webcompy.plugin._plugin import WebComPyPlugin, WebComPyPluginException
from webcompy.router._router import Router
from webcompy.ui._styles import ui_style_asset_url
from webcompy_server import configure_server_context
from webcompy_server._html import generate_html


class _TestApp:
    def __init__(self, plugins: list[str] | None = None):
        from webcompy.components._generator import define_component
        from webcompy.elements import raw as html

        @define_component()
        def TestRoot(context):
            return html.DIV({}, "test")

        config = WebComPyAppConfig(plugins=plugins or [])
        self.app = WebComPyApp(root_component=TestRoot, config=config)
        configure_server_context(self.app)


class TestWebComPyPlugin:
    def test_defaults(self):
        assert WebComPyPlugin.name == ""
        assert WebComPyPlugin.version == "0.1.0"
        assert WebComPyPlugin.get_providers() == {}
        assert WebComPyPlugin.get_scripts() == []

    def test_subclass_overrides(self):
        class MyPlugin(WebComPyPlugin):
            name = "my-plugin"

            @staticmethod
            def get_providers():
                return {"key": "value"}

        assert MyPlugin.name == "my-plugin"
        assert MyPlugin.get_providers() == {"key": "value"}

    def test_get_scripts_returns_plugin_scripts(self):
        class ScriptedPlugin(WebComPyPlugin):
            @staticmethod
            def get_scripts():
                return [
                    PluginScript(attrs={"src": "foo.js"}),
                    PluginScript(attrs={"src": "bar.js"}),
                ]

        scripts = ScriptedPlugin.get_scripts()
        assert len(scripts) == 2
        assert scripts[0].attrs["src"] == "foo.js"
        assert scripts[1].attrs["src"] == "bar.js"

    def test_on_app_init_is_noop_by_default(self):
        plugin = WebComPyPlugin()
        obj = object()
        plugin.on_app_init(cast("Any", obj))  # should not raise

    def test_on_app_ready_is_noop_by_default(self):
        plugin = WebComPyPlugin()
        obj = object()
        plugin.on_app_ready(cast("Any", obj))  # should not raise


class TestPluginManager:
    def test_discovery_valid_path(self):
        import sys

        test_module = sys.modules[__name__]
        cast("Any", test_module).TestPluginForDiscovery = type("TestPluginForDiscovery", (WebComPyPlugin,), {})
        try:
            test_app = _TestApp()
            pm = PluginManager(test_app.app)
            pm.discover(["tests.unit.test_plugin_system:TestPluginForDiscovery"])
            assert len(pm._plugin_classes) == 1
        finally:
            delattr(test_module, "TestPluginForDiscovery")

    def test_discovery_invalid_path_no_colon(self):
        test_app = _TestApp()
        pm = PluginManager(test_app.app)
        try:
            pm.discover(["invalid_path"])
            raise AssertionError("expected exception")
        except WebComPyPluginException as e:
            assert "missing ':' separator" in str(e)

    def test_discovery_invalid_path_empty_module(self):
        test_app = _TestApp()
        pm = PluginManager(test_app.app)
        try:
            pm.discover([":ClassName"])
            raise AssertionError("expected exception")
        except WebComPyPluginException:
            pass

    def test_discovery_non_plugin_class(self):
        class NotAPlugin:
            pass

        import sys

        test_module = sys.modules[__name__]
        cast("Any", test_module).NotAPlugin = NotAPlugin
        try:
            test_app = _TestApp()
            pm = PluginManager(test_app.app)
            try:
                pm.discover(["tests.unit.test_plugin_system:NotAPlugin"])
                raise AssertionError("expected exception")
            except WebComPyPluginException:
                pass
        finally:
            delattr(test_module, "NotAPlugin")

    def test_init_all_registers_providers(self):
        class ProviderPlugin(WebComPyPlugin):
            @staticmethod
            def get_providers():
                return {"my_key": "my_value"}

        test_app = _TestApp()
        pm = PluginManager(test_app.app)
        import sys

        test_module = sys.modules[__name__]
        cast("Any", test_module).ProviderPlugin = ProviderPlugin
        try:
            pm.discover(["tests.unit.test_plugin_system:ProviderPlugin"])
            pm.init_all()
            from webcompy.di import inject

            ctx = test_app.app.create_render_context()
            try:
                pm.init_render_context(ctx)
                assert inject("my_key") == "my_value"
            finally:
                ctx.dispose()
        finally:
            delattr(test_module, "ProviderPlugin")

    def test_init_all_calls_on_app_init(self):
        called: list[WebComPyApp | None] = []

        class InitPlugin(WebComPyPlugin):
            def on_app_init(self, app):
                called.append(app)

        test_app = _TestApp()
        pm = PluginManager(test_app.app)
        import sys

        test_module = sys.modules[__name__]
        cast("Any", test_module).InitPlugin = InitPlugin
        try:
            pm.discover(["tests.unit.test_plugin_system:InitPlugin"])
            pm.init_all()
            assert len(called) == 1
            assert called[0] is test_app.app
        finally:
            delattr(test_module, "InitPlugin")

    def test_scripts_collected_from_plugins(self):
        class ScriptedPlugin(WebComPyPlugin):
            @staticmethod
            def get_scripts():
                return [PluginScript(attrs={"src": "baz.js"})]

        test_app = _TestApp()
        pm = PluginManager(test_app.app)
        import sys

        test_module = sys.modules[__name__]
        cast("Any", test_module).ScriptedPlugin = ScriptedPlugin
        try:
            pm.discover(["tests.unit.test_plugin_system:ScriptedPlugin"])
            scripts = pm.scripts
            assert len(scripts) == 1
            assert scripts[0].attrs["src"] == "baz.js"
        finally:
            delattr(test_module, "ScriptedPlugin")

    def test_empty_plugins_list_is_noop(self):
        test_app = _TestApp(plugins=[])
        pm = PluginManager(test_app.app)
        pm.discover([])
        pm.init_all()
        assert pm.scripts == []


class TestGenerateHtmlWithPluginScripts:
    @pytest.mark.asyncio
    async def test_plugin_manager_scripts_included(self):
        class PluginForHtml(WebComPyPlugin):
            @staticmethod
            def get_scripts():
                return [
                    PluginScript(
                        attrs={"type": "text/javascript", "src": "https://example.com/plugin.js"},
                        condition="location.search.includes('debug')",
                    )
                ]

        import sys

        test_module = sys.modules[__name__]
        cast("Any", test_module).PluginForHtml = PluginForHtml
        try:
            test_app = _TestApp(plugins=["tests.unit.test_plugin_system:PluginForHtml"])
            ctx = test_app.app.create_render_context()
            html_str = await generate_html(
                ctx,
                app_package_name="test_pkg",
                dev_mode=False,
                prerender=False,
                wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            )
            ctx.dispose()
            assert "https://example.com/plugin.js" in html_str
            assert "location.search.includes('debug')" in html_str
        finally:
            delattr(test_module, "PluginForHtml")

    @pytest.mark.asyncio
    async def test_plugin_manager_pre_paint_scripts_routed_before_stylesheets(self):
        class PrePaintPlugin(WebComPyPlugin):
            @staticmethod
            def get_scripts():
                return [
                    PluginScript(
                        attrs={"type": "text/javascript"},
                        script="window.__pluginPrePaint = true;",
                        pre_paint=True,
                    )
                ]

        import sys

        test_module = sys.modules[__name__]
        cast("Any", test_module).PrePaintPlugin = PrePaintPlugin
        try:
            test_app = _TestApp(plugins=["tests.unit.test_plugin_system:PrePaintPlugin"])
            test_app.app.append_style(":root { --x: 1; }")
            test_app.app.set_head({"link": [{"rel": "stylesheet", "href": "/styles/app.css"}]})
            ctx = test_app.app.create_render_context()
            html_str = await generate_html(
                ctx,
                app_package_name="test_pkg",
                dev_mode=False,
                prerender=False,
                wheel_filename="test_pkg-0+sha.abcdef12-py3-none-any.whl",
            )
            ctx.dispose()
            head_section = html_str.split("<body>")[0]
            pre_pos = head_section.find("window.__pluginPrePaint = true;")
            dyn_pos = head_section.find('data-webcompy-dynamic="0"')
            app_css_pos = head_section.find('href="/styles/app.css"')
            index_css_pos = head_section.find(ui_style_asset_url("/", "index.css").lstrip("/"))
            assert -1 not in (pre_pos, dyn_pos, app_css_pos, index_css_pos)
            assert dyn_pos < pre_pos < app_css_pos < index_css_pos
        finally:
            delattr(test_module, "PrePaintPlugin")


class TestRouterHooks:
    def test_before_route_change_cancel(self):
        router = Router(history=MockHistoryPort(mode="hash"))
        cancelled: list[bool] = []

        def guard(from_path, to_path):
            if "/admin" in to_path:
                return False
            return None

        router.before_route_change.append(guard)
        router.after_route_change.append(lambda p: cancelled.append(False))
        router.__set_path__("/admin", {})
        assert len(cancelled) == 0

    def test_before_route_change_allow(self):
        router = Router(history=MockHistoryPort(mode="hash"))
        navigated: list[str] = []

        def guard(from_path, to_path):
            return True

        router.before_route_change.append(guard)
        router.after_route_change.append(navigated.append)
        router.__set_path__("/about", {})
        assert len(navigated) == 1
        assert navigated[0] == "/about/"

    def test_multiple_guards_short_circuit(self):
        router = Router(history=MockHistoryPort(mode="hash"))
        second_called = False

        def guard_a(from_path, to_path):
            return False

        def guard_b(from_path, to_path):
            nonlocal second_called
            second_called = True
            return True

        router.before_route_change.extend([guard_a, guard_b])
        router.__set_path__("/blocked", {})
        assert not second_called

    def test_on_route_error_suppress(self):
        class BadRouter(Router):
            def __init__(self):
                self._history = cast("Any", type("Hist", (), {"_value": "/", "value": "/", "state": None})())
                self.__routes__ = []
                self.before_route_change = []
                self.after_route_change = []
                self.on_route_error = []

            def _compute_current_match(self):
                raise ValueError("test error")

        router = BadRouter()
        suppressed = False

        def handler(e):
            nonlocal suppressed
            suppressed = True
            return True

        router.on_route_error.append(handler)
        result = router.current_match.value
        assert suppressed
        assert result is None

    def test_on_route_error_propagate(self):
        class BadRouter(Router):
            def __init__(self):
                self._history = cast("Any", type("Hist", (), {"_value": "/", "value": "/", "state": None})())
                self.__routes__ = []
                self.before_route_change = []
                self.after_route_change = []
                self.on_route_error = []

            def _compute_current_match(self):
                raise ValueError("test error")

        router = BadRouter()
        called = False

        def handler(e):
            nonlocal called
            called = True
            return False

        import pytest

        router.on_route_error.append(handler)
        with pytest.raises(ValueError):
            _ = router.current_match.value
        assert called
