"""Browser FFI port backed by Pyodide's ``pyodide.ffi``."""

from __future__ import annotations

from importlib import import_module
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._browser._raw import is_js_none, to_js_object
from webcompy.ports._ffi import FFIPort
from webcompy.utils._environment import IS_BROWSER_MAIN


class BrowserFFIPort(FFIPort):
    def __init__(self) -> None:
        if not IS_BROWSER_MAIN:
            raise WebComPyException("BrowserFFIPort is only available in browser environment")
        assert _raw_browser is not None
        self._browser = _raw_browser
        self._ffi = import_module("pyodide.ffi")

    def create_proxy(self, obj: Any) -> Any:
        return self._ffi.create_proxy(obj)

    def destroy_proxy(self, proxy: Any) -> None:
        if hasattr(proxy, "destroy"):
            proxy.destroy()

    def is_none(self, obj: Any) -> bool:
        return is_js_none(obj)

    def to_js(self, obj: Any) -> Any:
        return to_js_object(obj)

    def assign(self, target: Any, source: Any) -> None:
        self._browser.Object.assign(target, to_js_object(source))
