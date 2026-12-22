# Spec Delta

## ADDED Requirements

### Requirement: Optional pyarrow dependency SHALL load lazily with actionable installation messages [REQ-DATACTR-001]

- **Boundary**: `api`

`webcompy_data_server` SHALL import successfully with only base dependencies and SHALL NOT import `pyarrow` or third-party database drivers at import time. Arrow IPC use SHALL import `pyarrow` lazily and SHALL raise `ImportError` instructing `pip install "webcompy-data-server[arrow]"` when `pyarrow` is absent.

#### Scenario: [API] Importing webcompy_data_server without optional extras installed

- **WHEN** `import webcompy_data_server` runs with only base dependencies (`webcompy`, `webcompy-server`, `webcompy-data`)
- **THEN** import SHALL succeed with `pyarrow` and third-party driver modules absent, and Arrow IPC extraction without `pyarrow` SHALL raise `ImportError` instructing `pip install "webcompy-data-server[arrow]"`

### Requirement: DBAPIConnection SHALL adapt any PEP 249 driver off the asyncio event loop with transparent SQL passthrough [REQ-DATACTR-002]

- **Boundary**: `api`

`DBAPIConnection` (`type = "dbapi"`, `SQLiteConnection` preset `type = "sqlite"`) SHALL require exactly one of a PEP 249 `factory` (`factory(ctx)` only in request scope) or a pool `borrow` context manager, and SHALL run blocking calls on a bounded executor (defaults `max_workers=4`, SQLite preset `1`) passing SQL and parameters to `cursor.execute()` unmodified.

#### Scenario: [API] PEP 249 adapter executes queries, mutations, and chunked streaming off-loop

- **WHEN** `DBAPIConnection` wraps a `factory` or pool `borrow` and executes bound query, mutation, and streaming contracts concurrently with other coroutines
- **THEN** the concurrent coroutine SHALL complete its scheduled steps, SQL and parameters SHALL reach `cursor.execute()` unmodified, rows SHALL map via `cursor.description`, mutations SHALL commit on success and rollback on error, streaming SHALL yield `fetchmany(chunk_size)` chunks, and `close()` SHALL shut down the executor and close the managed singleton connection

### Requirement: DBAPIConnection SHALL support duck-typed Arrow IPC extraction over WCPB [REQ-DATACTR-003]

- **Boundary**: `contract`

When an `ArrowTableBytes` query or streaming contract runs on `DBAPIConnection` and the cursor exposes a duck-typed Arrow method, `DBAPIConnection` SHALL invoke that method off-loop and return Arrow IPC bytes over WCPB v1 without `fetchall()` or Python row-dict materialization. Without an Arrow method, it SHALL build `ArrowTableBytes` from fetched rows instead.

#### Scenario: [Contract] Duck-typed Arrow cursor streams ArrowTableBytes over WCPB

- **WHEN** a cursor implements `fetch_arrow_table()`/`to_arrow_table()`/`fetch_arrow_all()` for a query or `fetch_arrow_batches()`/`fetch_record_batch()`/`to_arrow_reader()` for streaming and serves `ArrowTableBytes` contracts
- **THEN** `DBAPIConnection` SHALL invoke the Arrow method off-loop, return valid Arrow IPC bytes inside `ArrowTableBytes` over WCPB v1, and record zero `fetchall()` calls

### Requirement: AsyncClientConnection SHALL wrap async-native database and HTTP clients with uniform lifecycle and RPC glue [REQ-DATACTR-004]

- **Boundary**: `contract`

`AsyncClientConnection[TClient]` (`type = "async_client"`) SHALL accept a sync-or-async `open_fn`, optional sync-or-async `close_fn` and `healthcheck_fn`, and async `request_scope_fn(client, ctx, exit_stack)`, integrating the client into `DataServerPlugin` bindings with cache, timeout, exit-stack teardown, and error sanitization from the base connection.

#### Scenario: [Contract] AsyncClientConnection manages client lifecycle and per-request scoped sessions

- **WHEN** an application registers `AsyncClientConnection(open_fn=..., close_fn=..., request_scope_fn=...)` on `DataServerPlugin` and invokes bound query and mutation contracts
- **THEN** `open_fn` SHALL initialize the client on startup, `request_scope_fn` SHALL register per-request cleanup on the request exit stack, queries SHALL honor cache and timeout rules with sanitized errors, and `close_fn` SHALL dispose the client on shutdown

## REMOVED Requirements

### Requirement: Optional pyarrow dependency SHALL load lazily with actionable installation messages
**Reason**: Replaced by refreshed `[REQ-DATACTR-001]`.
**Migration**: See ADDED `[REQ-DATACTR-001]` above; the unnumbered original title is retired.

### Requirement: DBAPIConnection SHALL adapt any PEP 249 driver off the asyncio event loop with transparent SQL passthrough
**Reason**: Replaced by refreshed `[REQ-DATACTR-002]`.
**Migration**: See ADDED `[REQ-DATACTR-002]` above; the unnumbered original title is retired.

### Requirement: DBAPIConnection SHALL support duck-typed Arrow IPC extraction over WCPB
**Reason**: Replaced by refreshed `[REQ-DATACTR-003]`.
**Migration**: See ADDED `[REQ-DATACTR-003]` above; the unnumbered original title is retired.

### Requirement: AsyncClientConnection SHALL wrap async-native database and HTTP clients with uniform lifecycle and RPC glue
**Reason**: Replaced by refreshed `[REQ-DATACTR-004]`.
**Migration**: See ADDED `[REQ-DATACTR-004]` above; the unnumbered original title is retired.
