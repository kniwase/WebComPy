## MODIFIED Requirements

### Requirement: dict repeat template verification [TEST-LIST-006]

- **Traces**: `REQ-LIST-006`
- **Tier**: `tier-3`
- **Boundary-Classes**: `api`; two-arg dict template, missing one-arg dict overload, runtime `TypeError`, `key` arg `ValueError`
- **Pass-Criteria**: SHALL hold: dict repeat exposes only `(value, key)`; dynamic 1-arg raises `TypeError`; dict `key` raises `ValueError` naming `key`.

#### Scenario: Traced requirement 006 holds

- **WHEN** dict repeats are type-checked and run with 2-arg, 1-arg, and `key` arguments
- **THEN** every stated pass criterion SHALL hold with exact equality
