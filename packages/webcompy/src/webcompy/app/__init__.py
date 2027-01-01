"""Application bootstrapping, configuration, rendering, and reactive app styles."""

from __future__ import annotations

from webcompy.app._app import WebComPyApp
from webcompy.app._config import PluginScript, WebComPyAppConfig
from webcompy.app._render_context import RenderContext
from webcompy.app.styles import (
    PrePaintStorage,
    PrePaintStyle,
    pre_paint_vars,
    reactive_block,
    reactive_style,
    use_pre_paint_style,
)
from webcompy.plugin._manager import PluginManager
from webcompy.plugin._plugin import WebComPyPlugin, WebComPyPluginException
from webcompy.resources import resolve_static_asset_url

__all__ = [
    "PluginManager",
    "PluginScript",
    "PrePaintStorage",
    "PrePaintStyle",
    "RenderContext",
    "WebComPyApp",
    "WebComPyAppConfig",
    "WebComPyPlugin",
    "WebComPyPluginException",
    "pre_paint_vars",
    "reactive_block",
    "reactive_style",
    "resolve_static_asset_url",
    "use_pre_paint_style",
]
