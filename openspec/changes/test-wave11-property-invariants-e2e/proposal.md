# Proposal: Wave 11: Add Hypothesis Property/Oracle Tests, Consolidate Invariants, and Slim Playwright E2E

- **Change ID**: `test-wave11-property-invariants-e2e`
- **Wave / PR**: `wave-11` (PR 11-1)
- **Affected Behavior Boundaries**: `end-user`, `api`, `contract`

## Why

`tier-3` deterministic cores currently have 0 property/stateful oracle tests, while 117 Playwright E2E files (58 core + 59 docs) carry 27 skips and slow CI feedback by testing behaviors replaceable with `webcompy-testing`.

## What Changes

_No existing behavior specs directly refactored in this change (see tasks below)._

## Known Issues Addressed

None directly addressed (test coverage & E2E slimming).

## Non-goals

- No new framework feature behavior or breaking public API changes.
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
