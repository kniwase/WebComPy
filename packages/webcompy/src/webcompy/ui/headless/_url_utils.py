"""Shared URL safety helpers for UI components."""

from __future__ import annotations

import html
import re
from typing import Any

from webcompy.signal._base import SignalBase

__all__ = ["is_safe_url", "sanitize_safe_url"]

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
