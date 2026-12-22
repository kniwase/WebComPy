# Design Notes: Wave 7 (Batch 7B): Refresh Dependency Resolver, PackageKind, Local Cache, Wheel Builder, PWA, and Single-File HTML

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- `package-kind` and `project-local-cache` were reclassified from Wave 1 as genuine CLI/build behavioral specs.
