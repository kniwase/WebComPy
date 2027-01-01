"""App-package resource loading via ``ResourcePort``."""

from __future__ import annotations

import re
from pathlib import Path

from webcompy.di import inject
from webcompy.di._keys import STATIC_ASSET_MANIFEST_KEY
from webcompy.exception import WebComPyException
from webcompy.ports._keys import RESOURCE_PORT_KEY

_SPECIAL_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def _normalize_source(source: str | Path) -> str:
    if isinstance(source, str):
        path = source
    elif isinstance(source, Path):
        if source.is_absolute():
            raise WebComPyException(f"Absolute paths are not supported: {source}")
        path = source.as_posix()
    else:
        raise WebComPyException(f"Invalid source type: expected str or Path, got {type(source).__name__}")
    if ".." in path.split("/"):
        raise WebComPyException(f"Path contains '..' segments: {path}")
    return path


def _get_port():
    port = inject(RESOURCE_PORT_KEY, default=None)
    if port is None:
        raise WebComPyException(
            "RESOURCE_PORT_KEY not found in the current DI scope. "
            "load_text / load_bytes must be called from inside a render context."
        )
    return port


async def load_text(source: str | Path) -> str:
    """Load a text resource from the app package.

    Resolves ``source`` relative to the application package root and
    delegates to the active ``ResourcePort``.

    Args:
        source: Resource path as a string or relative ``Path``; absolute
            paths and ``..`` segments are rejected.

    Returns:
        The decoded text content of the resource.

    Raises:
        WebComPyException: If ``source`` is absolute, contains ``..``,
            has an unsupported type, or no ``ResourcePort`` is available
            in the current DI scope.

    """
    path = _normalize_source(source)
    port = _get_port()
    return await port.load_text(path)


async def load_bytes(source: str | Path) -> bytes:
    """Load a binary resource from the app package.

    Resolves ``source`` relative to the application package root and
    delegates to the active ``ResourcePort``.

    Args:
        source: Resource path as a string or relative ``Path``; absolute
            paths and ``..`` segments are rejected.

    Returns:
        The raw bytes of the resource.

    Raises:
        WebComPyException: If ``source`` is absolute, contains ``..``,
            has an unsupported type, or no ``ResourcePort`` is available
            in the current DI scope.

    """
    path = _normalize_source(source)
    port = _get_port()
    return await port.load_bytes(path)


def resolve_static_asset_url(path: str) -> str:
    """Resolve a static asset path to its content-hashed serving URL when available.

    Consults the active render context's ``base_url`` and the DI-provided
    ``STATIC_ASSET_MANIFEST_KEY`` mapping (populated during SSR and hydrated
    from ``#wc-manifest`` in the browser). External URIs, protocol-relative
    URLs, ``data:`` URIs, and fragment-only references are returned unchanged.

    Args:
        path: Logical static asset path (for example ``"/styles/site.css"``
            or ``"styles/site.css"``), optionally with query/fragment suffixes.

    Returns:
        Resolved URL pointing to the content-hashed asset path when present
        in the manifest, otherwise normalized relative to ``base_url``.

    """
    if not path or path.startswith(("#", "//")) or _SPECIAL_SCHEME_RE.match(path):
        return path

    url_no_frag, frag_sep, fragment = path.partition("#")
    path_part, qsep, query = url_no_frag.partition("?")
    suffix = f"{qsep}{query}{frag_sep}{fragment}"

    from webcompy.components._component import _active_app_context

    ctx = _active_app_context.get()
    base_url = ctx.config.base_url if ctx is not None else "/"
    stripped_base = base_url.strip("/")
    normalized_base = f"/{stripped_base}/" if stripped_base else "/"

    if path_part.startswith(normalized_base):
        rel = path_part[len(normalized_base) :]
    elif path_part.startswith("/"):
        rel = path_part[1:]
    else:
        rel = path_part
        while rel.startswith("./"):
            rel = rel[2:]

    manifest = inject(STATIC_ASSET_MANIFEST_KEY, default=None)
    if manifest and rel in manifest:
        return f"{normalized_base}{manifest[rel]}{suffix}"
    return f"{normalized_base}{rel}{suffix}"
