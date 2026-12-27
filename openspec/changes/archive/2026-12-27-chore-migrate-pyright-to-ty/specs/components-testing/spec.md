## MODIFIED Requirements

### Requirement: Component invocation typing overload verification [TEST-COMP-037]

- **Traces**: `REQ-COMP-037`
- **Tier**: `tier-1`
- **Boundary-Classes**: positional `TypedDict` and dataclass props valid and invalid, zero-argument call, keyword props call, typed `slots=` and `key=` arguments with wrong types
- **Pass-Criteria**: `ty` SHALL report zero diagnostics on valid fixtures and SHALL report errors on invalid positional props and on wrongly typed `slots=` or `key=` arguments.

#### Scenario: Traced requirement 037 holds

- **WHEN** `ty` runs against positive and negative component invocation fixtures
- **THEN** positive fixtures SHALL pass with zero errors and every negative fixture SHALL trigger a type error
