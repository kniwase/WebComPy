# Design: CPython `webcompy-data-server` Package — `connections.toml`, `SecretValue`, `ConnectorRegistry`, `ServerCacheStore`, `DataServerPlugin`, and Standard Database Connectors

## Context

WebComPy splits data access cleanly across two packages:

1. `packages/webcompy-data` (Change 3): Zero-third-party-dependency pure-Python package shared across browser UI, Pyodide Workers, and CPython servers (`QueryContract`, `MutationContract`, `StreamingQueryContract`, `ArrowTableBytes`, `ParquetBytes`, `DatasetTicket`, `DataSource` DI, `SqliteWorkerConnection`).
2. `packages/webcompy-data-server` (this change): CPython-only server package building on `webcompy-server` (Change 1 `RpcRequestContext`, `AsyncExitStack`, `ServerPlugin`, `ServerRpcMiddleware`; Change 2 `WCPB` v1 binary framing and `StreamingProcedure` binary chunking) and `webcompy-data`.

Keeping `webcompy-data-server` base dependencies limited strictly to `webcompy`, `webcompy-server`, and `webcompy-data`—with database drivers isolated behind optional extras (`sql`, `d1`, `duckdb`, `snowflake`, `arrow`, `all`) and lazy imports—lets any backend install only the exact driver it deploys while sharing a unified, vendor-neutral configuration, caching, security, and contract-binding layer.

## Goals / Non-Goals

### Goals

- Provide a deterministic, stdlib-`tomllib` `connections.toml` configuration system with 5-tier precedence, `WEBCOMPY_CONN_<NAME>__<FIELD>` overrides, `${ENV}` / `${ENV:-default}` interpolation, fileless env-only mode, `SecretValue` masking, and `*_file` mounted-secret resolution.
- Define an open `BaseConnection[TClient]` abstraction and `entry_points(group="webcompy_data.connectors")` `ConnectorRegistry` supporting arbitrary databases without modifying WebComPy core.
- Enforce fail-closed multi-tenant/per-user query caching (`ServerCacheStore`) and automatic DSN/credential sanitization across all RPC execution paths (`DataServerPlugin`).
- Ship four production-grade connectors (`SQLConnection`, `D1Connection`, `DuckDBConnection`, `SnowflakeConnection`) plus zero-external-DB Layer 1/2 test doubles (`FakeConnection`, `InMemorySQLiteConnection`).

### Non-Goals

- Shipping `webcompy-data-server` to browsers or Web Workers (explicitly rejected by `webcompy-cli` dependency resolution).
- Replacing user migration tools (Alembic, Atlas, dbt, D1 migrations) or enforcing a proprietary ORM.

## Architecture & Decisions

### 1. `connections.toml`, 5-Tier Precedence, and `SecretValue` (`config.py`, `secrets.py`)

- **Discovery order**:
  1. `file_path` argument when explicitly passed (`file_path=None` disables file discovery in isolated unit tests).
  2. `WEBCOMPY_CONNECTIONS_FILE` environment variable: if set to `""` (empty string), file loading is disabled (pure env/programmatic mode); if set to a non-empty path that does not exist, startup fails closed with `ConnectionConfigError`.
  3. `./connections.toml` relative to `base_dir` (default `Path.cwd()`).
  4. `./.webcompy/connections.toml` relative to `base_dir`.
  - Relative file paths inside `connections.toml` (such as `private_key_file = "./keys/rsa.p8"` or `path = "./analytics.duckdb"`) resolve relative to the **parent directory of `connections.toml`** (or `base_dir` when configured via environment variables).
- **5-Tier Precedence**:
  1. Explicit Python constructor keyword arguments (`DataServerPlugin(connections={...})` or `SQLConnection(..., pool_size=20)`).
  2. `WEBCOMPY_CONN_<NAME_UPPER>__<FIELD_UPPER>[__<SUBFIELD_UPPER>]` environment variables (double-underscore `__` hierarchy, e.g. `WEBCOMPY_CONN_MAIN_AURORA_PG__POOL_SIZE=20`, `WEBCOMPY_CONN_LOCAL_OLAP__PRAGMAS__MEMORY_LIMIT=4GB`). Connection names in `[connections.<name>]` MUST match `^[A-Za-z0-9_]+$` and MUST NOT contain `__` (validated at startup with `ConnectionConfigError`) so every TOML connection key maps cleanly to valid POSIX environment variable names and override splitting is unambiguous. Environment-variable string values are coerced according to the connector's `config_schema` field types (`int`/`float` parsing, case-insensitive boolean literals `true`/`1`/`yes`/`on` vs `false`/`0`/`no`/`off`, and raising `ConnectionConfigError` fail-closed on invalid type literals). Allows defining connections **entirely via environment variables** (`WEBCOMPY_CONN_APP_DB__TYPE=sql`, `WEBCOMPY_CONN_APP_DB__URL=...`) with no `connections.toml` on disk.
  3. `[connections.<name>]` merged over `[defaults]` (`default_ttl`, `cache_scope`, `timeout_seconds`, `max_retries`, `strict_permissions`) in `connections.toml`.
  4. Opt-in connector-specific external standard configuration (`external_config_fallback=True`, default `False`), such as standard `PG*` / `AWS_*` variables or `~/.snowflake/connections.toml`. Keeping `external_config_fallback=False` by default prevents ambient developer workstation credentials from silently leaking into tests or local runs.
  5. Connector schema field defaults.
- **Safe `${ENV}` / `${ENV:-default}` string interpolation & strict schema validation**:
  - Uses a regex scanner (`\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}`) with **zero `eval` or shell expansion**; referencing an unset variable with no `:-default` raises `ConnectionConfigError` naming the missing variable and connection field.
  - Each registered connector class declares a typed `config_schema` (frozen dataclass / allowed field map). Any unknown key in `[defaults]` or `[connections.<name>]` (or via `WEBCOMPY_CONN_*` for a configured connection) raises `ConnectionConfigError` at startup so typos like `pool_recyle = 3300` or `cahe_scope = "user"` never fail silently.
- **`SecretValue` & `*_file` secret loading**:
  - `SecretValue(raw: str | bytes)`: `__repr__` and `__str__` always return `"SecretValue('***')"` / `"***"`, `__format__` returns `"***"`, equality compares via `hmac.compare_digest`, and raw contents are exposed only via `.get_secret_value()`. Passing a `SecretValue` to `json.dumps` raises `TypeError` immediately.
  - Automatic secret classification: fields named `password`, `token`, `api_token`, `secret`, `private_key`, `private_key_passphrase`, `*_secret`, `*_token`, or `*_key` (excluding non-secret schema keys like `storage_key` or `partition_key`) are wrapped in `SecretValue`, and URL credentials (`postgresql+asyncpg://user:secret@host/db`) are scrubbed via `redact_dsn(url)` (`postgresql+asyncpg://user:***@host/db`) in all logs, reprs, and error messages.
  - `*_file` companion convention: for every secret field `<field>` (e.g., `password`, `api_token`, `private_key`), `<field>_file` reads the secret bytes/UTF-8 text (stripping trailing `\r\n` on single-line tokens while preserving PEM block structure for `private_key_file`). Specifying both `<field>` and `<field>_file` at the same precedence tier raises `ConnectionConfigError`. On POSIX (`os.name == "posix"`), if `(st_mode & 0o077) != 0` (group/world-accessible), `load_secret_file` emits a `SecurityWarning` log by default and raises `ConnectionConfigError` when `strict_permissions = true`.

### 2. `BaseConnection[TClient]`, `ConnectorRegistry`, Fail-Closed `ServerCacheStore` & `DataServerPlugin`

- **`ConnectorRegistry` (`registry.py`)**:
  - Built-in connectors (`"sql"`, `"d1"`, `"duckdb"`, `"snowflake"`) are registered lazily by dotted import path so `import webcompy_data_server` imports zero optional third-party drivers until a connection of that `type` is instantiated.
  - Third-party packages register custom connectors either programmatically via `register_connector("clickhouse", ClickHouseConnection)` or declaratively via `pyproject.toml`:
    ```toml
    [project.entry-points."webcompy_data.connectors"]
    clickhouse = "my_pkg.clickhouse:ClickHouseConnection"
    ```
    discovered lazily via `importlib.metadata.entry_points(group="webcompy_data.connectors")`.
- **`BaseConnection[TClient]` (`connection.py`)**:
  - Common metadata: `name: str`, `scope: Literal["singleton", "request"] = "singleton"`, `default_ttl: float = 0.0`, `cache_scope: Literal["global", "user", "none"] = "user"`, `timeout_seconds: float = 30.0`, `max_retries: int = 0`.
  - Invariant: `scope == "request"` **or** any connection with per-request row-level security (such as `SQLConnection` with `rls_setup is not None`, even though its pool uses `scope == "singleton"`) **cannot** use `cache_scope == "global"`; attempting to set `cache_scope="global"` either on the connection config or on `bind_query(..., cache_scope="global")` raises `ConnectionConfigError` at startup/bind time because caller-specific credentials/RLS would otherwise leak rows across users/tenants!
  - Contract binding helpers on `BaseConnection` **and** declarative import-time binding:
    - Instance methods on `BaseConnection`:
      - `conn.bind_query(registry, contract, handler_or_sql, *, ttl: float | None = None, cache_scope: Literal["global", "user", "none"] | None = None)`
      - `conn.bind_mutation(registry, contract, handler_or_sql, *, invalidates_tags: Sequence[str] = ())`
      - `conn.bind_streaming_query(registry, contract, handler_or_sql)`
    - Declarative import-time helpers (`webcompy_data_server.bind_query` / `bind_mutation` / `bind_streaming_query`, plus equivalent `DataServerPlugin.bind_*` convenience methods) accepting `connection: str = "default"` so apps configured via `connections.toml` or `WEBCOMPY_CONN_*` (where `BaseConnection` instances are created asynchronously in `DataServerPlugin.on_startup`) can bind contracts synchronously onto `ProcedureRegistry` at module import time. Each declarative handler resolves `inject_connection(connection)` at call time, while `DataServerPlugin.on_startup` validates that every declaratively bound `connection` name exists and satisfies `cache_scope` invariants (`ConnectionConfigError` fail-closed at startup).
    - Handlers receive `(client_or_conn, params: P)` with active `DIScope` (`inject(RpcRequestContext)`, `inject(AsyncExitStack)`), automatic `asyncio.wait_for(..., timeout=conn.timeout_seconds)`, `ServerCacheStore` lookup/storage on `bind_query`, and automatic `ServerCacheStore.invalidate(tags=...)` on `bind_mutation` success!
- **Fail-Closed `ServerCacheStore` (`cache.py`)**:
  - Cache key: `ServerCacheKey(conn_name: str, contract_name: str, principal_key: str, params_hash: str)`.
  - Principal resolution & Fail-Closed rule:
    - `DataServerPlugin(..., principal_resolver: Callable[[RpcRequestContext], str | None] | None = None)` (defaulting to reading an authenticated principal `InjectKey` if configured; **never** trusting unverified raw client headers as a cache key unless explicitly configured by the app's auth middleware/resolver!).
    - When effective `cache_scope == "none"` or `effective_ttl <= 0`: bypasses cache.
    - When effective `cache_scope == "global"` (permitted only on `scope == "singleton"` without per-request RLS): uses `principal_key = "__global__"`.
    - When effective `cache_scope == "user"` (default, and mandatory for `scope == "request"` or RLS-enabled connections): invokes `principal_resolver(inject(RpcRequestContext))`. If there is no active `RpcRequestContext`, or `principal_resolver` is unset, or it returns `None` or `""`, `ServerCacheStore` **fails closed to uncached execution** (executes the query directly against the database without reading from or writing to any shared `"anonymous"` bucket!).
  - Singleflight deduplication on identical `ServerCacheKey` prevents thundering-herd cache stampedes on expensive analytical queries while cloning/immutably storing results (`ArrowTableBytes` `bytes` are immutable and zero-copy safe to share across cache hits!).
- **`DataServerPlugin(ServerPlugin)` & Error Sanitization (`plugin.py`, `tickets.py`)**:
  - `on_startup(server_scope)`: Loads `ConnectionsConfig`, instantiates configured `BaseConnection` objects via `ConnectorRegistry`, validates all declaratively bound connection names and `cache_scope` invariants, registers connections in `server_scope` (`inject_connection(name: str = "default")`), opens `"singleton"` pools, optionally runs `await conn.healthcheck()` when `verify_on_startup=True`, and provides `ServerCacheStore`.
  - `get_server_rpc_middlewares()`: Installs `_DataServerRpcMiddleware`:
    1. Enters/tracks per-request connection leases on `inject(contextlib.AsyncExitStack)` when `inject_connection(name)` resolves a `scope="request"` connection, guaranteeing deterministic session/transaction close on unary return, batch entry completion, or SSE/WS stream cancellation.
    2. Catches non-`RpcError` exceptions escaping database handlers, scrubs any DSNs / `SecretValue` values via `sanitize_error_message(...)` in server logs, and raises sanitized `RpcError(INTERNAL_ERROR, "Database operation failed")` (never leaking SQL text, table names, hostnames, or credentials to the client). Explicit `RpcError` raised intentionally by application domain logic passes through untouched.
  - `on_shutdown(server_scope)`: Closes all registered connections in reverse initialization order (`await conn.close()`) and clears `ServerCacheStore`.
  - `tickets.py`: Provides `build_dataset_ticket(url, *, format, row_count=None, byte_size=None, ttl_seconds=300, headers=()) -> DatasetTicket` and `PresignedUrlProvider` protocol so server handlers exporting large Parquet/Arrow extracts to S3, Cloudflare R2, GCS, or Snowflake stages can return short-lived `DatasetTicket`s cleanly.

### 3. Standard 4 Connectors (`connectors/`)

1. **`SQLConnection` (`connectors/sql.py`, extra `sql = ["sqlalchemy[asyncio]>=2.0"]`)**:
   - Wraps SQLAlchemy 2.x `AsyncEngine` (`create_async_engine`).
   - **Writer / Reader automatic split**: Configures `_write_engine` from `url` and `_read_engine` from `read_url` (defaulting to `_write_engine` when `read_url` is omitted). `bind_query` and `bind_streaming_query` execute against `_read_engine` by default (`use_writer=True` opt-in for read-your-own-writes), while `bind_mutation` always executes inside a transaction (`async with write_engine.begin() as conn:`) on `_write_engine`.
   - **Dynamic IAM / OAuth token injection (`token_provider`)**: Attaches a SQLAlchemy `@event.listens_for(engine.sync_engine, "do_connect")` listener (or async creator wrapper) invoking `token_provider()` whenever a new physical connection is established—supporting short-lived AWS Aurora / RDS IAM authentication tokens, Aurora DSQL tokens (`auroradsql+psycopg`), and Cloud SQL IAM tokens—paired with `pool_pre_ping=True`, `pool_recycle` (default `3300`), `pool_size`, `max_overflow`, and `isolation_level`.
   - **Multi-tenant RLS (`rls_setup`) & Escape Hatches**: When `rls_setup: Callable[[AsyncConnection, RpcRequestContext], Awaitable[None]]` is configured (e.g., executing `SET LOCAL app.current_tenant = :tenant`), every query and mutation opens a transaction bound to `AsyncExitStack` and awaits `rls_setup(conn, inject(RpcRequestContext))` before executing user SQL (failing closed if `rls_setup` raises!), and `cache_scope="global"` is rejected with `ConnectionConfigError` on both the connection config and `bind_query(...)`. Exposes `.engine`, `.read_engine`, and `@asynccontextmanager async def session(*, readonly: bool = False) -> AsyncIterator[AsyncSession]` for teams with existing SQLAlchemy ORM models.
   - **Server-side cursor streaming**: `bind_streaming_query` uses `conn.stream(text(sql), params)` (`execution_options={"stream_results": True}`) with configurable `chunk_size`, yielding typed batch dataclasses or `ArrowTableBytes` (when `pyarrow` is installed).
2. **`D1Connection` (`connectors/d1.py`, uses `httpx` already in `webcompy-server`, extra `d1 = ["httpx>=0.27"]`)**:
   - Pure async HTTP connector requiring zero C extensions.
   - **Two modes**:
     - `mode = "rest_api"`: Calls `POST {api_base_url}/accounts/{account_id}/d1/database/{database_id}/query` with `Authorization: Bearer <token>` and JSON `{"sql": sql, "params": positional_params}` (converting named `:param` placeholders via a SQL-lexer-aware pass that skips single-quoted string literals such as `'12:30:00'`, quoted identifiers, and `--`/`/* ... */` SQL comments into positional `?` + ordered `params` list so developers can share identical `:param` SQL templates between browser `SqliteWorkerConnection` and server `D1Connection`!).
     - `mode = "worker_proxy"`: Calls `POST {endpoint_url}` (a Cloudflare Worker binding `env.DB.prepare(sql).bind(...params)`) with `Authorization: Bearer <token>` and custom `headers`, bypassing Cloudflare REST API rate limits for high-concurrency production apps.
   - **Idempotent retry & batching**: Retries `bind_query` on transient `httpx.TransportError` or HTTP `429`/`502`/`503`/`504` up to `max_retries` (honoring `Retry-After`), never auto-retrying `bind_mutation` unless `retry_mutations=True` is explicitly set.
3. **`DuckDBConnection` (`connectors/duckdb.py`, extra `duckdb = ["duckdb>=1.1"]`)**:
   - Opens `:memory:` or file-backed `path` (`read_only: bool = False`, `pragmas: Mapping[str, str | int | bool] = {}` validated against identifier rules).
   - Executes all DuckDB C++ operations on a dedicated bounded `concurrent.futures.ThreadPoolExecutor` via `loop.run_in_executor` using per-call `conn.cursor()` handles so analytical scans never block the ASGI asyncio event loop.
   - **Zero-dict columnar fast path**: When a `QueryContract` has `result_type is ArrowTableBytes` (or `StreamingQueryContract` has `chunk_type is ArrowTableBytes`), serializes `cursor.fetch_arrow_table()` / `fetch_record_batch(chunk_size)` directly into Arrow IPC stream `bytes` wrapped in `ArrowTableBytes` and transmits over `WCPB` v1 with zero Python per-row `dict` allocation!
4. **`SnowflakeConnection` (`connectors/snowflake.py`, extra `snowflake = ["snowflake-connector-python>=3.12"]`)**:
   - **`auth_mode` resolution (`"auto" | "spcs_caller" | "spcs_oauth" | "keypair" | "pat" | "externalbrowser"`)**:
     - `"auto"`:
       1. Checks active `RpcRequestContext` for `sf-context-current-user-token` header AND presence of SPCS service token file (`spcs_token_file`, default `"/snowflake/session/token"`). When present, connects using SPCS Restricted Caller's Rights (`authenticator="oauth"`, combining service token + caller user token) and **forces per-request connection isolation (`scope="request"`) and `cache_scope="user"`** (deriving principal key via SHA-256 of the caller user token if no custom `principal_resolver` is set, and closing the connection on `AsyncExitStack` teardown so caller rights never bleed across requests!).
       2. **Startup & defensive request-time cache guard**: Whenever `auth_mode == "auto"` and `spcs_token_file` is present on disk, `DataServerPlugin.on_startup` and `bind_query` **reject `cache_scope="global"` with `ConnectionConfigError`** (requiring explicit `auth_mode="spcs_oauth"` if a shared service-level global cache is intentionally desired). Defensively at request time, whenever `sf-context-current-user-token` is present on `RpcRequestContext`, `ServerCacheStore` enforces user-scoped or uncached execution even if the connection did not start with `scope="request"`.
       3. Otherwise, if `spcs_token_file` exists, uses SPCS service OAuth (`"spcs_oauth"`).
       4. Otherwise, if `private_key` / `private_key_file` is configured, uses PKCS#8 key-pair auth (`"keypair"`); else if `token` / `token_file` is configured, uses Programmatic Access Token (`"pat"`).
       5. Otherwise, if `external_config_fallback=True`, delegates to `~/.snowflake/connections.toml`; otherwise raises an actionable `ConnectionConfigError`.
     - Explicit `auth_mode="spcs_caller"` automatically forces `scope="request"` and rejects requests missing `sf-context-current-user-token` with `RpcError(-32001, "Missing caller token")` (fail-closed!).
   - **Direct Arrow IPC & Escape Hatches**: Runs blocking connector calls in a bounded `ThreadPoolExecutor`; uses `cursor.fetch_arrow_all()` / `cursor.fetch_arrow_batches()` to serialize Arrow IPC `ArrowTableBytes` directly (falling back cleanly to row mapping for non-Arrow result types), and exposes `.cursor()` and optional `.snowpark_session()`.

### 4. CLI Browser-Bundle Guard & Layer 1/2 Test Doubles (`_dependency_resolver.py`, `testing.py`)

- **CLI Server-Only Package Guard**: Add `_SERVER_ONLY_WORKSPACE_PACKAGES = frozenset({"webcompy_server", "webcompy_cli", "webcompy_testing", "webcompy_data_server"})` in `packages/webcompy-cli/src/webcompy_cli/_dependency_resolver.py` so declaring `webcompy-data-server` (or `webcompy-server`) in `WebComPyBuildConfig.dependencies` or `WorkerBuildConfig.dependencies` immediately reports an actionable build error pointing to `webcompy-data`.
- **Layer 1 & Layer 2 Test Doubles (`webcompy_data_server.testing`)**:
  - `FakeConnection`: In-memory scriptable `BaseConnection` recording bound calls, parameters, and active `RpcRequestContext` headers for fast unit tests without SQL.
  - `InMemorySQLiteConnection`: Async stdlib-`sqlite3`-backed `BaseConnection` supporting `bind_query`, `bind_mutation`, `bind_streaming_query`, named `:param` SQL, and `ArrowTableBytes` (when `pyarrow` is installed), plus `create_test_data_plugin(..., file_path=None, load_env=False)` so Layer 1/2 `pytest` and `create_test_asgi_app` + `test_rpc_context` suites run hermetically without reading host `connections.toml` or `WEBCOMPY_CONN_*` environment variables.

## Risks / Trade-offs

- **[Risk] Optional driver packages (`sqlalchemy`, `duckdb`, `snowflake-connector-python`, `pyarrow`) bloating base installs or CI** → Base `webcompy-data-server` has zero third-party DB driver dependencies; optional drivers live strictly in `[project.optional-dependencies]` (`sql`, `d1`, `duckdb`, `snowflake`, `arrow`, `all`), use `TYPE_CHECKING` / lazy runtime imports with clear install instructions, and test connector wire/auth boundaries via lightweight fakes alongside real `aiosqlite` / `duckdb` / `httpx.MockTransport` tests in CI.
- **[Risk] Accidental cross-user cache hit on SPCS Caller's Rights or RLS connections** → Prevented structurally in three places: (1) `scope="request"`, RLS-enabled connections (`rls_setup is not None`), and `SnowflakeConnection(auth_mode="auto")` when `spcs_token_file` exists all reject `cache_scope="global"` at startup/bind validation time, (2) requests carrying `sf-context-current-user-token` defensively enforce user-scoped/uncached execution, and (3) `ServerCacheStore` fails closed to uncached execution whenever `cache_scope="user"` has no verified non-empty `principal_key`.
