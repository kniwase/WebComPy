"""Static CSS content hashing, reference rewriting, and static HTML placeholder helpers."""

from __future__ import annotations

import hashlib
import html
import posixpath
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

from webcompy.ui._styles import ui_style_asset_url
from webcompy_cli._exception import WebComPyCliException

STATIC_CSS_URL_PREFIX: Final[str] = "_webcompy-static"
"""URL path segment under which content-hashed user static CSS files are served."""

STATIC_CSS_CACHE_CONTROL: Final[str] = "public, max-age=31536000, immutable"
"""HTTP ``Cache-Control`` header value for content-hashed user static CSS files."""

STATIC_CSS_MEDIA_TYPE: Final[str] = "text/css; charset=utf-8"
"""MIME media type served for user static CSS files."""

UI_INDEX_CSS_PLACEHOLDER: Final[bytes] = b"__WEBCOMPY_UI_INDEX_CSS__"
"""Placeholder token replaced with the hashed framework ``index`` stylesheet URL."""

UI_PROSE_CSS_PLACEHOLDER: Final[bytes] = b"__WEBCOMPY_UI_PROSE_CSS__"
"""Placeholder token replaced with the hashed framework ``prose`` stylesheet URL."""

_SPECIAL_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
_URL_TOKEN_RE = re.compile(r"url\(\s*(?:\"([^\"]*)\"|'([^']*)'|([^)\s\"']+))\s*\)", re.IGNORECASE)
_IMPORT_RE = re.compile(
    r"@import\s+(?:url\(\s*(?:\"([^\"]*)\"|'([^']*)'|([^)\s\"']+))\s*\)|\"([^\"]*)\"|'([^']*)')",
    re.IGNORECASE,
)
_IDENT_CHAR_RE = re.compile(r"[A-Za-z0-9_-]")


def _is_ident_boundary(css_text: str, pos: int) -> bool:
    return pos == 0 or _IDENT_CHAR_RE.match(css_text[pos - 1]) is None


def _is_parent_escape(resolved: str) -> bool:
    return resolved == ".." or resolved.startswith("../")


def _normalize_base_url(base_url: str) -> str:
    stripped = base_url.strip("/")
    return f"/{stripped}/" if stripped else "/"


def _is_relative_css_ref(raw_ref: str) -> bool:
    return bool(raw_ref) and not raw_ref.startswith(("#", "/", "//")) and _SPECIAL_SCHEME_RE.match(raw_ref) is None


def _resolve_relative_posix(css_rel_posix: str, raw_ref: str) -> tuple[str, str]:
    no_frag, frag_sep, fragment = raw_ref.partition("#")
    path_part, qsep, query = no_frag.partition("?")
    suffix = f"{qsep}{query}{frag_sep}{fragment}"
    base_dir = posixpath.dirname(css_rel_posix)
    joined = posixpath.join(base_dir, path_part) if base_dir else path_part
    normalized = posixpath.normpath(joined)
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized, suffix


def _extract_import_deps(css_rel_posix: str, css_text: str, css_set: frozenset[str]) -> list[str]:
    deps: list[str] = []
    pos = 0
    length = len(css_text)

    while pos < length:
        if css_text.startswith("/*", pos):
            end = css_text.find("*/", pos + 2)
            if end == -1:
                break
            pos = end + 2
            continue

        import_match = _IMPORT_RE.match(css_text, pos) if _is_ident_boundary(css_text, pos) else None
        if import_match is not None:
            raw_target = next((g for g in import_match.groups() if g is not None), "")
            if _is_relative_css_ref(raw_target):
                resolved, _ = _resolve_relative_posix(css_rel_posix, raw_target)
                if resolved in css_set and resolved not in deps:
                    deps.append(resolved)
            pos = import_match.end()
            continue

        if css_text[pos] in ('"', "'"):
            quote = css_text[pos]
            end = pos + 1
            while end < length:
                if css_text[end] == "\\":
                    end += 2
                    continue
                if css_text[end] == quote:
                    end += 1
                    break
                end += 1
            pos = end
            continue

        pos += 1

    return deps


def _rewrite_css_references(
    css_rel_posix: str,
    css_text: str,
    *,
    base_url: str,
    hashed_map: Mapping[str, str],
) -> str:
    normalized_base = _normalize_base_url(base_url)
    out_parts: list[str] = []
    pos = 0
    length = len(css_text)

    while pos < length:
        if css_text.startswith("/*", pos):
            end = css_text.find("*/", pos + 2)
            if end == -1:
                out_parts.append(css_text[pos:])
                break
            out_parts.append(css_text[pos : end + 2])
            pos = end + 2
            continue

        import_match = _IMPORT_RE.match(css_text, pos) if _is_ident_boundary(css_text, pos) else None
        if import_match is not None:
            raw_target = next((g for g in import_match.groups() if g is not None), "")
            if _is_relative_css_ref(raw_target):
                resolved, suffix = _resolve_relative_posix(css_rel_posix, raw_target)
                if resolved not in hashed_map and _is_parent_escape(resolved):
                    out_parts.append(import_match.group(0))
                    pos = import_match.end()
                    continue
                mapped = hashed_map.get(resolved, resolved)
                new_target = f"{normalized_base}{mapped}{suffix}"
                matched_text = import_match.group(0)
                quote = "'" if ("'" in matched_text and '"' not in matched_text) else '"'
                if "url(" in matched_text.lower():
                    out_parts.append(f"@import url({quote}{new_target}{quote})")
                else:
                    out_parts.append(f"@import {quote}{new_target}{quote}")
                pos = import_match.end()
                continue
            out_parts.append(import_match.group(0))
            pos = import_match.end()
            continue

        url_match = _URL_TOKEN_RE.match(css_text, pos) if _is_ident_boundary(css_text, pos) else None
        if url_match is not None:
            raw_target = next((g for g in url_match.groups() if g is not None), "")
            if _is_relative_css_ref(raw_target):
                resolved, suffix = _resolve_relative_posix(css_rel_posix, raw_target)
                if _is_parent_escape(resolved):
                    out_parts.append(url_match.group(0))
                    pos = url_match.end()
                    continue
                new_target = f"{normalized_base}{resolved}{suffix}"
                if url_match.group(1) is not None:
                    out_parts.append(f'url("{new_target}")')
                elif url_match.group(2) is not None:
                    out_parts.append(f"url('{new_target}')")
                else:
                    out_parts.append(f"url({new_target})")
                pos = url_match.end()
                continue
            out_parts.append(url_match.group(0))
            pos = url_match.end()
            continue

        if css_text[pos] in ('"', "'"):
            quote = css_text[pos]
            end = pos + 1
            while end < length:
                if css_text[end] == "\\":
                    end += 2
                    continue
                if css_text[end] == quote:
                    end += 1
                    break
                end += 1
            out_parts.append(css_text[pos:end])
            pos = end
            continue

        out_parts.append(css_text[pos])
        pos += 1

    return "".join(out_parts)


def _hashed_rel_path(orig_rel: str, content: bytes) -> str:
    digest = hashlib.sha256(content).hexdigest()[:8]
    directory, sep, filename = orig_rel.rpartition("/")
    stem, dot, ext = filename.rpartition(".")
    hashed_name = f"{stem}.{digest}.{ext}" if dot else f"{filename}.{digest}"
    return f"{directory}{sep}{hashed_name}" if directory else hashed_name


def build_static_css_assets(
    static_files_dir: Path | None,
    *,
    base_url: str,
    relative_paths: Sequence[str],
) -> tuple[dict[str, tuple[bytes, str]], dict[str, str]]:
    """Normalize and content-hash static CSS files for immutable serving.

    Rewrites relative ``url(...)`` references against each stylesheet's
    original ``static/`` directory to ``{base_url}<path>``, resolves relative
    ``@import`` edges between discovered static CSS files in topological
    order so dependency edits cascade into importer hashes, and rejects
    circular ``@import`` graphs with ``WebComPyCliException``.

    Args:
        static_files_dir: Source static files root directory, or ``None``.
        base_url: Application base URL prefix (for example ``"/"`` or ``"/docs/"``).
        relative_paths: POSIX-relative paths discovered under ``static_files_dir``.

    Returns:
        A pair ``(static_css_files, static_css_manifest)`` where
        ``static_css_files`` maps hashed paths relative to ``_webcompy-static/``
        to ``(utf8_bytes, media_type)`` tuples and ``static_css_manifest`` maps
        original ``static/``-relative CSS paths to
        ``"_webcompy-static/<hashed_rel>"``.

    """
    if static_files_dir is None or not static_files_dir.is_dir():
        return {}, {}

    css_rels = tuple(sorted(rel for rel in relative_paths if rel.lower().endswith(".css")))
    if not css_rels:
        return {}, {}

    raw_texts: dict[str, str] = {rel: (static_files_dir / rel).read_bytes().decode("utf-8") for rel in css_rels}
    css_set = frozenset(css_rels)
    deps_map: dict[str, list[str]] = {rel: _extract_import_deps(rel, raw_texts[rel], css_set) for rel in css_rels}

    order: list[str] = []
    visiting: list[str] = []
    visited: set[str] = set()

    def _visit(node: str) -> None:
        if node in visited:
            return
        if node in visiting:
            cycle_start = visiting.index(node)
            cycle = " -> ".join((*visiting[cycle_start:], node))
            raise WebComPyCliException(f"Circular static CSS @import detected: {cycle}")
        visiting.append(node)
        for dep in deps_map[node]:
            _visit(dep)
        visiting.pop()
        visited.add(node)
        order.append(node)

    for rel in css_rels:
        _visit(rel)

    static_css_files: dict[str, tuple[bytes, str]] = {}
    static_css_manifest: dict[str, str] = {}
    for rel in order:
        rewritten_text = _rewrite_css_references(
            rel,
            raw_texts[rel],
            base_url=base_url,
            hashed_map=static_css_manifest,
        )
        rewritten_bytes = rewritten_text.encode("utf-8")
        hashed_rel = _hashed_rel_path(rel, rewritten_bytes)
        static_css_files[hashed_rel] = (rewritten_bytes, STATIC_CSS_MEDIA_TYPE)
        static_css_manifest[rel] = f"{STATIC_CSS_URL_PREFIX}/{hashed_rel}"

    return dict(sorted(static_css_files.items())), dict(sorted(static_css_manifest.items()))


def substitute_static_html_placeholders(
    content: bytes,
    *,
    base_url: str,
    ui_css_manifest: Mapping[str, str] | None = None,
) -> bytes:
    """Replace UI CSS placeholder tokens inside static HTML bytes.

    Replaces ``__WEBCOMPY_UI_INDEX_CSS__`` and ``__WEBCOMPY_UI_PROSE_CSS__``
    with their resolved hashed ``/_webcompy-ui/`` URLs prefixed by
    ``base_url``.

    Args:
        content: Raw static HTML file bytes.
        base_url: Application base URL prefix (for example ``"/"`` or ``"/docs/"``).
        ui_css_manifest: Optional logical-to-hashed UI CSS manifest override.

    Returns:
        Updated HTML bytes with any placeholder tokens replaced.

    """
    if b"__WEBCOMPY_UI_" not in content:
        return content
    if UI_INDEX_CSS_PLACEHOLDER in content:
        index_url = html.escape(
            ui_style_asset_url(base_url, "index.css", manifest=ui_css_manifest),
            quote=True,
        ).encode("utf-8")
        content = content.replace(UI_INDEX_CSS_PLACEHOLDER, index_url)
    if UI_PROSE_CSS_PLACEHOLDER in content:
        prose_url = html.escape(
            ui_style_asset_url(base_url, "prose.css", manifest=ui_css_manifest),
            quote=True,
        ).encode("utf-8")
        content = content.replace(UI_PROSE_CSS_PLACEHOLDER, prose_url)
    return content


__all__ = [
    "STATIC_CSS_CACHE_CONTROL",
    "STATIC_CSS_MEDIA_TYPE",
    "STATIC_CSS_URL_PREFIX",
    "UI_INDEX_CSS_PLACEHOLDER",
    "UI_PROSE_CSS_PLACEHOLDER",
    "build_static_css_assets",
    "substitute_static_html_placeholders",
]
