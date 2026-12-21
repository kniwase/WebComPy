"""Browser fetch port on the browser ``fetch`` API with streaming support."""

from __future__ import annotations

import contextlib
import hashlib
from typing import Any, cast

from webcompy.hydration._payload import TransferFetchEntry
from webcompy.ports._browser._globals import _resolve_web_globals, _resolve_worker_url
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._fetch import (
    ByteFetchStream,
    FetchPort,
    FetchStream,
    Response,
    _BufferedByteFetchStream,
    _BufferedFetchStream,
    _is_textual_media_type,
)
from webcompy.utils._environment import ENVIRONMENT, IS_EMSCRIPTEN, IS_WORKER


def _js_buffer_to_bytes(browser_obj: Any, buf: Any) -> bytes:
    if isinstance(buf, bytes):
        return buf
    if isinstance(buf, (bytearray, memoryview)):
        return bytes(buf)
    uint8_ctor = getattr(browser_obj, "Uint8Array", None)
    target = uint8_ctor.new(buf) if uint8_ctor is not None else buf
    to_bytes = getattr(target, "to_bytes", None)
    if callable(to_bytes):
        return bytes(cast("Any", to_bytes()))
    return bytes(cast("Any", target))


def _bytes_to_js_uint8array(browser_obj: Any, data: bytes) -> Any:
    ffi = browser_obj.pyodide.ffi
    js_val = ffi.to_js(data)
    uint8_ctor = getattr(browser_obj, "Uint8Array", None)
    if uint8_ctor is not None:
        return uint8_ctor.new(js_val)
    return js_val


def _headers_to_dict(headers_obj: Any) -> dict[str, str]:
    return dict(
        zip(
            list(headers_obj.keys()),
            list(headers_obj.values()),
            strict=True,
        )
    )


def _header_value(headers: dict[str, str], name: str) -> str:
    target = name.lower()
    for key, value in headers.items():
        if key.lower() == target:
            return value
    return ""


class _BrowserFetchStream(FetchStream):
    def __init__(
        self,
        status_code: int,
        headers: dict[str, str],
        ok: bool,
        reader: Any,
        decoder: Any,
        controller: Any,
    ) -> None:
        super().__init__(status_code, headers, ok)
        self._reader = reader
        self._decoder = decoder
        self._controller = controller
        self._done = False

    def close(self) -> None:
        if self._closed:
            return
        super().close()
        with contextlib.suppress(Exception):
            self._reader.cancel()
        self._controller.abort()

    async def __anext__(self) -> str:
        while True:
            if self._closed or self._done:
                raise StopAsyncIteration
            try:
                result = await self._reader.read()
            except Exception:
                if self._closed:
                    raise StopAsyncIteration from None
                raise
            if result.done:
                self._done = True
                tail = self._decoder.decode()
                if tail:
                    return tail
                raise StopAsyncIteration
            text = self._decoder.decode(bytes(result.value), stream=True)
            if text:
                return text


class _BrowserByteFetchStream(ByteFetchStream):
    def __init__(
        self,
        status_code: int,
        headers: dict[str, str],
        ok: bool,
        reader: Any,
        controller: Any,
        browser_obj: Any,
    ) -> None:
        super().__init__(status_code, headers, ok)
        self._reader = reader
        self._controller = controller
        self._browser = browser_obj
        self._done = False

    def close(self) -> None:
        if self._closed:
            return
        super().close()
        with contextlib.suppress(Exception):
            self._reader.cancel()
        self._controller.abort()

    async def __anext__(self) -> bytes:
        while True:
            if self._closed or self._done:
                raise StopAsyncIteration
            try:
                result = await self._reader.read()
            except Exception:
                if self._closed:
                    raise StopAsyncIteration from None
                raise
            if self._closed:
                raise StopAsyncIteration
            if result.done:
                self._done = True
                raise StopAsyncIteration
            chunk = _js_buffer_to_bytes(self._browser, result.value)
            if chunk:
                return chunk


class BrowserFetchPort(FetchPort):
    """Browser ``FetchPort`` backed by the browser ``fetch()`` API.

    Args:
        base_url: Optional document base URL used to resolve relative URLs inside
            worker ``blob:`` script origins.

    """

    def __init__(self, *, base_url: str | None = None) -> None:
        self._browser = _resolve_web_globals(
            "BrowserFetchPort",
            environment=ENVIRONMENT,
            is_emscripten=IS_EMSCRIPTEN,
            is_worker=IS_WORKER,
            raw_browser=_raw_browser,
        )
        self._base_url = base_url
        self._response_cache: dict[str, Response] = {}

    def _resolve_request_url(self, url: str) -> str:
        base_url = getattr(self, "_base_url", None)
        if IS_WORKER or base_url is not None:
            return _resolve_worker_url(self._browser, url, base_href=base_url)
        return url

    def _cache_key(self, url: str, method: str, body: str | bytes | None = None) -> str:
        if method == "GET":
            return url
        if body is None:
            key_body = ""
        elif isinstance(body, str):
            key_body = body
        else:
            key_body = hashlib.sha256(body).hexdigest()
        return f"{method}:{url}:{key_body}"

    def populate_from_transfer(self, data: dict[str, TransferFetchEntry]) -> None:
        for key, entry in data.items():
            self._response_cache[key] = Response(
                text=entry.body,
                headers=entry.headers,
                status_code=entry.status_code,
                status_text="OK" if entry.status_code < 400 else "Error",
                ok=entry.status_code < 400,
            )

    def _prepare_request(
        self,
        url: str,
        headers: dict[str, str] | None,
        body: str | bytes | None,
    ) -> tuple[str, Any, Any]:
        req_headers: Any = None
        if headers:
            req_headers = self._browser.Headers.new()
            for key, value in headers.items():
                req_headers.set(key, value)
        js_body: Any = (
            _bytes_to_js_uint8array(self._browser, bytes(body)) if isinstance(body, (bytes, bytearray)) else body
        )
        return self._resolve_request_url(url), req_headers, js_body

    async def fetch(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        body: str | bytes | None = None,
    ) -> Response:
        cache_key = self._cache_key(url, method, body)
        if cache_key in self._response_cache:
            return self._response_cache[cache_key]

        target_url, req_headers, js_body = self._prepare_request(url, headers, body)
        res = await self._browser.fetch(target_url, method=method, headers=req_headers, body=js_body)

        headers_dict = _headers_to_dict(res.headers)
        content_type = _header_value(headers_dict, "content-type")
        if not _is_textual_media_type(content_type):
            array_buf = await res.arrayBuffer()
            content = _js_buffer_to_bytes(self._browser, array_buf)
            return Response(
                text="",
                content=content,
                headers=headers_dict,
                status_code=res.status,
                status_text=res.statusText,
                ok=res.ok,
            )

        cloned = res.clone()
        text = await res.text()
        try:
            array_buf = await cloned.arrayBuffer()
            content = _js_buffer_to_bytes(self._browser, array_buf)
        except Exception:
            content = text.encode("utf-8")
        return Response(
            text=text,
            content=content,
            headers=headers_dict,
            status_code=res.status,
            status_text=res.statusText,
            ok=res.ok,
        )

    async def stream(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        body: str | bytes | None = None,
    ) -> FetchStream:
        controller = self._browser.AbortController.new()
        target_url, req_headers, js_body = self._prepare_request(url, headers, body)
        try:
            res = await self._browser.fetch(
                target_url,
                method=method,
                headers=req_headers,
                body=js_body,
                signal=controller.signal,
            )
        except BaseException:
            with contextlib.suppress(Exception):
                controller.abort()
            raise

        headers_dict = _headers_to_dict(res.headers)
        if res.body is None:
            return _BufferedFetchStream(res.status, headers_dict, res.ok, "")
        reader = res.body.getReader()
        decoder = self._browser.TextDecoder.new("utf-8")
        return _BrowserFetchStream(res.status, headers_dict, res.ok, reader, decoder, controller)

    async def stream_bytes(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        body: str | bytes | None = None,
    ) -> ByteFetchStream:
        controller = self._browser.AbortController.new()
        target_url, req_headers, js_body = self._prepare_request(url, headers, body)
        try:
            res = await self._browser.fetch(
                target_url,
                method=method,
                headers=req_headers,
                body=js_body,
                signal=controller.signal,
            )
        except BaseException:
            with contextlib.suppress(Exception):
                controller.abort()
            raise

        headers_dict = _headers_to_dict(res.headers)
        if res.body is None:
            return _BufferedByteFetchStream(res.status, headers_dict, res.ok, b"")
        reader = res.body.getReader()
        return _BrowserByteFetchStream(res.status, headers_dict, res.ok, reader, controller, self._browser)
