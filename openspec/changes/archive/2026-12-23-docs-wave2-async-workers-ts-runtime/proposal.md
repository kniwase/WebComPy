# Proposal: Wave 2 (Batch 2D): Refresh Async, Scheduler, Web Workers, and TS Runtime Specs

- **Change ID**: `docs-wave2-async-workers-ts-runtime`
- **Wave / PR**: `wave-2` (PR 2-4)
- **Affected Behavior Boundaries**: `api`, `contract`, `end-user`

## Why

`ts-runtime` was newly added in `v0.0.20` and must be enrolled into the 3-spec layout (`REQ-TSRT-*` + `ts-runtime-testing` linked to `runtime/tests/*.test.ts`), alongside refreshing `async`, `async-scheduler` (extracting permanent bare-`asyncio` guardrails into `async-scheduler-invariants`), and `web-workers` to Direct Pyodide.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `async` | 67 / 3 / 8 | 0 | 0 | 0 | 0 | Refresh (`REQ-ASYNC-*`, `api`/`contract`) + `async-testing` |
| `async-scheduler` | 141 / 6 / 19 | 6 | 14 | 0 | 3 | Refresh (`REQ-ASCHED-*`, `contract`) + `async-scheduler-testing` + `async-scheduler-invariants` (`INV-ASCHED-*`, permanent no-bare-asyncio rule) |
| `web-workers` | 291 / 18 / 42 | 3 | 15 | 6 | 2 | Refresh (`REQ-WORKER-*`, `api`/`contract`) + `web-workers-testing` |
| `ts-runtime` | 78 / 9 / 11 | 0 | 9 | 1 | 0 | Refresh (`REQ-TSRT-*`, `contract`/`end-user`) + `ts-runtime-testing` (map to Vitest `runtime/tests/`; eliminate 9 `file_path` leaks) |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only async async-testing async-scheduler async-scheduler-testing async-scheduler-invariants web-workers web-workers-testing ts-runtime ts-runtime-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added capabilities and verify via `python3 scripts/check-doc-spec-refs.py`.
