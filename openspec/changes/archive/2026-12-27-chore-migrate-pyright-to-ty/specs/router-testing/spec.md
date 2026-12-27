## MODIFIED Requirements

### Requirement: static typing and invariance verification [TEST-ROUTER-031]

- **Traces**: `REQ-ROUTER-031`
- **Tier**: `tier-1`
- **Boundary-Classes**: valid sync/async signatures, typed-route generators, `ComponentContext[None]`, `ComponentContext[int]`, zero-arg function
- **Pass-Criteria**: `ty` SHALL report 0 errors on valid fixtures (ignoring `invalid-type-form` only on `create_typed_route()`) and >=1 error on each invalid fixture.

#### Scenario: Traced requirement 031 holds

- **WHEN** `ty` checks the valid and invalid decorator fixtures
- **THEN** every stated pass criterion SHALL hold with exact value equality
