# WebComPy Data Server Core Specification

## Purpose

Defines the CPython-only `webcompy-data-server` (`webcompy_data_server`) Pure Glue core: optional 3-tier stdlib `tomllib` `connections.toml` configuration and flat `WEBCOMPY_CONN_<NAME>__<FIELD>` overrides, `SecretValue` masking and POSIX `*_file` checks, `entry_points`-extensible `ConnectorRegistry`, `BaseConnection` and declarative RPC contract bindings, fail-closed per-user `ServerCacheStore`, `DataServerPlugin` lifecycle and driver error sanitization, `build_dataset_ticket`, and host-isolated Layer 1/2 testing doubles.

## Requirements

### Requirement: connections.toml loader SHALL enforce 3-tier precedence, __ env overrides, safe ${ENV} expansion, and unknown-key rejection

`load_connections_config()` SHALL optionally parse TOML via stdlib `tomllib` discovering `WEBCOMPY_CONNECTIONS_FILE` (empty string disables file loading; missing explicit path fails closed) → `./connections.toml` (missing default file starts cleanly without error). It SHALL apply precedence `kwargs > WEBCOMPY_CONN_<NAME>__<FIELD> env > connections.toml > defaults`, expand `${ENV}`/`${ENV:-default}` without `eval`, and fail closed on unknown keys.

#### Scenario: Three-tier precedence, __ environment overrides, and fileless startup

- **WHEN** `connections.toml` configures `[connections.app_db]` with `timeout_seconds = 30`, `WEBCOMPY_CONN_APP_DB__TIMEOUT_SECONDS=15` is set, and `WEBCOMPY_CONN_LOCAL__TYPE=sqlite` defines a second connection with no file entry
- **THEN** `app_db` SHALL resolve `timeout_seconds == 15` (unless overridden by explicit Python kwargs) and `local` SHALL load cleanly from environment variables even when no `connections.toml` exists on disk

#### Scenario: Unknown configuration key or missing ${ENV} variable fails closed at startup

- **WHEN** `[connections.app_db]` contains an unrecognized key `timeot_seconds = 10` or references `${UNSET_DB_PASSWORD}` without a `:-default` fallback
- **THEN** `load_connections_config()` SHALL raise `ConnectionConfigError` naming the offending connection and key or missing variable before opening any connection

### Requirement: SecretValue and *_file secret loading SHALL prevent credential leakage and check POSIX file permissions

`SecretValue` SHALL return `"***"` / `"SecretValue('***')"` across `str()`, `repr()`, and `format()`, raise `TypeError` on `json.dumps`, and expose raw data only via `.get_secret_value()`. Secret fields SHALL support `<field>_file` loading, redact DSN passwords via `redact_dsn()`, and warn on POSIX group/other-readable secret files (failing closed when `strict_permissions=True`).

#### Scenario: SecretValue masking, DSN password redaction, and strict POSIX *_file permission enforcement

- **WHEN** a connection configures `url = "postgresql+asyncpg://u:s3cr3t@db.internal:5432/app"` and `api_token_file` pointing to a `0o644` file under `strict_permissions = true`
- **THEN** `str()`, `repr()`, and `redact_dsn()` outputs SHALL never contain `"s3cr3t"`, `json.dumps` on `SecretValue` SHALL raise `TypeError`, and `strict_permissions = true` SHALL reject the `0o644` secret file with `ConnectionConfigError` (succeeding once `0o600` is set)

### Requirement: BaseConnection and ConnectorRegistry SHALL support open entry_points plugin discovery and uniform contract binding

`ConnectorRegistry` SHALL register built-in connectors (`sqlite`, `dbapi`, `async_client`) lazily and discover external connectors via `register_connector(type_name, cls)` and `importlib.metadata.entry_points(group="webcompy_data.connectors")`. `BaseConnection[TClient]` SHALL support `scope="singleton" | "request"` (rejecting `cache_scope="global"` whenever `scope="request"`), `bind_query`, `bind_mutation`, `bind_streaming_query`, timeout enforcement, `healthcheck()`, and `close()`, alongside declarative import-time `bind_*` helpers validated in `DataServerPlugin.on_startup`.

#### Scenario: Discovering a custom third-party connector via entry_points and binding contracts

- **WHEN** an external package advertises `clickhouse = "pkg.ch:ClickHouseConnection"` under `entry_points(group="webcompy_data.connectors")` and `connections.toml` declares `type = "clickhouse"`
- **THEN** `ConnectorRegistry` SHALL resolve and instantiate `ClickHouseConnection` and bind `QueryContract`, `MutationContract`, and `StreamingQueryContract` handlers onto `ProcedureRegistry` (either directly or declaratively via `bind_query(..., connection=...)` validated at `DataServerPlugin.on_startup`)

### Requirement: ServerCacheStore SHALL isolate per-user cached queries and fail closed when principal resolution is unavailable

`ServerCacheStore` SHALL key cached `bind_query` results by `(conn.name, contract.name, principal_key, params_hash)` with singleflight deduplication, TTL expiration, and post-mutation tag invalidation. When `cache_scope == "user"` (default, and mandatory for `scope == "request"`), `ServerCacheStore` SHALL resolve `principal_key` via `principal_resolver(inject(RpcRequestContext))` and bypass caching whenever `principal_key` is `None` or empty.

#### Scenario: User-scoped cache isolates principals and fails closed without an authenticated principal

- **WHEN** user `"alice"` and user `"bob"` invoke the same `QueryContract` on a `cache_scope="user"` connection, followed by an unauthenticated call where `principal_resolver` returns `None`
- **THEN** `"alice"` and `"bob"` SHALL never receive each other's cached rows, and the unauthenticated call SHALL execute uncached without reading from or writing to any shared anonymous cache bucket

### Requirement: DataServerPlugin and Layer 1-2 test doubles SHALL manage connection lifecycles, sanitize driver errors, and isolate host state

`DataServerPlugin` SHALL implement `ServerPlugin` to initialize connections in `on_startup`, provide `inject_connection(name)`, close per-request leases via `inject(AsyncExitStack)`, sanitize non-`RpcError` driver exceptions (scrubbing DSNs, SQL text, and `SecretValue`s before returning JSON-RPC `-32603`), and close connections in reverse order in `on_shutdown`. `webcompy_data_server.testing` SHALL export `FakeConnection` and `InMemorySQLiteConnection` defaulting to `file_path=None, load_env=False`.

#### Scenario: Request-scoped teardown, driver error sanitization, and host-isolated Layer 1-2 testing

- **WHEN** a database handler running under `DataServerPlugin` and `test_rpc_context` raises a raw driver error containing `"postgresql://app:topsecret@10.0.0.5/prod"` and `"SELECT * FROM salaries"`
- **THEN** the per-request session on `AsyncExitStack` SHALL close deterministically and the RPC response SHALL return sanitized `-32603` error text containing neither `"topsecret"`, `"10.0.0.5"`, nor `"salaries"`
