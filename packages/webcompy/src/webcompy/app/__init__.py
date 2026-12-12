"""Application bootstrapping, configuration, rendering, and reactive app styles."""

from __future__ import annotations

import importlib as _importlib
from typing import TYPE_CHECKING, Any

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

if TYPE_CHECKING:
    from webcompy.app._worker_context import WorkerAppRenderContext, boot_worker_app, run_app_worker

_LAZY_ATTRS: dict[str, tuple[str, str]] = {
    "WorkerAppRenderContext": ("._worker_context", "WorkerAppRenderContext"),
    "boot_worker_app": ("._worker_context", "boot_worker_app"),
    "run_app_worker": ("._worker_context", "run_app_worker"),
}


def __getattr__(name: str) -> Any:
    if name in _LAZY_ATTRS:
        mod_name, attr_name = _LAZY_ATTRS[name]
        mod = _importlib.import_module(mod_name, __name__)
        value = getattr(mod, attr_name)
        globals()[name] = value
        return value
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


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
    "WorkerAppRenderContext",
    "boot_worker_app",
    "pre_paint_vars",
    "reactive_block",
    "reactive_style",
    "run_app_worker",
    "use_pre_paint_style",
]
