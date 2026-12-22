# Design Notes: Wave 13: Enable Protected-Test Anti-Tampering & 1-to-1 Traceability CI Gates

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- **Protected-test edit approval contract**: Edits to protected test layers (`tests/acceptance/`, `tests/invariants/`, `runtime/tests/`) are permitted in a PR **only** when either:
  1. `openspec/specs/` (matching `{cap}/spec.md` or `{cap}-testing/spec.md` / `{cap}-invariants/spec.md`) is co-modified in the same PR diff (spec-first contract update), **or**
  2. The PR carries an explicit maintainer-applied `approved-protected-test-edit` label (or CODEOWNERS review approval) for pure test-quality strengthening without weakening assertions.
- **CI `detect-scope` & blind-spot fixes**: Update `.github/workflows/ci.yml` `detect-scope` so PRs touching **only** `runtime/tests/` or **only** `openspec/specs/*-testing/` still trigger the protected-test anti-tampering, traceability, and diff-guard checks (instead of skipping `lint` / `test`).
- **Standardized `TEST-<DOMAIN>-<NNN>` tag syntax & tier coverage**:
  - Python (`tests/acceptance/`, plus `tier-2` `tests/browser/` and `tier-1` `e2e/` where a `-testing` spec maps a requirement to browser/E2E tiers): `@pytest.mark.spec("TEST-<DOMAIN>-<NNN>")` (registered in `pyproject.toml` `[tool.pytest.ini_options].markers`).
  - TypeScript (`runtime/tests/*.test.ts`): `// @spec TEST-TSRT-<NNN>` comment or `[TEST-TSRT-<NNN>]` test/describe title tag parsed deterministically by the traceability script.
- **Cross-runtime anti-tampering scope**: `scripts/check_protected_tests.py` enforces rules across **both** Python (`tests/acceptance/`, `tests/invariants/`: no `skip`, `skipif`, `xfail`, `# type: ignore`, private `_` imports/attrs, or `.assert_called*`) and TypeScript (`runtime/tests/`: no `.skip`, `.todo`, `@ts-ignore`, `@ts-expect-error`, or uncontracted private bridge access).
