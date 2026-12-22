# Design Notes: Wave 3 (Batch 3B): Refresh Template Engine, Components, Composables, and Custom Elements

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Compress the 46 `>500`-char requirements across `template-engine` (22), `components` (9), `composables` (11), and `custom-element-components` (4) by converting multi-axis HTML/directive/lifecycle rules into compact decision tables and splitting Boundary B (`api`) vs Boundary C (`contract`) clauses.
- Replace internal `_active_component_context`, `_transferable_signals`, and private template AST helper references with observable component-setup, hydration, and Element-tree contracts.
- Document `hashlib.md5(component_name)` component ID derivation (`components/_libs.py:480`) purely as verified current behavior without altering the hash algorithm.
