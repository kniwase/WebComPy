# Spec Delta

## ADDED Requirements

### Requirement: connections.toml loader SHALL enforce 3-tier precedence, __ env overrides, safe ${ENV} expansion, and unknown-key rejection [REQ-DATASRV-001]

- **Boundary**: `api`

`load_connections_config()` SHALL discover `WEBCOMPY_CONNECTIONS_FILE` (empty value disables file loading; missing explicit path fails), otherwise `./connections.toml` when present. Precedence SHALL be kwargs > `WEBCOMPY_CONN_<NAME>__<FIELD>` > TOML > defaults. `${ENV}`/`${ENV:-default}` SHALL expand without `eval`; unknown keys SHALL raise `ConnectionConfigError`.

#### Scenario: [API] Three-tier precedence and env-only connection

- **WHEN** `[connections.app_db]` sets `timeout_seconds = 30`, `WEBCOMPY_CONN_APP_DB__TIMEOUT_SECONDS=15` is set, and `WEBCOMPY_CONN_LOCAL__TYPE=sqlite` has no TOML entry
- **THEN** `app_db` SHALL resolve `timeout_seconds == 15` unless a kwargs override applies, and `local` SHALL resolve `type == "sqlite"` from environment alone

#### Scenario: [API] Unknown key and missing env variable fail at load

- **WHEN** `[connections.app_db]` contains `timeot_seconds = 10` or `${UNSET_DB_PASSWORD}` without a `:-default` fallback
- **THEN** `load_connections_config()` SHALL raise `ConnectionConfigError` naming the connection and the offending key or variable

### Requirement: SecretValue and *_file secret loading SHALL prevent credential leakage and check POSIX file permissions [REQ-DATASRV-002]

- **Boundary**: `api`

`SecretValue` SHALL return `***` from `str()`/`format()` and `SecretValue('***')` from `repr()`, raise `TypeError` from `json.dumps`, and expose raw only via `get_secret_value()`. Secret fields SHALL support `<field>_file`; `redact_dsn()` SHALL mask DSN passwords; POSIX group/other-readable secret files SHALL warn, or fail under `strict_permissions=True`.

#### Scenario: [API] Secret masking and strict POSIX file check

- **WHEN** a DSN password `s3cr3t` is passed to `redact_dsn()`, `SecretValue` rendering, and `api_token_file` is a `0o644` file with `strict_permissions=true`
- **THEN** no rendering or redaction output SHALL contain `s3cr3t`, `json.dumps` on the `SecretValue` SHALL raise `TypeError`, and the `0o644` file SHALL be rejected while a `0o600` file SHALL load

### Requirement: BaseConnection and ConnectorRegistry SHALL support open entry_points plugin discovery and uniform contract binding [REQ-DATASRV-003]

- **Boundary**: `contract`

`ConnectorRegistry` SHALL lazily provide `sqlite`, `dbapi`, `async_client` and resolve `register_connector()` types plus `webcompy_data.connectors` entry points. `BaseConnection` SHALL support `singleton`/`request`, forbid `global` cache for request scope, and bind query/mutation/streaming contracts with timeout, `healthcheck()`, and `close()`.

#### Scenario: [Contract] Entry-point connector and contract binding

- **WHEN** a package advertises `clickhouse = "pkg.ch:ClickHouseConnection"` in group `webcompy_data.connectors` and configuration declares `type = "clickhouse"`
- **THEN** `ConnectorRegistry` SHALL instantiate `ClickHouseConnection`, query/mutation/streaming bindings SHALL register on `ProcedureRegistry`, and declarative bindings SHALL be validated at `DataServerPlugin.on_startup`

### Requirement: ServerCacheStore SHALL isolate per-user cached queries and fail closed when principal resolution is unavailable [REQ-DATASRV-004]

- **Boundary**: `contract`

`ServerCacheStore` SHALL key by `(conn.name, contract.name, principal_key, params_hash)`, with singleflight, TTL expiry, and tag invalidation. With `cache_scope="user"` (default; required for request scope), it SHALL obtain `principal_key` from `principal_resolver(RpcRequestContext)` and bypass cache when the resolver returns `None` or empty.

#### Scenario: [Contract] Per-user isolation and fail-closed cache bypass

- **WHEN** `alice` and `bob` invoke the same `QueryContract` with `cache_scope="user"`, followed by a call whose resolver returns `None`
- **THEN** they SHALL NOT receive each other's cached rows, and the later call SHALL execute uncached without reading or writing a shared anonymous bucket

### Requirement: DataServerPlugin and Layer 1-2 test doubles SHALL manage connection lifecycles, sanitize driver errors, and isolate host state [REQ-DATASRV-005]

- **Boundary**: `contract`

`DataServerPlugin` SHALL open connections, validate bindings, close in reverse order, and convert non-`RpcError` errors to `-32603` without DSN passwords or SQL. `create_test_data_plugin()` SHALL default `file_path=None`/`load_env=False`; `FakeConnection` SHALL record calls; `InMemorySQLiteConnection` SHALL use `:memory:`; `build_dataset_ticket()` SHALL reject `ttl_seconds<=0`.

#### Scenario: [Contract] Driver-error sanitization and request teardown

- **WHEN** a handler under `DataServerPlugin` raises a driver error containing `"postgresql://app:topsecret@10.0.0.5/prod"` and `"SELECT * FROM salaries"`
- **THEN** the request-scoped lease SHALL close on exit-stack teardown and the `-32603` response SHALL contain neither `topsecret`, `10.0.0.5`, nor `salaries`

## REMOVED Requirements

### Requirement: connections.toml loader SHALL enforce 3-tier precedence, __ env overrides, safe ${ENV} expansion, and unknown-key rejection
**Reason**: Replaced by refreshed `REQ-DATASRV-001` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-DATASRV-001` in ADDED Requirements above.

### Requirement: SecretValue and *_file secret loading SHALL prevent credential leakage and check POSIX file permissions
**Reason**: Replaced by refreshed `REQ-DATASRV-002` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-DATASRV-002` in ADDED Requirements above.

### Requirement: BaseConnection and ConnectorRegistry SHALL support open entry_points plugin discovery and uniform contract binding
**Reason**: Replaced by refreshed `REQ-DATASRV-003` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-DATASRV-003` in ADDED Requirements above.

### Requirement: ServerCacheStore SHALL isolate per-user cached queries and fail closed when principal resolution is unavailable
**Reason**: Replaced by refreshed `REQ-DATASRV-004` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-DATASRV-004` in ADDED Requirements above.

### Requirement: DataServerPlugin and Layer 1-2 test doubles SHALL manage connection lifecycles, sanitize driver errors, and isolate host state
**Reason**: Replaced by refreshed `REQ-DATASRV-005` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-DATASRV-005` in ADDED Requirements above.
