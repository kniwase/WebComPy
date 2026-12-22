# Design Notes: Wave 3 (Batch 3A): Refresh Elements, Virtual DOM, and List Reconciliation & Consolidate Fragmented DOM Specs

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Merge `element-preserve-children` and `nested-dynamic-element` into `elements` (`REQ-ELEM-*`) and retire both (updating `.agents/skills/webcompy-browser-development/SKILL.md:35`, `openspec/SPEC_INDEX.md`, and `.agents/skills/webcompy-review/SKILL.md`).
- Merge `dict-repeat-overload` into `list-reconciliation` (`REQ-LIST-*`) and retire it.
- Rewrite the 355 private internal leaks (`_render`, `_refresh`, `_hydrate_node`, `_node_idx`, `_preserve_children`, `_last_mutation`, etc.) into observable Boundary A/B/C contracts (rendered DOM/HTML output, hydration adoption/mismatch behavior, key-preserving DOM reuse, and `DOMPort` calls), extracting an `elements-invariants` spec only if any permanent cross-module guard cannot be expressed as an observable contract.
