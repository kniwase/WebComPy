## MODIFIED Requirements

### Requirement: theme config verification [TEST-CONFIG-023]

- **Traces**: `REQ-CONFIG-023`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; partial dict defaults, invalid value/unknown key `ValueError`, wrong-type `TypeError`, `persist=False` no-cookie toggle, zero `data-theme`
- **Pass-Criteria**: SHALL fill `default="system"`, `persist=True`, `preset="default"`, `density="comfortable"`; raise `ValueError`/`TypeError` on bad values/keys/types; skip cookie on `persist=False`.

#### Scenario: Traced requirement 023 holds

- **WHEN** partial, preset/density, invalid, unknown-key, and wrong-type theme configs are constructed and a toggle runs under both persist values with a fake cookie store
- **THEN** every stated pass criterion SHALL hold with exact value equality and exception types
