# Design: Core / DOM / State / Router Spec Remediation (PR 14-3)

## Authoring Rules Applied

1. **ID Preservation**: Retired IDs (`REQ-APP-010..012`, `REQ-PROJCFG-005`, `REQ-COMPOSABLE-012`, `REQ-ASYNCR-017`, `REQ-ROUTER-019, 021, 022`, `REQ-REACT-010, 013`) and their paired `TEST-*` IDs are left as gaps—never renumbered or reused. New port contracts (`TransitionPort`, `MediaQueryPort`) receive trailing IDs `REQ-PORT-038`, `REQ-PORT-039` and `TEST-PORT-038`, `TEST-PORT-039`.
2. **Delta Style**: Requirements whose scenario headings stay intact use `## MODIFIED Requirements`; requirements whose scenario headings change or are retired use `## REMOVED Requirements` (plus `## ADDED Requirements` with an updated prose title when replaced under the same ID).
3. **Direct `## Purpose` Updates**: Because OpenSpec ignores `## Purpose` in deltas for existing capabilities, the 10 stale `## Purpose` blocks are updated directly in `openspec/specs/{cap}/spec.md` during Stage 1.
4. **Canonical Ownership for Deduplication**:
   - `WebComPyAppConfig` / `WebComPyBuildConfig` selector, constructor keywords, and module derivation belong to `app-config` (`REQ-CONFIG-001, 004, 006, 007, 009`), retiring duplicates in `app` (`REQ-APP-010..012`) and `project-config` (`REQ-PROJCFG-005`).
   - `use_router()` belongs to `router` (`REQ-ROUTER-023`), retiring duplicate `REQ-COMPOSABLE-012`.
   - `CallbackConsumerNode` / `SignalReceivable` invariants belong to `reactive-invariants` (`INV-REACT-001`) and `REQ-REACT-001..009, 011, 012`, retiring `REQ-REACT-010, 013`.
   - `pytest-asyncio` strict-mode rules now live in `INV-TESTPATH-010`, retiring `REQ-ASYNCR-017`.
