---
title: Database Connections
description: Wire CPython database drivers and async clients on the server with webcompy-data-server — optional 3-tier connections.toml, SecretValue, DataServerPlugin, fail-closed ServerCacheStore, ConnectorRegistry entry_points, PEP 249 DBAPIConnection, and AsyncClientConnection.
---

# Database Connections

`webcompy-data-server` (`webcompy_data_server`) is the CPython-only Pure Glue package that connects your shared `webcompy_data` contracts to real databases, warehouses, and HTTP APIs without imposing an ORM or bundling third-party drivers. Install only the database driver you already use (`sqlite3` in stdlib, `duckdb`, `psycopg`, `sqlalchemy` + `asyncpg`, `httpx`, `snowflake-connector-python`, or any custom connector) and connect it through `DBAPIConnection` (PEP 249) or `AsyncClientConnection`.

## Architecture & Pure Glue core

```text
Browser / App Worker                 CPython Server (ASGI)
────────────────────                 ─────────────────────
QueryContract / MutationContract ──▶ DataServerPlugin (ServerPlugin)
  (WCPB v1 / JSON-RPC)                 ├── ServerCacheStore (fail-closed cache_scope="user")
                                       ├── SecretValue + error sanitization (-32603)
                                       ├── DBAPIConnection (PEP 249 ThreadPool + Arrow IPC)
                                       ├── AsyncClientConnection (SQLAlchemy / asyncpg / httpx)
                                       └── ConnectorRegistry (entry_points)
```

- **Zero driver dependencies**: `import webcompy_data_server` imports only `webcompy`, `webcompy_server`, `webcompy_data`, and the Python standard library. Install `pip install "webcompy-data-server[arrow]"` only when extracting `ArrowTableBytes` via `pyarrow`.
- **Browser bundle exclusion**: `webcompy-data-server` is strictly server-only; WebComPy's dependency resolver fails closed if a browser app or worker attempts to declare it in browser dependencies.

## Optional `connections.toml` & 3-tier precedence

`load_connections_config()` (called automatically by `DataServerPlugin`) discovers configuration optionally without requiring a TOML file on disk:

1. `WEBCOMPY_CONNECTIONS_FILE` environment variable (empty string disables file discovery; a missing explicit file path raises `ConnectionConfigError`).
2. `./connections.toml` relative to `base_dir` (if absent, starts cleanly in programmatic / env-only mode).

Precedence from highest to lowest:

1. **Python `overrides` / explicit instances** passed to `DataServerPlugin(connections=...)`.
2. **Flat environment variables** (`WEBCOMPY_CONN_<NAME_UPPER>__<FIELD_UPPER>`, e.g., `WEBCOMPY_CONN_APP_DB__TIMEOUT_SECONDS=15`).
3. **`connections.toml` `[connections.<name>]` merged over `[defaults]`**, then connector defaults.

Values support `${ENV}` (fails closed at startup with `ConnectionConfigError` if unset) and `${ENV:-default}` expansion without `eval`, and unknown configuration keys are rejected before any pool opens.

```toml
# connections.toml (MUST live at the project root, NEVER inside app_package_path)
[defaults]
timeout_seconds = 30.0
cache_scope = "user"
strict_permissions = true

[connections.app_db]
type = "sqlite"
path = "./data/app.db"
read_only = false

[connections.d1]
type = "async_client"
timeout_seconds = 10.0
```

## `SecretValue`, `*_file` loading, and CLI secret guard

- Fields named `password`, `token`, `api_token`, `secret`, `private_key`, `private_key_passphrase`, or ending in `_secret`, `_token`, `_key` (excluding non-secret identifiers such as `storage_key` or `primary_key`) are wrapped in `SecretValue` automatically.
- `str(secret)`, `repr(secret)`, and `format(secret)` always emit `"***"`, `json.dumps(secret)` raises `TypeError`, and `.get_secret_value()` / `.get_secret_str()` / `.get_secret_bytes()` unwrap raw material only at the driver call site.
- Any secret field accepts `<field>_file` (e.g., `api_token_file = "/run/secrets/d1_token"`). On POSIX systems, group- or world-readable files (`mode & 0o077 != 0`) emit `SecurityWarning` by default or raise `ConnectionConfigError` when `strict_permissions=True`.
- **Keep secrets out of browser archives**: Place `connections.toml`, `.env*`, `*.p8`, `*.pem`, `*.key`, and `*credentials*.json` at the project root **outside** `app_package_path` and `static_files_dir`. The CLI fail-closed secret guard aborts builds and wheel creation if any match appears inside browser-packaged directories.

## `DataServerPlugin`, fail-closed `ServerCacheStore`, and `ConnectorRegistry`

`DataServerPlugin` implements `ServerPlugin` to open connections on startup, run optional `healthcheck()` checks (`verify_on_startup=True`), validate declarative bindings, sanitize non-`RpcError` exceptions (scrubbing DSN passwords, SQL text, and `SecretValue`s before returning JSON-RPC `-32603`), and close connections in reverse order on shutdown.

`ServerCacheStore` deduplicates concurrent identical queries and partitions entries by `(conn_name, contract_name, principal_key, params_hash)`:

- When `cache_scope="user"` (default, and mandatory whenever `scope="request"`), `principal_resolver(inject(RpcRequestContext))` must return a non-empty principal key; if it returns `None` or empty, caching is bypassed fail-closed (never written to a shared anonymous bucket).
- Third-party connectors plug in via `register_connector(type_name, cls)` or standard Python packaging `entry_points(group="webcompy_data.connectors")`.

## Driver recipes

### 1. SQLite (`SQLiteConnection`) and DuckDB (`DBAPIConnection` + Arrow fast path)

`SQLiteConnection` (`type = "sqlite"`) is a zero-config preset of `DBAPIConnection`. For DuckDB, wrap `duckdb.connect` in `DBAPIConnection` so blocking analytical queries run on its bounded `ThreadPoolExecutor` and `ArrowTableBytes` contracts use DuckDB's zero-row-dict `fetch_arrow_table()` / `fetch_arrow_batches()` path automatically:

```python
import duckdb
from webcompy.rpc import ProcedureRegistry
from webcompy_data import ArrowTableBytes, QueryContract
from webcompy_data_server import DBAPIConnection, DataServerPlugin, SQLiteConnection

rpc_registry = ProcedureRegistry()

sqlite_conn = SQLiteConnection(
    name="local_meta",
    path="./data/meta.db",
    pragmas={"journal_mode": "WAL", "foreign_keys": True},
)

duckdb_conn = DBAPIConnection(
    name="analytics",
    factory=lambda: duckdb.connect("./data/warehouse.duckdb", read_only=True),
    max_workers=4,
    chunk_size=5000,
)

data_plugin = DataServerPlugin(
    connections={"local_meta": sqlite_conn, "analytics": duckdb_conn},
    rpc_registries=[rpc_registry],
)

duck_arrow_query = QueryContract("analytics.arrow_sales", SalesFilter, ArrowTableBytes)
data_plugin.bind_query(
    rpc_registry,
    duck_arrow_query,
    "SELECT region, SUM(amount) AS total FROM sales WHERE region = $region GROUP BY region",
    connection="analytics",
)
```

Notice SQL strings and parameter mappings pass through **verbatim** to the underlying PEP 249 driver (`$region` for DuckDB, `%(name)s` for `psycopg`, `:name` for SQLite/Oracle) with zero `paramstyle` rewriting.

### 2. PostgreSQL / AWS Aurora (`psycopg` pool or `SQLAlchemy AsyncEngine`)

Use `DBAPIConnection(borrow=pool.connection)` for synchronous `psycopg_pool.ConnectionPool`, or `AsyncClientConnection` for async-native `SQLAlchemy AsyncEngine` / `asyncpg` with per-request session cleanup on `AsyncExitStack`:

```python
import os
from contextlib import AsyncExitStack
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import text
from webcompy.rpc import RpcRequestContext
from webcompy_data_server import AsyncClientConnection, DataServerPlugin


def make_pg_connection() -> AsyncClientConnection[tuple]:
    def _open():
        engine = create_async_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
        return (engine, async_sessionmaker(engine, expire_on_commit=False))

    async def _close(pair):
        engine, _ = pair
        await engine.dispose()

    async def _request_scope(pair, ctx: RpcRequestContext, stack: AsyncExitStack):
        _, session_factory = pair
        session: AsyncSession = await stack.enter_async_context(session_factory())
        tenant_id = ctx.headers.get("x-tenant-id", "")
        if tenant_id:
            await session.execute(text("SELECT set_config('app.tenant_id', :tid, true)"), {"tid": tenant_id})
        return session

    return AsyncClientConnection(
        open_fn=_open,
        close_fn=_close,
        request_scope_fn=_request_scope,
        scope="request",       # enforces cache_scope != "global"
        cache_scope="user",
        name="pg",
    )
```

### 3. Cloudflare D1 (`AsyncClientConnection` + `httpx.AsyncClient`)

Wrap an `httpx.AsyncClient` inside `AsyncClientConnection` targeting either Cloudflare's D1 REST API or a low-latency Cloudflare D1 Proxy Worker:

```python
import os
import httpx
from webcompy_data_server import AsyncClientConnection, DataServerPlugin

d1_conn = AsyncClientConnection(
    name="d1",
    open_fn=lambda: httpx.AsyncClient(
        base_url=os.environ["D1_PROXY_URL"],
        headers={"Authorization": f"Bearer {os.environ['D1_PROXY_TOKEN']}"},
        timeout=10.0,
    ),
    close_fn=lambda client: client.aclose(),
)

plugin = DataServerPlugin(connections={"d1": d1_conn}, rpc_registries=[rpc_registry])


@plugin.bind_query(rpc_registry, list_orders, connection="d1")
async def _list_orders_d1(client: httpx.AsyncClient, params: OrderFilter) -> OrderList:
    resp = await client.post("/query", json={"sql_key": "orders.by_region", "region": params.region})
    resp.raise_for_status()
    rows = resp.json()["results"]
    return OrderList(items=[OrderRow(**r) for r in rows])
```

### 4. Snowflake / SPCS Caller's Rights (`DBAPIConnection` + `scope="request"`)

Inside Snowpark Container Services (SPCS), each request delivers an ingress `Sf-Context-Current-User-Token` header. Use `scope="request"` with a `factory(ctx: RpcRequestContext)` callable so every request opens and closes an isolated Caller's Rights connection via `AsyncExitStack` without sharing credentials or `cache_scope="global"` across users (indexing `ctx.headers["sf-context-current-user-token"]` fails closed when Caller's Rights is mandatory, whereas `templates/closed-network-spcs/server.py` uses `.get(...)` to allow falling back to the SPCS session token when optional):

```python
import os
import snowflake.connector
from webcompy.rpc import RpcRequestContext
from webcompy_data_server import DBAPIConnection


def _open_spcs_conn(ctx: RpcRequestContext):
    user_token = ctx.headers["sf-context-current-user-token"]
    with open("/snowflake/session/token", encoding="utf-8") as fh:
        spcs_token = fh.read().strip()
    return snowflake.connector.connect(
        host=os.environ["SNOWFLAKE_HOST"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        authenticator="oauth",
        token=f"{spcs_token}.{user_token}",
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
    )


snowflake_conn = DBAPIConnection(
    name="snowflake",
    factory=_open_spcs_conn,
    scope="request",
    cache_scope="user",
)
```

## Testing

Use Layer 1 (`FakeConnection` / `InMemorySQLiteConnection`) and Layer 2 (`create_test_data_plugin()`, defaulting to `file_path=None, load_env=False` so developer workstation files never leak into tests) alongside `test_rpc_context()` from `webcompy_testing`:

```python
from webcompy_data_server.testing import InMemorySQLiteConnection, create_test_data_plugin
from webcompy_server._plugin import ServerPluginRunner
from webcompy_testing import test_rpc_context

conn = InMemorySQLiteConnection(schema_sql="CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
plugin = create_test_data_plugin(connections={"default": conn}, rpc_registries=[rpc_registry])
```

## Next steps

- Deploy these connectors with complete project layouts in [Deployment Templates](/documents/server/deployment-templates).
- Declare shared contracts and SWR hooks in [Data Contracts & SWR Cache](/documents/advanced/data-contracts-and-cache).
- Pair server connectors with browser offline SQLite sync in [Local SQLite Worker & Table Sync](/documents/advanced/local-sqlite-and-sync).
- Embed `DataServerPlugin` inside host FastAPI apps in [ASGI Integration](/documents/server/asgi-integration) and test server handlers in [Testing](/documents/server/testing).
- Full API: [Data Packages API](/documents/api/data-packages).
