# Design: Front-Door Refresh and Active Terminology Cleanup

## Rationale & Placement Decisions

- **Keep root READMEs focused on the primary Pyodide + CLI path**: Moving the standalone `<script type="py">` HTML example to the final section of `docs_app/documents/installation.md` keeps the primary onboarding path aligned with the current CLI workflow (`start --dev`, `generate`, `generate --single-file`) and live browser demos while preserving discoverability via a one-line link in `Get started` / `はじめ方`.
- **Use qualitative UI descriptions**: Describing the first-party UI toolkit by capability (tables, inline editor, SVG charts, forms, chat, overlays, figure/MathML) prevents drift whenever components are added or consolidated.
- **Compare by architecture category, not brand names**: A four-category table in `why_webcompy.md` communicates WebComPy's real trade-offs (Pyodide cold start, `0.0.x` maturity, zero-server option, Python-only stack) without framing specific third-party tools as competitors.
- **Avoid adding legacy-term regex guards**: Because this change removes the obsolete framing directly from active files, adding legacy-term blocklists to `scripts/check-doc-spec-refs.py` would retain unnecessary historical context in tooling scripts.
- **Separate front-door copy from mechanical terminology cleanup by commit**: Using one branch with distinct logical commits keeps review diffs easy to read while consolidating all active `"Direct Pyodide"` edits in one PR.

## Migration & Verification Notes

- `docs_app/documents/what_is_webcompy.md`, `why_webcompy.md`, and `installation.md` belong to `SMALL_SECTIONS` in `llms-small.txt`; keep additions concise and verify both `llms.txt` (`<= 50,000 B`) and `llms-small.txt` (`<= 300,000 B`) via `python3 scripts/check_llms_docs.py`.
- Adding the standalone HTML code block to `installation.md` increases its rendered `pre.code-block` count from 7 to 8, so `e2e/docs/test_installation.py` must be updated in the same change.
- Verify the rendered `h2` anchor ID for `## Standalone HTML with PyScript (no CLI)` before finalizing links in `README.md` and `README.ja.md`.
- Preserve exact requirement IDs, Boundaries, and E2E selectors (`h1#why-webcompy`, `h2#why-not-webcompy`, `"cold start"`, and `What is WebComPy` / `Installation` pager links).
- Do not edit `[tool.mutmut]` in `pyproject.toml` or any file under `tests/acceptance/`, `tests/invariants/`, or `runtime/tests/`.
