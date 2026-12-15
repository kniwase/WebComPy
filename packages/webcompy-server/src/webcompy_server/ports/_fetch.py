"""Server-side fetch port with self-site ASGI support."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
from collections.abc import AsyncIterator, Mapping
from typing import TYPE_CHECKING, Any

import httpx

from webcompy.exception import WebComPyException
from webcompy.hydration._payload import TransferFetchEntry
from webcompy.ports._fetch import (
    ByteFetchStream,
    FetchPort,
    Response,
    _BufferedByteFetchStream,
    _is_textual_media_type,
)

if TYPE_CHECKING:
    from starlette.types import ASGIApp


_FORWARDED_SSR_HEADER_ALLOWLIST: frozenset[str] = frozenset({"cookie", "authorization"})


class _NoOpCookies(httpx.Cookies):
    """Cookie jar that never persists ``Set-Cookie`` headers across SSR requests."""

    def extract_cookies(self, response: httpx.Response) -> None:
        return None


def _response_content_type(headers: Mapping[str, str]) -> str:
    for key, value in headers.items():
        if key.lower() == "content-type":
            return value
    return ""


class _ServerByteFetchStream(ByteFetchStream):
    def __init__(
        self,
        status_code: int,
        headers: dict[str, str],
        ok: bool,
        stream_cm: Any,
        response: httpx.Response,
    ) -> None:
        super().__init__(status_code, headers, ok)
        self._stream_cm = stream_cm
        self._response = response
        self._iter: AsyncIterator[bytes] | None = response.aiter_bytes()
        self._release_task: asyncio.Task[None] | None = None
        self._pending_next: asyncio.Task[bytes] | None = None

    async def _release(self) -> None:
        cm = self._stream_cm
        self._stream_cm = None
        self._iter = None
        if cm is not None:
            with contextlib.suppress(Exception):
                await cm.__aexit__(None, None, None)

    def _ensure_release_task(self) -> asyncio.Task[None] | None:
        if self._release_task is None and self._stream_cm is not None:
            with contextlib.suppress(RuntimeError):
                self._release_task = asyncio.get_running_loop().create_task(self._release())
        return self._release_task

    def close(self) -> None:
        if self._closed:
            return
        super().close()
        self._iter = None
        pending = self._pending_next
        if pending is not None:
            self._pending_next = None
            if not pending.done():
                pending.cancel()
        self._ensure_release_task()

    async def aclose(self) -> None:
        self.close()
        task = self._release_task
        if task is not None:
            try:
                await task
            finally:
                if task.done() and self._release_task is task:
                    self._release_task = None
        else:
            await self._release()

    async def __anext__(self) -> bytes:
        if self._closed or self._iter is None:
            await self.aclose()
            raise StopAsyncIteration
        it = self._iter

        async def _pull() -> bytes:
            return await it.__anext__()

        next_task: asyncio.Task[bytes] = asyncio.create_task(_pull())
        self._pending_next = next_task
        try:
            chunk = await next_task
        except asyncio.CancelledError:
            if self._closed:
                await self.aclose()
                raise StopAsyncIteration from None
            if not next_task.done():
                next_task.cancel()
                with contextlib.suppress(BaseException):
                    await next_task
            raise
        except StopAsyncIteration:
            await self._release()
            raise
        except Exception:
            await self._release()
            if self._closed:
                raise StopAsyncIteration from None
            raise
        finally:
            if self._pending_next is next_task:
                self._pending_next = None
        if self._closed:
            await self.aclose()
            raise StopAsyncIteration
        return chunk


class ServerFetchPort(FetchPort):
    """Server-side ``FetchPort``.

    ``noop = True`` marks this port as a pure no-op for realtime
    connections: ``use_event_source`` (non-GET) uses it as the signal that
    SSR/SSG degradation (warning + empty closed handle) applies, rather than
    issuing a fetch request through the port. The port itself remains fully
    functional for ordinary ``fetch()`` calls during SSR/SSG.
    """

    noop = True

    def __init__(self, external_client: httpx.AsyncClient | None = None) -> None:
        self._external_client = external_client
        self._prototype: ServerFetchPort | None = None
        self._self_site_client: httpx.AsyncClient | None = None
        self._asgi_app: ASGIApp | None = None
        self._blocked_paths: list[str] = []
        self._mount_prefixes: list[str] = []
        self._base_url: str = "/"
        self._embedded: bool = False
        self._response_cache: dict[str, Response] = {}
        self._forwarded_headers: dict[str, str] = {}

    def is_self_site_url(self, url: str) -> bool:
        """Return whether ``url`` targets the same site.

        Args:
            url: URL to check.

        Returns:
            ``True`` for relative URLs starting with ``/`` or ``.``.

        """
        if url.startswith("//"):
            return False
        return url.startswith("/") or url.startswith(".")

    def configure(
        self,
        asgi_app: ASGIApp,
        blocked_paths: list[str] | None = None,
        base_url: str | None = None,
        mount_prefixes: list[str] | None = None,
        *,
        embedded: bool = False,
    ) -> None:
        """Configure the ASGI app and routing for self-site fetches.

        Args:
            asgi_app: ASGI application handling self-site requests.
            blocked_paths: Page routes blocked during SSR to avoid recursion.
            base_url: Base URL prefix for resolving relative paths.
            mount_prefixes: Mount prefixes considered self-site.
            embedded: Whether the app is embedded under a host app.

        Returns:
            ``None``.

        Raises:
            WebComPyException: If the port is already configured.

        """
        if self._asgi_app is not None:
            raise WebComPyException("ServerFetchPort is already configured")
        self._asgi_app = asgi_app
        self._blocked_paths = blocked_paths or []
        self._mount_prefixes = ["/" + p.strip("/") for p in (mount_prefixes or []) if p.strip("/")]
        if base_url is not None:
            self._base_url = base_url
        self._embedded = embedded
        client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=asgi_app),
        )
        if hasattr(client, "_cookies"):
            client._cookies = _NoOpCookies()
        self._self_site_client = client

    def _is_mount_path(self, path: str) -> bool:
        clean_path = path.split("?", 1)[0].split("#", 1)[0]
        return any(clean_path == prefix or clean_path.startswith(prefix + "/") for prefix in self._mount_prefixes)

    def _resolve_self_site_path(self, url: str) -> str:
        if self._embedded:
            if url.startswith("."):
                base = self._base_url.rstrip("/")
                url = url.lstrip(".")
                url = url.lstrip("/")
                return f"{base}/{url}" if base else f"/{url}"
            return url
        if url.startswith("/") and self._is_mount_path(url):
            return url
        base = self._base_url.rstrip("/")
        if url.startswith("."):
            url = url.lstrip(".")
            url = url.lstrip("/")
            return f"{base}/{url}" if base else f"/{url}"
        return f"{base}{url}" if base else url

    def _is_blocked(self, path: str) -> bool:
        if path in self._blocked_paths:
            return True
        path_segments = path.strip("/").split("/")
        for blocked in self._blocked_paths:
            blocked_clean = blocked.strip("/")
            blocked_segments = blocked_clean.split("/")
            if len(path_segments) != len(blocked_segments):
                continue
            match = True
            for ps, bs in zip(path_segments, blocked_segments, strict=False):
                if bs.startswith(":"):
                    continue
                if ps != bs:
                    match = False
                    break
            if match:
                return True
        return False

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

    @staticmethod
    def _extract_url_from_cache_key(key: str) -> str:
        for method in ("GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"):
            prefix = f"{method}:"
            if key.startswith(prefix):
                return key[len(prefix) :].rsplit(":", 1)[0]
        return key

    def _ensure_external_client(self) -> httpx.AsyncClient:
        if self._external_client is None:
            self._external_client = httpx.AsyncClient()
        return self._external_client

    def _merge_forwarded_headers(self, headers: dict[str, str] | None) -> dict[str, str] | None:
        if not self._forwarded_headers:
            return headers
        explicit = dict(headers) if headers else {}
        explicit_lower = {k.lower() for k in explicit}
        merged = {k: v for k, v in self._forwarded_headers.items() if k.lower() not in explicit_lower}
        merged.update(explicit)
        return merged

    @staticmethod
    def _build_response(res: httpx.Response) -> Response:
        res_headers = dict(res.headers)
        content_type = _response_content_type(res_headers)
        text = res.text if _is_textual_media_type(content_type) else ""
        return Response(
            text=text,
            content=res.content,
            headers=res_headers,
            status_code=res.status_code,
            status_text=res.reason_phrase,
            ok=res.is_success,
        )

    async def fetch(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        body: str | bytes | None = None,
    ) -> Response:
        """Fetch ``url`` via external client or in-process ASGI transport.

        Args:
            url: Target URL.
            method: HTTP method.
            headers: Optional request headers.
            body: Optional request body as text or bytes.

        Returns:
            HTTP ``Response``.

        """
        if not self.is_self_site_url(url):
            client = (
                self._prototype._ensure_external_client()
                if self._prototype is not None
                else self._ensure_external_client()
            )
            res = await client.request(method, url, headers=headers, content=body)
            return self._build_response(res)

        if self._asgi_app is None:
            return Response(
                text="ServerFetchPort is not configured. Call configure() before fetching self-site URLs.",
                headers={},
                status_code=500,
                status_text="Internal Server Error",
                ok=False,
            )

        resolved_path = self._resolve_self_site_path(url)
        cache_key = self._cache_key(resolved_path, method, body)
        if cache_key in self._response_cache:
            return self._response_cache[cache_key]

        if not self._is_mount_path(resolved_path) and self._is_blocked(resolved_path):
            return Response(
                text=(
                    f"Path '{resolved_path}' is blocked during server-side rendering "
                    f"because it matches a page route. Fetching a page URL during SSR "
                    f"would cause infinite recursion."
                ),
                headers={},
                status_code=500,
                status_text="Internal Server Error",
                ok=False,
            )

        assert self._self_site_client is not None
        request_url = f"http://webcompy-internal{resolved_path}"
        merged_headers = self._merge_forwarded_headers(headers)
        res = await self._self_site_client.request(
            method,
            request_url,
            headers=merged_headers,
            content=body,
        )
        response = self._build_response(res)
        self._response_cache[cache_key] = response
        return response

    async def stream_bytes(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        body: str | bytes | None = None,
    ) -> ByteFetchStream:
        """Open an incremental binary streaming request via ``httpx``.

        Args:
            url: Target URL.
            method: HTTP method.
            headers: Optional request headers.
            body: Optional request body as text or bytes.

        Returns:
            A :class:`ByteFetchStream` yielding raw ``bytes`` chunks.

        """
        if not self.is_self_site_url(url):
            client = (
                self._prototype._ensure_external_client()
                if self._prototype is not None
                else self._ensure_external_client()
            )
            stream_cm = client.stream(method, url, headers=headers, content=body)
            res = await stream_cm.__aenter__()
            return _ServerByteFetchStream(res.status_code, dict(res.headers), res.is_success, stream_cm, res)

        if self._asgi_app is None:
            return _BufferedByteFetchStream(
                500,
                {},
                False,
                b"ServerFetchPort is not configured. Call configure() before fetching self-site URLs.",
            )

        resolved_path = self._resolve_self_site_path(url)
        if not self._is_mount_path(resolved_path) and self._is_blocked(resolved_path):
            return _BufferedByteFetchStream(
                500,
                {},
                False,
                (
                    f"Path '{resolved_path}' is blocked during server-side rendering "
                    f"because it matches a page route. Fetching a page URL during SSR "
                    f"would cause infinite recursion."
                ).encode(),
            )

        assert self._self_site_client is not None
        request_url = f"http://webcompy-internal{resolved_path}"
        merged_headers = self._merge_forwarded_headers(headers)
        stream_cm = self._self_site_client.stream(method, request_url, headers=merged_headers, content=body)
        res = await stream_cm.__aenter__()
        return _ServerByteFetchStream(res.status_code, dict(res.headers), res.is_success, stream_cm, res)

    def _clone_for_context(
        self,
        *,
        forwarded_headers: Mapping[str, str] | None = None,
    ) -> ServerFetchPort:
        clone = ServerFetchPort(external_client=self._external_client)
        clone._prototype = self
        clone._asgi_app = self._asgi_app
        clone._blocked_paths = self._blocked_paths
        clone._mount_prefixes = self._mount_prefixes
        clone._base_url = self._base_url
        clone._embedded = self._embedded
        clone._self_site_client = self._self_site_client
        if forwarded_headers:
            clone._forwarded_headers = {
                k.lower(): str(v)
                for k, v in forwarded_headers.items()
                if k.lower() in _FORWARDED_SSR_HEADER_ALLOWLIST and v
            }
        return clone

    def get_transfer_data(self) -> dict[str, TransferFetchEntry]:
        """Collect cache entries eligible for hydration transfer.

        Excludes external URLs, ``204`` or empty responses, ``WCPB`` binary
        RPC responses, and any non-textual binary ``Content-Type`` response.

        Returns:
            Mapping of cache keys to transfer entries for self-site responses.

        """
        result: dict[str, TransferFetchEntry] = {}
        for key, response in self._response_cache.items():
            url = self._extract_url_from_cache_key(key)
            if not self.is_self_site_url(url):
                continue
            content_type = _response_content_type(response.headers)
            if not _is_textual_media_type(content_type):
                continue
            if response.status_code == 204 or not response.text:
                continue
            result[key] = TransferFetchEntry(
                status_code=response.status_code,
                headers=response.headers,
                body=response.text,
            )
        return result

    def clear_cache(self) -> None:
        """Clear the response cache.

        Returns:
            ``None``.

        """
        self._response_cache.clear()

    async def close(self) -> None:
        """Close underlying HTTP clients.

        Returns:
            ``None``.

        """
        if self._external_client is not None:
            await self._external_client.aclose()
        if self._self_site_client is not None:
            await self._self_site_client.aclose()
