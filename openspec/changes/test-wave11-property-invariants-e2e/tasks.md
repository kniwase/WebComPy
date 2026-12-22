# Tasks: Wave 11: Add Hypothesis Property/Oracle Tests, Consolidate Invariants, and Slim Playwright E2E

- [ ] 1. Add `hypothesis` to dev dependencies and write Property / Stateful Oracle tests for `tier-3` cores (Signal graph, list reconciliation, Router matching, WCPB/Transfer Codec).
- [ ] 2. Consolidate structural/governance tests into `tests/invariants/` mapped to all `-invariants` specs (`INV-*`).
- [ ] 3. Demote E2E tests replaceable by `webcompy-testing` FakePorts from `e2e/core/` and `e2e/docs/` into `tests/acceptance/api/`, keeping Playwright E2E focused on minimal critical paths with 0 permanent skips.
- [ ] 4. Verify `uv run python -m pytest tests/` and `scripts/run-e2e-tests.sh` pass cleanly.
