## ADDED Requirements

### Requirement: Lazy pyarrow import in webcompy_server.data verification [TEST-DATACTR-007]

- **Traces**: `REQ-DATACTR-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; fresh-interpreter `webcompy_server.data` import without `pyarrow`/drivers, blocked `pyarrow` `ImportError` message naming `webcompy-server[arrow]`
- **Pass-Criteria**: SHALL hold: a fresh interpreter importing `webcompy_server.data` leaves `pyarrow`, `sqlite3`, `sqlalchemy`, `duckdb`, and `snowflake` absent from `sys.modules`, and blocked `pyarrow` raises `ImportError` containing `webcompy-server[arrow]`.

#### Scenario: Traced requirement 007 holds

- **WHEN** `webcompy_server.data` is imported in a fresh interpreter and an Arrow query runs with `pyarrow` import blocked
- **THEN** every stated pass criterion SHALL hold with exact equality

## REMOVED Requirements

### Requirement: Lazy pyarrow import verification [TEST-DATACTR-001]
**Reason**: Replaced by `TEST-DATACTR-007` with `REQ-DATACTR-007`.
**Migration**: Run `TEST-DATACTR-007`.
