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
    _page_module_path,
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
_FENCE_OPEN_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_CODE_SPAN_RE = re.compile(r"`([^`]+)`")
_IDENTIFIER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_LINK_RE = re.compile(r"^- \[([^\]]+)\]\((https://[^)\s]+)\)(?::\s*(.+))?$")
_MARKER_RE = re.compile(r"<!--\s*(?:author|generated):(?:start|end)")


def _extract_all_names(tree: ast.Module) -> set[str] | None:
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (
                    isinstance(target, ast.Name)
                    and target.id == "__all__"
                    and isinstance(node.value, (ast.List, ast.Tuple))
                ):
                    names: set[str] = set()
                    for elt in node.value.elts:
                        if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                            names.add(elt.value)
                    return names
    return None


def _extract_top_level_public_names(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if not node.name.startswith("_"):
                names.add(node.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                bound = alias.asname or alias.name.split(".", 1)[0]
                if not bound.startswith("_"):
                    names.add(bound)
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == "*":
                    continue
                bound = alias.asname or alias.name
                if not bound.startswith("_"):
                    names.add(bound)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and not target.id.startswith("_"):
                    names.add(target.id)
        elif (
            isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and not node.target.id.startswith("_")
        ):
            names.add(node.target.id)
    return names


def _collect_public_module_exports() -> dict[str, set[str]]:
    surface = collect_public_surface()
    module_exports: dict[str, set[str]] = {
        "webcompy": set(),
        "webcompy_server": set(),
        "webcompy_cli": set(),
        "webcompy_testing": set(),
        "webcompy_data": set(),
        "webcompy_data_server": set(),
    }

    for sym in surface.values():
        if sym.is_internal:
            continue
        for mod, export_name in sym.exports:
            module_exports.setdefault(mod, set()).add(export_name)

    for root in PACKAGE_ROOTS:
        for py_file in root.rglob("*.py"):
            rel_parts = py_file.relative_to(root.parent).with_suffix("").parts
            if rel_parts[-1] == "__init__":
                if any(part.startswith("_") for part in rel_parts[:-1]):
                    continue
                mod_name = ".".join(rel_parts[:-1])
            elif all(not part.startswith("_") for part in rel_parts):
                mod_name = ".".join(rel_parts)
            else:
                continue

            exports = module_exports.setdefault(mod_name, set())
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            all_names = _extract_all_names(tree)
            if all_names is not None:
                exports.update(all_names)
            else:
                exports.update(_extract_top_level_public_names(tree))

    return module_exports


def _iter_lines_outside_fences(lines: list[str]) -> list[str]:
    outside: list[str] = []
    fence_char: str | None = None
    fence_len = 0
    for line in lines:
        if fence_char is not None:
            stripped = line.strip()
            if stripped.startswith(fence_char * fence_len) and stripped == fence_char * len(stripped):
                fence_char = None
                fence_len = 0
            continue
        match = _FENCE_OPEN_RE.match(line)
        if match:
            fence = match.group(1)
            fence_char = fence[0]
            fence_len = len(fence)
            continue
        outside.append(line)
    return outside


def _validate_preamble(preamble: str, errors: list[str]) -> None:
    if preamble.startswith("\ufeff"):
        errors.append(f"{PREAMBLE_PATH.relative_to(ROOT)}: must not begin with UTF-8 BOM")
    lines = preamble.splitlines()
    if not lines or lines[0].strip() != "# WebComPy":
        errors.append(f"{PREAMBLE_PATH.relative_to(ROOT)}: line 1 must be '# WebComPy'")
    non_empty_after_h1 = [line for line in lines[1:] if line.strip()]
    if not non_empty_after_h1 or not non_empty_after_h1[0].startswith("> "):
        errors.append(f"{PREAMBLE_PATH.relative_to(ROOT)}: summary blockquote must immediately follow '# WebComPy'")
    body_after_h1 = "\n".join(_iter_lines_outside_fences(lines[1:]))
    if _HEADING_LINE_RE.search(body_after_h1):
        errors.append(
            f"{PREAMBLE_PATH.relative_to(ROOT)}: preamble must contain no Markdown headings after '# WebComPy'"
        )
    if "openspec/" in preamble.lower():
        errors.append(f"{PREAMBLE_PATH.relative_to(ROOT)}: must not reference internal openspec/ paths")

    module_exports = _collect_public_module_exports()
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
            row_modules = _CODE_SPAN_RE.findall(cells[1])
            for mod in row_modules:
                if mod not in module_exports:
                    errors.append(f"Cheat sheet references unknown module: `{mod}`")
            row_exports: set[str] = set()
            for mod in row_modules:
                row_exports.update(module_exports.get(mod, ()))
            for token in _CODE_SPAN_RE.findall(cells[2]):
                if "." in token:
                    if token not in module_exports:
                        errors.append(f"Cheat sheet references unknown module: `{token}`")
                else:
                    ident = _IDENTIFIER_RE.fullmatch(token)
                    if ident:
                        checked_symbols += 1
                        if token not in row_exports:
                            errors.append(
                                f"Cheat sheet references symbol `{token}` not exported by {row_modules or ['<none>']}"
                            )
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
    manifest_entries = [dict(entry) for sec in DOCS_SECTIONS for entry in sec["pages"]]
    if len(pages) != len(manifest_entries):
        errors.append(f"Resolved {len(pages)} pages, expected {len(manifest_entries)} from DOCS_SECTIONS")

    demo_count = 0
    for entry, page in zip(manifest_entries, pages, strict=False):
        rendered = render_page_doc(page)
        if rendered.startswith("\ufeff"):
            errors.append(f"{page.md_url_path}: rendered Markdown contains UTF-8 BOM")
        if _MARKER_RE.search(rendered):
            errors.append(f"{page.md_url_path}: contains unstripped author/generated HTML markers")
        module_path = _page_module_path(entry)
        if module_path.is_file():
            module_text = module_path.read_text(encoding="utf-8")
            if ("_demos/" in module_text or "demo_app" in module_text or "demo_path" in module_text) and (
                page.demo_rel is None
            ):
                errors.append(f"{page.route_path}: page module references a demo but demo_rel was not resolved")
        if page.demo_rel is not None:
            demo_count += 1
            if "## Complete demo source" not in rendered or "```python\n" not in rendered:
                errors.append(f"{page.md_url_path}: missing inlined demo source section")

    if demo_count == 0:
        errors.append("Expected at least one demo-backed page resolved from DOCS_SECTIONS")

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
