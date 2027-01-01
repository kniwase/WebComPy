## MODIFIED Requirements

### Requirement: browser-relevant fields verification [TEST-CONFIG-003]

- **Traces**: `REQ-CONFIG-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; browser-only field set, `use_prose_style` default/TypeError, excluded build fields, server-import isolation
- **Pass-Criteria**: SHALL hold: field set matches REQ-CONFIG-003 (`use_prose_style=True`); non-bool raises `TypeError`; build/worker/secret fields absent; no server modules imported.

#### Scenario: Traced requirement 003 holds

- **WHEN** a fresh interpreter imports `WebComPyAppConfig` from `webcompy.app`, inspects defaults, and passes a non-boolean `use_prose_style`
- **THEN** every stated pass criterion SHALL hold with exact value equality
