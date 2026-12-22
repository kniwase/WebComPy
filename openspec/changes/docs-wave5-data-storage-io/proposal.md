# Proposal: Wave 5 (Batch 5D): Refresh WebComPy Data Layer, IndexedDB Storage, and File I/O Specs

- **Change ID**: `docs-wave5-data-storage-io`
- **Wave / PR**: `wave-5` (PR 5-5)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

Data persistence and sync specs (`webcompy-data-*`, `indexed-db-storage`, `file-io`) must explicitly close rollback, conflict, quota-exceeded, and partial-failure edge cases with 1-to-1 `-testing` specs.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `webcompy-data-core` | 61 / 4 / 7 | 0 | 0 | 0 | 0 | Refresh (`REQ-DATA-*`, `api`/`contract`) + `webcompy-data-core-testing` |
| `webcompy-data-connectors` | 43 / 4 / 4 | 0 | 0 | 0 | 0 | Refresh (`REQ-DATACTR-*`, `api`/`contract`) + `webcompy-data-connectors-testing` |
| `webcompy-data-local-sync` | 50 / 4 / 5 | 0 | 0 | 0 | 0 | Refresh (`REQ-DATASYNC-*`, `api`/`contract`) + `webcompy-data-local-sync-testing` |
| `webcompy-data-server-core` | 57 / 5 / 6 | 0 | 0 | 0 | 0 | Refresh (`REQ-DATASRV-*`, `api`/`contract`) + `webcompy-data-server-core-testing` |
| `indexed-db-storage` | 27 / 2 / 3 | 0 | 0 | 0 | 0 | Refresh (`REQ-IDB-*`, `api`/`contract`) + `indexed-db-storage-testing` |
| `file-io` | 39 / 3 / 5 | 0 | 0 | 0 | 0 | Refresh (`REQ-FILEIO-*`, `api`/`contract`) + `file-io-testing` |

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
