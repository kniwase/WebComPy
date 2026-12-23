# Design Notes: Wave 6 (Batch 6B): Refresh Markdown Conformance, Document, Code Block, and Syntax Highlight Lexers

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- **Resolve `markdown-conformance` internal `gfm_deviation` contradiction**: `openspec/specs/markdown-conformance/spec.md` Req 1 (`lines 27`) mandates `the gfm_deviation marker SHALL NOT be reintroduced`, while Req 4 (`lines 79-86`) still instructs marking deviation tests with `pytest.mark.gfm_deviation`. Verify current `tests/conformance/` (`xfail.json` vs marker usage) in `T1` and retire the obsolete Req 4 rule in `T2a` so the spec is internally consistent.
- **Direct main-spec `## Purpose` fix**: Replace the placeholder `Purpose: TBD` directly in `openspec/specs/syntax-highlight-lexers/spec.md` (since `openspec` ignores delta `## Purpose` on existing capabilities).
