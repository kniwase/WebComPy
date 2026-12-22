# Proposal: Wave 3 (Batch 3D): Refresh Teleport, Transition, Head VDOM, and Styles & Consolidate Scoped CSS

- **Change ID**: `docs-wave3-portal-head-styles`
- **Wave / PR**: `wave-3` (PR 3-4)
- **Affected Behavior Boundaries**: `api`, `end-user`, `contract`

## Why

Portal, head metadata, transition, and styling specs need Boundary A/B separation and 1-to-1 `-testing` coverage, while `scoped-css-incremental` is a single-change delta spec that should be folded into `reactive-scoped-style`.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `teleport` | 229 / 11 / 29 | 0 | 0 | 0 | 0 | Refresh (`REQ-TELEPORT-*`, `api`/`end-user`) + `teleport-testing` |
| `transition` | 164 / 9 / 20 | 0 | 0 | 0 | 0 | Refresh (`REQ-TRANS-*`, `api`/`end-user`) + `transition-testing` |
| `head-vdom` | 105 / 7 / 13 | 0 | 0 | 0 | 0 | Refresh (`REQ-HEAD-*`, `api`/`end-user`) + `head-vdom-testing` |
| `app-styles` | 129 / 9 / 16 | 0 | 0 | 0 | 0 | Refresh (`REQ-APPSTYLE-*`, `api`/`end-user`) + `app-styles-testing` |
| `reactive-scoped-style` | 169 / 11 / 17 | 0 | 0 | 0 | 0 | Refresh (`REQ-SCOPEDCSS-*`, `api`/`end-user`) + `reactive-scoped-style-testing` (absorb `scoped-css-incremental`) |
| `scoped-css-incremental` | 164 / 11 / 22 | 0 | 0 | 0 | 0 | Merge into `reactive-scoped-style` & Retire |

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
