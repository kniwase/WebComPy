"""Locate, bundle, hash, and load the framework's CSS stylesheet files."""

from __future__ import annotations

import functools
import hashlib
import re
from collections.abc import Mapping
from importlib.resources import files
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from importlib.abc import Traversable

UI_STYLES_URL_PREFIX: Final[str] = "_webcompy-ui"
"""URL path segment under which hashed framework UI CSS bundles are served."""

UI_STYLES_CACHE_CONTROL: Final[str] = "public, max-age=31536000, immutable"
"""HTTP ``Cache-Control`` header value for content-hashed UI CSS bundles."""

UI_STYLES_MEDIA_TYPE: Final[str] = "text/css; charset=utf-8"
"""MIME media type served for framework UI CSS bundles."""

_STYLES_PACKAGE = "webcompy.ui._styles"
_STYLES_FILES: tuple[str, ...] = (
    "index.css",
    "tokens.css",
    "reset.css",
    "layout.css",
    "components.css",
    "primitives.css",
    "code-block.css",
    "syntax-theme.css",
    "prose.css",
)
_BUNDLE_LOGICAL_NAMES: tuple[str, ...] = ("index.css", "prose.css")
_LAYER_ORDER_DECL: Final[str] = "@layer reset, tokens, layout, components, prose, app;"
_LOCAL_IMPORT_RE = re.compile(r'@import\s+url\(\s*(["\'])\./([^"\'?#)]+)\1\s*\)\s*;')


def get_styles_dir() -> Traversable:
    """Return the directory containing the framework stylesheet files."""
    return files("webcompy").joinpath("ui", "_styles")  # type: ignore[return-value]


def _read_source_styles_files() -> dict[str, bytes]:
    styles_dir = get_styles_dir()
    result: dict[str, bytes] = {}
    for name in _STYLES_FILES:
        entry = styles_dir.joinpath(name)
        if not entry.is_file():
            continue
        with entry.open("rb") as fh:
            result[name] = fh.read()
    return result


def get_styles_files() -> dict[str, bytes]:
    """Return a mapping of relative filename to file content for the framework CSS.

    Works both for installed wheels and for source-tree development because
    ``importlib.resources.files`` resolves to the package data on disk in
    either case.
    """
    return _read_source_styles_files()


def get_styles_file(name: str) -> bytes | None:
    """Return the content of one framework stylesheet file.

    Args:
        name: Filename relative to the styles directory.

    Returns:
        The file content as bytes, or ``None`` when ``name`` is not one of
        the bundled framework stylesheets or the file is missing.

    """
    if name not in _STYLES_FILES:
        return None
    entry = get_styles_dir().joinpath(name)
    if not entry.is_file():
        return None
    with entry.open("rb") as fh:
        return fh.read()


def _expand_imports(
    name: str,
    sources: Mapping[str, bytes],
    stack: tuple[str, ...] = (),
) -> str:
    if name in stack:
        cycle = " -> ".join((*stack, name))
        raise ValueError(f"Circular stylesheet import detected: {cycle}")
    raw = sources.get(name)
    if raw is None:
        raise ValueError(f"Missing framework stylesheet {name!r}")
    text = raw.decode("utf-8")

    def _replace(match: re.Match[str]) -> str:
        target = match.group(2)
        if target not in sources:
            raise ValueError(f"Stylesheet {name!r} imports missing file {target!r}")
        return _expand_imports(target, sources, (*stack, name))

    return _LOCAL_IMPORT_RE.sub(_replace, text)


def _hashed_bundle_name(logical_name: str, content: bytes) -> str:
    stem, dot, ext = logical_name.rpartition(".")
    digest = hashlib.sha256(content).hexdigest()[:8]
    if not dot:
        return f"{logical_name}.{digest}"
    return f"{stem}.{digest}.{ext}"


def build_ui_style_bundles(styles_files: Mapping[str, bytes] | None = None) -> Mapping[str, bytes]:
    """Build the bundled framework CSS assets from source stylesheet files.

    Expands local ``@import url("./...")`` directives inside ``index.css`` in
    order while preserving the six-layer ``@layer`` declaration at the top.
    ``prose.css`` is kept as an independent bundle so applications may opt out.

    Args:
        styles_files: Optional mapping of source stylesheet filenames to raw
            bytes. When ``None``, reads directly from the package data
            directory.

    Returns:
        Immutable mapping from logical bundle name (``"index.css"`` and
        ``"prose.css"``) to bundled UTF-8 CSS bytes.

    Raises:
        ValueError: If ``index.css`` or ``prose.css`` is missing, an imported
            stylesheet is missing, or a circular import is detected.

    """
    sources = _read_source_styles_files() if styles_files is None else styles_files
    if "index.css" not in sources:
        raise ValueError("Missing framework stylesheet 'index.css'")
    if "prose.css" not in sources:
        raise ValueError("Missing framework stylesheet 'prose.css'")

    expanded_index = _expand_imports("index.css", sources)
    if "@import url(" in expanded_index:
        raise ValueError("Bundled index.css still contains unresolved @import url() directives")
    stripped_index = expanded_index.lstrip()
    if not stripped_index.startswith(_LAYER_ORDER_DECL):
        expanded_index = f"{_LAYER_ORDER_DECL}\n\n{expanded_index}"

    expanded_prose = _expand_imports("prose.css", sources)
    if "@import url(" in expanded_prose:
        raise ValueError("Bundled prose.css still contains unresolved @import url() directives")

    return MappingProxyType(
        {
            "index.css": expanded_index.encode("utf-8"),
            "prose.css": expanded_prose.encode("utf-8"),
        }
    )


@functools.cache
def _cached_bundles() -> Mapping[str, bytes]:
    return build_ui_style_bundles()


@functools.cache
def load_ui_styles_manifest() -> Mapping[str, str]:
    """Return the immutable logical-to-hashed manifest for framework UI CSS bundles.

    Returns:
        Immutable mapping from logical bundle filename (``"index.css"``,
        ``"prose.css"``) to its content-hashed serving filename (for example
        ``"index.a1b2c3d4.css"``).

    """
    bundles = _cached_bundles()
    return MappingProxyType({name: _hashed_bundle_name(name, bundles[name]) for name in _BUNDLE_LOGICAL_NAMES})


@functools.cache
def _hashed_to_logical() -> Mapping[str, str]:
    return MappingProxyType({hashed: logical for logical, hashed in load_ui_styles_manifest().items()})


def ui_style_file_names() -> tuple[str, ...]:
    """Return all content-hashed framework UI CSS bundle serving filenames.

    Returns:
        Sorted tuple of hashed serving filenames declared in the UI CSS manifest.

    """
    return tuple(sorted(load_ui_styles_manifest().values()))


def read_ui_style_file(hashed_name: str) -> bytes:
    """Read bundled bytes of a framework UI CSS asset by its content-hashed name.

    Args:
        hashed_name: Content-hashed serving filename from the UI CSS manifest.

    Returns:
        UTF-8 encoded CSS bundle bytes.

    Raises:
        KeyError: If ``hashed_name`` is not listed in the UI CSS manifest.

    """
    mapping = _hashed_to_logical()
    if hashed_name not in mapping:
        raise KeyError(hashed_name)
    logical_name = mapping[hashed_name]
    return _cached_bundles()[logical_name]


def ui_style_asset_url(
    base_url: str,
    logical_name: str,
    *,
    manifest: Mapping[str, str] | None = None,
) -> str:
    """Build the serving URL for a logical framework UI CSS bundle.

    Args:
        base_url: Application base URL prefix (for example ``"/"`` or ``"/docs/"``).
        logical_name: Logical bundle filename (``"index.css"`` or ``"prose.css"``).
        manifest: Optional logical-to-hashed manifest override.

    Returns:
        URL path pointing to the content-hashed UI CSS bundle.

    Raises:
        KeyError: If ``logical_name`` is not listed in the UI CSS manifest.

    """
    resolved_manifest = load_ui_styles_manifest() if manifest is None else manifest
    if logical_name not in resolved_manifest:
        raise KeyError(logical_name)
    hashed_name = resolved_manifest[logical_name]
    prefix = base_url if base_url.endswith("/") else f"{base_url}/"
    return f"{prefix}{UI_STYLES_URL_PREFIX}/{hashed_name}"


def get_bundled_index_css() -> bytes:
    """Return the bundled UTF-8 bytes of the default framework UI stylesheet.

    Returns:
        Concatenated ``index.css`` bundle bytes with all imports expanded.

    """
    return _cached_bundles()["index.css"]


def get_bundled_prose_css() -> bytes:
    """Return the bundled UTF-8 bytes of the framework prose typography stylesheet.

    Returns:
        UTF-8 bytes of the ``prose.css`` bundle.

    """
    return _cached_bundles()["prose.css"]


__all__ = [
    "UI_STYLES_CACHE_CONTROL",
    "UI_STYLES_MEDIA_TYPE",
    "UI_STYLES_URL_PREFIX",
    "build_ui_style_bundles",
    "get_bundled_index_css",
    "get_bundled_prose_css",
    "get_styles_dir",
    "get_styles_file",
    "get_styles_files",
    "load_ui_styles_manifest",
    "read_ui_style_file",
    "ui_style_asset_url",
    "ui_style_file_names",
]
