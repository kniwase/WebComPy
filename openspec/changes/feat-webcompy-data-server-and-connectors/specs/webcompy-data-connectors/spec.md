## ADDED Requirements

### Requirement: Optional driver dependencies SHALL load lazily with actionable installation messages

`webcompy_data_server` SHALL import third-party database drivers (`sqlalchemy`, `duckdb`, `snowflake.connector`, `pyarrow`) lazily only when a connection of that type or Arrow helper is used, leaving `import webcompy_data_server` free of optional driver imports and raising an `ImportError` naming the exact extra (`pip install "webcompy-data-server[sql]"`, `[duckdb]`, `[snowflake]`, `[arrow]`) when missing.

#### Scenario: Importing webcompy_data_server without optional extras installed

- **WHEN** `import webcompy_data_server` runs in an environment with only base dependencies (`webcompy`, `webcompy-server`, `webcompy-data`)
- **THEN** import SHALL succeed with zero third-party driver imports, and instantiating `DuckDBConnection` when `duckdb` is absent SHALL raise `ImportError` instructing `pip install "webcompy-data-server[duckdb]"`

### Requirement: SQLConnection SHALL support SQLAlchemy 2.x AsyncEngine Writer-Reader routing, IAM do_connect tokens, RLS, and streaming

`SQLConnection` (`type = "sql"`) SHALL manage primary `url` and optional `read_url` `AsyncEngine` pools (routing queries to `read_url` unless `use_writer=True` and mutations to `url`), refresh dynamic tokens via `token_provider` on `do_connect` with `pool_pre_ping`/`pool_recycle`/`isolation_level`, run `rls_setup` per request on `AsyncExitStack`, reject `cache_scope="global"` on both connection configuration and `bind_query(..., cache_scope="global")` with `ConnectionConfigError` whenever `rls_setup` is configured, stream cursors, and expose `.engine`, `.read_engine`, and `.session()`.

#### Scenario: Routing queries to Aurora Reader, mutations to Writer, refreshing IAM tokens, and enforcing RLS

- **WHEN** `SQLConnection` is configured with `url`, `read_url`, `token_provider`, and `rls_setup` setting tenant context from `inject(RpcRequestContext)`
- **THEN** `bind_query` SHALL execute on `read_url`, `bind_mutation` SHALL execute inside a transaction on `url`, new physical connections SHALL invoke `token_provider` via `do_connect`, every statement SHALL run after `rls_setup` within the request's `AsyncExitStack` transaction, and configuring `cache_scope="global"` on either the connection or `bind_query` SHALL raise `ConnectionConfigError`

### Requirement: D1Connection SHALL support Cloudflare D1 REST API and Worker Proxy modes with mandatory prepared parameters

`D1Connection` (`type = "d1"`) SHALL execute SQL over async `httpx.AsyncClient` without native C drivers in either `mode = "rest_api"` (`account_id`, `database_id`, Bearer `api_token`) or `mode = "worker_proxy"` (`endpoint_url`, Bearer `api_token`), converting named `:param` placeholders into positional `?` + `params` arrays and applying bounded backoff retries on HTTP `429`/`502`/`503`/`504` only for idempotent `bind_query` calls by default.

#### Scenario: Switching D1Connection between REST API and Worker Proxy modes with prepared parameters and query-only retry

- **WHEN** a parameterized `:tenant_id` query and mutation execute against `D1Connection` in `"rest_api"` and `"worker_proxy"` modes and the upstream returns transient HTTP `429` once
- **THEN** both modes SHALL transmit prepared `{"sql": "... ? ...", "params": [...]}` payloads without string interpolation, `bind_query` SHALL retry and succeed after `429`, and `bind_mutation` SHALL NOT auto-retry unless `retry_mutations=True`

### Requirement: DuckDBConnection SHALL execute off the asyncio event loop and extract zero-dict ArrowTableBytes over WCPB

`DuckDBConnection` (`type = "duckdb"`) SHALL support `:memory:` and file-backed databases (`path`, `read_only`, validated `pragmas`), run blocking DuckDB execution inside a bounded `ThreadPoolExecutor` without blocking the ASGI event loop, and serialize `ArrowTableBytes` unary results and `StreamingQueryContract` Arrow record batches directly from DuckDB's Arrow interface without intermediate Python per-row `dict` materialization.

#### Scenario: Concurrent analytical DuckDB ArrowTableBytes query leaves the asyncio event loop responsive

- **WHEN** a `QueryContract[..., ArrowTableBytes]` and `StreamingQueryContract[..., ArrowTableBytes]` execute against `DuckDBConnection` over `WCPB` v1 while concurrent healthcheck coroutines run on the event loop
- **THEN** the event loop SHALL remain non-blocked and the client SHALL receive valid Arrow IPC stream bytes inside `ArrowTableBytes` with zero Base64 encoding or Python row-dict conversion

### Requirement: SnowflakeConnection SHALL resolve auth_mode auto with request-scoped SPCS Caller's Rights and direct Arrow IPC streaming

`SnowflakeConnection` (`type = "snowflake"`) SHALL resolve `auth_mode="auto"` in order: (1) SPCS Restricted Caller's Rights (`sf-context-current-user-token` + `spcs_token_file`, forcing `scope="request"` teardown and `cache_scope="user"`), (2) SPCS OAuth, (3) PKCS#8 `keypair` or `pat`, and (4) opt-in external config. Whenever `auth_mode="auto"` and `spcs_token_file` is present (or `auth_mode="spcs_caller"`), `cache_scope="global"` SHALL be rejected at startup and on `bind_query` with `ConnectionConfigError` (requiring explicit `auth_mode="spcs_oauth"` for shared service-level caching), and any request carrying `sf-context-current-user-token` SHALL defensively enforce user-scoped or uncached execution. It SHALL extract `ArrowTableBytes` via `fetch_arrow_all()`/`fetch_arrow_batches()` off-loop and expose `.cursor()` and `.snowpark_session()`.

#### Scenario: SPCS Caller's Rights auto-detection enforces per-request session isolation, startup cache guard, and direct Arrow batch streaming

- **WHEN** `SnowflakeConnection(auth_mode="auto")` starts with an SPCS service token file present and handles an RPC request carrying `Sf-Context-Current-User-Token` (or fails closed with `RpcError(-32001)` under explicit `auth_mode="spcs_caller"` when the header is missing)
- **THEN** configuring `cache_scope="global"` on the connection or `bind_query` SHALL fail closed at startup/bind with `ConnectionConfigError`, the request SHALL open an isolated caller-scoped session closed on `AsyncExitStack` exit, cache entries SHALL be partitioned strictly per caller (or bypassed defensively), and `fetch_arrow_all()` / `fetch_arrow_batches()` SHALL stream directly into `ArrowTableBytes`
