"""Accessors for prebuilt TypeScript runtime bundles bundled in ``webcompy_server``."""

from __future__ import annotations

import functools
import importlib.resources
import json
from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

RUNTIME_URL_PREFIX: Final[str] = "_webcompy-runtime"
"""URL path segment under which hashed TypeScript runtime bundles are served."""

RUNTIME_CACHE_CONTROL: Final[str] = "public, max-age=31536000, immutable"
"""HTTP ``Cache-Control`` header value for content-hashed runtime bundles."""

RUNTIME_MEDIA_TYPE: Final[str] = "text/javascript; charset=utf-8"
"""MIME media type served for TypeScript runtime JavaScript bundles."""

_RUNTIME_PACKAGE: Final[str] = "webcompy_server._runtime"
_MANIFEST_FILENAME: Final[str] = "manifest.json"


@functools.cache
def load_runtime_manifest() -> Mapping[str, str]:
    """Load and cache the bundled runtime asset manifest.

    Returns:
        Immutable mapping from logical bundle filename (for example
        ``"main.js"``) to its content-hashed serving filename (for example
        ``"main.<hash>.js"``).

    Raises:
        ValueError: If ``manifest.json`` is not a JSON object mapping strings to strings.

    """
    raw_text = importlib.resources.files(_RUNTIME_PACKAGE).joinpath(_MANIFEST_FILENAME).read_text(encoding="utf-8")
    parsed = json.loads(raw_text)
    if not isinstance(parsed, dict):
        raise ValueError("Bundled runtime manifest must be a JSON object")
    validated: dict[str, str] = {}
    for logical_name, hashed_name in sorted(parsed.items()):
        if not isinstance(logical_name, str) or not isinstance(hashed_name, str):
            raise ValueError("Bundled runtime manifest entries must map strings to strings")
        validated[logical_name] = hashed_name
    return MappingProxyType(validated)


@functools.cache
def _hashed_to_logical() -> Mapping[str, str]:
    return MappingProxyType({hashed: logical for logical, hashed in load_runtime_manifest().items()})


def runtime_file_names() -> tuple[str, ...]:
    """Return all content-hashed runtime bundle serving filenames.

    Returns:
        Sorted tuple of hashed serving filenames declared in ``manifest.json``.

    """
    return tuple(sorted(load_runtime_manifest().values()))


def read_runtime_file(hashed_name: str) -> bytes:
    """Read raw bytes of a bundled runtime file by its content-hashed name.

    Args:
        hashed_name: Content-hashed serving filename from ``manifest.json``.

    Returns:
        UTF-8 encoded JavaScript bundle bytes.

    Raises:
        KeyError: If ``hashed_name`` is not listed in the runtime manifest.

    """
    mapping = _hashed_to_logical()
    if hashed_name not in mapping:
        raise KeyError(hashed_name)
    logical_name = mapping[hashed_name]
    return importlib.resources.files(_RUNTIME_PACKAGE).joinpath(logical_name).read_bytes()


def runtime_asset_url(base_url: str, logical_name: str) -> str:
    """Build the serving URL for a logical runtime bundle name.

    Args:
        base_url: Application base URL prefix (for example ``"/"`` or ``"/docs/"``).
        logical_name: Logical bundle filename (for example ``"main.js"``).

    Returns:
        URL path pointing to the content-hashed runtime bundle.

    Raises:
        KeyError: If ``logical_name`` is not listed in the runtime manifest.

    """
    manifest = load_runtime_manifest()
    if logical_name not in manifest:
        raise KeyError(logical_name)
    hashed_name = manifest[logical_name]
    prefix = base_url if base_url.endswith("/") else f"{base_url}/"
    return f"{prefix}{RUNTIME_URL_PREFIX}/{hashed_name}"


__all__ = [
    "RUNTIME_CACHE_CONTROL",
    "RUNTIME_MEDIA_TYPE",
    "RUNTIME_URL_PREFIX",
    "load_runtime_manifest",
    "read_runtime_file",
    "runtime_asset_url",
    "runtime_file_names",
]
