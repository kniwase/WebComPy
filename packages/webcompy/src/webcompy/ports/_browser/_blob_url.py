"""Browser Blob Object URL port backed by ``globalThis.Blob`` and ``globalThis.URL``."""

from __future__ import annotations

from importlib import import_module
from typing import Any

from webcompy.exception import WebComPyException
from webcompy.ports._blob_url import BlobUrlPort
from webcompy.utils._environment import IS_EMSCRIPTEN, IS_WORKER, is_live_client


def _resolve_blob_runtime() -> tuple[Any, Any]:
    js_mod = import_module("js")
    pyodide_ffi = import_module("pyodide.ffi")
    return js_mod, pyodide_ffi.to_js


class BrowserBlobUrlPort(BlobUrlPort):
    """Browser ``BlobUrlPort`` usable on both main thread and Pyodide Web Workers."""

    def __init__(self) -> None:
        if not (IS_EMSCRIPTEN and (is_live_client() or IS_WORKER)):
            raise WebComPyException("BrowserBlobUrlPort is only available in browser or worker environment")
        self._js, self._to_js = _resolve_blob_runtime()

    def create_object_url(
        self,
        data: bytes | bytearray | memoryview,
        mime_type: str = "application/octet-stream",
    ) -> str:
        """Create a browser ``blob:`` Object URL from ``data``.

        Args:
            data: Raw binary payload (including empty ``b""``).
            mime_type: MIME type for the constructed ``Blob``.

        Returns:
            The ``blob:`` Object URL string returned by ``URL.createObjectURL``.

        """
        raw_bytes = bytes(data)
        js_bytes = self._to_js(raw_bytes)
        opts = self._to_js({"type": mime_type}, dict_converter=self._js.Object.fromEntries)
        blob = self._js.Blob.new([js_bytes], opts)
        return str(self._js.URL.createObjectURL(blob))

    def revoke_object_url(self, url: str) -> None:
        """Revoke a previously minted ``blob:`` Object URL.

        Args:
            url: Object URL string to release.

        """
        if not url:
            return
        self._js.URL.revokeObjectURL(url)
