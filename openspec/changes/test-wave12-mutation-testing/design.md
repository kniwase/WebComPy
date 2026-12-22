# Design Notes: Wave 12: Introduce Scoped Mutation Testing (mutmut & StrykerJS) for tier-2/tier-3 Calibration

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Scope strictly to deterministic `tier-2`/`tier-3` modules + `tests/acceptance/` and `runtime/tests/`; exclude Playwright E2E.
- Run on Calibration / weekly Nightly / pre-release (not every PR).
