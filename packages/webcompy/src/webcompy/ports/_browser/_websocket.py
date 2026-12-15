"""Browser WebSocket port using the native ``WebSocket``."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.ports._browser._fetch import _bytes_to_js_uint8array, _js_buffer_to_bytes
from webcompy.ports._browser._globals import _resolve_web_globals, _resolve_worker_url
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._websocket import WebSocketConnection, WebSocketPort
from webcompy.utils._environment import ENVIRONMENT, IS_EMSCRIPTEN, IS_WORKER


def _accepts_binary_arg(callback: Any) -> bool:
    try:
        sig = inspect.signature(callback)
    except (TypeError, ValueError):
        return True
    for param in sig.parameters.values():
        if param.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.POSITIONAL_ONLY):
            return True
        if param.kind == inspect.Parameter.POSITIONAL_OR_KEYWORD:
            return True
    return False


class BrowserWebSocketConnection(WebSocketConnection):
    def __init__(self, ws: Any, cleanup: Callable[[], None], browser_obj: Any = None) -> None:
        self._ws = ws
        self._cleanup = cleanup
        self._browser = browser_obj
        self._closed = False

    def send(self, data: str | bytes) -> None:
        if self._closed:
            return
        if isinstance(data, (bytes, bytearray)):
            payload = (
                _bytes_to_js_uint8array(self._browser, bytes(data))
                if self._browser is not None
                else bytes(data)
            )
            self._ws.send(payload)
            return
        self._ws.send(data)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._cleanup()


class BrowserWebSocketPort(WebSocketPort):
    """Browser ``WebSocketPort`` backed by the browser ``WebSocket`` API.

    Args:
        base_url: Optional document base URL used to resolve relative ``ws://`` /
            ``wss://`` URLs inside worker ``blob:`` script origins.

    """

    def __init__(self, *, base_url: str | None = None) -> None:
        self._browser = _resolve_web_globals(
            "BrowserWebSocketPort",
            environment=ENVIRONMENT,
            is_emscripten=IS_EMSCRIPTEN,
            is_worker=IS_WORKER,
            raw_browser=_raw_browser,
        )
        self._base_url = base_url

    def open(
        self,
        url: str,
        *,
        protocols: tuple[str, ...] = (),
        on_open: Callable[[], None],
        on_message: Callable[[str], None],
        on_binary: Callable[[bytes], None] | Callable[[], None],
        on_error: Callable[[], None],
        on_close: Callable[[int, str, bool], None],
    ) -> WebSocketConnection:
        ffi = self._browser.pyscript.ffi
        ws_ctor = getattr(self._browser, "WebSocket", None)
        if ws_ctor is None:
            window_obj = getattr(self._browser, "window", None)
            ws_ctor = getattr(window_obj, "WebSocket", None) if window_obj is not None else None
        if ws_ctor is None:
            raise WebComPyException("WebSocket is not available in this environment")
        base_url = getattr(self, "_base_url", None)
        target_url = (
            _resolve_worker_url(self._browser, url, base_href=base_url, websocket=True)
            if IS_WORKER or base_url is not None
            else url
        )
        ws = ws_ctor.new(target_url, ffi.to_js(list(protocols))) if protocols else ws_ctor.new(target_url)
        ws.binaryType = "arraybuffer"
        binary_takes_arg = _accepts_binary_arg(on_binary)

        def _open_handler(_event: Any) -> None:
            on_open()

        def _error_handler(_event: Any) -> None:
            on_error()

        def _message_handler(event: Any) -> None:
            data = event.data
            if isinstance(data, str):
                on_message(data)
            else:
                if binary_takes_arg:
                    on_binary(_js_buffer_to_bytes(self._browser, data))  # type: ignore[call-arg]
                else:
                    on_binary()  # type: ignore[call-arg]

        def _close_handler(event: Any) -> None:
            on_close(int(event.code), str(event.reason), bool(event.wasClean))

        proxies: list[Any] = []
        try:
            open_proxy = ffi.create_proxy(_open_handler)
            proxies.append(open_proxy)
            error_proxy = ffi.create_proxy(_error_handler)
            proxies.append(error_proxy)
            message_proxy = ffi.create_proxy(_message_handler)
            proxies.append(message_proxy)
            close_proxy = ffi.create_proxy(_close_handler)
            proxies.append(close_proxy)
            ws.addEventListener("open", open_proxy)
            ws.addEventListener("error", error_proxy)
            ws.addEventListener("message", message_proxy)
            ws.addEventListener("close", close_proxy)
        except Exception:
            for proxy in proxies:
                if hasattr(proxy, "destroy"):
                    proxy.destroy()
            ws.close()
            raise

        def _cleanup() -> None:
            ws.removeEventListener("open", open_proxy)
            ws.removeEventListener("error", error_proxy)
            ws.removeEventListener("message", message_proxy)
            ws.removeEventListener("close", close_proxy)
            for proxy in (open_proxy, error_proxy, message_proxy, close_proxy):
                if hasattr(proxy, "destroy"):
                    proxy.destroy()
            ws.close()

        return BrowserWebSocketConnection(ws, _cleanup, self._browser)
