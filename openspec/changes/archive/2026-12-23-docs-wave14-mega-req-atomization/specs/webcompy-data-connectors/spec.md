# Delta for webcompy-data-connectors

## REMOVED Requirements

### Requirement: DBAPIConnection SHALL adapt any PEP 249 driver off the asyncio event loop with transparent SQL passthrough [REQ-DATACTR-002]
**Reason**: Combined `DBAPIConnection` off-loop PEP 249 adapter (`REQ-DATACTR-002`) with the `SQLiteConnection` preset (`REQ-DATACTR-005`).
**Migration**: Split into `REQ-DATACTR-002` and `REQ-DATACTR-005`.

### Requirement: AsyncClientConnection SHALL wrap async-native database and HTTP clients with uniform lifecycle and RPC glue [REQ-DATACTR-004]
**Reason**: Mixed public `AsyncClientConnection` API (`api` boundary, `REQ-DATACTR-004`) with per-request scoping & `DataServerPlugin` integration (`contract` boundary, `REQ-DATACTR-006`).
**Migration**: Split into `REQ-DATACTR-004` and `REQ-DATACTR-006`.

## ADDED Requirements

### Requirement: DBAPIConnection adapts PEP 249 drivers off-loop with SQL passthrough [REQ-DATACTR-002]

- **Boundary**: `api`

`DBAPIConnection` (`type = "dbapi"`, `DBAPIConnectionProto`, `DBAPICursorProto`, `DBAPIFactory`, `DBAPIBorrow`) SHALL require exactly one of `factory` (`factory(ctx)` in request scope) or pool `borrow`, run blocking calls on a bounded `ThreadPoolExecutor` (`max_workers=4` default), pass SQL/params to `cursor.execute()` unmodified, map rows via `cursor.description`, commit/rollback mutations, stream `fetchmany(chunk_size)`, and close on `close()`.

#### Scenario: [API] PEP 249 adapter executes queries, mutations, and chunked streaming off-loop

- **WHEN** `DBAPIConnection` wraps a `factory` or `borrow` and runs concurrent query, mutation, and streaming contracts
- **THEN** concurrent coroutines SHALL run, SQL/params SHALL pass unmodified, mutations SHALL commit/rollback, streaming SHALL yield `fetchmany(chunk_size)` chunks, and `close()` SHALL shut down the executor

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
