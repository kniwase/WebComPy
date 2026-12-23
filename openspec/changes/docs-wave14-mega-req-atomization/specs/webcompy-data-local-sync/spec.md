# Delta for webcompy-data-local-sync

## REMOVED Requirements

### Requirement: SqliteWorkerConnection SHALL isolate SQL inside the worker and enforce engine-level read-only queries [REQ-DATASYNC-001]
**Reason**: Split worker SQLite connection setup (`REQ-DATASYNC-001`), `leaf_worker_guard` DAG check (`REQ-DATASYNC-005`), and 3-layer read-only defense (`REQ-DATASYNC-006`).
**Migration**: Split across `REQ-DATASYNC-001`, `REQ-DATASYNC-005`, and `REQ-DATASYNC-006`.

### Requirement: SqliteWorkerConnection SHALL serialize writes with 2-tier durability, flush barriers, and synchronous COMMIT-turn snapshots [REQ-DATASYNC-002]
**Reason**: Split serialized durability/flush (`REQ-DATASYNC-002`) from validated `.db` export/import (`REQ-DATASYNC-007`).
**Migration**: Split across `REQ-DATASYNC-002` and `REQ-DATASYNC-007`.

## MODIFIED Requirements

### Requirement: TableSyncSpec and use_table_sync SHALL synchronize server datasets into SqliteWorkerConnection atomically [REQ-DATASYNC-003]

- **Boundary**: `api`

`webcompy_data` SHALL export `TableSyncSpec`, `SyncEngine`, `SyncMode`, `SyncRunResult`, `TableSyncResult`, `SYNC_META_TABLE_SQL`, and `use_table_sync`, while `SqliteWorkerConnection.bind_table_sync()` registers sync targets. `replace` swaps rows in one transaction; `upsert` applies rows, tombstones, and cursor per batch, calling `flush()` before tag invalidation.

#### Scenario: [API] Watermark upsert synchronization applies delta rows and tombstones atomically

- **WHEN** `use_table_sync` runs `mode="upsert"` from cursor `None` to `"c1"`, then from `"c1"` to `"c2"` with updated rows and deleted IDs, including a primary key already present
- **THEN** rows and the sync-metadata cursor SHALL advance to `"c2"`, persisted after `flush()`, exactly one row SHALL exist for the repeated primary key with the new values, and queries with configured invalidation tags SHALL refresh
- **WHEN** a batch fails before `COMMIT` from a constraint error or duplicate key
- **THEN** that batch rows and cursor SHALL roll back to the pre-batch cursor, and tag invalidation SHALL NOT run for the failed batch
- **WHEN** a later streaming `upsert` batch fails after earlier batches committed
- **THEN** earlier committed batches SHALL remain, the failed batch SHALL roll back, and the sync SHALL raise without `flush()` or tag invalidation for the failed batch

### Requirement: SqliteTestHarness SHALL provide sub-millisecond in-memory seed resets and failure .db artifact dumps for Layer 4 E2E tests [REQ-DATASYNC-004]

- **Boundary**: `api`

`webcompy_data.testing` SHALL export `SqliteTestHarness` and `build_seed_bytes()`, building seed bytes from schema and seed callbacks, resetting live state without re-running schema inserts, validating seed bytes before replacement, and dumping current bytes to a path.

#### Scenario: [API] Resetting stateful E2E SQLite state between tests and dumping on failure

- **WHEN** a test mutates rows through the worker data source, calls `await harness.dump_to(path)`, then calls `await harness.reset()`
- **THEN** the dumped file SHALL open as SQLite containing the mutated rows, queries after reset SHALL return the exact seed rows, and the persisted store SHALL still hold pre-reset bytes after a default reset
- **WHEN** reset seed bytes fail header or integrity validation
- **THEN** `ValueError` SHALL be raised and live state SHALL equal its pre-reset state

## ADDED Requirements

### Requirement: SqliteWorkerConnection lazily imports sqlite3 and binds typed SQL handlers [REQ-DATASYNC-001]

- **Boundary**: `contract`

`SqliteWorkerConnection` SHALL import `sqlite3` lazily only when a connection opens in the worker, restore persisted bytes before running `schema_sql`, and expose typed `bind_query()` and `bind_mutation()` bindings with no raw-SQL RPC endpoint.

#### Scenario: [Contract] Lazy sqlite3 import and persisted byte restore before schema

- **WHEN** `SqliteWorkerConnection` imports vs. opens over persisted bytes
- **THEN** `sqlite3` SHALL stay absent on import, load on open, and restore persisted bytes before `schema_sql`

### Requirement: SqliteWorkerConnection serializes transactions with 2-tier durability and flush barriers [REQ-DATASYNC-002]

- **Boundary**: `contract`

`SqliteWorkerConnection` SHALL serialize queries, mutations, imports, and resets under an internal connection lock, capture snapshots synchronously in the `COMMIT` turn, roll back failed mutations, persist per `DurabilityMode` (`"immediate"`/`"debounced"`), and ensure `flush()` awaits every committed snapshot (keeping rows queryable on quota error).

#### Scenario: [Contract] Synchronous COMMIT-turn snapshot and flush barrier

- **WHEN** concurrent debounced writers commit batches (including a quota failure cleared later) and the caller awaits `flush()`
- **THEN** persisted snapshots SHALL reflect post-`COMMIT` boundaries only, quota failures SHALL keep rows queryable without rollback, and `flush()` SHALL persist all committed rows

### Requirement: leaf_worker_guard rejects nested worker-pool execution inside SQLite workers [REQ-DATASYNC-005]

- **Boundary**: `contract`

`leaf_worker_guard` (`webcompy.worker`) SHALL reject nested `WorkerPoolExecutor` submission or mapping from inside a `SqliteWorkerConnection` handler with `RuntimeError`, preserving the acyclic leaf-worker DAG.

#### Scenario: [Contract] Nested worker-pool call inside SQLite handler raises RuntimeError

- **WHEN** a bound SQLite handler attempts to submit work to a worker pool under `leaf_worker_guard`
- **THEN** `RuntimeError` SHALL be raised and zero nested tasks SHALL spawn

### Requirement: SqliteWorkerConnection enforces read-only queries via set_authorizer and PRAGMA query_only [REQ-DATASYNC-006]

- **Boundary**: `contract`

`SqliteWorkerConnection` SHALL execute `bind_query` handlers under a read-only authorizer and `PRAGMA query_only = ON`, denying `INSERT`, `UPDATE`, `DELETE`, DDL, and `ATTACH` with `DatabaseError` and zero mutation, then restoring write permission for subsequent mutations.

#### Scenario: [Contract] Query handler attempting INSERT, DDL, or ATTACH is denied

- **WHEN** a bound query executes `INSERT`, `UPDATE`, `DELETE`, `CREATE TABLE`, `DROP TABLE`, or `ATTACH DATABASE`, followed by a mutation
- **THEN** the query SHALL raise `DatabaseError` leaving state unchanged and the following mutation SHALL succeed

### Requirement: SqliteWorkerConnection validates .db export_bytes and import_bytes [REQ-DATASYNC-007]

- **Boundary**: `contract`

`export_bytes()` and `import_bytes(data)` SHALL validate `.db` images against `>= 100` bytes, the 16-byte `SQLITE_HEADER_MAGIC` header, and an integrity probe before replacing database state, persisting valid imports and cancelling stale pending debounced writes (`ValueError` on invalid input with state preserved).

#### Scenario: [Contract] Validated .db export_bytes and import_bytes interoperate and reject corrupt images

- **WHEN** valid `export_bytes()` output and separately truncated/corrupt bytes pass to `import_bytes(data)`
- **THEN** valid imports SHALL persist and cancel prior debounced saves, while invalid bytes SHALL raise `ValueError` preserving prior state
