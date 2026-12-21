"""Browser host port wrapping ``window``-level APIs."""

from __future__ import annotations

from collections.abc import Callable
from importlib import import_module
from typing import Any, TypeVar, overload

from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._host import HostPort
from webcompy.utils._environment import IS_BROWSER_MAIN

T_co = TypeVar("T_co", covariant=True)


class BrowserHostPort(HostPort):
    def __init__(self) -> None:
        if not IS_BROWSER_MAIN:
            raise WebComPyException("BrowserHostPort is only available in browser environment")
        assert _raw_browser is not None
        self._browser = _raw_browser
        self._ffi = import_module("pyodide.ffi")

    def schedule_macro_task(self, callback: Callable[..., Any]) -> None:
        proxy: Any = None

        def _run(*_args: Any) -> None:
            nonlocal proxy
            try:
                callback()
            finally:
                current = proxy
                proxy = None
                if current is not None and hasattr(current, "destroy"):
                    current.destroy()

        proxy = self._ffi.create_proxy(_run)
        self._browser.window.setTimeout(proxy, 0)

    def add_window_event_listener(self, event_type: str, handler: Any) -> Callable[[], None]:
        proxy = self._ffi.create_proxy(handler)
        self._browser.window.addEventListener(event_type, proxy)

        def _remove() -> None:
            self._browser.window.removeEventListener(event_type, proxy)
            if hasattr(proxy, "destroy"):
                proxy.destroy()

        return _remove

    @overload
    def create_js_global_getter(self, name: str, *, wrapper: Callable[[Any | None], T_co]) -> Callable[[], T_co]: ...
    @overload
    def create_js_global_getter(self, name: str, *, default: T_co) -> Callable[[], Any | T_co]: ...
    @overload
    def create_js_global_getter(self, name: str) -> Callable[[], Any | None]: ...
    def create_js_global_getter(
        self,
        name: str,
        *,
        wrapper: Callable[[Any | None], Any] | None = None,
        default: Any = None,
    ) -> Callable[[], Any]:
        def _getter() -> Any:
            value = getattr(self._browser.window, name, None)
            if wrapper is not None:
                return wrapper(value)
            if value is None:
                return default
            return value

        return _getter

    def trigger_download(
        self,
        data: bytes | memoryview,
        filename: str,
        mime_type: str = "application/octet-stream",
    ) -> None:
        """Trigger a browser download via ``Blob``, ``URL.createObjectURL``, and ``<a>``.

        Args:
            data: Raw binary file payload.
            filename: Suggested download filename passed to ``<a download>``.
            mime_type: MIME type for the constructed ``Blob``.

        """
        from webcompy.ports._browser._download import _trigger_browser_download

        _trigger_browser_download(self._browser, data, filename, mime_type)
