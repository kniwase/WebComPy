# Design Notes: Wave 2 (Batch 2B): Consolidate RenderContext & DI Specs and Refresh Plugin System

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Merge `render-context-abc` into `render-context` (`REQ-CTX-*`) and retire `render-context-abc`.
- Merge `di-scope` into `di-injection` (`REQ-DI-*`) and retire `di-scope`.
