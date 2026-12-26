## MODIFIED Requirements

### Requirement: ConnectorRegistry resolution verification [TEST-DATASRV-003]

- **Traces**: `REQ-DATASRV-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; built-in `sqlite`/`dbapi`/`async_client`, `register_connector()`, fake `webcompy_server.data.connectors` entry point, no eager driver imports
- **Pass-Criteria**: The traced behavior SHALL hold exactly: built-in, registered, and `webcompy_server.data.connectors` entry-point connectors resolve lazily without importing unrelated drivers.

#### Scenario: Traced requirement 003 holds

- **WHEN** `ConnectorRegistry` resolves built-in, registered, and fake entry-point connectors under `webcompy_server.data.connectors`
- **THEN** every stated pass criterion SHALL hold with exact equality

## ADDED Requirements

### Requirement: webcompy_server.data.testing doubles verification [TEST-DATASRV-010]

- **Traces**: `REQ-DATASRV-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `create_test_data_plugin` ignoring ambient files/env, `FakeConnection` `RecordedCall` log, `InMemorySQLiteConnection` `:memory:` queries imported from `webcompy_server.data.testing`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `create_test_data_plugin()` ignores ambient TOML/env defaults, `FakeConnection` records `RecordedCall` entries, and `InMemorySQLiteConnection` executes `:memory:` queries.

#### Scenario: Traced requirement 010 holds

- **WHEN** `create_test_data_plugin`, `FakeConnection`, and `InMemorySQLiteConnection` imported from `webcompy_server.data.testing` run in tests
- **THEN** ambient isolation, `RecordedCall` logs, and `:memory:` results SHALL hold with exact equality

## REMOVED Requirements

### Requirement: webcompy_data_server.testing doubles verification [TEST-DATASRV-009]
**Reason**: Replaced by `TEST-DATASRV-010` after consolidating `webcompy-data-server` into `webcompy_server.data`.
**Migration**: Update test imports to `webcompy_server.data.testing`.
