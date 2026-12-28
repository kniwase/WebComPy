"""Browser clipboard port delegating to ``navigator.clipboard``."""

from __future__ import annotations

from typing import Any

from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._clipboard import ClipboardPort
from webcompy.utils._environment import IS_BROWSER_MAIN


def _clipboard_or_raise() -> Any:
    if not IS_BROWSER_MAIN:
        raise WebComPyException("BrowserClipboardPort is only available in browser environment")
    if _raw_browser is None:
        raise WebComPyException("BrowserClipboardPort is only available in browser environment")
    navigator = getattr(_raw_browser, "navigator", None)
    clipboard = getattr(navigator, "clipboard", None) if navigator is not None else None
    if clipboard is None:
        raise WebComPyException("navigator.clipboard is unavailable (secure context required)")
    return clipboard


class BrowserClipboardPort(ClipboardPort):
    """Main-thread browser ``ClipboardPort`` using ``navigator.clipboard.writeText``.

    Raises:
        WebComPyException: If constructed outside the browser main
            environment or when ``navigator.clipboard`` is unavailable.

    """

    def __init__(self) -> None:
        _clipboard_or_raise()

    async def write_text(self, text: str) -> None:
        """Write text to the clipboard via ``navigator.clipboard.writeText``.

        Args:
            text: Text to place on the clipboard.

        Raises:
            WebComPyException: If ``navigator.clipboard`` is unavailable.

        """
        clipboard = _clipboard_or_raise()
        await clipboard.writeText(text)
