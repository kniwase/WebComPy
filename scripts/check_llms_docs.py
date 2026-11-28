#!/usr/bin/env python3
"""Validate LLM documentation generation, format compliance, symbol accuracy, and budgets."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for path_entry in (ROOT, ROOT / "packages/webcompy/src", Path(__file__).resolve().parent):
    path_str = str(path_entry)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from _api_surface import PACKAGE_ROOTS, collect_public_surface  # noqa: E402, I001
from docs_app._llms import (  # noqa: E402
    OPTIONAL_SECTIONS,
    PREAMBLE_PATH,
    SITE_BASE_URL,
    SMALL_SECTIONS,
    collect_llms_pages,
    render_llms_full_txt,
    render_llms_small_txt,
    render_llms_txt,
    render_page_doc,
)
from docs_app.docs_manifest import DOCS_SECTIONS  # noqa: E402

LLMS_TXT_MAX_BYTES = 50_000
LLMS_SMALL_MAX_BYTES = 300_000

_HEADING_LINE_RE = re.compile(r"^#{1,6}\s", re.MULTILINE)
_CODE_SPAN_RE = re.compile(r"`([^`]+)`")
_IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_LINK_RE = re.compile(r"^- \[([^\]]+)\]\((https://[^)\s]+)\)(?::\s*(.+))?$")
_MARKER_RE = re.compile(r"<!--\s*(?:author|generated):(?:start|end)")


def _collect_known_public_names() -> tuple[set[str], set[str]]:
    surface = collect_public_surface()
    symbol_names: set[str] = set()
    module_names: set[str] = {"webcompy", "webcompy_server", "webcompy_cli", "webcompy_testing"}

    for sym in surface.values():
        symbol_names.add(sym.name)
        for mod, export_name in sym.exports:
            symbol_names.add(export_name)
            module_names.add(mod)
        for member in sym.members:
            symbol_names.add(member.name)

    for root in PACKAGE_ROOTS:
        pkg_name = root.name
        for py_file in root.rglob("*.py"):
            rel_parts = py_file.relative_to(root.parent).with_suffix("").parts
            if rel_parts[-1] == "__init__":
                module_names.add(".".join(rel_parts[:-1]))
            elif not rel_parts[-1].startswith("_"):
                module_names.add(".".join(rel_parts))
            if py_file.name == "__init__.py":
                tree = ast.parse(py_file.read_text(encoding="utf-8"))
                for node in tree.body:
                    if isinstance(node, ast.Assign):
                        for target in node.targets:
                            if (
                                isinstance(target, ast.Name)
                                and target.id == "__all__"
                                and isinstance(node.value, (ast.List, ast.Tuple))
                            ):
                                for elt in node.value.elts:
                                    if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                        symbol_names.add(elt.value)
        module_names.add(pkg_name)

    return symbol_names, module_names


def _validate_preamble(preamble: str, errors: list[str]) -> None:
    if preamble.startswith("\ufeff"):
        errors.append(f"{PREAMBLE_PATH.relative_to(ROOT)}: must not begin with UTF-8 BOM")
    lines = preamble.splitlines()
    if not lines or lines[0].strip() != "# WebComPy":
        errors.append(f"{PREAMBLE_PATH.relative_to(ROOT)}: line 1 must be '# WebComPy'")
    non_empty_after_h1 = [line for line in lines[1:] if line.strip()]
    if not non_empty_after_h1 or not non_empty_after_h1[0].startswith("> "):
        errors.append(f"{PREAMBLE_PATH.relative_to(ROOT)}: summary blockquote must immediately follow '# WebComPy'")
    body_after_h1 = "\n".join(lines[1:])
    if _HEADING_LINE_RE.search(body_after_h1):
        errors.append(
            f"{PREAMBLE_PATH.relative_to(ROOT)}: preamble must contain no Markdown headings after '# WebComPy'"
        )
    if "openspec/" in preamble.lower():
        errors.append(f"{PREAMBLE_PATH.relative_to(ROOT)}: must not reference internal openspec/ paths")

    symbol_names, module_names = _collect_known_public_names()
    in_table = False
    checked_symbols = 0
    for line in lines:
        if line.strip() == "**Essential API cheat sheet**":
            in_table = True
            continue
        if in_table:
            if not line.strip():
                if checked_symbols > 0:
                    break
                continue
            if not line.lstrip().startswith("|"):
                if checked_symbols > 0:
                    break
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) < 3 or cells[0] in ("Area", "---") or set(cells[0]) == {"-"}:
                continue
            for token in _CODE_SPAN_RE.findall(cells[1]):
                if token not in module_names:
                    errors.append(f"Cheat sheet references unknown module: `{token}`")
            for token in _CODE_SPAN_RE.findall(cells[2]):
                if "." in token:
                    if token not in module_names:
                        errors.append(f"Cheat sheet references unknown module: `{token}`")
                else:
                    ident = _IDENTIFIER_RE.fullmatch(token)
                    if ident:
                        checked_symbols += 1
                        if token not in symbol_names:
                            errors.append(f"Cheat sheet references unknown public symbol: `{token}`")
    if checked_symbols == 0:
        errors.append("Cheat sheet table in docs_app/llms_preamble.md yielded zero verifiable public symbols")


def validate_llms_docs() -> list[str]:
    """Run all LLM documentation validations and return a list of error strings."""
    errors: list[str] = []
    if not PREAMBLE_PATH.is_file():
        return [f"Missing preamble file: {PREAMBLE_PATH.relative_to(ROOT)}"]

    preamble = PREAMBLE_PATH.read_text(encoding="utf-8")
    _validate_preamble(preamble, errors)

    pages = collect_llms_pages()
    manifest_total = sum(len(sec["pages"]) for sec in DOCS_SECTIONS)
    if len(pages) != manifest_total:
        errors.append(f"Resolved {len(pages)} pages, expected {manifest_total} from DOCS_SECTIONS")

    demo_count = 0
    for page in pages:
        rendered = render_page_doc(page)
        if rendered.startswith("\ufeff"):
            errors.append(f"{page.md_url_path}: rendered Markdown contains UTF-8 BOM")
        if _MARKER_RE.search(rendered):
            errors.append(f"{page.md_url_path}: contains unstripped author/generated HTML markers")
        if page.demo_rel is not None:
            demo_count += 1
            if "## Complete demo source" not in rendered or "```python\n" not in rendered:
                errors.append(f"{page.md_url_path}: missing inlined demo source section")

    if demo_count != 19:
        errors.append(f"Expected 19 demo-backed pages, resolved {demo_count}")

    llms_txt = render_llms_txt()
    llms_small = render_llms_small_txt()
    llms_full = render_llms_full_txt()

    llms_txt_bytes = len(llms_txt.encode("utf-8"))
    llms_small_bytes = len(llms_small.encode("utf-8"))
    if llms_txt_bytes > LLMS_TXT_MAX_BYTES:
        errors.append(f"/llms.txt exceeds byte budget: {llms_txt_bytes} > {LLMS_TXT_MAX_BYTES}")
    if llms_small_bytes > LLMS_SMALL_MAX_BYTES:
        errors.append(f"/llms-small.txt exceeds byte budget: {llms_small_bytes} > {LLMS_SMALL_MAX_BYTES}")

    h2_headings = [line for line in llms_txt.splitlines() if line.startswith("## ")]
    if not h2_headings or h2_headings[-1] != "## Optional":
        errors.append("/llms.txt must end with an '## Optional' H2 section")

    expected_non_optional = [f"## {sec['title']}" for sec in DOCS_SECTIONS if sec["title"] not in OPTIONAL_SECTIONS]
    if h2_headings[:-1] != expected_non_optional:
        errors.append(f"/llms.txt H2 headings {h2_headings[:-1]} do not match {expected_non_optional}")

    seen_urls: set[str] = set()
    for line in llms_txt.splitlines():
        if line.startswith("- ["):
            match = _LINK_RE.match(line)
            if not match:
                errors.append(f"/llms.txt malformed link line: {line!r}")
                continue
            url = match.group(2)
            desc = match.group(3)
            if not desc:
                errors.append(f"/llms.txt link missing description: {url}")
            if url in seen_urls:
                errors.append(f"/llms.txt duplicate link URL: {url}")
            seen_urls.add(url)

    for page in pages:
        expected_url = f"{SITE_BASE_URL}{page.md_url_path}"
        if expected_url not in seen_urls:
            errors.append(f"/llms.txt missing page link: {expected_url}")
        if page.section in SMALL_SECTIONS and expected_url not in llms_small:
            errors.append(f"/llms-small.txt missing small-tier section page: {expected_url}")
        if expected_url not in llms_full:
            errors.append(f"/llms-full.txt missing page: {expected_url}")

    for bundle_url in (f"{SITE_BASE_URL}/llms-small.txt", f"{SITE_BASE_URL}/llms-full.txt"):
        if bundle_url not in seen_urls:
            errors.append(f"/llms.txt Optional section missing bundle link: {bundle_url}")

    for name, text in (("llms.txt", llms_txt), ("llms-small.txt", llms_small), ("llms-full.txt", llms_full)):
        if _MARKER_RE.search(text):
            errors.append(f"/{name}: contains unstripped author/generated HTML markers")

    return errors


def main() -> int:
    """Validate LLM documentation outputs and print summary or diagnostics."""
    errors = validate_llms_docs()
    if errors:
        for err in errors:
            print(f"error: {err}", file=sys.stderr)
        print(f"{len(errors)} violation(s) found", file=sys.stderr)
        return 1

    llms_bytes = len(render_llms_txt().encode("utf-8"))
    small_bytes = len(render_llms_small_txt().encode("utf-8"))
    full_bytes = len(render_llms_full_txt().encode("utf-8"))
    pages = collect_llms_pages()
    print(
        f"OK: {len(pages)} pages validated "
        f"(llms.txt={llms_bytes}B, llms-small.txt={small_bytes}B, llms-full.txt={full_bytes}B)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
