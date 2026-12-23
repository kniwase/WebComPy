# Delta for webcompy-data-connectors-testing

## REMOVED Requirements

### Requirement: DBAPIConnection off-loop execution verification [TEST-DATACTR-002]
**Reason**: Split into `TEST-DATACTR-002` (`DBAPIConnection`) and `TEST-DATACTR-005` (`SQLiteConnection` preset).
**Migration**: Split into `TEST-DATACTR-002` and `TEST-DATACTR-005`.

### Requirement: AsyncClientConnection lifecycle verification [TEST-DATACTR-004]
**Reason**: Split into `TEST-DATACTR-004` (`AsyncClientConnection` lifecycle hooks) and `TEST-DATACTR-006` (per-request scoping & plugin integration).
**Migration**: Split into `TEST-DATACTR-004` and `TEST-DATACTR-006`.

## MODIFIED Requirements

### Requirement: Lazy pyarrow import verification [TEST-DATACTR-001]

- **Traces**: `REQ-DATACTR-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; fresh-interpreter `webcompy_data_server` import without `pyarrow`/drivers, blocked `pyarrow` `ImportError` message
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a fresh interpreter importing `webcompy_data_server` leaves `pyarrow`, `sqlite3`, `sqlalchemy`, `duckdb`, and `snowflake` absent from `sys.modules`; with `pyarrow` import blocked, an `ArrowTableBytes` query on a fake connection SHALL raise `ImportError` containing `webcompy-data-server[arrow]`.

#### Scenario: Traced requirement 001 holds

- **WHEN** `webcompy_data_server` is imported in a fresh interpreter and an Arrow query runs with `pyarrow` import blocked
- **THEN** every stated pass criterion SHALL hold with exact equality

### Requirement: Duck-typed Arrow IPC verification [TEST-DATACTR-003]

- **Traces**: `REQ-DATACTR-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; duck-typed `fetch_arrow_table`/`fetch_arrow_batches` cursor vs fallback row-fetch cursor
- **Pass-Criteria**: The traced behavior SHALL hold exactly: fake Arrow cursor unary `row_count` equals `3` and `score` equals `[10, 20, 30]`; streaming yields `2` frames concatenating to `[10, 20, 30]`; `fetchall`/`fetchmany` counts equal `0`/`0`; exact native SQL and parameters are recorded; fallback decodes fetched rows.

#### Scenario: Traced requirement 003 holds

- **WHEN** unary and streaming Arrow contracts run against a fake duck-typed Arrow cursor, and once against a cursor without Arrow methods
- **THEN** every stated pass criterion SHALL hold with exact equality

## ADDED Requirements

### Requirement: DBAPIConnection PEP 249 off-loop verification [TEST-DATACTR-002]

- **Traces**: `REQ-DATACTR-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `factory` vs `borrow`, neither/both `ConnectionConfigError`, off-loop concurrent steps, unmodified SQL/params, commit/rollback, `fetchmany(chunk_size)`, `close()`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: exact SQL/params at `cursor.execute`; commit/rollback `1`/`0` on success, `0`/`1` on failure; `chunk_size=2` over 4 rows yields `2` chunks; concurrent steps equal `5`; neither/both `factory`/`borrow` raises `ConnectionConfigError`; `close()` shuts down executor.

#### Scenario: Traced requirement 002 holds

- **WHEN** query, mutation, streaming, `factory`, and `borrow` cases run against fake PEP 249 connections
- **THEN** every stated pass criterion SHALL hold with exact equality

### Requirement: AsyncClientConnection lifecycle hook verification [TEST-DATACTR-004]

- **Traces**: `REQ-DATACTR-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; sync and async `open_fn`, `healthcheck_fn`, `close_fn` execution
- **Pass-Criteria**: The traced behavior SHALL hold exactly: sync and async `open_fn` initialize the client on `open()`, `healthcheck_fn` reports status on `healthcheck()`, and `close_fn` disposes on `close()`.

#### Scenario: Traced requirement 004 holds

- **WHEN** `AsyncClientConnection` opens, checks health, and closes with sync and async lifecycle callables
- **THEN** call order and returned health statuses SHALL hold with exact equality

### Requirement: SQLiteConnection preset verification [TEST-DATACTR-005]

- **Traces**: `REQ-DATACTR-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `SQLiteConnection` defaults (`max_workers=1`, `chunk_size=500`), `pragmas`, `schema_sql`, `read_only=True`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `SQLiteConnection` defaults `max_workers` to `1` and `chunk_size` to `500`, applies `pragmas` and `schema_sql` on open, and rejects writes when `read_only=True`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `SQLiteConnection` opens with `pragmas`, `schema_sql`, and `read_only=True`
- **THEN** defaults, schema/pragma application, and read-only enforcement SHALL hold with exact equality

### Requirement: AsyncClientConnection per-request scoping and plugin verification [TEST-DATACTR-006]

- **Traces**: `REQ-DATACTR-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `request_scope_fn` + `AsyncExitStack` enter/exit counts, `DataServerPlugin` cache/timeout, sanitized `-32603` error
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `enter`/`exit` counts are equal and nonzero, cached repeats return initial values until invalidation, and failures emit `Database operation failed` without secret, host, or SQL fragments.

#### Scenario: Traced requirement 006 holds

- **WHEN** bound query, mutation, and failing contracts run through `AsyncClientConnection` under `DataServerPlugin`
- **THEN** scope teardown counts, cached responses, and sanitized error messages SHALL hold with exact equality
