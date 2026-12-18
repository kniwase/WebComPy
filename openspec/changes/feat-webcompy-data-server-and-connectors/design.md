# Design: CPython `webcompy-data-server` Package — Pure Glue Core, PEP 249 `DBAPIConnection`, and `AsyncClientConnection`

## Context

WebComPy splits data access cleanly across two packages:

1. `packages/webcompy-data` (Change 3, merged): Zero-third-party-dependency pure-Python package shared across browser UI, Pyodide Workers, and CPython servers (`QueryContract`, `MutationContract`, `StreamingQueryContract`, `ArrowTableBytes`, `ParquetBytes`, `DatasetTicket`, `DataSource` DI, `SqliteWorkerConnection`).
2. `packages/webcompy-data-server` (this change): Lean CPython-only server package building on `webcompy-server` (`RpcRequestContext`, `AsyncExitStack`, `ServerPlugin`, `ServerRpcMiddleware`, `WCPB` v1 binary framing) and `webcompy-data`.

Rather than wrapping SQLAlchemy or maintaining four vendor-specific SDK connectors inside WebComPy's lockstep release cycle, `webcompy-data-server` acts as a **Pure Glue layer** with **zero third-party DB driver dependencies**:
- Synchronous Python database drivers (`sqlite3`, `duckdb`, `psycopg`, `PyMySQL`, `snowflake-connector-python`, `oracledb`, ADBC) are handled uniformly through a single PEP 249 (`DB-API 2.0`) Protocol adapter (`DBAPIConnection`).
- Asynchronous clients (`SQLAlchemy AsyncEngine`, `asyncpg`, `psycopg.AsyncConnection`, `httpx.AsyncClient` for Cloudflare D1, etc.) plug in directly via a minimal `AsyncClientConnection[TClient]` wrapper.
- Vendor-specific convenience presets (such as future optional extras or third-party packages) remain cleanly decoupled behind `BaseConnection` and `entry_points(group="webcompy_data.connectors")`.

## Goals / Non-Goals

### Goals

- Provide a minimal, optional stdlib-`tomllib` `connections.toml` loader with 3-tier precedence (`kwargs > WEBCOMPY_CONN_<NAME>__<FIELD> > connections.toml`), `${ENV}` / `${ENV:-default}` expansion, `SecretValue` masking, and `*_file` mounted-secret resolution.
- Define an open `BaseConnection[TClient]` abstraction and `entry_points(group="webcompy_data.connectors")` `ConnectorRegistry` supporting arbitrary databases without modifying WebComPy core.
- Enforce fail-closed multi-tenant/per-user query caching (`ServerCacheStore`) and automatic DSN/credential/SQL sanitization across all RPC execution paths (`DataServerPlugin`).
- Ship two universal, zero-driver-dependency adapters (`DBAPIConnection` for PEP 249 including stdlib `SQLiteConnection`, and `AsyncClientConnection` for async-native clients) plus zero-external-DB Layer 1/2 test doubles (`FakeConnection`, `InMemorySQLiteConnection`).

### Non-Goals

- Shipping `webcompy-data-server` to browsers or Web Workers (explicitly rejected by `webcompy-cli` dependency resolution).
- Bundling third-party DB driver wrappers (`SQLAlchemy`, `duckdb`, `snowflake-connector-python`, `D1` REST/Worker proxy) or reimplementing SQL lexers, connection pools, or cloud IAM/SPCS auth flows inside base `webcompy-data-server`.
- Replacing user migration tools (Alembic, Atlas, dbt, D1 migrations) or enforcing a proprietary ORM.

## Architecture & Decisions

### 1. Simplified `connections.toml` (3-Tier Precedence) and `SecretValue` (`config.py`, `secrets.py`)

- **Completely optional file discovery**:
  1. Explicit `file_path` argument (`file_path=None` disables file discovery in unit tests and programmatic apps).
  2. `WEBCOMPY_CONNECTIONS_FILE` environment variable: `""` disables file loading; a non-empty missing path fails closed with `ConnectionConfigError`.
  3. `./connections.toml` relative to `base_dir` (default `Path.cwd()`). If absent, starts cleanly in programmatic/env-only mode.
  - Relative file paths inside `connections.toml` (such as `path = "./app.db"` or `token_file = "./secrets/token"`) resolve relative to the parent directory of `connections.toml` (or `base_dir` for env-only mode).
- **3-Tier Precedence**:
  1. Explicit Python constructor keyword arguments (`DataServerPlugin(connections={...})` or `DBAPIConnection(...)`).
  2. `WEBCOMPY_CONN_<NAME_UPPER>__<FIELD_UPPER>` flat environment variable overrides (coerced by connector `config_schema` field types; connection names MUST match `^[A-Za-z0-9_]+$` without `__`). Allows fileless env-only configuration when desired.
  3. `[connections.<name>]` merged over `[defaults]` (`default_ttl`, `cache_scope`, `timeout_seconds`, `strict_permissions`) in `connections.toml`, falling back to connector schema defaults.
- **Safe `${ENV}` / `${ENV:-default}` expansion & unknown-key rejection**:
  - Regex scanner (`\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}`) with zero `eval` or shell expansion; unset variables without `:-default` raise `ConnectionConfigError`.
  - Each registered connector declares a typed `config_schema` (allowed field map); unknown keys in `[defaults]`, `[connections.<name>]`, or `WEBCOMPY_CONN_*` raise `ConnectionConfigError` at startup.
- **`SecretValue` & `*_file` secret loading**:
  - `SecretValue(raw: str | bytes)`: `__repr__` / `__str__` / `__format__` always return `"SecretValue('***')"` / `"***"`, equality uses `hmac.compare_digest`, `json.dumps` raises `TypeError`, and raw contents are exposed only via `.get_secret_value()`.
  - Fields named `password`, `token`, `api_token`, `secret`, `private_key`, `private_key_passphrase`, `*_secret`, `*_token`, or `*_key` (excluding non-secret keys like `storage_key` / `partition_key`) are wrapped in `SecretValue`, and URL credentials are scrubbed via `redact_dsn(url)`.
  - `<field>_file` companion convention loads mounted secrets (raising `ConnectionConfigError` if both `<field>` and `<field>_file` appear at the same tier), emitting a `SecurityWarning` on POSIX when `(st_mode & 0o077) != 0` and raising `ConnectionConfigError` when `strict_permissions=True`.

### 2. `BaseConnection[TClient]`, `ConnectorRegistry`, Fail-Closed `ServerCacheStore` & `DataServerPlugin`

- **`ConnectorRegistry` (`registry.py`)**:
  - Built-in connectors (`"sqlite"`, `"dbapi"`, `"async_client"`) are registered lazily with zero third-party imports.
  - External packages register custom connectors programmatically via `register_connector("snowflake", SnowflakeConnection)` or declaratively via `pyproject.toml`:
    ```toml
    [project.entry-points."webcompy_data.connectors"]
    snowflake = "my_pkg.snowflake:SnowflakeConnection"
    ```
    discovered lazily via `importlib.metadata.entry_points(group="webcompy_data.connectors")`.
- **`BaseConnection[TClient]` (`connection.py`)**:
  - Common metadata: `name: str`, `scope: Literal["singleton", "request"] = "singleton"`, `default_ttl: float = 0.0`, `cache_scope: Literal["global", "user", "none"] = "user"`, `timeout_seconds: float = 30.0`.
  - Invariant: `scope == "request"` **cannot** use `cache_scope == "global"`; configuring `cache_scope="global"` either on the connection or on `bind_query(..., cache_scope="global")` raises `ConnectionConfigError` at startup/bind time.
  - Instance binding methods (`conn.bind_query`, `conn.bind_mutation`, `conn.bind_streaming_query`) **and** declarative import-time helpers (`webcompy_data_server.bind_query` / `bind_mutation` / `bind_streaming_query(..., connection="default")`, plus `DataServerPlugin.bind_*`) binding synchronously onto `ProcedureRegistry` and validating connection existence and `cache_scope` invariants in `DataServerPlugin.on_startup`.
  - Handlers execute with active `DIScope` (`inject(RpcRequestContext)`, `inject(AsyncExitStack)`), `asyncio.wait_for(..., timeout=conn.timeout_seconds)`, `ServerCacheStore` lookup/storage on `bind_query`, and automatic `ServerCacheStore.invalidate(tags=...)` on `bind_mutation` success.
- **Fail-Closed `ServerCacheStore` (`cache.py`)**:
  - Cache key: `ServerCacheKey(conn_name: str, contract_name: str, principal_key: str, params_hash: str)`.
  - `DataServerPlugin(..., principal_resolver: Callable[[RpcRequestContext], str | None] | None = None)` never trusts unverified raw client headers by default.
  - `cache_scope == "none"` or `effective_ttl <= 0` bypasses cache; `cache_scope == "global"` (only on `scope == "singleton"`) uses `principal_key = "__global__"`; `cache_scope == "user"` (default, mandatory for `scope == "request"`) fails closed to **uncached execution** whenever `RpcRequestContext` is absent, `principal_resolver` is unset, or it returns `None` / `""`.
  - Singleflight deduplication prevents thundering-herd cache stampedes while safely sharing immutable `ArrowTableBytes` payloads.
- **`DataServerPlugin(ServerPlugin)` & Error Sanitization (`plugin.py`, `tickets.py`)**:
  - `on_startup(server_scope)`: Loads optional `ConnectionsConfig`, instantiates configured `BaseConnection` objects, validates declaratively bound names and `cache_scope` invariants, provides `inject_connection(name: str = "default")` in `server_scope`, opens `"singleton"` connections, optionally runs `await conn.healthcheck()` when `verify_on_startup=True`, and provides `ServerCacheStore`.
  - `get_server_rpc_middlewares()`: Installs `_DataServerRpcMiddleware` to bind `scope="request"` leases to `inject(contextlib.AsyncExitStack)` and catch non-`RpcError` exceptions escaping data handlers, scrubbing DSNs / `SecretValue`s / SQL text in logs and raising sanitized `RpcError(INTERNAL_ERROR, "Database operation failed")` (passing intentional application `RpcError`s through untouched).
  - `on_shutdown(server_scope)`: Closes registered connections in reverse initialization order (`await conn.close()`) and clears `ServerCacheStore`.
  - `tickets.py`: Provides `build_dataset_ticket(url, *, format, row_count=None, byte_size=None, ttl_seconds=300, headers=()) -> DatasetTicket` and `PresignedUrlProvider` protocol.

### 3. Universal Zero-Driver Adapters (`dbapi.py`, `async_client.py`)

1. **`DBAPIConnection` & `SQLiteConnection` (`dbapi.py`)**:
   - Defines PEP 249 structural Protocols (`DBAPIConnectionProto`, `DBAPICursorProto`) with zero third-party imports.
   - Accepts either:
     - `factory: Callable[[], DBAPIConnectionProto]` (or `Callable[[RpcRequestContext], DBAPIConnectionProto]` when `scope="request"`), or
     - `borrow: Callable[[], ContextManager[DBAPIConnectionProto]]` (for external pools such as `psycopg_pool.ConnectionPool.connection`, delegating pooling and token rotation entirely to the user's pool).
   - Executes all blocking DB-API calls inside a dedicated bounded `concurrent.futures.ThreadPoolExecutor` (`max_workers`, shut down cleanly on `close()`) so synchronous drivers (`sqlite3`, `duckdb`, `psycopg`, `PyMySQL`, `snowflake-connector-python`, `oracledb`) never block the ASGI event loop.
   - **Transparent SQL & parameter passthrough**: Does not parse or rewrite SQL placeholders (`paramstyle` remains native to the chosen driver).
   - **Result mapping & streaming**: Maps rows via `cursor.description` to `dict[str, Any]` or target contract `dataclass`es; `bind_mutation` commits on success and rolls back on exception; `bind_streaming_query` streams chunks via `cursor.fetchmany(chunk_size)`.
   - **Duck-typed Arrow IPC fast path**: When `result_type is ArrowTableBytes` (or `chunk_type is ArrowTableBytes`) and the cursor exposes `fetch_arrow_table()` / `fetch_arrow_all()` / `fetch_record_batch()` / `fetch_arrow_batches()` (as DuckDB, Snowflake, and ADBC cursors do), serializes Arrow tables/batches directly into `ArrowTableBytes` over `WCPB` v1 using a lazy `pyarrow` import (raising `ImportError` instructing `pip install "webcompy-data-server[arrow]"` if absent).
   - `SQLiteConnection` (`type = "sqlite"`) is a thin preset of `DBAPIConnection` backed by stdlib `sqlite3.connect(path, check_same_thread=False)` with optional `read_only` / `pragmas` support.
2. **`AsyncClientConnection[TClient]` (`async_client.py`)**:
   - Thin generic `BaseConnection[TClient]` for async-native clients (`SQLAlchemy AsyncEngine`, `asyncpg.Pool`, `psycopg.AsyncConnection`, `httpx.AsyncClient` for Cloudflare D1, etc.).
   - Accepts `open_fn: Callable[[], Awaitable[TClient] | TClient]`, optional `close_fn: Callable[[TClient], Awaitable[None] | None]`, optional `healthcheck_fn`, and optional `request_scope_fn: Callable[[TClient, RpcRequestContext, AsyncExitStack], Awaitable[TClient]]` (for per-request sessions/transactions/RLS setups owned by the application).
   - Handlers registered via `bind_query` / `bind_mutation` / `bind_streaming_query` receive `(client: TClient, params: P)` directly and automatically inherit `ServerCacheStore`, timeout enforcement, `AsyncExitStack` teardown, and error sanitization.

### 4. CLI Browser-Bundle Guard & Layer 1/2 Test Doubles (`_dependency_resolver.py`, `testing.py`)

- **CLI Server-Only Package Guard**: Add `_SERVER_ONLY_WORKSPACE_PACKAGES = frozenset({"webcompy_server", "webcompy_cli", "webcompy_testing", "webcompy_data_server"})` in `packages/webcompy-cli/src/webcompy_cli/_dependency_resolver.py` so declaring `webcompy-data-server` in browser/worker `dependencies` reports an actionable build error pointing to `webcompy-data`.
- **Layer 1 & Layer 2 Test Doubles (`webcompy_data_server.testing`)**:
  - `FakeConnection`: Scriptable in-memory `BaseConnection` recording bound calls, parameters, and active `RpcRequestContext` headers.
  - `InMemorySQLiteConnection`: Thin preset of `SQLiteConnection` (`":memory:"`), paired with `create_test_data_plugin(..., file_path=None, load_env=False)` so Layer 1/2 `pytest` and `create_test_asgi_app` + `test_rpc_context` suites run hermetically without reading host `connections.toml` or `WEBCOMPY_CONN_*`.

## Risks / Trade-offs

- **[Trade-off] No built-in vendor-specific connectors (`sql`/`d1`/`duckdb`/`snowflake`) in this change** → Deliberately keeps `webcompy-data-server` free of third-party DB driver lock-in and SDK churn. Users connect any PEP 249 driver via `DBAPIConnection` or any async driver via `AsyncClientConnection` in a few lines, and optional thin extras (e.g., `[snowflake,duckdb,sqlalchemy]`) or external `entry_points` packages can be layered on later without breaking core contracts.
- **[Risk] Accidental cross-user cache hit on request-scoped connections** → Prevented structurally in two places: (1) `scope="request"` rejects `cache_scope="global"` at startup and bind time with `ConnectionConfigError`, and (2) `ServerCacheStore` fails closed to uncached execution whenever `cache_scope="user"` has no verified non-empty `principal_key`.
