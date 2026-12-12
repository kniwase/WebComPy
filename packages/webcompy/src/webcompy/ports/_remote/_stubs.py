"""Baseline remote Cookie, MediaQuery, Transition, and Resource port implementations."""

from __future__ import annotations

import asyncio
import base64
import urllib.parse
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from logging import getLogger
from typing import Any

from webcompy.di import inject
from webcompy.di._keys import RESOURCE_DATA_KEY
from webcompy.ports._cookie import CookiePort
from webcompy.ports._dom import DOMNode
from webcompy.ports._keys import FETCH_PORT_KEY
from webcompy.ports._media_query import MediaQueryPort
from webcompy.ports._resource import ResourceNotFoundError, ResourcePort
from webcompy.ports._transition import TransitionPort, TransitionStyle

_logger = getLogger(__name__)


def _parse_cookie_header(header: str) -> dict[str, str]:
    cookies: dict[str, str] = {}
    if not header:
        return cookies
    for item in header.split(";"):
        stripped = item.strip()
        if "=" in stripped:
            name, _, val = stripped.partition("=")
            key = urllib.parse.unquote(name.strip())
            if key:
                cookies[key] = urllib.parse.unquote(val.strip())
    return cookies


class RemoteCookiePort(CookiePort):
    """Snapshot-backed in-memory ``CookiePort`` for worker-hosted app contexts.

    Args:
        cookie_header: Initial raw ``Cookie`` header string supplied during boot.

    """

    def __init__(self, cookie_header: str = "") -> None:
        self._store: dict[str, str] = _parse_cookie_header(cookie_header)

    def get(self, name: str) -> str | None:
        """Read a single cookie value by ``name``.

        Args:
            name: Cookie name.

        Returns:
            Stored cookie value, or ``None`` if absent.

        """
        return self._store.get(name)

    def set(
        self,
        name: str,
        value: str,
        *,
        max_age: int | None = None,
        expires: datetime | None = None,
        path: str = "/",
        domain: str | None = None,
        secure: bool = False,
        httponly: bool = False,
        samesite: str | None = None,
    ) -> None:
        """Store or delete a cookie value in the worker-local snapshot store.

        Args:
            name: Cookie name.
            value: Cookie value.
            max_age: Optional lifetime in seconds (``<= 0`` deletes the entry).
            expires: Optional expiration timestamp.
            path: Cookie path scope.
            domain: Optional domain scope.
            secure: Whether HTTPS is required.
            httponly: Whether cookie is HTTP-only.
            samesite: SameSite policy string.

        """
        if max_age is not None and max_age <= 0:
            self._store.pop(name, None)
            return
        self._store[name] = value

    def delete(self, name: str, path: str = "/") -> None:
        """Delete a cookie entry by ``name``.

        Args:
            name: Cookie name.
            path: Cookie path scope.

        """
        self._store.pop(name, None)

    def get_all(self) -> dict[str, str]:
        """Return a shallow copy of all stored cookies.

        Returns:
            Dictionary mapping cookie names to values.

        """
        return dict(self._store)


class RemoteMediaQueryPort(MediaQueryPort):
    """Snapshot-backed ``MediaQueryPort`` for worker-hosted app contexts.

    Args:
        dark: Initial ``prefers-color-scheme: dark`` flag from host boot state.
        reduced_motion: Initial ``prefers-reduced-motion: reduce`` flag.

    """

    def __init__(self, *, dark: bool = False, reduced_motion: bool = False) -> None:
        self._dark = bool(dark)
        self._reduced_motion = bool(reduced_motion)

    def prefers_dark(self) -> bool:
        """Return whether dark color scheme preference is set."""
        return self._dark

    def prefers_reduced_motion(self) -> bool:
        """Return whether reduced-motion preference is set."""
        return self._reduced_motion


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
