"""Browser cookie port backed by ``document.cookie``."""

from __future__ import annotations

from datetime import UTC, datetime
from email.utils import format_datetime
from urllib.parse import unquote

from webcompy import logging
from webcompy.exception import WebComPyException
from webcompy.ports._browser._raw import browser as _raw_browser
from webcompy.ports._cookie import CookiePort
from webcompy.utils._environment import IS_BROWSER_MAIN


class BrowserCookiePort(CookiePort):
    def __init__(self) -> None:
        if not IS_BROWSER_MAIN:
            raise WebComPyException("BrowserCookiePort is only available in browser environment")
        assert _raw_browser is not None
        self._browser = _raw_browser

    def get(self, name: str) -> str | None:
        cookies = self.get_all()
        return cookies.get(name)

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
        cookie = f"{name}={value}"
        if max_age is not None:
            cookie += f"; max-age={max_age}"
        if expires is not None:
            expires_utc = expires.astimezone(UTC) if expires.tzinfo is not None else expires.replace(tzinfo=UTC)
            cookie += f"; expires={format_datetime(expires_utc, usegmt=True)}"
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
        try:
            self._browser.document.cookie = cookie
        except Exception:
            logging.warning(f"webcompy cookie: failed to set cookie {name!r}")

    def delete(self, name: str, path: str = "/") -> None:
        self.set(name, "", max_age=0, path=path)

    def get_all(self) -> dict[str, str]:
        result: dict[str, str] = {}
        try:
            raw = self._browser.document.cookie
        except Exception:
            return result
        if raw:
            for item in raw.split("; "):
                if "=" in item:
                    key, _, value = item.partition("=")
                    result[unquote(key)] = unquote(value)
        return result
