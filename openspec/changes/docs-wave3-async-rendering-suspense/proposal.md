# Proposal: Wave 3 (Batch 3C): Refresh Async Rendering, Async Component Setup, Suspense, and ClientOnly

- **Change ID**: `docs-wave3-async-rendering-suspense`
- **Wave / PR**: `wave-3` (PR 3-3)
- **Affected Behavior Boundaries**: `api`, `contract`, `end-user`

## Why

`async-rendering`, `async-component-setup`, `suspense`, and `client-only` heavily reference private attributes (`_pending_async_template`, etc.) and obsolete PyScript terminology, obscuring their observable SSR/CSR contracts.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `async-rendering` | 459 / 22 / 54 | 0 | 0 | 0 | 0 | Refresh (`REQ-ASYNCR-*`, `contract`/`end-user`) + `async-rendering-testing` |
| `async-component-setup` | 287 / 11 / 35 | 0 | 0 | 0 | 0 | Refresh (`REQ-ASETUP-*`, `api`/`contract`) + `async-component-setup-testing` |
| `suspense` | 204 / 9 / 28 | 0 | 0 | 0 | 0 | Refresh (`REQ-SUSPENSE-*`, `api`/`end-user`) + `suspense-testing` |
| `client-only` | 117 / 7 / 13 | 0 | 0 | 0 | 0 | Refresh (`REQ-CLIENTONLY-*`, `api`/`end-user`) + `client-only-testing` |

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
