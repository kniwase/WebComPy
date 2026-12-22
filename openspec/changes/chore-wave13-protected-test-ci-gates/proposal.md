# Proposal: Wave 13: Enable Protected-Test Anti-Tampering & 1-to-1 Traceability CI Gates

- **Change ID**: `chore-wave13-protected-test-ci-gates`
- **Wave / PR**: `wave-13` (PR 13-1)
- **Affected Behavior Boundaries**: `contract (CI governance)`

## Why

To prevent AI coding agents from weakening protected BDD/Invariant tests during future feature implementation (Phase 3), CI must mechanically block skips, xfails, `# type: ignore`, private imports, mock assertions, and unapproved edits in protected layers.

## What Changes

_No existing behavior specs directly refactored in this change (see tasks below)._

## Known Issues Addressed

None directly addressed (completes SDD/BDD/TDD foundation).

## Non-goals

- No new framework feature behavior or breaking public API changes.
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
