# WebComPy Data Connectors Specification

## Purpose

Defines the zero-third-party-driver universal database and async client adapters shipped in `webcompy-data-server`: lazy optional `pyarrow` loading, the PEP 249 (DB-API 2.0) off-loop `DBAPIConnection` adapter and stdlib `SQLiteConnection` preset with transparent SQL passthrough and duck-typed Arrow IPC extraction over `WCPB`, and the generic `AsyncClientConnection[TClient]` wrapper for async-native clients.

## Requirements

### Requirement: Optional pyarrow dependency SHALL load lazily with actionable installation messages

`webcompy_data_server` SHALL keep base imports free of optional third-party database drivers or `pyarrow`, importing `pyarrow` lazily only when Arrow IPC serialization is invoked and raising `ImportError` instructing `pip install "webcompy-data-server[arrow]"` when missing.

#### Scenario: Importing webcompy_data_server without optional extras installed

- **WHEN** `import webcompy_data_server` runs with only base dependencies (`webcompy`, `webcompy-server`, `webcompy-data`)
- **THEN** import SHALL succeed with zero third-party DB driver or `pyarrow` imports, and invoking Arrow IPC extraction without `pyarrow` SHALL raise `ImportError` instructing `pip install "webcompy-data-server[arrow]"`

### Requirement: DBAPIConnection SHALL adapt any PEP 249 driver off the asyncio event loop with transparent SQL passthrough

`DBAPIConnection` (`type = "dbapi"`, with stdlib `SQLiteConnection` preset `type = "sqlite"`) SHALL accept either a connection `factory` (sync or request-scoped `factory(ctx)`) or a pool `borrow` context manager implementing PEP 249 (`cursor`, `commit`, `rollback`, `close`). It SHALL execute blocking calls on a bounded `ThreadPoolExecutor`, pass SQL and parameters transparently without rewriting `paramstyle`, map rows via `cursor.description`, commit/rollback on `bind_mutation`, and stream chunks via `fetchmany(chunk_size)`.

#### Scenario: PEP 249 adapter executes queries, mutations, and chunked streaming off-loop without blocking ASGI

- **WHEN** `DBAPIConnection` wraps a PEP 249 connection factory or pool `borrow` context manager and executes `bind_query`, `bind_mutation` (commit on success, rollback on error), and `bind_streaming_query` concurrently with event-loop coroutines
- **THEN** the asyncio event loop SHALL remain responsive, SQL and parameters SHALL reach `cursor.execute()` unmodified, rows SHALL map into the contract's result type, and `close()` SHALL shut down the executor and managed connections cleanly

### Requirement: DBAPIConnection SHALL support duck-typed Arrow IPC extraction over WCPB

When a `QueryContract[..., ArrowTableBytes]` or `StreamingQueryContract[..., ArrowTableBytes]` executes on `DBAPIConnection` and the underlying PEP 249 cursor exposes Arrow methods (`fetch_arrow_table`, `fetch_arrow_all`, `fetch_record_batch`, or `fetch_arrow_batches`), `DBAPIConnection` SHALL serialize Arrow tables or batches directly into `ArrowTableBytes` over `WCPB` v1 without intermediate Python row-dict materialization.

#### Scenario: Duck-typed Arrow cursor streams ArrowTableBytes over WCPB without row-dict conversion

- **WHEN** a `DBAPIConnection` cursor implements `fetch_arrow_table()` / `fetch_arrow_batches()` and serves `QueryContract[..., ArrowTableBytes]` and `StreamingQueryContract[..., ArrowTableBytes]`
- **THEN** `DBAPIConnection` SHALL invoke the cursor's Arrow interface off-loop and return valid Arrow IPC bytes inside `ArrowTableBytes` over `WCPB` v1 without calling `fetchall()` or allocating Python row dicts

### Requirement: AsyncClientConnection SHALL wrap async-native database and HTTP clients with uniform lifecycle and RPC glue

`AsyncClientConnection[TClient]` (`type = "async_client"`) SHALL accept `open_fn`, optional `close_fn`, optional `healthcheck_fn`, and optional `request_scope_fn(client, ctx, exit_stack)` to integrate arbitrary async clients (such as `SQLAlchemy AsyncEngine`, `asyncpg`, or `httpx.AsyncClient`) into `DataServerPlugin` with uniform `bind_query`, `bind_mutation`, `bind_streaming_query`, `ServerCacheStore`, `AsyncExitStack` teardown, and error sanitization.

#### Scenario: AsyncClientConnection manages async pool lifecycle and per-request scoped sessions

- **WHEN** an application registers `AsyncClientConnection(open_fn=..., close_fn=..., request_scope_fn=...)` on `DataServerPlugin` and invokes bound query and mutation contracts
- **THEN** `open_fn` SHALL initialize the client on `on_startup`, `request_scope_fn` SHALL register per-request cleanup on `inject(AsyncExitStack)`, queries SHALL honor `ServerCacheStore` and timeout rules, and `close_fn` SHALL dispose the client on `on_shutdown`
