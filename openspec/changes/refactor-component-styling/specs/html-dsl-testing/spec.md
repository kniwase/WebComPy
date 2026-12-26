## MODIFIED Requirements

### Requirement: Rich class composition verification [TEST-HTMLDSL-005]

- **Traces**: `REQ-HTMLDSL-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; recursive `list`/`tuple`/`dict`, `CssClass` token merging, `None`/`False`/blank omission, empty `class` omission, deduplication, reactive DOM updates
- **Pass-Criteria**: Static nested `ClassValue` SHALL fold once with zero signal edges, duplicates appear once first-seen, all-empty inputs omit `class`, and reactive `cls` tracks DOM mutations.

#### Scenario: Traced requirement 005 holds

- **WHEN** static, `CssClass`, all-empty, and signal-backed nested `cls` trees mount, hydrate, and toggle
- **THEN** static folding, deduplicated token order, empty `class` omission, and reactive DOM updates SHALL hold
