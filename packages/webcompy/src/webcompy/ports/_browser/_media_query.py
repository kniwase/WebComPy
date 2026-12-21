"""Browser media query port using ``window.matchMedia``."""

from __future__ import annotations

from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._media_query import MediaQueryPort
from webcompy.utils._environment import IS_BROWSER_MAIN


class BrowserMediaQueryPort(MediaQueryPort):
    def __init__(self) -> None:
        if not IS_BROWSER_MAIN:
            raise WebComPyException("BrowserMediaQueryPort is only available in browser environment")
        assert _raw_browser is not None
        self._browser = _raw_browser

    def prefers_dark(self) -> bool:
        return bool(self._browser.window.matchMedia("(prefers-color-scheme: dark)").matches)

    def prefers_reduced_motion(self) -> bool:
        return bool(self._browser.window.matchMedia("(prefers-reduced-motion: reduce)").matches)
