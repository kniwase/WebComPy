"""Dynamic LLM documentation generator and virtual static route definitions."""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from docs_app.docs_manifest import DOCS_SECTIONS, page_component_ref
from webcompy.template._frontmatter import split_frontmatter

if TYPE_CHECKING:
    from webcompy_cli.config import StaticRoute

SITE_BASE_URL = "https://webcompy.net"
DOCS_APP_DIR = Path(__file__).resolve().parent
PREAMBLE_PATH = DOCS_APP_DIR / "llms_preamble.md"
OPTIONAL_SECTIONS = frozenset({"Examples", "Migration"})
SMALL_SECTIONS = frozenset({"Getting Started", "Basic Usage", "Server & Tooling"})

_MARKER_LINE_RE = re.compile(r"^\s*<!--\s*(?:author|generated):(?:start|end)(?::[a-zA-Z0-9_-]+)?\s*-->\s*$")
_MULTI_BLANK_RE = re.compile(r"\n{3,}")


@dataclass(frozen=True)
class LlmsPageDoc:
    """Resolved metadata and source paths for a single documentation page."""

    section: str
    group: str | None
    label: str
    route_path: str
    md_url_path: str
    title: str
    description: str
    source_rel: str
    demo_rel: str | None


def _page_module_path(entry: dict) -> Path:
    from typing import Any, cast

    ref = page_component_ref(cast("Any", entry))
    module_name = ref.split(":", 1)[0]
    parts = module_name.split(".")
    if parts[0] == "docs_app":
        parts = parts[1:]
    return DOCS_APP_DIR.joinpath(*parts).with_suffix(".py")


def _extract_page_sources(entry: dict) -> tuple[str, str | None]:
    md_source: str | None = entry.get("source")
    demo_rel: str | None = None
    module_path = _page_module_path(entry)
    if module_path.is_file():
        tree = ast.parse(module_path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func_name = (
                    node.func.id
                    if isinstance(node.func, ast.Name)
                    else (node.func.attr if isinstance(node.func, ast.Attribute) else None)
                )
                if (
                    func_name == "load_markdown_document"
                    and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)
                ):
                    md_source = md_source or node.args[0].value
                for kw in node.keywords:
                    if kw.arg == "demo_app" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                        demo_rel = f"static/_demos/{kw.value.value}/app.py"
                    elif (
                        kw.arg == "demo_path" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str)
                    ):
                        demo_rel = "static/" + kw.value.value.lstrip("/")
            elif isinstance(node, ast.Dict):
                for key_node, val_node in zip(node.keys, node.values, strict=True):
                    if (
                        isinstance(key_node, ast.Constant)
                        and key_node.value == "demo_path"
                        and isinstance(val_node, ast.Constant)
                        and isinstance(val_node.value, str)
                    ):
                        demo_rel = "static/" + val_node.value.lstrip("/")

    if not md_source:
        raise ValueError(f"Could not resolve Markdown source for docs entry {entry['path']!r}")
    if not (DOCS_APP_DIR / md_source).is_file():
        raise ValueError(f"Missing Markdown source {md_source!r} for docs entry {entry['path']!r}")
    if demo_rel is not None and not (DOCS_APP_DIR / demo_rel).is_file():
        raise ValueError(f"Missing demo source {demo_rel!r} for docs entry {entry['path']!r}")
    return md_source, demo_rel


def collect_llms_pages() -> tuple[LlmsPageDoc, ...]:
    """Collect ordered documentation page descriptors from ``DOCS_SECTIONS``."""
    pages: list[LlmsPageDoc] = []
    for section in DOCS_SECTIONS:
        sec_title = section["title"]
        for entry in section["pages"]:
            route_path = entry["path"]
            md_source, demo_rel = _extract_page_sources(dict(entry))
            raw_text = (DOCS_APP_DIR / md_source).read_text(encoding="utf-8")
            metadata, _ = split_frontmatter(raw_text)
            title = " ".join(str(metadata.get("title") or entry["label"]).split())
            description = " ".join(str(metadata.get("description") or "").split())
            pages.append(
                LlmsPageDoc(
                    section=sec_title,
                    group=entry.get("group"),
                    label=entry["label"],
                    route_path=route_path,
                    md_url_path=f"{route_path}.md",
                    title=title,
                    description=description,
                    source_rel=md_source,
                    demo_rel=demo_rel,
                )
            )
    return tuple(pages)


def _strip_generator_markers(body: str) -> str:
    kept_lines = [line for line in body.splitlines() if not _MARKER_LINE_RE.match(line)]
    cleaned = _MULTI_BLANK_RE.sub("\n\n", "\n".join(kept_lines).strip())
    return cleaned


def render_page_doc(page: LlmsPageDoc) -> str:
    """Render clean, normalized Markdown for a single documentation page."""
    raw_text = (DOCS_APP_DIR / page.source_rel).read_text(encoding="utf-8")
    _, body = split_frontmatter(raw_text)
    normalized = _strip_generator_markers(body)
    if page.demo_rel is not None:
        demo_code = (DOCS_APP_DIR / page.demo_rel).read_text(encoding="utf-8").strip()
        normalized = f"{normalized}\n\n## Complete demo source\n\n```python\n{demo_code}\n```"
    return normalized.rstrip() + "\n"


def render_page_markdown(route_path: str) -> str:
    """Render clean, normalized Markdown for the page matching ``route_path``."""
    normalized_target = "/" + route_path.strip("/")
    for page in collect_llms_pages():
        if page.route_path == normalized_target:
            return render_page_doc(page)
    raise KeyError(f"Unknown docs route path: {route_path!r}")


def _read_preamble() -> str:
    return PREAMBLE_PATH.read_text(encoding="utf-8").strip()


def _format_link_line(page: LlmsPageDoc) -> str:
    url = f"{SITE_BASE_URL}{page.md_url_path}"
    desc = f"{page.group}: {page.description}" if page.group else page.description
    if desc:
        return f"- [{page.title}]({url}): {desc}"
    return f"- [{page.title}]({url})"


def render_llms_txt() -> str:
    """Render the ``llmstxt.org``-compliant ``/llms.txt`` index document."""
    pages = collect_llms_pages()
    parts: list[str] = [_read_preamble()]

    by_section: dict[str, list[LlmsPageDoc]] = {}
    for page in pages:
        by_section.setdefault(page.section, []).append(page)

    for section in DOCS_SECTIONS:
        sec_title = section["title"]
        if sec_title in OPTIONAL_SECTIONS:
            continue
        sec_pages = by_section.get(sec_title, [])
        lines = [f"## {sec_title}", "", *(_format_link_line(p) for p in sec_pages)]
        parts.append("\n".join(lines))

    optional_lines = ["## Optional", ""]
    for section in DOCS_SECTIONS:
        sec_title = section["title"]
        if sec_title not in OPTIONAL_SECTIONS:
            continue
        for page in by_section.get(sec_title, []):
            optional_lines.append(_format_link_line(page))
    optional_lines.extend(
        [
            f"- [Compact Context Bundle]({SITE_BASE_URL}/llms-small.txt): "
            "Smaller single-file alternative to llms-full.txt containing Getting Started, Basic Usage, "
            "and Server & Tooling (larger than this index; hundreds of KB).",
            f"- [Full Context Bundle]({SITE_BASE_URL}/llms-full.txt): "
            f"Complete single-file bundle concatenating all {len(pages)} documentation pages with runnable demo sources (~1 MB+).",
        ]
    )
    parts.append("\n".join(optional_lines))
    return "\n\n".join(parts).rstrip() + "\n"


def _render_bundle_entry(page: LlmsPageDoc) -> str:
    url = f"{SITE_BASE_URL}{page.md_url_path}"
    return f"---\n\nSource: {url} (Category: {page.section})\n\n{render_page_doc(page).rstrip()}"


def render_llms_small_txt() -> str:
    """Render the compact ``/llms-small.txt`` context bundle."""
    pages = collect_llms_pages()
    parts: list[str] = [_read_preamble()]

    for page in pages:
        if page.section in SMALL_SECTIONS:
            parts.append(_render_bundle_entry(page))

    by_section: dict[str, list[LlmsPageDoc]] = {}
    for page in pages:
        if page.section not in SMALL_SECTIONS:
            by_section.setdefault(page.section, []).append(page)

    index_lines = [
        "---",
        "",
        "## Additional documentation links",
        "",
        "Guides, UI Components, Advanced Usage, Examples, Migration, and full API Reference pages are omitted from this "
        "compact bundle to stay within smaller context limits. Fetch any page as raw Markdown below "
        f"or load the complete bundle at {SITE_BASE_URL}/llms-full.txt.",
    ]
    for section in DOCS_SECTIONS:
        sec_title = section["title"]
        if sec_title in SMALL_SECTIONS:
            continue
        index_lines.extend(["", f"### {sec_title}", ""])
        for page in by_section.get(sec_title, []):
            index_lines.append(_format_link_line(page))

    parts.append("\n".join(index_lines))
    return "\n\n".join(parts).rstrip() + "\n"


def render_llms_full_txt() -> str:
    """Render the full ``/llms-full.txt`` bundle containing all manifest documentation pages."""
    pages = collect_llms_pages()
    parts: list[str] = [_read_preamble(), *(_render_bundle_entry(page) for page in pages)]
    return "\n\n".join(parts).rstrip() + "\n"


def build_llms_static_routes() -> list[StaticRoute]:
    """Build virtual ``StaticRoute`` entries for ``docs_app`` LLM endpoints."""
    from webcompy_cli.config import StaticRoute

    pages = collect_llms_pages()
    routes: list[StaticRoute] = [
        StaticRoute("/llms.txt", render_llms_txt, media_type="text/plain; charset=utf-8"),
        StaticRoute("/llms-small.txt", render_llms_small_txt, media_type="text/plain; charset=utf-8"),
        StaticRoute("/llms-full.txt", render_llms_full_txt, media_type="text/plain; charset=utf-8"),
    ]
    for page in pages:
        routes.append(
            StaticRoute(
                page.md_url_path,
                lambda _page=page: render_page_doc(_page),
                media_type="text/markdown; charset=utf-8",
            )
        )
    return routes
