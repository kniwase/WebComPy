## MODIFIED Requirements

### Requirement: SQLiteConnection provides a stdlib SQLite DBAPI preset [REQ-DATACTR-005]

- **Boundary**: `api`

`webcompy_server.data` SHALL export `SQLiteConnection` (`type = "sqlite"`) as a `DBAPIConnection` preset using stdlib `sqlite3` with `read_only`, `pragmas`, `schema_sql`, `max_workers=1`, and `chunk_size=500` defaults.

#### Scenario: [API] SQLiteConnection preset configures single-writer stdlib sqlite3

- **WHEN** `SQLiteConnection` opens with `pragmas` and `schema_sql` (and `read_only=True` on read connections)
- **THEN** `max_workers` SHALL default to `1`, `chunk_size` to `500`, and `schema_sql`/`pragmas` SHALL apply on open

## ADDED Requirements

### Requirement: Optional pyarrow dependency in webcompy_server.data SHALL load lazily with actionable installation messages [REQ-DATACTR-007]

- **Boundary**: `api`

`webcompy_server.data` SHALL import successfully with only base dependencies and SHALL NOT import `pyarrow` or third-party database drivers at import time. Arrow IPC use SHALL import `pyarrow` lazily and SHALL raise `ImportError` instructing `pip install "webcompy-server[arrow]"` when `pyarrow` is absent.

#### Scenario: [API] Importing webcompy_server.data without optional extras installed

- **WHEN** `import webcompy_server.data` runs with only base dependencies (`webcompy`, `webcompy-server`)
- **THEN** import SHALL succeed with `pyarrow` and third-party driver modules absent, and Arrow IPC extraction without `pyarrow` SHALL raise `ImportError` instructing `pip install "webcompy-server[arrow]"`

## REMOVED Requirements

### Requirement: Optional pyarrow dependency SHALL load lazily with actionable installation messages [REQ-DATACTR-001]
**Reason**: Replaced by `REQ-DATACTR-007` after consolidating `webcompy-data-server` into `webcompy_server.data`.
**Migration**: Install `webcompy-server[arrow]` or `webcompy[arrow]` and import from `webcompy_server.data`.
