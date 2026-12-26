## MODIFIED Requirements

### Requirement: TableSyncSpec and use_table_sync SHALL synchronize server datasets into SqliteWorkerConnection atomically [REQ-DATASYNC-003]

- **Boundary**: `api`

`webcompy.data` SHALL export `TableSyncSpec`, `SyncEngine`, `SyncMode`, `SyncRunResult`, `TableSyncResult`, `SYNC_META_TABLE_SQL`, and `use_table_sync`, while `SqliteWorkerConnection.bind_table_sync()` registers sync targets. `replace` swaps rows in one transaction; `upsert` applies rows, tombstones, and cursor per batch, calling `flush()` before tag invalidation.

#### Scenario: [API] Watermark upsert synchronization applies delta rows and tombstones atomically

- **WHEN** `use_table_sync` runs `mode="upsert"` from cursor `None` to `"c1"`, then from `"c1"` to `"c2"` with updated rows and deleted IDs, including a primary key already present
- **THEN** rows and the sync-metadata cursor SHALL advance to `"c2"`, persisted after `flush()`, exactly one row SHALL exist for the repeated primary key with the new values, and queries with configured invalidation tags SHALL refresh
- **WHEN** a batch fails before `COMMIT` from a constraint error or duplicate key
- **THEN** that batch rows and cursor SHALL roll back to the pre-batch cursor, and tag invalidation SHALL NOT run for the failed batch
- **WHEN** a later streaming `upsert` batch fails after earlier batches committed
- **THEN** earlier committed batches SHALL remain, the failed batch SHALL roll back, and the sync SHALL raise without `flush()` or tag invalidation for the failed batch

### Requirement: SqliteTestHarness SHALL provide sub-millisecond in-memory seed resets and failure .db artifact dumps for Layer 4 E2E tests [REQ-DATASYNC-004]

- **Boundary**: `api`

`webcompy.data.testing` SHALL export `SqliteTestHarness` and `build_seed_bytes()`, building seed bytes from schema and seed callbacks, resetting live state without re-running schema inserts, validating seed bytes before replacement, and dumping current bytes to a path.

#### Scenario: [API] Resetting stateful E2E SQLite state between tests and dumping on failure

- **WHEN** a test mutates rows through the worker data source, calls `await harness.dump_to(path)`, then calls `await harness.reset()`
- **THEN** the dumped file SHALL open as SQLite containing the mutated rows, queries after reset SHALL return the exact seed rows, and the persisted store SHALL still hold pre-reset bytes after a default reset
- **WHEN** reset seed bytes fail header or integrity validation
- **THEN** `ValueError` SHALL be raised and live state SHALL equal its pre-reset state
