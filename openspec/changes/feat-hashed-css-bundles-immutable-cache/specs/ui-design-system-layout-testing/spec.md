## MODIFIED Requirements

### Requirement: layout.css cascade layer placement verification [TEST-UILAYOUT-001]

- **Traces**: `REQ-UILAYOUT-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; bundled `@layer layout` order, no standalone `layout.css`, single-file inlining, `prose.<hash>.css` default-on/opt-out
- **Pass-Criteria**: SHALL hold: `index.<hash>.css` places `@layer layout` between `@layer tokens` and `@layer components`; no `/_webcompy-ui/layout.css` emitted; `prose.<hash>.css` toggles via `use_prose_style`.

#### Scenario: Traced requirement 001 holds

- **WHEN** bundled CSS, SSG output, and single-file HTML are inspected under `use_prose_style=True` and `False`
- **THEN** `@layer layout` placement, absence of standalone `/_webcompy-ui/layout.css`, single-file inlining, and separate `prose.<hash>.css` behavior SHALL hold
