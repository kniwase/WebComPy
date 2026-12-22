# Proposal: Wave 10: Decouple Acceptance Tests from Private Internals and Wire 1-to-1 TEST-* Traceability

- **Change ID**: `test-wave10-acceptance-decoupling`
- **Wave / PR**: `wave-10` (PR 10-1)
- **Affected Behavior Boundaries**: `api`, `contract`

## Why

Existing tests rely on 2,217 private imports, 4,898 private attribute accesses, 665 mock/patch assertions, and 464 `sleep` calls, causing brittle refactors and 0% traceability to `{cap}-testing` `TEST-*` IDs.

## What Changes

_No existing behavior specs directly refactored in this change (see tasks below)._

## Known Issues Addressed

None directly addressed (test refactoring only).

## Non-goals

- No new framework feature behavior or breaking public API changes.
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Issue.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).

## Verification Strategy

- Run `npx --no-install openspec validate --changes` before apply/archive.
- Run `python3 scripts/audit_specs.py --strict --checks 1` and targeted `--only <specs> --check-legacy` checks on all touched specs.
- Keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` synchronized with all added, merged, or retired capabilities.
