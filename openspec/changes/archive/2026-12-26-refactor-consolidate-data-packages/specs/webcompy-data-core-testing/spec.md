## ADDED Requirements

### Requirement: webcompy.data.testing doubles verification [TEST-DATA-010]

- **Traces**: `REQ-DATA-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `FakeQueryClient`, `FakeDataSource`, `RecordedCall` imports from `webcompy.data.testing`, call recording under `TestRenderer`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `FakeQueryClient` and `FakeDataSource` resolve seeded handlers in memory without launching workers and `RecordedCall` captures every invoked call under `TestRenderer`.

#### Scenario: Traced requirement 010 holds

- **WHEN** unit tests exercise `FakeQueryClient`, `FakeDataSource`, and `RecordedCall` imported from `webcompy.data.testing` under `TestRenderer`
- **THEN** every stated pass criterion SHALL hold without launching any worker

## REMOVED Requirements

### Requirement: webcompy_data.testing doubles verification [TEST-DATA-009]
**Reason**: Replaced by `TEST-DATA-010` after consolidating `webcompy-data` into `webcompy.data`.
**Migration**: Update test imports to `webcompy.data.testing`.
