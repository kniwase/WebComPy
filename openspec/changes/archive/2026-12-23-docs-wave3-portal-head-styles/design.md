# Design Notes: Wave 3 (Batch 3D): Refresh Teleport, Transition, Head VDOM, and Styles & Consolidate Scoped CSS

> Temporary migration rationale and capability consolidation notes only. Permanent architectural or implementation invariants belong in `{cap}-invariants/spec.md`, not here.

## Consolidation & Migration Decisions

- Merge `scoped-css-incremental` into `reactive-scoped-style` (`REQ-SCOPEDCSS-*`) and retire `scoped-css-incremental` (updating `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`).
- Cross-reference `css-architecture-invariants` (`INV-CSSARCH-*`) for `@layer` ordering without duplicating invariant text.
- Because `openspec` ignores `## Purpose` in delta specs for existing capabilities, edit the main `## Purpose` sections of `openspec/specs/app-styles/spec.md` and `openspec/specs/reactive-scoped-style/spec.md` directly during `T2` so `openspec validate --all --strict` reports zero placeholder warnings.
- Tag internal bridge contracts explicitly as `contract` (`teleport` SSR block emission / marker consumption, `head-vdom` SSR head/scoped-styles split, `app-styles` `#wc-pre-paint` JSON manifest).
