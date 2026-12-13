"""Baseline remote Transition and Resource port stubs plus compatibility re-exports."""

from __future__ import annotations

import asyncio
import base64
import urllib.parse
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from logging import getLogger
from typing import Any

from webcompy.di import inject
from webcompy.di._keys import RESOURCE_DATA_KEY
from webcompy.ports._dom import DOMNode
from webcompy.ports._keys import FETCH_PORT_KEY
from webcompy.ports._remote._cookie import RemoteCookiePort, _parse_cookie_header
from webcompy.ports._remote._media_query import RemoteMediaQueryPort
from webcompy.ports._resource import ResourceNotFoundError, ResourcePort
from webcompy.ports._transition import TransitionPort, TransitionStyle

_logger = getLogger(__name__)

__all__ = [
    "RemoteCookiePort",
    "RemoteMediaQueryPort",
    "RemoteResourcePort",
    "RemoteTransitionPort",
    "_parse_cookie_header",
]


class _RemoteEmptyTransitionStyle:
    def get_property_value(self, name: str) -> str:
        return ""


class RemoteTransitionPort(TransitionPort):
    """Baseline disabled ``TransitionPort`` degrading transitions cleanly in workers."""

    @property
    def enabled(self) -> bool:
        """Return ``False`` so transitions degrade to immediate mount/removal."""
        return False

    def schedule_next_frame(self, callback: Callable[[], Any]) -> Callable[[], None]:
        """Return a no-op cancel handle without scheduling an animation frame.

        Args:
            callback: Deferred callback (not invoked in baseline mode).

        Returns:
            No-op cancellation callable.

        """
        return lambda: None

    def schedule_timeout(
        self,
        callback: Callable[[], Any],
        delay_ms: float,
    ) -> Callable[[], None]:
        """Return a no-op cancel handle without scheduling a transition timeout.

        Args:
            callback: Deferred callback.
            delay_ms: Requested delay in milliseconds.

        Returns:
            No-op cancellation callable.

        """
        return lambda: None

    def get_computed_style(self, node: DOMNode) -> TransitionStyle:
        """Return an empty read-only transition style view for ``node``.

        Args:
            node: Target DOM node.

        Returns:
            Empty :class:`TransitionStyle`.

        """
        return _RemoteEmptyTransitionStyle()


@dataclass
class _RemoteInflightFetch:
    event: asyncio.Event
    content: bytes | None = None
    error: ResourceNotFoundError | None = None
    cancelled: bool = False


class RemoteResourcePort(ResourcePort):
    """Worker-hosted ``ResourcePort`` resolving transfer payloads and HTTP fetches.

    Args:
        base_url: Application base URL prefix.
        resource_version: Optional version hash appended as ``?v=<version>``.

    """

    def __init__(self, base_url: str, *, resource_version: str | None = None) -> None:
        self._base_url = base_url.rstrip("/")
        normalized_version = resource_version.strip() if resource_version else ""
        self._resource_version: str | None = normalized_version or None
        self._preloaded: dict[str, bytes] = {}
        self._inflight: dict[str, _RemoteInflightFetch] = {}

    def _validate(self, path: str) -> None:
        if not path:
            raise ResourceNotFoundError(path or "<empty>", "worker", reason="empty path")
        if path.startswith("/"):
            raise ResourceNotFoundError(path, "worker", reason="path must be relative")
        if ".." in path.split("/"):
            raise ResourceNotFoundError(path, "worker", reason="path contains '..' segments")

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
                raise ResourceNotFoundError(path, "worker", reason="no FetchPort in DI scope")

            entry = _RemoteInflightFetch(event=asyncio.Event())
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
                        "worker",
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
                        "worker",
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
        """Load a resource as UTF-8 text from transfer data or via ``FetchPort``.

        Args:
            path: Package-relative POSIX resource path.

        Returns:
            Decoded UTF-8 text string.

        """
        self._validate(path)
        payload = self._decode_payload(path)
        if payload is not None:
            return payload.decode("utf-8")
        content = await self._fetch_bytes(path)
        return content.decode("utf-8")

    async def load_bytes(self, path: str) -> bytes:
        """Load a resource as raw bytes from transfer data or via ``FetchPort``.

        Args:
            path: Package-relative POSIX resource path.

        Returns:
            Raw byte payload.

        """
        self._validate(path)
        payload = self._decode_payload(path)
        if payload is not None:
            return payload
        return await self._fetch_bytes(path)

    async def preload(self, paths: Iterable[str]) -> None:
        """Warm caches for ``paths`` without raising on individual failures.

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
                _logger.warning("Remote resource preload failed for %r: %s", path, exc)
