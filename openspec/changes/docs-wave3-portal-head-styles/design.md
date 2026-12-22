# Design Notes: Wave 3 (Batch 3D): Refresh Teleport, Transition, Head VDOM, and Styles & Consolidate Scoped CSS

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Merge `scoped-css-incremental` into `reactive-scoped-style` (`REQ-SCOPEDCSS-*`) and retire `scoped-css-incremental`.
- Cross-reference `css-architecture-invariants` (`INV-CSS-*`) for `@layer` ordering without duplicating invariant text.
