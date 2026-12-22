# Proposal: Wave 6 (Batch 6B): Refresh Markdown Conformance, Document, Code Block, and Syntax Highlight Lexers

- **Change ID**: `docs-wave6-markdown-highlight`
- **Wave / PR**: `wave-6` (PR 6-2)
- **Affected Behavior Boundaries**: `api`, `end-user`, `contract`

## Why

Markdown parsing, XSS/HTML sanitization boundaries, and syntax highlighting specs carry 10 `>500`-char requirements, 8 leaks, 2 vague words, a placeholder `Purpose: TBD` in `syntax-highlight-lexers`, and an internal `gfm_deviation` contradiction in `markdown-conformance`, needing explicit error/malformed-input contracts and deterministic 1-to-1 `-testing` coverage.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `markdown-conformance` | 101 / 5 / 14 | 3 | 2 | 0 | 0 | Refresh (`REQ-MDCONF-*`, `contract`/`api`) + `markdown-conformance-testing` (resolve Req 1 vs Req 4 `gfm_deviation` contradiction) |
| `markdown-document` | 138 / 7 / 19 | 2 | 1 | 1 | 0 | Refresh (`REQ-MDDOC-*`, `api`/`end-user`) + `markdown-document-testing` |
| `code-block` | 188 / 10 / 23 | 3 | 5 | 0 | 0 | Refresh (`REQ-CODEBLK-*`, `api`/`end-user`) + `code-block-testing` |
| `syntax-highlight-lexers` | 268 / 16 / 35 | 2 | 0 | 1 | 0 | Refresh (`REQ-LEXER-*`, `api`/`contract`) + `syntax-highlight-lexers-testing` + fix placeholder `## Purpose` in main spec |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only markdown-conformance markdown-conformance-testing markdown-document markdown-document-testing code-block code-block-testing syntax-highlight-lexers syntax-highlight-lexers-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Verify `npx --no-install openspec validate --all --strict` reports zero placeholder `Purpose` warnings on `syntax-highlight-lexers`, and run `python3 scripts/check-doc-spec-refs.py`.
