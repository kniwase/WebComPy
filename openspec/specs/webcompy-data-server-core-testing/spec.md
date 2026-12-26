# webcompy-data-server-core-testing Specification

## Purpose

Verification specification for `webcompy-data-server-core`: each requirement traces exactly one `REQ-DATASRV-*` requirement to deterministic, environment-independent pass criteria using injected environment/files, fake entry points, fake connections, and in-memory SQLite, with no wall-clock thresholds.

## Requirements

### Requirement: connections.toml loader verification [TEST-DATASRV-001]

- **Traces**: `REQ-DATASRV-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; precedence, fileless default, empty env path, `${ENV}`/`${ENV:-default}`, unknown key, missing variable
- **Pass-Criteria**: The traced behavior SHALL hold exactly: env `15` overrides TOML `30` unless kwargs apply; env-only `local` type is `sqlite`; absent file and empty env path load zero connections; unknown key/unset `${ENV}` raise `ConnectionConfigError`.

#### Scenario: Traced requirement 001 holds

- **WHEN** loader cases run with injected mappings and temporary TOML files
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: SecretValue masking and DSN redaction verification [TEST-DATASRV-002]

- **Traces**: `REQ-DATASRV-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `str`/`repr`/`format`, `json.dumps`/`hash` `TypeError`, constant-time equality, `redact_dsn`, `sanitize_error_message`, `is_secret_field`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: outputs SHALL NOT contain `s3cr3t`; `json.dumps` and `hash` raise `TypeError`; `get_secret_value()` returns the raw secret; `is_secret_field` classifies secret keys accurately.

#### Scenario: Traced requirement 002 holds

- **WHEN** `SecretValue`, `redact_dsn`, `sanitize_error_message`, and `is_secret_field` run
- **THEN** masking, `TypeError`, and redaction outputs SHALL hold with exact equality

### Requirement: ConnectorRegistry resolution verification [TEST-DATASRV-003]

- **Traces**: `REQ-DATASRV-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; built-in `sqlite`/`dbapi`/`async_client`, `register_connector()`, fake `webcompy_server.data.connectors` entry point, no eager driver imports
- **Pass-Criteria**: The traced behavior SHALL hold exactly: built-in, registered, and `webcompy_server.data.connectors` entry-point connectors resolve lazily without importing unrelated drivers.

#### Scenario: Traced requirement 003 holds

- **WHEN** `ConnectorRegistry` resolves built-in, registered, and fake entry-point connectors under `webcompy_server.data.connectors`
- **THEN** every stated pass criterion SHALL hold with exact equality

### Requirement: ServerCacheStore principal isolation verification [TEST-DATASRV-004]

- **Traces**: `REQ-DATASRV-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; alice/bob isolation, `None`/empty bypass, singleflight, injected-clock TTL, tag invalidation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: alice/bob execute once each and receive only own rows on repeats; concurrent same-key calls execute once; `None`/empty execute every call; clock expiry and tag invalidation force re-execution.

#### Scenario: Traced requirement 004 holds

- **WHEN** principal, concurrent, expiry, and invalidation cases run with a counting fetcher and injected clock
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: DataServerPlugin lifecycle and sanitization verification [TEST-DATASRV-005]

- **Traces**: `REQ-DATASRV-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; startup open order, startup binding validation, reverse shutdown close order, `-32603` driver error sanitization
- **Pass-Criteria**: The traced behavior SHALL hold exactly: open/close order is exact reverse once each, and `-32603` output SHALL NOT contain `topsecret`, `10.0.0.5`, or `salaries`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `DataServerPlugin` starts up, catches a driver exception with DSN/SQL, and shuts down
- **THEN** open/close order and sanitized `-32603` error SHALL hold with exact equality

### Requirement: Secret file POSIX permission verification [TEST-DATASRV-006]

- **Traces**: `REQ-DATASRV-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `<field>_file` and `load_secret_file` at `0o644` (`strict=False` warn, `strict=True` error), `0o600`, trailing newline stripping vs `preserve_newlines=True`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `0o644` warns under non-strict and raises `ConnectionConfigError` under strict; `0o600` loads exact value; `preserve_newlines=True` keeps trailing newlines.

#### Scenario: Traced requirement 006 holds

- **WHEN** `load_secret_file` loads `0o644` and `0o600` files under both strict modes and newline settings
- **THEN** warnings, `ConnectionConfigError`, and loaded secret strings SHALL hold with exact equality

### Requirement: BaseConnection scoping and declarative bindings verification [TEST-DATASRV-007]

- **Traces**: `REQ-DATASRV-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `"singleton"` vs `"request"`, `"request"` + `cache_scope="global"` rejection, `bind_query`/`bind_mutation`/`bind_streaming_query`, `inject_connection()`, `healthcheck()`, `close()`
- **Pass-Criteria**: SHALL hold: `"request"` scope with `cache_scope="global"` raises `ConnectionConfigError`, all three contract bindings register via `get_registry_bindings()`.

#### Scenario: Traced requirement 007 holds

- **WHEN** `BaseConnection` runs with valid singleton/request scopes, invalid global cache, and declarative bindings
- **THEN** `ConnectionConfigError`, registered procedures, and lifecycle hooks SHALL hold with exact equality
- **AND** `healthcheck()`/`close()` delegate to the underlying connection.

### Requirement: build_dataset_ticket verification [TEST-DATASRV-008]

- **Traces**: `REQ-DATASRV-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; positive `ttl_seconds` with injected clock, `ttl_seconds <= 0` (`0` and negative) `ValueError`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: ticket expiry equals injected `now + ttl_seconds`, and `ttl_seconds <= 0` raises `ValueError`.

#### Scenario: Traced requirement 008 holds

- **WHEN** `build_dataset_ticket` runs with positive, zero, and negative `ttl_seconds`
- **THEN** expiry values and `ValueError` SHALL hold with exact equality

### Requirement: webcompy_server.data.testing doubles verification [TEST-DATASRV-010]

- **Traces**: `REQ-DATASRV-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `create_test_data_plugin` ignoring ambient files/env, `FakeConnection` `RecordedCall` log, `InMemorySQLiteConnection` `:memory:` queries imported from `webcompy_server.data.testing`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `create_test_data_plugin()` ignores ambient TOML/env defaults, `FakeConnection` records `RecordedCall` entries, and `InMemorySQLiteConnection` executes `:memory:` queries.

#### Scenario: Traced requirement 010 holds

- **WHEN** `create_test_data_plugin`, `FakeConnection`, and `InMemorySQLiteConnection` imported from `webcompy_server.data.testing` run in tests
- **THEN** ambient isolation, `RecordedCall` logs, and `:memory:` results SHALL hold with exact equality
