"""Browser client-side file download port with delayed Object URL revocation."""

from __future__ import annotations

from importlib import import_module
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._download import DownloadPort
from webcompy.utils._environment import IS_BROWSER_MAIN

_DOWNLOAD_REVOKE_DELAY_MS = 60_000


def _trigger_browser_download(
    raw_browser: Any,
    data: bytes | bytearray | memoryview | str,
    filename: str,
    mime_type: str = "application/octet-stream",
) -> None:
    raw_bytes = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    ffi = import_module("pyodide.ffi")
    js_bytes = ffi.to_js(raw_bytes)
    opts = ffi.to_js({"type": mime_type}, dict_converter=raw_browser.window.Object.fromEntries)
    blob = raw_browser.window.Blob.new([js_bytes], opts)
    url = raw_browser.window.URL.createObjectURL(blob)
    anchor = raw_browser.document.createElement("a")
    anchor.href = url
    anchor.download = filename
    body = getattr(raw_browser.document, "body", None)
    if body is not None:
        body.appendChild(anchor)
    anchor.click()
    if body is not None:
        body.removeChild(anchor)
    revoke_proxy: Any = None

    def _revoke(*_args: Any) -> None:
        nonlocal revoke_proxy
        try:
            raw_browser.window.URL.revokeObjectURL(url)
        finally:
            current = revoke_proxy
            revoke_proxy = None
            if current is not None and hasattr(current, "destroy"):
                current.destroy()

    revoke_proxy = ffi.create_proxy(_revoke)
    raw_browser.window.setTimeout(revoke_proxy, _DOWNLOAD_REVOKE_DELAY_MS)


class BrowserDownloadPort(DownloadPort):
    """Main-thread browser ``DownloadPort`` using ``<a download>`` with 60 s URL cleanup."""

    def __init__(self) -> None:
        if not IS_BROWSER_MAIN:
            raise WebComPyException("BrowserDownloadPort is only available in browser environment")
        assert _raw_browser is not None
        self._browser = _raw_browser

    def trigger_download(
        self,
        data: bytes | bytearray | memoryview | str,
        filename: str,
        mime_type: str = "application/octet-stream",
    ) -> None:
        """Trigger a browser file download with a 60-second delayed URL revocation.

        Args:
            data: Binary buffer or text payload (UTF-8 encoded when ``str``).
            filename: Suggested download filename passed to ``<a download>``.
            mime_type: MIME type for the constructed ``Blob``.

        """
        _trigger_browser_download(self._browser, data, filename, mime_type)
