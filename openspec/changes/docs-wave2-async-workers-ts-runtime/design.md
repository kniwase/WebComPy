# Design Notes: Wave 2 (Batch 2D): Refresh Async, Scheduler, Web Workers, and TS Runtime Specs

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- `ts-runtime` retains its explicit standalone `<script type="py">` fallback requirement as the sole permitted legacy-tag exception.
