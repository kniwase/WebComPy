# Proposal: Wave 4 (Batch 4B): Refresh Router, Router Hooks, and Scroll Restoration & Align router-testing

- **Change ID**: `docs-wave4-router-navigation`
- **Wave / PR**: `wave-4` (PR 4-2)
- **Affected Behavior Boundaries**: `api`, `end-user`, `contract`

## Why

`router` and `router-hooks` were redesigned with SubRouter dual APIs in `v0.0.20` and already have a reference `router-testing` spec. Aligning all IDs (`REQ-ROUTER-*` ↔ `TEST-ROUTER-*`), stripping 4 vague words from `router-testing`, and refreshing `scroll-restoration` completes routing verification.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `router` | 590 / 37 / 88 | 0 | 0 | 0 | 0 | Refresh (`REQ-ROUTER-*`, `api`/`end-user`/`contract`, `tier-3`) |
| `router-hooks` | 178 / 13 / 21 | 0 | 0 | 0 | 0 | Refresh (`REQ-RHOOKS-*`, `api`) + `router-hooks-testing` |
| `router-testing` | 163 / 13 / 13 | 0 | 0 | 0 | 0 | Align strict 1-to-1 `TEST-ROUTER-*` IDs with `router` & strip 4 vague words |
| `scroll-restoration` | 71 / 2 / 10 | 0 | 0 | 0 | 0 | Refresh (`REQ-SCROLL-*`, `end-user`/`api`) + `scroll-restoration-testing` |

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
