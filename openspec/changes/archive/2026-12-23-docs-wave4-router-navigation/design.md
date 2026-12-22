# Design Notes: Wave 4 (Batch 4B): Refresh Router, Router Hooks, and Scroll Restoration & Align router-testing

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Split `router-testing/spec.md` cleanly along capability lines so `scripts/audit_specs.py` Check 7 (`testing_trace_1to1`) passes strictly:
  1. Move the two `router-hooks` verification blocks (`Verb-Named Hook Registration Verification`, `Request-Clone Hook Inheritance & Isolation`) into `router-hooks-testing` (`TEST-RHOOKS-*`).
  2. Convert `End-to-End Multi-Module App Routing Flow` to `[TEST-ROUTER-FLOW-001]` (which is exempt from 1-to-1 `REQ` matching via `-FLOW-` tag).
  3. Add 1-to-1 `TEST-ROUTER-<NNN>` entries for every `REQ-ROUTER-<NNN>` in `router`.
  4. Replace legacy `Tier` values (`unit`, `typecheck`, `integration`) with `tier-1` / `tier-2` / `tier-3` and remove internal `_clone_for_request` / `_dirty` symbol references from `-testing` and `{cap}/spec.md`.
- Rewrite the 46 private-symbol leaks in `router` and 3 in `router-hooks` into observable navigation, matching, `SubRouter` resolution, and request-isolation contracts.
