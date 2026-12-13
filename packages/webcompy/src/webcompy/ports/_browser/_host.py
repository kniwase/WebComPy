"""Browser host port wrapping ``window``-level APIs."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar, overload

from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._host import HostPort
from webcompy.utils._environment import ENVIRONMENT

T_co = TypeVar("T_co", covariant=True)


class BrowserHostPort(HostPort):
    def __init__(self) -> None:
        if ENVIRONMENT != "pyscript":
            raise WebComPyException("BrowserHostPort is only available in browser environment")
        assert _raw_browser is not None
        self._browser = _raw_browser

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

        proxy = self._browser.pyscript.ffi.create_proxy(_run)
        self._browser.window.setTimeout(proxy, 0)

    def add_window_event_listener(self, event_type: str, handler: Any) -> Callable[[], None]:
        proxy = self._browser.pyscript.ffi.create_proxy(handler)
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
        raw_bytes = bytes(data) if isinstance(data, memoryview) else data
        ffi = self._browser.pyscript.ffi
        js_bytes = ffi.to_js(raw_bytes)
        opts = ffi.to_js({"type": mime_type}, dict_converter=self._browser.window.Object.fromEntries)
        blob = self._browser.window.Blob.new([js_bytes], opts)
        url = self._browser.window.URL.createObjectURL(blob)
        anchor = self._browser.document.createElement("a")
        anchor.href = url
        anchor.download = filename
        body = getattr(self._browser.document, "body", None)
        if body is not None:
            body.appendChild(anchor)
        anchor.click()
        if body is not None:
            body.removeChild(anchor)
        revoke_proxy: Any = None

        def _revoke(*_args: Any) -> None:
            nonlocal revoke_proxy
            try:
                self._browser.window.URL.revokeObjectURL(url)
            finally:
                current = revoke_proxy
                revoke_proxy = None
                if current is not None and hasattr(current, "destroy"):
                    current.destroy()

        revoke_proxy = ffi.create_proxy(_revoke)
        self._browser.window.setTimeout(revoke_proxy, 60000)
