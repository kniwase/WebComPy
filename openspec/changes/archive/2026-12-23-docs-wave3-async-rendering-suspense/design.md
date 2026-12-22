# Design Notes: Wave 3 (Batch 3C): Refresh Async Rendering, Async Component Setup, Suspense, and ClientOnly

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Replace the 495 private implementation leaks (`_pending_async_template`, `_render`, `_hydrate_node`, `_node_cache`, `_resolve_async_callback`) across `async-rendering`, `async-component-setup`, `suspense`, and `client-only` with observable lifecycle ordering, SSR fallback emission, hydration adoption/drain sequencing, and `AsyncSchedulerPort` render-task contracts.
- If any permanent cross-module guard (such as strict `is-None` node cache checks or callback execution ordering constraints) cannot be captured cleanly as an observable Boundary B/C requirement, extract it into `async-rendering-invariants` (`INV-ASYNCR-*`) rather than leaving `_symbol` leaks in `{cap}/spec.md`.
