# Design Notes: Wave 7 (Batch 7A): Refresh CLI, Inspect, Prebuild, Lockfile, and Loading Screen Specs

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Merge `inspect-pyexec` into `inspect-cli` (`REQ-INSPECT-*`) and retire `inspect-pyexec`.
- Refresh `loading-screen` as an active Direct Pyodide + `#wc-pre-paint` spec (Sunset bucket abolished in `v0.0.20`).
