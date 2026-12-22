# Proposal: Wave 1 (Batch 1C): Refresh Docs & Demo Lightweight Specs and Consolidate Tiny Docs Specs

- **Change ID**: `docs-wave1-docs-demo-specs`
- **Wave / PR**: `wave-1` (PR 1-4)
- **Affected Behavior Boundaries**: `end-user`, `api`, `contract`

## Why

Docs site and demo isolation specs hold 32 obsolete PyScript references (18 in `demo-iframe-isolation`, 10 in `docs-e2e`), 18 prose bodies over 500 chars in `docs-site-documents`, and two tiny 2-requirement specs (`docs-site-home`, `docs-migration-guide`) that fragment maintenance.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `docs-site-documents` | 588 / 44 / 79 | 0 | 0 | 0 | 0 | Keep as lightweight `end-user`/`api` spec; compress 18 >500-char reqs & strip private/path leaks |
| `docs-site-home` | 40 / 2 / 5 | 0 | 0 | 0 | 0 | Merge into `docs-site-documents` & Retire (fix 2 legacy refs) |
| `docs-api-reference` | 44 / 3 / 5 | 0 | 0 | 0 | 0 | Keep as lightweight `api`/`contract` spec; update package count to 6 packages if stale |
| `docs-llms-txt` | 111 / 7 / 14 | 0 | 0 | 0 | 0 | Keep as lightweight `contract`/`end-user` spec; sync with `check_llms_docs.py` |
| `docs-migration-guide` | 36 / 2 / 4 | 0 | 0 | 0 | 0 | Merge into `docs-site-documents` & Retire |
| `docs-e2e` | 184 / 12 / 28 | 0 | 0 | 0 | 0 | Keep as lightweight `contract` spec; refresh 10 legacy PyScript refs to Direct Pyodide |
| `demo-iframe-isolation` | 233 / 15 / 32 | 0 | 0 | 0 | 0 | Keep as lightweight `end-user`/`contract` spec; refresh 18 legacy PyScript refs to Direct Pyodide + TS `runtime/` |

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
