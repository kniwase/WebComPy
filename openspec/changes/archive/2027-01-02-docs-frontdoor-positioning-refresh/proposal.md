# Proposal: Refresh Front-Door Positioning, READMEs, and Active Terminology

## Summary

Refresh WebComPy's front-door documentation (`README.md`, `README.ja.md`, package READMEs, `templates/cloudflare-d1-edge/README.md`, `docs_app/documents/what_is_webcompy.md`, `docs_app/documents/why_webcompy.md`, `docs_app/documents/installation.md`, `docs_app/documents/quickstart.md`, `docs_app/templates/home.py`, `docs_app/llms_preamble.md`, `CONTRIBUTING.md`, `CONTRIBUTING.ja.md`, and `openspec/config.yaml`) so that newcomers immediately see WebComPy's current Pyodide runtime, isolated Web Workers, local-first storage, single-file HTML output, and dual authoring styles (`webcompy.elements` and `webcompy.flow`).

In the same branch (as a separate commit), remove transitional `"Direct Pyodide"` phrasing across active specifications, tests, E2E suites, `pyproject.toml` pytest markers, and four package docstrings, leaving historical records (`openspec/changes/archive/**` and `CHANGELOG.md`) untouched.

## Motivation

- Root READMEs still open with obsolete standalone CDN snippets as the primary path instead of live browser demos and the CLI workflow (including `generate --single-file`).
- Package READMEs, `what-is-webcompy`, `why-webcompy`, and the Home page lag behind current capabilities (`webcompy.flow`, `webcompy.css.StyleSheet`, isolated Web Workers, `webcompy.files`, `use_indexed_db`, `webcompy.data`, `--single-file`, `--standalone`).
- Standalone `<script type="py">` usage remains a supported browser-only fallback (`[REQ-TSRT-009]`), so it belongs in `docs_app/documents/installation.md` as a final optional section with a one-line pointer from both root READMEs rather than dominating the README front door.
- Eighty active files still carry the transitional `"Direct Pyodide"` phrase left over from the earlier runtime cutover.

## Behavior Boundaries Affected

- `end-user`: Root READMEs, Getting Started pages, Installation page, and Home page copy and navigation.
- `api`: Package README descriptions (`packages/*/README.md`), package docstrings, and `docs_app/llms_preamble.md`.
- `contract`: Active OpenSpec specifications (`openspec/specs/**`, `openspec/SPEC_INDEX.md`) and `openspec/config.yaml` terminology rules.

## Known Issues Addressed

None. This change does not touch component ID hashing, `BrowserHistoryPort` teardown, or module-level browser fallbacks.

## Non-goals

- No production runtime or CLI behavior changes.
- No changes to `docs_app/docs_manifest.py` page count (106 pages), demo count (30 demos), or route ordering.
- No hardcoded UI component counts in READMEs, package READMEs, Home, or Getting Started copy.
- No competitor framework brand names in `README.md`, `README.ja.md`, or `why_webcompy.md` (existing `/documents/migration/*` links stay intact).
- No production-readiness or zero-rewrite production migration claims; `0.0.x` maturity and trade-offs stay explicit.
- No regression-guard regexes added to `scripts/check-doc-spec-refs.py`.
- No edits to console-script entry points (`python -m webcompy` remains the documented CLI invocation).
- No edits to historical records (`openspec/changes/archive/**` and `CHANGELOG.md`).
