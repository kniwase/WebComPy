"""Browser media query port using ``window.matchMedia``."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._media_query import MediaQueryPort
from webcompy.utils._environment import IS_BROWSER_MAIN


class BrowserMediaQueryPort(MediaQueryPort):
    """Browser media query port backed by ``window.matchMedia``.

    Raises:
        WebComPyException: If constructed outside the browser main
            environment.

    """

    def __init__(self) -> None:
        if not IS_BROWSER_MAIN:
            raise WebComPyException("BrowserMediaQueryPort is only available in browser environment")
        assert _raw_browser is not None
        self._browser = _raw_browser

    def prefers_dark(self) -> bool:
        """Return whether the user prefers a dark color scheme.

        Returns:
            ``True`` when the dark color scheme query matches.

        """
        return bool(self._browser.window.matchMedia("(prefers-color-scheme: dark)").matches)

    def prefers_reduced_motion(self) -> bool:
        """Return whether the user prefers reduced motion.

        Returns:
            ``True`` when the reduced-motion query matches.

        """
        return bool(self._browser.window.matchMedia("(prefers-reduced-motion: reduce)").matches)

    def matches(self, query: str) -> bool:
        """Return whether a media query currently matches.

        Args:
            query: Media query string to evaluate.

        Returns:
            ``True`` when the query matches, otherwise ``False``.

        """
        return bool(self._browser.window.matchMedia(query).matches)

    def subscribe(self, query: str, callback: Callable[[bool], None]) -> Callable[[], None]:
        """Subscribe to changes of a media query.

        Args:
            query: Media query string to observe.
            callback: Callable invoked with the new match state on change.

        Returns:
            An idempotent callable that removes the subscription.

        """
        media_query_list = self._browser.window.matchMedia(query)

        def _on_change(event: Any = None) -> None:
            value = getattr(event, "matches", None)
            if value is None:
                value = getattr(media_query_list, "matches", False)
            callback(bool(value))

        proxy: Any = _on_change
        with suppress(Exception):
            from importlib import import_module

            proxy = import_module("pyodide.ffi").create_proxy(_on_change)

        used_legacy_listener = False
        if hasattr(media_query_list, "addEventListener"):
            media_query_list.addEventListener("change", proxy)
        else:
            used_legacy_listener = True
            media_query_list.addListener(proxy)

        removed = False

        def _unsubscribe() -> None:
            nonlocal removed, proxy
            if removed:
                return
            removed = True
            with suppress(Exception):
                if used_legacy_listener:
                    if hasattr(media_query_list, "removeListener"):
                        media_query_list.removeListener(proxy)
                elif hasattr(media_query_list, "removeEventListener"):
                    media_query_list.removeEventListener("change", proxy)
            current_proxy = proxy
            proxy = None
            if current_proxy is not None and hasattr(current_proxy, "destroy"):
                with suppress(Exception):
                    current_proxy.destroy()

        return _unsubscribe
