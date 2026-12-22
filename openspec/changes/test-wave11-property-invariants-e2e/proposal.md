# Proposal: Wave 11: Add Hypothesis Property/Oracle Tests, Consolidate Invariants, and Slim Playwright E2E

- **Change ID**: `test-wave11-property-invariants-e2e`
- **Wave / PR**: `wave-11` (PR 11-1)
- **Affected Behavior Boundaries**: `end-user`, `api`, `contract`

## Why

`tier-3` deterministic cores currently have 0 property/stateful oracle tests, while 117 Playwright E2E test files (58 `e2e/core/test_*.py` + 59 `e2e/docs/test_*.py`) carry 22 skip/xfail markers across 11 files (18 serving-mode skips + 4 `CI == "true"` CDN `skipif` markers) and slow CI feedback by testing behaviors replaceable with `webcompy-testing`.

## What Changes

| Spec | Planned Disposition |
| :--- | :--- |
| `docs-e2e` | Update (`REQ-DOCSE2E-*`) via delta spec to reflect E2E tests demoted to `tests/acceptance/api/` and consolidated `e2e/docs/` groups |
| `e2e-testing` | Update (`REQ-E2ETEST-*`) via delta spec to codify mode-specific separation (`prod` vs `static`) without runtime `pytest.skip` |

## Known Issues Addressed

None directly addressed (test coverage, E2E slimming & spec alignment).

## Non-goals

- No new framework feature behavior or breaking public API changes.
- Do not silently fix implementation bugs discovered during verification; document verified current behavior and file a separate GitHub Discussion per `CONTRIBUTING.md`.
- No OpenSpec `schema fork` (keep default `schema: spec-driven`).

## Verification Strategy

- Remove temporary `skip_specs: true` from `.openspec.yaml` before authoring `specs/docs-e2e/spec.md` and `specs/e2e-testing/spec.md` deltas.
- Verify `uv lock --check` after adding `hypothesis`, run `uv run python -m pytest tests/ --tb=short` (with Hypothesis property/oracle suites and `tests/invariants/`), and run `scripts/run-e2e-tests.sh --parallel` with `0` permanent skips.
- Run `npx --no-install openspec validate --all --strict` and `python3 scripts/audit_specs.py --strict --only docs-e2e e2e-testing --check-legacy`.
