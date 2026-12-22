# Spec Delta

## ADDED Requirements

### Requirement: SqliteWorkerConnection SHALL isolate SQL inside the worker and enforce engine-level read-only queries [REQ-DATASYNC-001]

- **Boundary**: `contract`

`SqliteWorkerConnection` SHALL import `sqlite3` lazily in the worker, restore persisted bytes before `schema_sql`, bind only typed `QueryContract` and `MutationContract` handlers with no raw-SQL RPC, reject nested worker-pool calls, and run queries under the read-only authorizer and `PRAGMA query_only = ON`, denying writes, DDL, and `ATTACH`.

#### Scenario: [Contract] Query handler attempting INSERT, DDL, or ATTACH is denied

- **WHEN** a handler bound via `bind_query` attempts `INSERT`, `UPDATE`, `DELETE`, `CREATE TABLE`, `DROP TABLE`, or `ATTACH DATABASE`
- **THEN** the call SHALL raise `DatabaseError` as not authorized, database state SHALL equal its pre-call state, and a following mutation SHALL execute with normal write permission
- **WHEN** a bound handler attempts nested worker-pool work inside the SQLite worker
- **THEN** the attempt SHALL raise `RuntimeError` and no nested task SHALL run

### Requirement: SqliteWorkerConnection SHALL serialize writes with 2-tier durability, flush barriers, and synchronous COMMIT-turn snapshots [REQ-DATASYNC-002]

- **Boundary**: `contract`

`SqliteWorkerConnection` SHALL serialize queries, mutations, imports, and resets so authorizer changes and `BEGIN IMMEDIATE` transactions cannot interleave, capture a snapshot in the `COMMIT` turn, roll back failed mutations, persist by durability mode, and make `flush()` await persistence of every committed snapshot.

#### Scenario: [Contract] Synchronous COMMIT-turn snapshot and flush barrier

- **WHEN** concurrent debounced writers commit batches and the caller awaits `flush()`
- **THEN** every persisted snapshot SHALL reflect a post-`COMMIT` boundary with no mid-transaction rows, and the injected store at `storage_key` SHALL contain all committed rows when `flush()` returns
- **WHEN** persisting a committed snapshot fails with a quota error from the injected store
- **THEN** the committed rows SHALL remain queryable with no rollback of the `COMMIT`, an immediate-mode call SHALL raise the store error, a debounced timer failure SHALL emit `RuntimeWarning`, and a later `flush()` SHALL persist the rows once the store accepts writes

#### Scenario: [Contract] Validated .db export_bytes and import_bytes interoperate

- **WHEN** `export_bytes()` output is passed to `import_bytes(data)` on another connection
- **THEN** imported rows SHALL equal exported rows, the image SHALL persist to the injected store, and a pending debounced persist from before import SHALL NOT overwrite imported state
- **WHEN** `import_bytes(data)` receives bytes below 100 bytes, without the 16-byte SQLite header, or failing the integrity probe
- **THEN** `ValueError` SHALL be raised and active database state SHALL equal its pre-import state

### Requirement: TableSyncSpec and use_table_sync SHALL synchronize server datasets into SqliteWorkerConnection atomically [REQ-DATASYNC-003]

- **Boundary**: `api`

`TableSyncSpec`, `SyncEngine`, `bind_table_sync`, and `use_table_sync` SHALL pull server query or streaming batches into `SqliteWorkerConnection`: `replace` swaps rows in one transaction; `upsert` applies rows, tombstones, and cursor in one transaction per batch, then `flush()` precedes tag invalidation.

#### Scenario: [API] Watermark upsert synchronization applies delta rows and tombstones atomically

- **WHEN** `use_table_sync` runs `mode="upsert"` from cursor `None` to `"c1"`, then from `"c1"` to `"c2"` with updated rows and deleted IDs, including a primary key already present
- **THEN** rows and the sync-metadata cursor SHALL advance to `"c2"`, persisted after `flush()`, exactly one row SHALL exist for the repeated primary key with the new values, and queries with configured invalidation tags SHALL refresh
- **WHEN** a batch fails before `COMMIT` from a constraint error or duplicate key
- **THEN** that batch rows and cursor SHALL roll back to the pre-batch cursor, and tag invalidation SHALL NOT run for the failed batch
- **WHEN** a later streaming `upsert` batch fails after earlier batches committed
- **THEN** earlier committed batches SHALL remain, the failed batch SHALL roll back, and the sync SHALL raise without `flush()` or tag invalidation for the failed batch

### Requirement: SqliteTestHarness SHALL provide sub-millisecond in-memory seed resets and failure .db artifact dumps for Layer 4 E2E tests [REQ-DATASYNC-004]

- **Boundary**: `api`

`SqliteTestHarness` SHALL build seed bytes from schema and an optional seed callback, reset live state to those bytes without re-running schema or seed inserts, validate seed bytes before replacing live state, and dump current database bytes to a caller path for offline inspection.

#### Scenario: [API] Resetting stateful E2E SQLite state between tests and dumping on failure

- **WHEN** a test mutates rows through the worker data source, calls `await harness.dump_to(path)`, then calls `await harness.reset()`
- **THEN** the dumped file SHALL open as SQLite containing the mutated rows, queries after reset SHALL return the exact seed rows, and the persisted store SHALL still hold pre-reset bytes after a default reset
- **WHEN** reset seed bytes fail header or integrity validation
- **THEN** `ValueError` SHALL be raised and live state SHALL equal its pre-reset state

## REMOVED Requirements

### Requirement: SqliteWorkerConnection SHALL isolate SQL inside the worker and enforce engine-level read-only queries
**Reason**: Refreshed in place with `[REQ-DATASYNC-001]`, a single `contract` boundary, observable serialization wording, and the nested worker-pool rejection stated as `RuntimeError`.
**Migration**: See the ADDED requirement with the same title (`REQ-DATASYNC-001`).

### Requirement: SqliteWorkerConnection SHALL serialize writes with 2-tier durability, flush barriers, and synchronous COMMIT-turn snapshots
**Reason**: Refreshed in place with `[REQ-DATASYNC-002]`, a single `contract` boundary, rollback on mutation failure, quota-failure persistence retry, and validated import probing stated without lock internals.
**Migration**: See the ADDED requirement with the same title (`REQ-DATASYNC-002`).

### Requirement: TableSyncSpec and use_table_sync SHALL synchronize server datasets into SqliteWorkerConnection atomically
**Reason**: Refreshed in place with `[REQ-DATASYNC-003]`, a single `api` boundary, per-batch atomicity for streaming upserts, conflict update, rollback, and partial-failure behavior stated without sync-metadata internals.
**Migration**: See the ADDED requirement with the same title (`REQ-DATASYNC-003`).

### Requirement: SqliteTestHarness SHALL provide sub-millisecond in-memory seed resets and failure .db artifact dumps for Layer 4 E2E tests
**Reason**: Refreshed in place with `[REQ-DATASYNC-004]` and a single `api` boundary; seed validation, exact restored rows, and default non-persisting reset are stated without timing assertions in the body.
**Migration**: See the ADDED requirement with the same title (`REQ-DATASYNC-004`).
