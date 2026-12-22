# Design Notes: Wave 2 (Batch 2A): Refresh App, Config, Lifecycle, and Error Handling Specs

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Absorb observable browser/server config API contracts previously duplicated in `config-separation` into `app-config`, `project-config`, and `app`.
