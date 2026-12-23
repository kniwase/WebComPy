# Delta for composables-testing

## REMOVED Requirements

### Requirement: use_router DI access verification [TEST-COMPOSABLE-012]
**Reason**: Paired `REQ-COMPOSABLE-012` retired as duplicate of `REQ-ROUTER-023`.
**Migration**: Covered by `TEST-ROUTER-023` in `openspec/specs/router-testing/spec.md`.

## MODIFIED Requirements

### Requirement: use_theme pair verification [TEST-COMPOSABLE-014]
- **Traces**: `REQ-COMPOSABLE-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the pair reflects the manager theme, `set`, `toggle`, and `cycle` update signal and the reactive `:root` `color-scheme` style rule without setting `data-theme`, and a missing manager raises `LookupError`.

#### Scenario: Traced requirement 014 holds
- **WHEN** `use_theme` runs against a fake manager, each controller method is invoked, and the manager is absent
- **THEN** signal values, the dynamic `:root` `color-scheme` style rule, absence of `data-theme`, and the `LookupError` SHALL match expectations exactly
