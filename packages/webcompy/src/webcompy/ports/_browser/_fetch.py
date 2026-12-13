"""Browser fetch port on PyScript's ``fetch`` with streaming support."""

from __future__ import annotations

import contextlib
import hashlib
from typing import Any

from webcompy.hydration._payload import TransferFetchEntry
from webcompy.ports._browser._globals import _resolve_web_globals, _resolve_worker_url
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._fetch import FetchPort, FetchStream, Response, _BufferedFetchStream
from webcompy.utils._environment import ENVIRONMENT, IS_EMSCRIPTEN, IS_WORKER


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

        req_headers: Any = None
        if headers:
            req_headers = self._browser.Headers.new()
            for key, value in headers.items():
                req_headers.set(key, value)
        target_url = self._resolve_request_url(url)
        res = await self._browser.fetch(target_url, method=method, headers=req_headers, body=body)

        headers_obj = res.headers
        cloned = res.clone()
        text = await res.text()
        try:
            array_buf = await cloned.arrayBuffer()
            content = bytes(array_buf)
        except Exception:
            content = text.encode("utf-8")
        response = Response(
            text=text,
            content=content,
            headers=dict(
                zip(
                    list(headers_obj.keys()),
                    list(headers_obj.values()),
                    strict=True,
                )
            ),
            status_code=res.status,
            status_text=res.statusText,
            ok=res.ok,
        )
        return response

    async def stream(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        body: str | bytes | None = None,
    ) -> FetchStream:
        controller = self._browser.AbortController.new()
        req_headers: Any = None
        if headers:
            req_headers = self._browser.Headers.new()
            for key, value in headers.items():
                req_headers.set(key, value)
        target_url = self._resolve_request_url(url)
        try:
            res = await self._browser.fetch(
                target_url,
                method=method,
                headers=req_headers,
                body=body,
                signal=controller.signal,
            )
        except BaseException:
            with contextlib.suppress(Exception):
                controller.abort()
            raise

        headers_obj = res.headers
        headers_dict = dict(
            zip(
                list(headers_obj.keys()),
                list(headers_obj.values()),
                strict=True,
            )
        )
        if res.body is None:
            return _BufferedFetchStream(res.status, headers_dict, res.ok, "")
        reader = res.body.getReader()
        decoder = self._browser.TextDecoder.new("utf-8")
        return _BrowserFetchStream(res.status, headers_dict, res.ok, reader, decoder, controller)
