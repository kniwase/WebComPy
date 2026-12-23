# Delta for app-lifecycle-testing

## MODIFIED Requirements

### Requirement: Custom-element registration before hydration verification [TEST-LIFECYCLE-010]

- **Traces**: `REQ-LIFECYCLE-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: named definitions register before adoption, empty component-store startup skips custom-element registration without failing, and server render uses no browser registry.

#### Scenario: Traced requirement 010 holds

- **WHEN** the contract behavior for custom-element registration before hydration is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality
