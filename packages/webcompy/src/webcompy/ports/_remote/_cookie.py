"""Worker-side remote cookie port backed by snapshot mirrors and ``ck`` ops."""

from __future__ import annotations

import urllib.parse
from datetime import UTC, datetime
from email.utils import format_datetime
from typing import TYPE_CHECKING

from webcompy.ports._cookie import CookiePort
from webcompy.ports._remote._protocol import op_cookie_set

if TYPE_CHECKING:
    from webcompy.ports._remote._dom import RemoteDOMPort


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
    """Remote ``CookiePort`` seeded from ``boot_app`` and synced via ``ck`` ops.

    Reads operate synchronously against an in-worker cookie map parsed from the
    initial ``boot_app["cookie"]`` snapshot (and refreshed on inbound
    ``cookie_sync`` messages). Mutations serialize RFC 6265 cookie strings
    identically to :class:`BrowserCookiePort`, update the readable local
    mirror, and emit ``ck`` instructions through the paired
    :class:`RemoteDOMPort`.

    Args:
        cookie_header: Initial ``document.cookie`` / ``Cookie`` header string.
        dom_port: Optional :class:`RemoteDOMPort` receiving outbound ``ck``
            instructions; when omitted, mutations only update the local mirror.

    """

    def __init__(
        self,
        cookie_header: str = "",
        *,
        dom_port: RemoteDOMPort | None = None,
    ) -> None:
        self._dom_port = dom_port
        self._cookies: dict[str, str] = _parse_cookie_header(cookie_header)

    def get(self, name: str) -> str | None:
        """Return the value of cookie ``name``, or ``None`` if absent.

        Args:
            name: Cookie name.

        Returns:
            Decoded cookie string value, or ``None`` if missing.

        """
        return self._cookies.get(name)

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
        """Set a cookie and emit a host ``ck`` instruction when connected to DOMPort.

        Args:
            name: Cookie name.
            value: Cookie value.
            max_age: Optional max lifetime in seconds; non-positive values delete
                the cookie from the readable mirror.
            expires: Optional expiration timestamp.
            path: Cookie path scope (defaults to ``"/"``).
            domain: Optional domain scope.
            secure: Whether to include the ``secure`` attribute.
            httponly: Whether to include the ``httponly`` attribute (excluded
                from ``document.cookie`` readable mirrors).
            samesite: Optional ``SameSite`` attribute value.

        """
        cookie = f"{name}={value}"
        if max_age is not None:
            cookie += f"; max-age={max_age}"
        expired = max_age is not None and max_age <= 0
        if expires is not None:
            expires_utc = expires.astimezone(UTC) if expires.tzinfo is not None else expires.replace(tzinfo=UTC)
            cookie += f"; expires={format_datetime(expires_utc, usegmt=True)}"
            if expires_utc <= datetime.now(UTC):
                expired = True
        if path:
            cookie += f"; path={path}"
        if domain:
            cookie += f"; domain={domain}"
        if secure:
            cookie += "; secure"
        if httponly:
            cookie += "; httponly"
        if samesite:
            cookie += f"; samesite={samesite}"

        if expired:
            self._cookies.pop(name, None)
        elif not httponly:
            self._cookies[name] = value

        if self._dom_port is not None:
            self._dom_port.emit(op_cookie_set(cookie))

    def delete(self, name: str, path: str = "/") -> None:
        """Delete cookie ``name`` for ``path`` by setting ``max-age=0``.

        Args:
            name: Cookie name.
            path: Cookie path scope (defaults to ``"/"``).

        """
        self.set(name, "", max_age=0, path=path)

    def get_all(self) -> dict[str, str]:
        """Return a shallow copy of all readable cookies in the local mirror.

        Returns:
            Dictionary mapping cookie names to decoded string values.

        """
        return dict(self._cookies)

    def sync_cookie_header(self, cookie_header: str) -> None:
        """Replace the local cookie mirror from an inbound ``cookie_sync`` string.

        Args:
            cookie_header: Updated ``document.cookie`` string from the host.

        """
        self._cookies = _parse_cookie_header(cookie_header)
