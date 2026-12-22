# Proposal: Wave 13: Enable Protected-Test Anti-Tampering & 1-to-1 Traceability CI Gates

- **Change ID**: `chore-wave13-protected-test-ci-gates`
- **Wave / PR**: `wave-13` (PR 13-1)
- **Affected Behavior Boundaries**: `contract (CI governance)`

## Why

To prevent AI coding agents from weakening protected BDD/Invariant tests (`tests/acceptance/`, `tests/invariants/`, `runtime/tests/`) during future feature implementation (Phase 3), CI must mechanically block skips, xfails, `# type: ignore` / `@ts-ignore` / `@ts-expect-error`, private imports, mock assertions, missing `TEST-*` traceability, and unapproved edits in protected layers.

## What Changes

_No existing behavior specs directly refactored in this change (see tasks below)._

## Known Issues Addressed

None directly addressed (completes SDD/BDD/TDD foundation).

## Non-goals

- No new framework feature behavior or breaking public API changes.
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).

## Verification Strategy

- Run `python3 scripts/check_protected_tests.py` (covering `tests/acceptance/`, `tests/invariants/`, and `runtime/tests/`) and the 1-to-1 `TEST-*` traceability checker across `openspec/specs/*-testing/spec.md`, `tests/acceptance/`, `runtime/tests/`, `tests/browser/`, and `e2e/`.
- Verify `.github/workflows/ci.yml` `detect-scope` and gate jobs trigger properly on `runtime/tests/`-only and `openspec/specs/*-testing/`-only diffs, as well as blocking unapproved protected-test edits.
- Verify full CI green across `openspec`, `openspec-check`, `lint`, `typecheck`, `runtime-check`, `test`, `browser-tests`, `e2e-matrix`, `check_protected_tests.py`, and `audit_specs.py --strict --check-legacy`.
