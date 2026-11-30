"""Programmatic virtual static route definition."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class StaticRoute:
    """Programmatic virtual static endpoint served alongside the app.

    Registered as an exact ASGI route during serving and materialized
    into static or prebuild output directories during builds. Production
    mode caches rendered bytes per route, whereas development mode
    evaluates the handler on every request.

    Args:
        path: Non-empty, non-root URL path (e.g. ``"/llms.txt"``). Must not
            contain ``..`` segments, ``{``/``}`` template braces, trailing
            slashes, ``/_webcompy*`` reserved prefixes, ``index.html`` /
            ``404.html``, or directory/mount collisions.
        handler: Zero-argument sync or async callable returning ``bytes`` or
            UTF-8 ``str`` content.
        media_type: Explicit ``Content-Type`` media type, or ``None`` to
            infer from ``path`` with UTF-8 charset for ``text/*`` responses.
        cache_control: Explicit ``Cache-Control`` header value, or ``None``
            to use serving-mode defaults.

    Attributes:
        path: Normalized target URL path for the virtual static route.
        handler: Zero-argument sync or async content producer.
        media_type: Explicit MIME type override, or ``None`` for inference.
        cache_control: Explicit ``Cache-Control`` override, or ``None``.

    """

    path: str
    handler: Callable[[], bytes | str | Awaitable[bytes | str]]
    media_type: str | None = None
    cache_control: str | None = None
