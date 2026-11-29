"""Browser resource port (payload decoding plus fetch-based fallback)."""

from __future__ import annotations

import asyncio
import base64
import urllib.parse
from collections.abc import Iterable
from dataclasses import dataclass
from logging import getLogger

from webcompy.di import inject
from webcompy.di._keys import RESOURCE_DATA_KEY
from webcompy.exception import WebComPyException
from webcompy.ports._keys import FETCH_PORT_KEY
from webcompy.ports._resource import ResourceNotFoundError, ResourcePort
from webcompy.utils._environment import ENVIRONMENT

_logger = getLogger(__name__)


@dataclass
class _InflightFetch:
    event: asyncio.Event
    content: bytes | None = None
    error: ResourceNotFoundError | None = None
    cancelled: bool = False


class BrowserResourcePort(ResourcePort):
    """Browser resource port resolving embedded payloads and versioned HTTP fetches.

    Args:
        base_url: Application base URL prefix.
        resource_version: Optional aggregate content digest appended as
            ``?v=<version>`` to resource endpoint requests.

    Raises:
        WebComPyException: If instantiated outside the browser environment.

    """

    def __init__(self, base_url: str, *, resource_version: str | None = None) -> None:
        if ENVIRONMENT != "pyscript":
            raise WebComPyException("BrowserResourcePort is only available in browser environment")
        self._base_url = base_url.rstrip("/")
        normalized_version = resource_version.strip() if resource_version else ""
        self._resource_version: str | None = normalized_version or None
        self._preloaded: dict[str, bytes] = {}
        self._inflight: dict[str, _InflightFetch] = {}

    def _validate(self, path: str) -> None:
        if not path:
            raise ResourceNotFoundError(path or "<empty>", "browser", reason="empty path")
        if path.startswith("/"):
            raise ResourceNotFoundError(path, "browser", reason="path must be relative")
        segments = path.split("/")
        if ".." in segments:
            raise ResourceNotFoundError(path, "browser", reason="path contains '..' segments")

    def _resource_url(self, path: str) -> str:
        url = f"{self._base_url}/_webcompy-resource/{path}"
        if self._resource_version is not None:
            encoded_version = urllib.parse.quote(self._resource_version, safe="")
            return f"{url}?v={encoded_version}"
        return url

    def _decode_payload(self, path: str) -> bytes | None:
        data = inject(RESOURCE_DATA_KEY, default={})
        encoded = data.get(path)
        if encoded is None:
            return None
        return base64.b64decode(encoded)

    async def _fetch_bytes(self, path: str) -> bytes:
        while True:
            preloaded = self._preloaded.get(path)
            if preloaded is not None:
                return preloaded
            existing = self._inflight.get(path)
            if existing is not None:
                await existing.event.wait()
                if existing.cancelled:
                    continue
                if existing.error is not None:
                    raise existing.error
                assert existing.content is not None
                return existing.content

            fetch_port = inject(FETCH_PORT_KEY, default=None)
            if fetch_port is None:
                raise ResourceNotFoundError(path, "browser", reason="no FetchPort in DI scope")

            entry = _InflightFetch(event=asyncio.Event())
            self._inflight[path] = entry
            url = self._resource_url(path)
            try:
                try:
                    response = await fetch_port.fetch(url)
                except asyncio.CancelledError:
                    entry.cancelled = True
                    raise
                except Exception as exc:
                    err = ResourceNotFoundError(
                        path,
                        "browser",
                        reason=f"payload miss and fetch failed: {exc}",
                    )
                    entry.error = err
                    raise err from exc
                except BaseException:
                    entry.cancelled = True
                    raise
                if not response.ok:
                    err = ResourceNotFoundError(
                        path,
                        "browser",
                        reason=f"payload miss and fetch returned HTTP {response.status_code}",
                    )
                    entry.error = err
                    raise err
                self._preloaded[path] = response.content
                entry.content = response.content
                return response.content
            finally:
                if self._inflight.get(path) is entry:
                    self._inflight.pop(path, None)
                entry.event.set()

    async def load_text(self, path: str) -> str:
        """Load a resource as UTF-8 text from the payload, cache, or endpoint.

        Args:
            path: Package-relative POSIX resource path.

        Returns:
            Decoded UTF-8 text contents of the resource.

        """
        self._validate(path)
        payload = self._decode_payload(path)
        if payload is not None:
            return payload.decode("utf-8")
        content = await self._fetch_bytes(path)
        return content.decode("utf-8")

    async def load_bytes(self, path: str) -> bytes:
        """Load a resource as raw bytes from the payload, cache, or endpoint.

        Args:
            path: Package-relative POSIX resource path.

        Returns:
            Raw byte contents of the resource.

        """
        self._validate(path)
        payload = self._decode_payload(path)
        if payload is not None:
            return payload
        return await self._fetch_bytes(path)

    async def preload(self, paths: Iterable[str]) -> None:
        """Prime browser resource caches without raising on individual failures.

        Args:
            paths: Package-relative POSIX resource paths to preload.

        """
        if inject(FETCH_PORT_KEY, default=None) is None:
            return
        for path in paths:
            try:
                self._validate(path)
                if self._decode_payload(path) is not None or path in self._preloaded:
                    continue
                await self._fetch_bytes(path)
            except Exception as exc:
                _logger.warning("Resource preload failed for %r: %s", path, exc)
