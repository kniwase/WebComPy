# Proposal: Wave 3 (Batch 3C): Refresh Async Rendering, Async Component Setup, Suspense, and ClientOnly

- **Change ID**: `docs-wave3-async-rendering-suspense`
- **Wave / PR**: `wave-3` (PR 3-3)
- **Affected Behavior Boundaries**: `api`, `contract`, `end-user`

## Why

`async-rendering`, `async-component-setup`, `suspense`, and `client-only` heavily reference private attributes (495 impl leaks such as `_pending_async_template`, `_render`, `_hydrate_node`), 29 `>500`-char requirements, and 30 obsolete PyScript references, obscuring their observable SSR/CSR contracts.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `async-rendering` | 459 / 22 / 54 | 15 | 268 | 2 | 20 | Refresh (`REQ-ASYNCR-*`, `contract`/`end-user`) + `async-rendering-testing` (optional `async-rendering-invariants` if needed) |
| `async-component-setup` | 287 / 11 / 35 | 8 | 152 | 1 | 0 | Refresh (`REQ-ASETUP-*`, `api`/`contract`) + `async-component-setup-testing` |
| `suspense` | 204 / 9 / 28 | 5 | 62 | 0 | 7 | Refresh (`REQ-SUSPENSE-*`, `api`/`end-user`/`contract`) + `suspense-testing` |
| `client-only` | 117 / 7 / 13 | 1 | 13 | 0 | 3 | Refresh (`REQ-CLIENTONLY-*`, `api`/`end-user`) + `client-only-testing` |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only async-rendering async-rendering-testing async-component-setup async-component-setup-testing suspense suspense-testing client-only client-only-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized and verify via `python3 scripts/check-doc-spec-refs.py`.
