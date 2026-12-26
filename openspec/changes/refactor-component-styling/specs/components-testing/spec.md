## ADDED Requirements

### Requirement: display keyword verification [TEST-COMP-038]

- **Traces**: `REQ-COMP-038`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid `display="block"` `@layer app` class SSR/runtime parity without `webcompy-cid-*`, invalid `display` error listing valid values, author `cls` override
- **Pass-Criteria**: SHALL hold: `display="block"` emits a deterministic `@layer app` rule setting `display: block;` identically in SSR and runtime output with zero `webcompy-cid-*` attributes.

#### Scenario: Traced requirement 038 holds

- **WHEN** components are defined with a valid display, an invalid display, and a valid display plus author `cls` style
- **THEN** every stated pass criterion SHALL hold with exact CSS text, exception content, and computed display value
- **AND** `display="bolck"` raises `WebComPyComponentException` listing all valid values, and an author `cls` flex rule computes to `display: flex`.

## REMOVED Requirements

### Requirement: display keyword verification [TEST-COMP-029]
**Reason**: Retired with `REQ-COMP-029` when migrating wrapper display rules to `webcompy.css`.
**Migration**: Replaced by `TEST-COMP-038`.

### Requirement: scoped CSS isolation and ID derivation verification [TEST-COMP-004]
**Reason**: Retired with `REQ-COMP-004`.
**Migration**: Covered by `TEST-CSSSTYLE-001` and `TEST-CSSSTYLE-003`.

### Requirement: nested scoped style structure verification [TEST-COMP-005]
**Reason**: Retired with `REQ-COMP-005`.
**Migration**: Covered by `TEST-CSSSTYLE-003`.

### Requirement: nested scoped style type safety verification [TEST-COMP-006]
**Reason**: Retired with `REQ-COMP-006`.
**Migration**: Covered by `TEST-CSSSTYLE-003`.

### Requirement: at-rule and pseudo-selector breadth verification [TEST-COMP-007]
**Reason**: Retired with `REQ-COMP-007`.
**Migration**: Covered by `TEST-CSSSTYLE-002` and `TEST-CSSSTYLE-003`.

### Requirement: runtime scoped style injection verification [TEST-COMP-008]
**Reason**: Retired with `REQ-COMP-008`.
**Migration**: Covered by `TEST-CSSSTYLE-007`.

### Requirement: scoped_styles mapping verification [TEST-COMP-009]
**Reason**: Retired with `REQ-COMP-009`.
**Migration**: Covered by `TEST-CSSSTYLE-007`.

### Requirement: layer wrapping verification [TEST-COMP-019]
**Reason**: Retired with `REQ-COMP-019`.
**Migration**: Covered by `INV-CSSARCH-008`.

### Requirement: reactive scoped style registration verification [TEST-COMP-020]
**Reason**: Retired with `REQ-COMP-020`.
**Migration**: Covered by `TEST-CSSSTYLE-008`.

### Requirement: reactive style tracking verification [TEST-COMP-021]
**Reason**: Retired with `REQ-COMP-021`.
**Migration**: Covered by `TEST-CSSSTYLE-007`.

### Requirement: depth-aware selector scoping verification [TEST-COMP-023]
**Reason**: Retired with `REQ-COMP-023`.
**Migration**: Covered by `TEST-CSSSTYLE-003`.

### Requirement: pseudo-element cid insertion verification [TEST-COMP-024]
**Reason**: Retired with `REQ-COMP-024`.
**Migration**: Covered by `TEST-CSSSTYLE-003`.

### Requirement: declaration-body at-rule verification [TEST-COMP-025]
**Reason**: Retired with `REQ-COMP-025`.
**Migration**: Covered by `TEST-CSSSTYLE-004` and `TEST-CSSSTYLE-005`.

### Requirement: nesting parent rejection verification [TEST-COMP-026]
**Reason**: Retired with `REQ-COMP-026`.
**Migration**: `&` nesting is verified by `TEST-CSSSTYLE-003`.

### Requirement: host selector verification [TEST-COMP-033]
**Reason**: Retired with `REQ-COMP-033`.
**Migration**: Host wrapper styling is verified by `TEST-CSSSTYLE-006`.
