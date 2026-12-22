# Proposal: Wave 9: Physically Separate Tests into 4 Layers (acceptance / invariants / unit / e2e)

- **Change ID**: `test-wave9-4layer-separation`
- **Wave / PR**: `wave-9` (PR 9-1)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

304 flat `test_*.py` files currently coexist directly under `tests/`, mixing public contract checks with private-helper tests and 30 files still mentioning PyScript. Physically separating `tests/acceptance/api/`, `tests/acceptance/contracts/`, `tests/invariants/`, and `tests/unit/` establishes clear protection boundaries.

## What Changes

_No existing behavior specs directly refactored in this change (see tasks below)._

## Known Issues Addressed

None directly addressed (test restructuring only).

## Non-goals

- No new framework feature behavior or breaking public API changes.
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
