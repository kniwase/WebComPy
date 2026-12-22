# Proposal: Wave 6 (Batch 6B): Refresh Markdown Conformance, Document, Code Block, and Syntax Highlight Lexers

- **Change ID**: `docs-wave6-markdown-highlight`
- **Wave / PR**: `wave-6` (PR 6-2)
- **Affected Behavior Boundaries**: `api`, `end-user`, `contract`

## Why

Markdown parsing, XSS/HTML sanitization boundaries, and syntax highlighting specs need explicit error/malformed-input contracts and deterministic 1-to-1 `-testing` coverage.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `markdown-conformance` | 101 / 5 / 14 | 0 | 0 | 0 | 0 | Refresh (`REQ-MDCONF-*`, `contract`/`api`) + `markdown-conformance-testing` |
| `markdown-document` | 138 / 7 / 19 | 0 | 0 | 0 | 0 | Refresh (`REQ-MDDOC-*`, `api`/`end-user`) + `markdown-document-testing` |
| `code-block` | 188 / 10 / 23 | 0 | 0 | 0 | 0 | Refresh (`REQ-CODEBLK-*`, `api`/`end-user`) + `code-block-testing` |
| `syntax-highlight-lexers` | 268 / 16 / 35 | 0 | 0 | 0 | 0 | Refresh (`REQ-LEXER-*`, `api`/`contract`) + `syntax-highlight-lexers-testing` |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
