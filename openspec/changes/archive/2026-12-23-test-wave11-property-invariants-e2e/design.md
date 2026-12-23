# Design Notes: Wave 11: Add Hypothesis Property/Oracle Tests, Consolidate Invariants, and Slim Playwright E2E

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Demoting E2E assertions replaceable by `webcompy-testing` FakePorts out of `e2e/docs/` and `e2e/core/` alters the file-per-route / matrix requirements in `docs-e2e/spec.md` and `e2e-testing/spec.md`; therefore this change updates both specs via delta specs (removing temporary `skip_specs: true` before authoring deltas) and updates `scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml` matrices in lockstep.
- Replace runtime `pytest.skip()` calls for `prod`-only / `static`-only E2E checks with dedicated mode-scoped E2E files or parameterized collection filtering per `e2e-testing/spec.md`, and handle CDN `skipif(CI == "true")` markers outside the `0`-skip critical E2E matrix (or via dedicated offline-local fixtures).
