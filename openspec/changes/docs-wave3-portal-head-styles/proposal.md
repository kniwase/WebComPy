# Proposal: Wave 3 (Batch 3D): Refresh Teleport, Transition, Head VDOM, and Styles & Consolidate Scoped CSS

- **Change ID**: `docs-wave3-portal-head-styles`
- **Wave / PR**: `wave-3` (PR 3-4)
- **Affected Behavior Boundaries**: `api`, `end-user`, `contract`

## Why

Portal, head metadata, transition, and styling specs need Boundary A/B/C separation and 1-to-1 `-testing` coverage, `app-styles` and `reactive-scoped-style` still carry placeholder `## Purpose` blocks, and `scoped-css-incremental` is a single-change delta spec that belongs inside `reactive-scoped-style`.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `teleport` | 229 / 11 / 29 | 5 | 3 | 1 | 0 | Refresh (`REQ-TELEPORT-*`, `api`/`end-user`/`contract`) + `teleport-testing` |
| `transition` | 164 / 9 / 20 | 5 | 4 | 0 | 1 | Refresh (`REQ-TRANS-*`, `api`/`end-user`/`contract`) + `transition-testing` |
| `head-vdom` | 105 / 7 / 13 | 1 | 9 | 1 | 1 | Refresh (`REQ-HEAD-*`, `api`/`end-user`/`contract`) + `head-vdom-testing` |
| `app-styles` | 129 / 9 / 16 | 2 | 0 | 1 | 0 | Refresh (`REQ-APPSTYLE-*`, `api`/`end-user`/`contract`) + `app-styles-testing` + fix placeholder `## Purpose` in main spec |
| `reactive-scoped-style` | 169 / 11 / 17 | 1 | 2 | 0 | 0 | Refresh (`REQ-SCOPEDCSS-*`, `api`/`end-user`/`contract`) + `reactive-scoped-style-testing` + fix placeholder `## Purpose` in main spec (absorb `scoped-css-incremental`) |
| `scoped-css-incremental` | 164 / 11 / 22 | 0 | 11 | 0 | 0 | Merge into `reactive-scoped-style` & Retire |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only teleport teleport-testing transition transition-testing head-vdom head-vdom-testing app-styles app-styles-testing reactive-scoped-style reactive-scoped-style-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Run `python3 scripts/check-doc-spec-refs.py` after retiring `scoped-css-incremental` and verify `npx --no-install openspec validate --all --strict` reports zero placeholder `Purpose` warnings on `app-styles` and `reactive-scoped-style`.
