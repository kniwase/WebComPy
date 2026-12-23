# Delta for app-config-testing

## MODIFIED Requirements

### Requirement: bootstrap ports verification [TEST-CONFIG-022]
- **Traces**: `REQ-CONFIG-022`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `WebComPyApp.__init__` leaves ports unprovisioned, while `create_render_context()` provisions browser or server port classes per environment so `inject()` succeeds during root rendering.

#### Scenario: Traced requirement 022 holds
- **WHEN** apps are constructed and render contexts are created under browser and server fakes whose root component injects all four ports
- **THEN** every stated pass criterion SHALL hold with exact value equality
