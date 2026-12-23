# Delta for reactive-scoped-style-testing

## MODIFIED Requirements

### Requirement: scoped_styles surface verification [TEST-SCOPEDCSS-014]

- **Traces**: `REQ-SCOPEDCSS-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `scoped_styles` keys are component ids ordered by sorted component name with no entry for unstyled components, and a test-ASGI GET response body contains `data-webcompy-cid="` plus the `*[hidden]` utility rule.

#### Scenario: Traced requirement 014 holds

- **WHEN** `scoped_styles` is read and the test ASGI app serves a styled page
- **THEN** key order by sorted component name, exclusions, and both response markers SHALL hold exactly
