# Proposal: Wave 12: Introduce Scoped Mutation Testing (mutmut & StrykerJS) for tier-2/tier-3 Calibration

- **Change ID**: `test-wave12-mutation-testing`
- **Wave / PR**: `wave-12` (PR 12-1)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

Line coverage does not verify whether acceptance tests actually reject regressions. Scoped mutation testing (`mutmut` for Python and `StrykerJS` for active TypeScript `runtime/`) provides deterministic calibration at >= 80% Mutation Score.

## What Changes

_No existing behavior specs directly refactored in this change (see tasks below)._

## Known Issues Addressed

None directly addressed (test calibration).

## Non-goals

- No new framework feature behavior or breaking public API changes.
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
