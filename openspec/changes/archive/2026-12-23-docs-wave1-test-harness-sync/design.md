# Design Notes: Wave 1 (Batch 1B): Sync Internal Test Harness Specs to Direct Pyodide & Convert Execution Paths to -invariants

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Harness specs (`e2e-testing`, `browser-test-harness`, `browser-dualrun`, `browser-probes`) are kept as lightweight `tier-1` `contract` specs (exempt from mandatory 1-to-1 `-testing` specs per `openspec/config.yaml` and `scripts/audit_specs.py`, where `e2e-testing` is explicitly exempted from `-testing` suffix classification).
- `test-execution-paths` converts to `test-execution-paths-invariants` (`INV-TESTPATH-*`) and retires the un-suffixed `test-execution-paths` capability (`retire_capabilities: true`), ready to incorporate the 4-layer test layout in Wave 9.
- `browser-probes` prose (`"seven contract areas"`) is reconciled with the 9 contract areas already listed in its Requirement body (including Blob URL and IndexedDB probes).
