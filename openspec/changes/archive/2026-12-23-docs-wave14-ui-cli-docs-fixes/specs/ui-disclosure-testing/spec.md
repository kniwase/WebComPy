# Delta for ui-disclosure-testing

## MODIFIED Requirements

### Requirement: headless/themed pair verification [TEST-UIDISC-009]
- **Traces**: `REQ-UIDISC-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each of the eight names resolves in `webcompy.ui.headless` and `webcompy.ui.components`, top-level `webcompy.ui` exports equal the themed `webcompy.ui.components` exports (and exclude headless symbols), and the primitives stylesheet contains a rule marker for every family component.

#### Scenario: Traced requirement 009 holds
- **WHEN** the `webcompy.ui`, `webcompy.ui.components`, and `webcompy.ui.headless` import paths are resolved and the primitives stylesheet text is inspected
- **THEN** every stated pass criterion SHALL hold with exact identity and marker-presence equality
