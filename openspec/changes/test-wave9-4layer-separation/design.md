# Design Notes: Wave 9: Physically Separate Tests into 4 Layers (acceptance / invariants / unit / e2e)

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Update `test-execution-paths-invariants` (`INV-TESTPATH-*`) to codify the 4-layer directory layout.
- Classify `runtime/tests/*.test.ts` (8 Vitest files) as Boundary C contract tests.
