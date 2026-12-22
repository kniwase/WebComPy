# Design Notes: Wave 1 (Batch 1B): Sync Internal Test Harness Specs to Direct Pyodide & Convert Execution Paths to -invariants

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Harness specs are kept as lightweight `tier-1` `contract` specs (exempt from mandatory 1-to-1 `-testing` specs).
- `test-execution-paths` converts to `test-execution-paths-invariants` (`INV-TESTPATH-*`), ready to incorporate the 4-layer test layout in Wave 9.
