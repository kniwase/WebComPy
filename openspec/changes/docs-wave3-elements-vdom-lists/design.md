# Design Notes: Wave 3 (Batch 3A): Refresh Elements, Virtual DOM, and List Reconciliation & Consolidate Fragmented DOM Specs

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Merge `element-preserve-children` and `nested-dynamic-element` into `elements` (`REQ-ELEM-*`) and retire both.
- Merge `dict-repeat-overload` into `list-reconciliation` (`REQ-LIST-*`) and retire it.
