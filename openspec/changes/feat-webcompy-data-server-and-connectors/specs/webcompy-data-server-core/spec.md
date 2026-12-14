## ADDED Requirements

### Requirement: connections.toml loader SHALL enforce 5-tier precedence, __ env overrides, safe ${ENV} expansion, and unknown-key rejection

`load_connections_config()` SHALL parse TOML via stdlib `tomllib` discovering `WEBCOMPY_CONNECTIONS_FILE` (empty string disables file loading; missing explicit path fails closed) → `./connections.toml` → `./.webcompy/connections.toml`, resolving relative paths from the file's parent directory. It SHALL apply precedence `kwargs > WEBCOMPY_CONN_<NAME>__<FIELD> env > connections.toml > opt-in external config > defaults`, expand `${ENV}`/`${ENV:-default}` without `eval`, and fail on unknown keys.

#### Scenario: Five-tier precedence, nested __ environment overrides, and fileless env-only startup

- **WHEN** `connections.toml` sets `pool_size = 10` on `[connections.app_db]`, `WEBCOMPY_CONN_APP_DB__POOL_SIZE=20` is set in the environment, and `WEBCOMPY_CONN_EDGE_DB__TYPE=d1` defines a second connection with no file entry
- **THEN** `app_db` SHALL resolve `pool_size == 20` (unless overridden by explicit Python kwargs) and `edge_db` SHALL load cleanly from environment variables even when no `connections.toml` file exists on disk

#### Scenario: Unknown configuration key or missing ${ENV} variable fails closed at startup

- **WHEN** `[connections.app_db]` contains an unrecognized key `pool_recyle = 3300` or references `${UNSET_DB_PASSWORD}` without a `:-default` fallback
- **THEN** `load_connections_config()` SHALL raise `ConnectionConfigError` naming the offending connection and key or missing variable before opening any socket

### Requirement: SecretValue and *_file secret loading SHALL prevent credential leakage and check POSIX file permissions

`SecretValue` SHALL return `"***"` / `"SecretValue('***')"` across `str()`, `repr()`, and `format()`, raise `TypeError` on `json.dumps`, and expose raw data only via `.get_secret_value()`. All secret fields (`password`, `token`, `api_token`, `secret`, `private_key`, `*_secret`, `*_token`, `*_key`) SHALL support `<field>_file` mounted-secret loading, redact DSN passwords via `redact_dsn()`, and warn on POSIX group/other-readable secret files (or fail closed when `strict_permissions=True`).

#### Scenario: SecretValue masking, DSN password redaction, and strict POSIX *_file permission enforcement

- **WHEN** a connection configures `url = "postgresql+asyncpg://u:s3cr3t@db.internal:5432/app"` and `api_token_file` pointing to a `0o644` file under `strict_permissions = true`
- **THEN** `str()`, `repr()`, and `redact_dsn()` outputs SHALL never contain `"s3cr3t"`, `json.dumps` on `SecretValue` SHALL raise `TypeError`, and `strict_permissions = true` SHALL reject the `0o644` secret file with `ConnectionConfigError` (succeeding once `0o600` is set)

### Requirement: BaseConnection and ConnectorRegistry SHALL support open entry_points plugin discovery and uniform contract binding

`ConnectorRegistry` SHALL register built-in connectors lazily and discover third-party connectors via `register_connector(type_name, cls)` and `importlib.metadata.entry_points(group="webcompy_data.connectors")`. `BaseConnection[TClient]` SHALL support `scope="singleton" | "request"` (rejecting `cache_scope="global"` on both connection configuration and `bind_query(..., cache_scope="global")` whenever `scope="request"` or per-request row-level security such as `SQLConnection.rls_setup` is configured), `bind_query`, `bind_mutation`, `bind_streaming_query`, per-call timeout enforcement, `healthcheck()`, and `close()`. `webcompy_data_server` SHALL also expose declarative import-time helpers (`bind_query`, `bind_mutation`, `bind_streaming_query` accepting `connection: str = "default"`, plus `DataServerPlugin.bind_*`) that bind onto `ProcedureRegistry` synchronously before `on_startup`, resolve `inject_connection(connection)` at call time, and validate connection existence and `cache_scope` invariants during `DataServerPlugin.on_startup`.

#### Scenario: Discovering a custom third-party connector via entry_points and binding contracts

- **WHEN** an external package advertises `clickhouse = "pkg.ch:ClickHouseConnection"` under `entry_points(group="webcompy_data.connectors")` and `connections.toml` declares `type = "clickhouse"`
- **THEN** `ConnectorRegistry` SHALL resolve and instantiate `ClickHouseConnection` and bind `QueryContract`, `MutationContract`, and `StreamingQueryContract` handlers onto `ProcedureRegistry` (either directly on the connection or declaratively via `bind_query(..., connection=...)` resolved at call time after `DataServerPlugin.on_startup`)

### Requirement: ServerCacheStore SHALL isolate per-user cached queries and fail closed when principal resolution is unavailable

`ServerCacheStore` SHALL key cached `bind_query` results by `(conn.name, contract.name, principal_key, params_hash)` with singleflight deduplication, TTL expiration, and post-mutation tag invalidation. When `cache_scope == "user"` (mandatory for `scope == "request"` and for connections with per-request RLS such as `SQLConnection.rls_setup`), `ServerCacheStore` SHALL resolve `principal_key` via `principal_resolver(inject(RpcRequestContext))` and SHALL bypass caching altogether whenever `principal_key` is `None` or empty.

#### Scenario: User-scoped cache isolates principals and fails closed without an authenticated principal

- **WHEN** user `"alice"` and user `"bob"` invoke the same `QueryContract` on a `cache_scope="user"` connection, followed by an unauthenticated call where `principal_resolver` returns `None`
- **THEN** `"alice"` and `"bob"` SHALL never receive each other's cached rows, and the unauthenticated call SHALL execute uncached without reading from or writing to any shared anonymous cache bucket

### Requirement: DataServerPlugin and Layer 1-2 test doubles SHALL manage connection lifecycles, sanitize driver errors, and isolate host state

`DataServerPlugin` SHALL implement `ServerPlugin` to initialize connections in `on_startup`, provide `inject_connection(name)`, close per-request sessions via `inject(AsyncExitStack)`, sanitize non-`RpcError` driver exceptions (scrubbing DSNs, SQL text, and `SecretValue`s before returning JSON-RPC `-32603`), and close pools in reverse order in `on_shutdown`. `webcompy_data_server.testing` SHALL export `FakeConnection` and `InMemorySQLiteConnection` defaulting to `file_path=None, load_env=False`.

#### Scenario: Request-scoped teardown, driver error sanitization, and host-isolated Layer 1-2 testing

- **WHEN** a database handler running under `DataServerPlugin` and `test_rpc_context` raises a raw driver error containing `"postgresql://app:topsecret@10.0.0.5/prod"` and `"SELECT * FROM salaries"`
- **THEN** the per-request session on `AsyncExitStack` SHALL close deterministically and the RPC response SHALL return sanitized `-32603` error text containing neither `"topsecret"`, `"10.0.0.5"`, nor `"salaries"`
