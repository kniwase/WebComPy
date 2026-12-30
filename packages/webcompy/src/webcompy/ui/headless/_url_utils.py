"""Shared URL safety helpers for UI components."""

from __future__ import annotations

import html
import re
from typing import Any
from urllib.parse import urlsplit

from webcompy.signal._base import SignalBase

__all__ = ["is_safe_url", "sanitize_safe_url", "validate_url"]

_DANGEROUS_SCHEMES = ("javascript:", "data:", "vbscript:")
_CONTROL_OR_SPACE_RE = re.compile(r"[\x00-\x20\x7f\\]+")


def _normalize_for_check(raw: str) -> str:
    """Normalize a URL string for scheme inspection.

    Args:
        raw: Raw URL string to inspect.

    Returns:
        The HTML-unescaped value with ASCII whitespace, control
        characters, and backslashes removed, lowercased.

    """
    decoded = raw
    for _ in range(3):
        unescaped = html.unescape(decoded)
        if unescaped == decoded:
            break
        decoded = unescaped
    return _CONTROL_OR_SPACE_RE.sub("", decoded).lower()


def is_safe_url(raw: str) -> bool:
    """Report whether a URL string avoids dangerous schemes.

    Args:
        raw: URL string to inspect.

    Returns:
        True when the normalized value is non-empty and does not
        start with ``javascript:``, ``data:``, or ``vbscript:``.

    """
    if not isinstance(raw, str):
        return False
    normalized = _normalize_for_check(raw)
    return bool(normalized) and not normalized.startswith(_DANGEROUS_SCHEMES)


def sanitize_safe_url(raw: Any) -> str | None:
    """Return a URL string only when it is safe to render.

    Args:
        raw: Plain URL string or a signal holding a URL string.

    Returns:
        The original URL string when it is safe, otherwise ``None``.

    """
    value = raw.value if isinstance(raw, SignalBase) else raw
    if not isinstance(value, str):
        return None
    return value if is_safe_url(value) else None


def validate_url(url: str, *, allowed_schemes: frozenset[str]) -> str:
    """Validate a URL against an allowlist of schemes.

    Args:
        url: URL string to validate.
        allowed_schemes: Lowercase scheme names permitted for the URL.

    Returns:
        The original unmutated URL string when valid.

    Raises:
        ValueError: If the URL is not a string or fails validation
            against ``allowed_schemes``.

    """
    if not isinstance(url, str):
        raise ValueError("URL must be a string")
    if any(0x00 <= ord(char) <= 0x1F or ord(char) == 0x7F for char in url):
        raise ValueError("URL must not contain control characters")
    if url != url.lstrip(" "):
        raise ValueError("URL must not have leading spaces")
    inspected = url.replace(" ", "")
    if not inspected:
        raise ValueError("URL must not be empty")
    for candidate in (url, inspected):
        if candidate.startswith(("//", "/\\", "\\")):
            raise ValueError("Protocol-relative or backslash-prefixed URLs are not allowed")
    raw_parsed = urlsplit(url)
    ins_parsed = urlsplit(inspected)
    if raw_parsed.scheme.lower() != ins_parsed.scheme.lower():
        raise ValueError("URL scheme must not contain spaces")
    scheme = ins_parsed.scheme.lower()
    if scheme:
        if scheme not in allowed_schemes:
            raise ValueError(f"Disallowed URL scheme: {scheme}")
        if scheme in {"http", "https"} and (
            not raw_parsed.netloc
            or raw_parsed.netloc != ins_parsed.netloc
            or any(char.isspace() for char in raw_parsed.netloc)
        ):
            raise ValueError("Invalid HTTP(S) authority")
        if scheme == "blob" and not ins_parsed.netloc.strip() and not ins_parsed.path.strip().lstrip("/").strip():
            raise ValueError("Empty or degenerate blob URL")
    elif raw_parsed.netloc or ins_parsed.netloc:
        raise ValueError("Schemeless URL with authority is not allowed")
    return url
