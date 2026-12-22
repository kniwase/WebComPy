# Design Notes: Wave 2 (Batch 2C): Refresh Port Abstraction, Provisioning, Resource Port, and Browser API Specs

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Compress the 15 `>500`-char requirements in `port-abstraction` (35 reqs total) by separating per-port ABC contracts cleanly and moving multi-axis port provisioning/capability matrices into compact tables.
- Rewrite private internal references in `port-provisioning` (47 leaks) and `browser-api` (23 leaks, e.g., private `_raw` helpers) into observable Boundary B/C contracts (DI port resolution, 3-value `ENVIRONMENT`, `is_live_client()`, and lazy `window` proxy semantics).
- Keep `BrowserHistoryPort.__del__` `popstate` cleanup (`ports/_browser/_history.py:124-127`) documented as verified current behavior until a dedicated lifecycle cleanup change addresses it.
