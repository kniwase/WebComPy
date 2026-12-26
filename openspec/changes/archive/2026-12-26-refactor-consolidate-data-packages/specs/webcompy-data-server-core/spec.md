## MODIFIED Requirements

### Requirement: SecretValue masking and DSN/error redaction prevent credential leakage [REQ-DATASRV-002]

- **Boundary**: `api`

`webcompy_server.data` SHALL export `SecretValue`, `is_secret_field()`, `redact_dsn()`, and `sanitize_error_message()`. `SecretValue` SHALL return `***` from `str()`/`format()`, `SecretValue('***')` from `repr()`, raise `TypeError` from `json.dumps()` and `hash()`, use constant-time equality, and expose raw values only via `get_secret_value()`.

#### Scenario: [API] SecretValue masking, constant-time equality, and DSN redaction

- **WHEN** `SecretValue("s3cr3t")`, `redact_dsn()`, `sanitize_error_message()`, and `is_secret_field()` run
- **THEN** outputs SHALL never contain `"s3cr3t"` and `json.dumps()` / `hash()` on `SecretValue` SHALL raise `TypeError`

### Requirement: ConnectorRegistry resolves builtin and entry_points connector types lazily [REQ-DATASRV-003]

- **Boundary**: `contract`

`ConnectorRegistry`, `get_default_registry()`, `register_connector()`, and `CONNECTOR_ENTRY_POINT_GROUP` (`"webcompy_server.data.connectors"`) SHALL lazily provide `sqlite`, `dbapi`, and `async_client` connectors and resolve custom registered or entry-point connector classes without importing unused third-party drivers.

#### Scenario: [Contract] Entry-point connector and builtin resolution

- **WHEN** `ConnectorRegistry` resolves built-in `"sqlite"`/`"dbapi"`/`"async_client"` or an `entry_points` connector `"clickhouse"` under `"webcompy_server.data.connectors"`
- **THEN** the matching connector class SHALL instantiate with zero unrelated driver imports

### Requirement: build_dataset_ticket validates TTL and generates presigned descriptors [REQ-DATASRV-008]

- **Boundary**: `api`

`build_dataset_ticket()` and `PresignedUrlProvider` (`webcompy_server.data`) SHALL construct `DatasetTicket` descriptors with monotonic or injected TTL expiry and reject `ttl_seconds <= 0` with `ValueError`.

#### Scenario: [API] Dataset ticket creation and non-positive TTL rejection

- **WHEN** `build_dataset_ticket()` runs with positive TTL vs. `ttl_seconds <= 0`
- **THEN** positive TTL SHALL compute exact expiry and `ttl_seconds <= 0` SHALL raise `ValueError`

## ADDED Requirements

### Requirement: webcompy_server.data.testing provides host-isolated Layer 1-2 test doubles [REQ-DATASRV-010]

- **Boundary**: `api`

`webcompy_server.data.testing` SHALL export `create_test_data_plugin()` (defaulting `file_path=None`, `load_env=False`), `FakeConnection`, `InMemorySQLiteConnection` (`:memory:`), and `RecordedCall` for host-isolated server contract tests.

#### Scenario: [API] Test doubles isolate connections without ambient TOML or env files

- **WHEN** `create_test_data_plugin()`, `FakeConnection`, and `InMemorySQLiteConnection` run in tests
- **THEN** ambient config files SHALL be ignored, `FakeConnection` SHALL record `RecordedCall` entries, and `InMemorySQLiteConnection` SHALL query `:memory:` SQLite

## REMOVED Requirements

### Requirement: webcompy_data_server.testing provides host-isolated Layer 1-2 test doubles [REQ-DATASRV-009]
**Reason**: Replaced by `REQ-DATASRV-010` after consolidating `webcompy-data-server` into `webcompy_server.data`.
**Migration**: Import `create_test_data_plugin`, `FakeConnection`, `InMemorySQLiteConnection`, and `RecordedCall` from `webcompy_server.data.testing` instead of `webcompy_data_server.testing`.
