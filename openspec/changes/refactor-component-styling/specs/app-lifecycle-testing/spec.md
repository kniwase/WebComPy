## MODIFIED Requirements

### Requirement: WebComPyApp forwarding verification [TEST-LIFECYCLE-007]

- **Traces**: `REQ-LIFECYCLE-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; active-context vs no-context forwarded properties, removed `app.style` and `app.scoped_styles` `AttributeError`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: forwarded values match the active context, fallbacks match config, and accessing removed `app.style` or `app.scoped_styles` raises `AttributeError`.

#### Scenario: Traced requirement 007 holds

- **WHEN** the api behavior for webcompyapp forwarding is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality
