## MODIFIED Requirements

### Requirement: Testing integration verification [TEST-CTX-006]

- **Traces**: `REQ-CTX-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; render_app_html finally cleanup, removed helpers and `webcompy.testing` `ImportError`, override filtering
- **Pass-Criteria**: SHALL hold: helpers dispose contexts in `finally`; removed helpers and `webcompy.testing` raise `ImportError`; overrides filter to declared fields.

#### Scenario: Traced requirement 006 holds

- **WHEN** `render_app_html` renders, generation fails, and removed helpers plus `webcompy.testing` are imported
- **THEN** disposal SHALL occur in both cases and the removed imports SHALL fail with `ImportError`
