# WebComPy Data Connectors Specification

## Purpose

Defines the zero-third-party-driver universal database and async client adapters shipped in `webcompy-data-server`: lazy optional `pyarrow` loading, the PEP 249 (DB-API 2.0) off-loop `DBAPIConnection` adapter and stdlib `SQLiteConnection` preset with transparent SQL passthrough and duck-typed Arrow IPC extraction over `WCPB`, and the generic `AsyncClientConnection[TClient]` wrapper for async-native clients.

## Requirements

### Requirement: Optional pyarrow dependency SHALL load lazily with actionable installation messages [REQ-DATACTR-001]

- **Boundary**: `api`

`webcompy_data_server` SHALL import successfully with only base dependencies and SHALL NOT import `pyarrow` or third-party database drivers at import time. Arrow IPC use SHALL import `pyarrow` lazily and SHALL raise `ImportError` instructing `pip install "webcompy-data-server[arrow]"` when `pyarrow` is absent.

#### Scenario: [API] Importing webcompy_data_server without optional extras installed

- **WHEN** `import webcompy_data_server` runs with only base dependencies (`webcompy`, `webcompy-server`, `webcompy-data`)
- **THEN** import SHALL succeed with `pyarrow` and third-party driver modules absent, and Arrow IPC extraction without `pyarrow` SHALL raise `ImportError` instructing `pip install "webcompy-data-server[arrow]"`

### Requirement: DBAPIConnection adapts PEP 249 drivers off-loop with SQL passthrough [REQ-DATACTR-002]

- **Boundary**: `api`

`DBAPIConnection` (`type = "dbapi"`, `DBAPIConnectionProto`, `DBAPICursorProto`, `DBAPIFactory`, `DBAPIBorrow`) SHALL require exactly one of `factory` (`factory(ctx)` in request scope) or pool `borrow`, run blocking calls on a bounded `ThreadPoolExecutor` (`max_workers=4` default), pass SQL/params to `cursor.execute()` unmodified, map rows via `cursor.description`, commit/rollback mutations, stream `fetchmany(chunk_size)`, and close on `close()`.

#### Scenario: [API] PEP 249 adapter executes queries, mutations, and chunked streaming off-loop

- **WHEN** `DBAPIConnection` wraps a `factory` or `borrow` and runs concurrent query, mutation, and streaming contracts
- **THEN** concurrent coroutines SHALL run, SQL/params SHALL pass unmodified, mutations SHALL commit/rollback, streaming SHALL yield `fetchmany(chunk_size)` chunks, and `close()` SHALL shut down the executor

### Requirement: DBAPIConnection SHALL support duck-typed Arrow IPC extraction over WCPB [REQ-DATACTR-003]

- **Boundary**: `contract`

When an `ArrowTableBytes` query or streaming contract runs on `DBAPIConnection` and the cursor exposes a duck-typed Arrow method, `DBAPIConnection` SHALL invoke that method off-loop and return Arrow IPC bytes over WCPB v1 without `fetchall()` or Python row-dict materialization. Without an Arrow method, it SHALL build `ArrowTableBytes` from fetched rows instead.

#### Scenario: [Contract] Duck-typed Arrow cursor streams ArrowTableBytes over WCPB

- **WHEN** a cursor implements `fetch_arrow_table()`/`to_arrow_table()`/`fetch_arrow_all()` for a query or `fetch_arrow_batches()`/`fetch_record_batch()`/`to_arrow_reader()` for streaming and serves `ArrowTableBytes` contracts
- **THEN** `DBAPIConnection` SHALL invoke the Arrow method off-loop, return valid Arrow IPC bytes inside `ArrowTableBytes` over WCPB v1, and record zero `fetchall()` calls

### Requirement: AsyncClientConnection wraps async-native clients with lifecycle hooks [REQ-DATACTR-004]

- **Boundary**: `api`

`AsyncClientConnection[TClient]` (`type = "async_client"`) SHALL accept sync-or-async `open_fn` (`AsyncOpenFn`), optional sync-or-async `close_fn` (`AsyncCloseFn`) and `healthcheck_fn` (`AsyncHealthcheckFn`), and optional async `request_scope_fn` (`AsyncRequestScopeFn`), exposing `open()`, `close()`, and `healthcheck()` lifecycle hooks.

#### Scenario: [API] AsyncClientConnection lifecycle hooks invoke open_fn, healthcheck_fn, and close_fn

- **WHEN** `AsyncClientConnection(open_fn=..., close_fn=..., healthcheck_fn=...)` opens, checks health, and closes
- **THEN** `open_fn`, `healthcheck_fn`, and `close_fn` SHALL execute in order for both sync and async functions

### Requirement: SQLiteConnection provides a stdlib SQLite DBAPI preset [REQ-DATACTR-005]

- **Boundary**: `api`

`webcompy_data_server` SHALL export `SQLiteConnection` (`type = "sqlite"`) as a `DBAPIConnection` preset using stdlib `sqlite3` with `read_only`, `pragmas`, `schema_sql`, `max_workers=1`, and `chunk_size=500` defaults.

#### Scenario: [API] SQLiteConnection preset configures single-writer stdlib sqlite3

- **WHEN** `SQLiteConnection` opens with `pragmas` and `schema_sql` (and `read_only=True` on read connections)
- **THEN** `max_workers` SHALL default to `1`, `chunk_size` to `500`, and `schema_sql`/`pragmas` SHALL apply on open

### Requirement: AsyncClientConnection integrates per-request scoping and plugin cache/error policies [REQ-DATACTR-006]

- **Boundary**: `contract`

Under `DataServerPlugin`, `AsyncClientConnection` SHALL run `request_scope_fn(client, ctx, exit_stack)` on request scopes with `AsyncExitStack` teardown, inheriting `BaseConnection` caching, timeout enforcement, and sanitized `-32603` error reporting.

#### Scenario: [Contract] AsyncClientConnection runs per-request scoping with cache and error sanitization

- **WHEN** bound contracts run through `AsyncClientConnection` under `DataServerPlugin`
- **THEN** `request_scope_fn` SHALL enter/exit per request, queries SHALL honor cache/timeout rules, and errors SHALL sanitize secrets and SQL
