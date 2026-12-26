## MODIFIED Requirements

### Requirement: Rich class composition verification [TEST-HTMLDSL-005]

- **Traces**: `REQ-HTMLDSL-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `ClassValue` export on `webcompy.elements`, recursive `list`/`tuple`/`dict`, `CssClass` `RenderContext` collection, `None`/`False`/blank omission, deduplication
- **Pass-Criteria**: Static nested `ClassValue` SHALL fold once, duplicates appear once first-seen, `CssClass` registers in `RenderContext`, and reactive `cls` tracks DOM mutations.

#### Scenario: Traced requirement 005 holds

- **WHEN** `ClassValue` is imported from `webcompy.elements` (and checked in `__all__`) and static, `CssClass`, and signal-backed nested `cls` trees mount, hydrate, and toggle
- **THEN** export resolution, `RenderContext` rule collection, static folding, deduplicated token order, and reactive DOM updates SHALL hold
