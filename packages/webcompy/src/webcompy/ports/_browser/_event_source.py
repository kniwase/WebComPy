"""Browser Server-Sent Events port using the native ``EventSource``."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.ports._browser._globals import _resolve_web_globals, _resolve_worker_url
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._browser._raw import is_js_none
from webcompy.ports._event_source import EventSourcePort
from webcompy.utils._environment import ENVIRONMENT, IS_EMSCRIPTEN, IS_WORKER

_CLOSED_READY_STATE = 2


class BrowserEventSourcePort(EventSourcePort):
    """Browser ``EventSourcePort`` backed by the browser ``EventSource`` API.

    Args:
        base_url: Optional document base URL used to resolve relative URLs inside
            worker ``blob:`` script origins.

    """

    def __init__(self, *, base_url: str | None = None) -> None:
        self._browser = _resolve_web_globals(
            "BrowserEventSourcePort",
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
        events: tuple[str, ...],
        on_open: Callable[[], None],
        on_message: Callable[[str, str, str], None],
        on_error: Callable[[], None],
        on_close: Callable[[], None],
    ) -> Callable[[], None]:
        ffi = self._browser.pyodide.ffi
        es_ctor = getattr(self._browser, "EventSource", None)
        if es_ctor is None:
            window_obj = getattr(self._browser, "window", None)
            es_ctor = getattr(window_obj, "EventSource", None) if window_obj is not None else None
        if es_ctor is None:
            raise WebComPyException("EventSource is not available in this environment")
        base_url = getattr(self, "_base_url", None)
        target_url = (
            _resolve_worker_url(self._browser, url, base_href=base_url) if IS_WORKER or base_url is not None else url
        )
        es = es_ctor.new(target_url)

        def _open_handler(_event: Any) -> None:
            on_open()

        def _error_handler(_event: Any) -> None:
            if int(es.readyState) == _CLOSED_READY_STATE:
                on_close()
            else:
                on_error()

        def _message_handler(event: Any) -> None:
            data = event.data
            last_event_id = event.lastEventId
            on_message(
                str(event.type),
                "" if is_js_none(data) else str(data),
                "" if is_js_none(last_event_id) else str(last_event_id),
            )

        proxies: list[Any] = []
        try:
            open_proxy = ffi.create_proxy(_open_handler)
            proxies.append(open_proxy)
            error_proxy = ffi.create_proxy(_error_handler)
            proxies.append(error_proxy)
            message_proxy = ffi.create_proxy(_message_handler)
            proxies.append(message_proxy)
            es.addEventListener("open", open_proxy)
            es.addEventListener("error", error_proxy)
            for event_type in events:
                es.addEventListener(event_type, message_proxy)
        except Exception:
            for proxy in proxies:
                if hasattr(proxy, "destroy"):
                    proxy.destroy()
            es.close()
            raise

        def _cleanup() -> None:
            es.removeEventListener("open", open_proxy)
            es.removeEventListener("error", error_proxy)
            for event_type in events:
                es.removeEventListener(event_type, message_proxy)
            for proxy in (open_proxy, error_proxy, message_proxy):
                if hasattr(proxy, "destroy"):
                    proxy.destroy()
            es.close()
            on_close()

        return _cleanup
