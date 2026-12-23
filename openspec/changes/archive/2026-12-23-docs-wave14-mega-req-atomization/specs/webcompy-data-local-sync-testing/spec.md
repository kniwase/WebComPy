# Delta for webcompy-data-local-sync-testing

## REMOVED Requirements

### Requirement: Worker isolation and read-only guard verification [TEST-DATASYNC-001]
**Reason**: Split into `TEST-DATASYNC-001`, `TEST-DATASYNC-005`, and `TEST-DATASYNC-006`.
**Migration**: Split across `TEST-DATASYNC-001`, `TEST-DATASYNC-005`, and `TEST-DATASYNC-006`.

### Requirement: Serialized durability, flush, quota, and import verification [TEST-DATASYNC-002]
**Reason**: Split into `TEST-DATASYNC-002` and `TEST-DATASYNC-007`.
**Migration**: Split across `TEST-DATASYNC-002` and `TEST-DATASYNC-007`.

## MODIFIED Requirements

### Requirement: Atomic table sync, conflict, rollback, and partial-failure verification [TEST-DATASYNC-003]

- **Traces**: `REQ-DATASYNC-003`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; `TableSyncSpec`, `SyncEngine`, `SqliteWorkerConnection.bind_table_sync`, `use_table_sync`, replace swap, watermark upsert, tombstones, repeated primary key, failed-batch rollback, later streaming batch failure, tag invalidation after flush
- **Pass-Criteria**: The traced behavior SHALL hold exactly: sync batches apply atomically with stated conflict and rollback outcomes, `flush()` precedes tag invalidation, and earlier committed batches survive later failures.

#### Scenario: Traced requirement 003 holds

- **WHEN** replace and upsert syncs run via `SqliteWorkerConnection.bind_table_sync` and `use_table_sync` through `c1` and `c2` with tombstones, repeated key, failing batch, and failing later streaming batch
- **THEN** row sets, cursor sequence, invalidation counts, and raised errors SHALL equal the exact pass criteria

### Requirement: Seed reset and failure dump verification [TEST-DATASYNC-004]

- **Traces**: `REQ-DATASYNC-004`
- **Tier**: `tier-2`
- **Boundary-Classes**: `api`; `SqliteTestHarness` and `build_seed_bytes()` from `webcompy_data.testing`, seed build, exact reset, default non-persisting reset, invalid seed rejection, failure dump openable as SQLite
- **Pass-Criteria**: The traced behavior SHALL hold exactly: seed reset restores deterministic state without persisting by default, and failed dumps leave the store unchanged.

#### Scenario: Traced requirement 004 holds

- **WHEN** a test builds seed bytes via `build_seed_bytes()`, mutates rows, dumps via `SqliteTestHarness.dump_to`, resets by default, and attempts reset with invalid seed bytes
- **THEN** dumped rows, post-reset rows, persisted bytes, and the raised error SHALL equal the exact pass criteria

## ADDED Requirements

### Requirement: Lazy sqlite3 open and typed handler binding verification [TEST-DATASYNC-001]

- **Traces**: `REQ-DATASYNC-001`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; fresh-import `sqlite3` absence, persisted bytes restored before `schema_sql`, `bind_query`/`bind_mutation` typed registration
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `sqlite3` remains unimported until connection open, persisted bytes restore before `schema_sql`, and only bound typed query/mutation contracts execute.

#### Scenario: Traced requirement 001 holds

- **WHEN** `SqliteWorkerConnection` imports, opens with persisted bytes, and executes bound typed queries/mutations
- **THEN** `sqlite3` import timing, restored state, and bound handler execution SHALL hold with exact equality

### Requirement: Serialized durability and flush barrier verification [TEST-DATASYNC-002]

- **Traces**: `REQ-DATASYNC-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; concurrent serialized commits, `COMMIT`-turn snapshots, `"immediate"` vs `"debounced"` durability, `flush()` barrier, quota failure retry
- **Pass-Criteria**: The traced behavior SHALL hold exactly: serialized commits capture post-`COMMIT` snapshots only, `flush()` persists debounced writes, and quota failures keep committed rows queryable until retry.

#### Scenario: Traced requirement 002 holds

- **WHEN** concurrent writers commit under `"immediate"` and `"debounced"` modes with a transient quota failure cleared before `flush()`
- **THEN** snapshot consistency, warning/error behavior, and persisted rows after `flush()` SHALL hold with exact equality

### Requirement: leaf_worker_guard DAG rejection verification [TEST-DATASYNC-005]

- **Traces**: `REQ-DATASYNC-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; nested `WorkerPoolExecutor.submit` and `map` inside `leaf_worker_guard`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: any nested worker-pool submission or mapping inside `leaf_worker_guard` raises `RuntimeError` with zero nested tasks spawned.

#### Scenario: Traced requirement 005 holds

- **WHEN** a bound SQLite handler attempts `WorkerPoolExecutor.submit` or `map` under `leaf_worker_guard`
- **THEN** `RuntimeError` and zero spawned nested tasks SHALL hold with exact equality

### Requirement: Read-only authorizer and PRAGMA query_only verification [TEST-DATASYNC-006]

- **Traces**: `REQ-DATASYNC-006`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; `INSERT`/`UPDATE`/`DELETE`/`CREATE`/`DROP`/`ATTACH` inside `bind_query`, subsequent `bind_mutation` success
- **Pass-Criteria**: The traced behavior SHALL hold exactly: all six mutating/DDL/ATTACH statement classes raise `DatabaseError` inside `bind_query` leaving state unchanged, and a following `bind_mutation` succeeds.

#### Scenario: Traced requirement 006 holds

- **WHEN** each denied SQL class runs inside `bind_query` followed by a valid `bind_mutation`
- **THEN** `DatabaseError`, unchanged query rows, and mutation success SHALL hold with exact equality

### Requirement: Validated .db export and import verification [TEST-DATASYNC-007]

- **Traces**: `REQ-DATASYNC-007`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; valid `export_bytes()` -> `import_bytes()`, `< 100` bytes, bad `SQLITE_HEADER_MAGIC`, corrupt integrity probe, pending debounced write cancellation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: valid images import, persist, and cancel prior debounced saves; invalid images raise `ValueError` leaving active state unchanged.

#### Scenario: Traced requirement 007 holds

- **WHEN** valid and defective `.db` byte images pass to `import_bytes` after a debounced write
- **THEN** imported rows, debounced-timer cancellation, `ValueError`, and preserved pre-import state SHALL hold with exact equality
