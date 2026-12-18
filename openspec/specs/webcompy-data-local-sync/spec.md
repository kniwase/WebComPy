# WebComPy Data Local Sync Specification

## Purpose

Defines the browser-local SQLite Single-Writer worker (`SqliteWorkerConnection`), 3-layer read-only query defense (`set_authorizer` and `PRAGMA query_only`), 2-tier IndexedDB snapshot durability with synchronous COMMIT-turn serialization and flush barriers, atomic `TableSyncSpec` server-to-local synchronization (`replace` and watermark `upsert`), and sub-millisecond `SqliteTestHarness` reset/dump utilities.

## Requirements

### Requirement: SqliteWorkerConnection SHALL isolate SQL inside the worker and enforce engine-level read-only queries

`SqliteWorkerConnection` SHALL import `sqlite3` lazily inside the worker, restore persisted bytes from `inject(INDEXED_DB_PORT_KEY)` before running `schema_sql`, bind typed `QueryContract` and `MutationContract` handlers onto `worker.rpc` with zero raw-SQL RPC endpoints, forbid nested `WorkerPoolExecutor` calls (Leaf-Worker DAG rule), and wrap every `bind_query` call in `set_authorizer` + `PRAGMA query_only = ON` denying writes, DDL, and `ATTACH`.

#### Scenario: Query handler attempting INSERT, DDL, or ATTACH is denied by SQLite set_authorizer

- **WHEN** a handler bound via `conn.bind_query(contract, bad_handler)` attempts `INSERT`, `UPDATE`, `DELETE`, `CREATE TABLE`, `DROP TABLE`, or `ATTACH DATABASE`
- **THEN** SQLite SHALL reject the statement with `DatabaseError` (`not authorized`), leave database state unchanged, and restore normal authorizer state in `finally:` for subsequent `bind_mutation` calls

### Requirement: SqliteWorkerConnection SHALL serialize writes with 2-tier durability, flush barriers, and synchronous COMMIT-turn snapshots

`SqliteWorkerConnection` SHALL serialize SQLite connection execution (both `bind_query` and mutations/imports/resets) under an `asyncio.Lock` (`_conn_lock`) so connection-global `set_authorizer`/`PRAGMA query_only` toggles and `BEGIN IMMEDIATE ... COMMIT` (`ROLLBACK` on error) transactions cannot interleave across `await` boundaries, while capturing `conn.serialize()` (or temp-file `backup()`) synchronously in the `COMMIT` turn before releasing `_conn_lock`. `durability="immediate"` SHALL await coalesced `IndexedDBPort.put()` after releasing `_conn_lock`; `durability="debounced"` SHALL return after `COMMIT` + sync snapshot and persist on timer or explicit `await source.flush()`.

#### Scenario: Synchronous COMMIT-turn snapshot prevents concurrent await interleaving and flush barrier guarantees IndexedDB durability

- **WHEN** multiple `WorkerPoolExecutor` tasks concurrently write batches to `SqliteWorkerConnection(..., durability="debounced")` via `inject_worker_peer(db_worker)` and the caller awaits `await worker_source.flush()`
- **THEN** every snapshot SHALL reflect a clean post-`COMMIT` boundary with zero mid-transaction interleaving, and `IndexedDBPort.get(storage_key)` SHALL contain all committed rows immediately after `await worker_source.flush()` returns

#### Scenario: Validated .db export_bytes and import_bytes interoperate with webcompy.files

- **WHEN** `export_bytes()` is called on `SqliteWorkerConnection` and passed to `import_bytes(data)` on another instance
- **THEN** `import_bytes` SHALL verify the 16-byte `"SQLite format 3\x00"` header (raising `ValueError` on non-SQLite bytes without corrupting active state), deserialize the database, and persist it to `IndexedDBPort`

### Requirement: TableSyncSpec and use_table_sync SHALL synchronize server datasets into SqliteWorkerConnection atomically

`TableSyncSpec`, `SyncEngine`, `conn.bind_table_sync`, and `use_table_sync` SHALL pull data from a `server_source` `QueryContract` or `StreamingQueryContract` into `SqliteWorkerConnection`. `mode="replace"` SHALL replace target rows inside `BEGIN IMMEDIATE ... COMMIT`; `mode="upsert"` SHALL track cursors in `_webcompy_sync_meta(dataset, cursor, synced_at)` and apply upserts, tombstones, and cursor updates in one transaction before `flush()` and tag invalidation.

#### Scenario: Watermark upsert synchronization applies delta rows and tombstones atomically and invalidates local queries

- **WHEN** `use_table_sync` runs a `mode="upsert"` `TableSyncSpec` across an initial sync (`cursor=None -> "c1"`) and a delta sync (`cursor="c1" -> "c2"`) carrying updated rows and deleted IDs
- **THEN** `_webcompy_sync_meta` and target table rows SHALL advance atomically to `"c2"`, persisted in `IndexedDBPort`, and active local `use_query` hooks matching `invalidates_tags` SHALL refresh automatically
- **WHEN** a mid-sync failure occurs before `COMMIT`
- **THEN** both table rows and `_webcompy_sync_meta` cursor SHALL roll back cleanly to `"c1"`

### Requirement: SqliteTestHarness SHALL provide sub-millisecond in-memory seed resets and failure .db artifact dumps for Layer 4 E2E tests

`webcompy_data.testing` SHALL export `SqliteTestHarness` supporting pre-built binary SQLite seed generation (`build_seed_bytes`), between-test in-memory database reset via `deserialize(seed_bytes)` without re-executing schema DDL or row inserts, and `dump_to(path)` exporting the current `.db` byte image on test failure for offline `sqlite3` CLI inspection.

#### Scenario: Resetting stateful E2E SQLite state between tests via deserialize and dumping on failure

- **WHEN** a test mutates rows through `WorkerDataSource(db_worker)`, calls `await harness.dump_to(tmp_path / "failed.db")`, and then calls `await harness.reset()`
- **THEN** `failed.db` SHALL be a valid SQLite database containing the mutated rows, and after `await harness.reset()` subsequent queries SHALL observe the exact pristine seed state
