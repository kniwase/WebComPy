# Delta for list-reconciliation-testing

## MODIFIED Requirements

### Requirement: dict repeat template verification [TEST-LIST-006]

- **Traces**: `REQ-LIST-006`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: dict repeat with a two-argument `(value, key)` template SHALL pass `(value, key)` sequences; dict repeat with a one-argument `(value)` template SHALL raise `TypeError` at runtime; passing `key` with a dict sequence SHALL raise `ValueError` naming `key`.

#### Scenario: Traced requirement 006 holds
- **WHEN** dict repeats run with a value-key template, with a one-arg template, and with `key` supplied on a dict
- **THEN** `(value, key)` invocation, `TypeError` on 1-arg runtime execution, and `ValueError` naming `key` SHALL hold with exact equality
