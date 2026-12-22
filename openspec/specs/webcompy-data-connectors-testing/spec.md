# webcompy-data-connectors-testing Specification

## Purpose

Verification specification for `webcompy-data-connectors`: each requirement traces exactly one `REQ-DATACTR-*` requirement to deterministic tier-1 pass criteria exercisable in CPython unit tests with fake PEP 249 connections and cursors, a fake async client, blocked `pyarrow` import, and fresh-interpreter import checks, without external database, network, or browser access.

## Requirements

### Requirement: Lazy pyarrow import verification [TEST-DATACTR-001]

- **Traces**: `REQ-DATACTR-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a fresh interpreter importing `webcompy_data_server` leaves `pyarrow`, `sqlite3`, `sqlalchemy`, `duckdb`, and `snowflake` absent from `sys.modules`; with `pyarrow` import blocked, an `ArrowTableBytes` query on a fake connection SHALL raise `ImportError` containing `webcompy-data-server[arrow]`.

#### Scenario: Traced requirement 001 holds

- **WHEN** `webcompy_data_server` is imported in a fresh interpreter and an Arrow query runs with `pyarrow` import blocked
- **THEN** every stated pass criterion SHALL hold with exact equality

### Requirement: DBAPIConnection off-loop execution verification [TEST-DATACTR-002]

- **Traces**: `REQ-DATACTR-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: SHALL hold exactly: exact SQL/params at `cursor.execute`; commit/rollback `1`/`0` on success, `0`/`1` on failure; `chunk_size=2` over 4 rows SHALL yield `2` chunks `[1, 2, 3, 4]`; concurrent steps SHALL equal `5`; `borrow` counts `1`/`1`; `factory(ctx)` SHALL record caller and close at exit; neither/both SHALL raise `ConnectionConfigError`; `close()` SHALL mark singleton closed.

#### Scenario: Traced requirement 002 holds

- **WHEN** query, mutation, streaming, `factory`, and `borrow` cases run against fake or in-memory PEP 249 connections
- **THEN** every stated pass criterion SHALL hold with exact equality

### Requirement: Duck-typed Arrow IPC verification [TEST-DATACTR-003]

- **Traces**: `REQ-DATACTR-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: SHALL hold exactly: fake Arrow cursor unary `row_count` SHALL equal `3` and `score` SHALL equal `[10, 20, 30]`; streaming SHALL yield `2` frames concatenating to `[10, 20, 30]`; `fetchall`/`fetchmany` counts SHALL be `0`/`0`; exact native SQL and parameters SHALL be recorded; the no-Arrow-method fallback SHALL decode to the fetched rows.

#### Scenario: Traced requirement 003 holds

- **WHEN** unary and streaming Arrow contracts run against a fake duck-typed Arrow cursor, and once against a cursor without Arrow methods
- **THEN** every stated pass criterion SHALL hold with exact equality

### Requirement: AsyncClientConnection lifecycle verification [TEST-DATACTR-004]

- **Traces**: `REQ-DATACTR-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: contract
- **Pass-Criteria**: SHALL hold exactly: startup events SHALL equal `[pool_opened]`; a repeated scoped query SHALL return the first value and the post-invalidation query the incremented value; enter/exit counts SHALL be equal and nonzero; shutdown SHALL record one close; failures SHALL surface `Database operation failed` without secret, host, or SQL fragment; sync `open_fn` SHALL be accepted.

#### Scenario: Traced requirement 004 holds

- **WHEN** bound query, mutation, and failing contracts run against a fake async pool through startup and shutdown
- **THEN** every stated pass criterion SHALL hold with exact equality
