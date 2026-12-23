# Proposal: Wave 4 (Batch 4B): Refresh Router, Router Hooks, and Scroll Restoration & Align router-testing

- **Change ID**: `docs-wave4-router-navigation`
- **Wave / PR**: `wave-4` (PR 4-2)
- **Affected Behavior Boundaries**: `api`, `end-user`, `contract`

## Why

`router` and `router-hooks` were redesigned with SubRouter dual APIs in `v0.0.20` and already have a partial `router-testing` spec. However, `router` and `router-hooks` carry 49 private symbol leaks and 22 `>500`-char requirements, and `router-testing` currently contains 2 `router-hooks` requirements (which would fail Check 7 `orphan_test` once `router-hooks-testing` is added), lacks ~27 `TEST-ROUTER-*` entries for 1-to-1 parity, uses non-standard `Tier` labels (`unit`/`typecheck`/`integration`), and contains 4 vague words.

## What Changes

| Spec | Lines / Reqs / Scens | >500 | Impl Leaks | Vague | Legacy | Planned Disposition |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `router` | 590 / 37 / 88 | 17 | 46 | 4 | 1 | Refresh (`REQ-ROUTER-*`, `api`/`end-user`/`contract`, `tier-3`) |
| `router-hooks` | 178 / 13 / 21 | 5 | 3 | 0 | 0 | Refresh (`REQ-RHOOKS-*`, `api`/`contract`) + `router-hooks-testing` (`TEST-RHOOKS-*`) |
| `router-testing` | 163 / 13 / 13 | 0 | 0 | 4 | 0 | Migrate 2 `router-hooks` cases to `router-hooks-testing`; convert flow to `[TEST-ROUTER-FLOW-001]`; expand `TEST-ROUTER-*` to 1-to-1 parity with `router`; normalize `Tier` to `tier-1`/`tier-2`/`tier-3`; strip 4 vague words & private refs |
| `scroll-restoration` | 71 / 2 / 10 | 2 | 0 | 2 | 1 | Refresh (`REQ-SCROLL-*`, `end-user`/`api`/`contract`) + `scroll-restoration-testing` |

## Known Issues Addressed

None directly addressed (spec-refresh only).

## Non-goals

- **No production code changes** (`packages/` and `runtime/src/` MUST remain untouched).
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).
- Do not refactor or move test files (deferred to Waves 9-13).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/` deltas and run `npx --no-install openspec validate --changes`.
- Run `python3 scripts/audit_specs.py --strict --only router router-testing router-hooks router-hooks-testing scroll-restoration scroll-restoration-testing --check-legacy` and `python3 scripts/audit_specs.py --strict --checks 1`.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized and verify via `python3 scripts/check-doc-spec-refs.py`.
