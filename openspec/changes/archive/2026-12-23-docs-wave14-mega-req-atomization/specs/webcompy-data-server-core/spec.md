# Delta for webcompy-data-server-core

## REMOVED Requirements

### Requirement: SecretValue and *_file secret loading SHALL prevent credential leakage and check POSIX file permissions [REQ-DATASRV-002]
**Reason**: Split in-memory `SecretValue`/redaction masking (`REQ-DATASRV-002`) from POSIX `*_file` file loading and permission enforcement (`REQ-DATASRV-006`).
**Migration**: Split into `REQ-DATASRV-002` and `REQ-DATASRV-006`.

### Requirement: BaseConnection and ConnectorRegistry SHALL support open entry_points plugin discovery and uniform contract binding [REQ-DATASRV-003]
**Reason**: Split `ConnectorRegistry` discovery (`REQ-DATASRV-003`) from `BaseConnection` scoping, declarative bindings, and lifecycle (`REQ-DATASRV-007`).
**Migration**: Split into `REQ-DATASRV-003` and `REQ-DATASRV-007`.

### Requirement: DataServerPlugin and Layer 1-2 test doubles SHALL manage connection lifecycles, sanitize driver errors, and isolate host state [REQ-DATASRV-005]
**Reason**: Combined 5 unrelated concerns (`DataServerPlugin` lifecycle & sanitization, `build_dataset_ticket`, and `webcompy_data_server.testing` doubles).
**Migration**: Split across `REQ-DATASRV-005`, `REQ-DATASRV-008`, and `REQ-DATASRV-009`.

## MODIFIED Requirements

### Requirement: connections.toml loader SHALL enforce 3-tier precedence, __ env overrides, safe ${ENV} expansion, and unknown-key rejection [REQ-DATASRV-001]

- **Boundary**: `api`

`load_connections_config()` (`CONNECTIONS_FILE_ENV`, `CONN_ENV_PREFIX`, `ConnectionsConfig`, `ConnectionsDefaults`, `ConnectionEntryConfig`) SHALL discover `WEBCOMPY_CONNECTIONS_FILE` or `./connections.toml`. Precedence SHALL be kwargs > `WEBCOMPY_CONN_<NAME>__<FIELD>` > TOML > defaults. `${ENV}`/`${ENV:-default}` expand without `eval`; unknown keys raise `ConnectionConfigError`.

#### Scenario: [API] Three-tier precedence and env-only connection

- **WHEN** `[connections.app_db]` sets `timeout_seconds = 30`, `WEBCOMPY_CONN_APP_DB__TIMEOUT_SECONDS=15` is set, and `WEBCOMPY_CONN_LOCAL__TYPE=sqlite` has no TOML entry
- **THEN** `app_db` SHALL resolve `timeout_seconds == 15` unless a kwargs override applies, and `local` SHALL resolve `type == "sqlite"` from environment alone

#### Scenario: [API] Unknown key and missing env variable fail at load

- **WHEN** `[connections.app_db]` contains `timeot_seconds = 10` or `${UNSET_DB_PASSWORD}` without a `:-default` fallback
- **THEN** `load_connections_config()` SHALL raise `ConnectionConfigError` naming the connection and the offending key or variable

### Requirement: ServerCacheStore SHALL isolate per-user cached queries and fail closed when principal resolution is unavailable [REQ-DATASRV-004]

- **Boundary**: `contract`

`ServerCacheStore` (`SERVER_CACHE_STORE_KEY`, `get_server_cache_store()`, `ServerCacheBackend`, `InMemoryServerCacheBackend`, `CacheEntry`, `CacheScope`, `ServerCacheKey`, `GLOBAL_PRINCIPAL_KEY`, `PrincipalResolver`) SHALL key by `(conn.name, contract.name, principal_key, params_hash)`. With `cache_scope="user"` (default), a `None`/empty principal SHALL bypass cache fail-closed.

#### Scenario: [Contract] Per-user isolation and fail-closed cache bypass

- **WHEN** `alice` and `bob` invoke the same `QueryContract` with `cache_scope="user"`, followed by a call whose resolver returns `None`
- **THEN** they SHALL NOT receive each other's cached rows, and the later call SHALL execute uncached without reading or writing a shared anonymous bucket

## ADDED Requirements

### Requirement: SecretValue masking and DSN/error redaction prevent credential leakage [REQ-DATASRV-002]

- **Boundary**: `api`

`webcompy_data_server` SHALL export `SecretValue`, `is_secret_field()`, `redact_dsn()`, and `sanitize_error_message()`. `SecretValue` SHALL return `***` from `str()`/`format()`, `SecretValue('***')` from `repr()`, raise `TypeError` from `json.dumps()` and `hash()`, use constant-time equality, and expose raw values only via `get_secret_value()`.

#### Scenario: [API] SecretValue masking, constant-time equality, and DSN redaction

- **WHEN** `SecretValue("s3cr3t")`, `redact_dsn()`, `sanitize_error_message()`, and `is_secret_field()` run
- **THEN** outputs SHALL never contain `"s3cr3t"` and `json.dumps()` / `hash()` on `SecretValue` SHALL raise `TypeError`

### Requirement: ConnectorRegistry resolves builtin and entry_points connector types lazily [REQ-DATASRV-003]

- **Boundary**: `contract`

`ConnectorRegistry`, `get_default_registry()`, `register_connector()`, and `CONNECTOR_ENTRY_POINT_GROUP` (`"webcompy_data.connectors"`) SHALL lazily provide `sqlite`, `dbapi`, and `async_client` connectors and resolve custom registered or entry-point connector classes without importing unused third-party drivers.

#### Scenario: [Contract] Entry-point connector and builtin resolution

- **WHEN** `ConnectorRegistry` resolves built-in `"sqlite"`/`"dbapi"`/`"async_client"` or an `entry_points` connector `"clickhouse"`
- **THEN** the matching connector class SHALL instantiate with zero unrelated driver imports

### Requirement: DataServerPlugin manages connection lifecycles and sanitizes driver errors [REQ-DATASRV-005]

- **Boundary**: `contract`

`DataServerPlugin` (`DATA_CONNECTIONS_KEY`) SHALL open configured connections in order, validate declarative bindings at startup, close connections in reverse order on shutdown, and convert non-`RpcError` driver exceptions to JSON-RPC `-32603` stripped of DSN credentials and SQL fragments.

#### Scenario: [Contract] Driver-error sanitization and request teardown

- **WHEN** a handler under `DataServerPlugin` raises a driver error containing `"postgresql://app:topsecret@10.0.0.5/prod"` and `"SELECT * FROM salaries"`
- **THEN** the request lease SHALL close on teardown and the `-32603` error SHALL contain neither `topsecret`, `10.0.0.5`, nor `salaries`

### Requirement: Secret file loading enforces POSIX permission checks [REQ-DATASRV-006]

- **Boundary**: `api`

`load_secret_file()` and `<field>_file` config resolution SHALL load secrets from disk (stripping trailing newlines unless `preserve_newlines=True`) and check POSIX permissions: group/other-readable files (`0o644`) SHALL emit `SecurityWarning` when `strict_permissions=False` and raise `ConnectionConfigError` when `strict_permissions=True`.

#### Scenario: [API] POSIX permission check rejects world-readable secret under strict_permissions

- **WHEN** `load_secret_file` loads a `0o644` file under `strict_permissions=False` vs. `strict_permissions=True`, and a `0o600` file
- **THEN** `0o644` SHALL warn under non-strict, raise `ConnectionConfigError` under strict, and `0o600` SHALL load via `get_secret_value()`

### Requirement: BaseConnection enforces scoping, declarative bindings, and lifecycle hooks [REQ-DATASRV-007]

- **Boundary**: `contract`

`BaseConnection`, `ConnectionScope` (`"singleton"`/`"request"`), `inject_connection()`, `DeclarativeBinding`, `bind_query`, `bind_mutation`, `bind_streaming_query`, and `get_registry_bindings()` SHALL enforce scope rules (forbidding `"global"` cache on `"request"` scope), timeout wrapping, `healthcheck()`, and `close()`.

#### Scenario: [Contract] Request scope forbids global cache and declarative bindings register on startup

- **WHEN** a `"request"`-scoped connection configures `cache_scope="global"`, and valid declarative bindings validate on `DataServerPlugin` startup
- **THEN** `"global"` on `"request"` SHALL raise `ConnectionConfigError` and valid bindings SHALL register on `ProcedureRegistry`

### Requirement: build_dataset_ticket validates TTL and generates presigned descriptors [REQ-DATASRV-008]

- **Boundary**: `api`

`build_dataset_ticket()` and `PresignedUrlProvider` (`webcompy_data_server`) SHALL construct `DatasetTicket` descriptors with monotonic or injected TTL expiry and reject `ttl_seconds <= 0` with `ValueError`.

#### Scenario: [API] Dataset ticket creation and non-positive TTL rejection

- **WHEN** `build_dataset_ticket()` runs with positive TTL vs. `ttl_seconds <= 0`
- **THEN** positive TTL SHALL compute exact expiry and `ttl_seconds <= 0` SHALL raise `ValueError`

### Requirement: webcompy_data_server.testing provides host-isolated Layer 1-2 test doubles [REQ-DATASRV-009]

- **Boundary**: `api`

`webcompy_data_server.testing` SHALL export `create_test_data_plugin()` (defaulting `file_path=None`, `load_env=False`), `FakeConnection`, `InMemorySQLiteConnection` (`:memory:`), and `RecordedCall` for host-isolated server contract tests.

#### Scenario: [API] Test doubles isolate connections without ambient TOML or env files

- **WHEN** `create_test_data_plugin()`, `FakeConnection`, and `InMemorySQLiteConnection` run in tests
- **THEN** ambient config files SHALL be ignored, `FakeConnection` SHALL record `RecordedCall` entries, and `InMemorySQLiteConnection` SHALL query `:memory:` SQLite
