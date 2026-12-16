# Tasks

> **Prerequisite**: Execute after Change 2 (`feat-rpc-binary-transport-and-streaming`) and Local-First Track 2 (`feat-blob-and-file-ports` and `feat-indexeddb-storage`) are merged.

## 1. Workspace Package Scaffolding & CI/Release Integration (`packages/webcompy-data`)

- [x] 1.1 Create `packages/webcompy-data/` (`pyproject.toml` depending strictly on lockstep `webcompy` with zero external PyPI dependencies, `README.md`, `LICENSE`, `src/webcompy_data/__init__.py`, and `src/webcompy_data/py.typed`), and register `webcompy-data` in root `pyproject.toml` (`[tool.uv.sources]`, `[tool.ruff.lint.isort]`, `[tool.pyright]`), `packages/webcompy/pyproject.toml` (`data` and `full` extras), and `uv.lock`.
- [x] 1.2 Update `scripts/bump_version.py`, `scripts/verify_built_distributions.py`, `scripts/check-docstrings.py`, `scripts/_api_surface.py`, `.github/workflows/ci.yml`, and `.github/workflows/release.yml` (adding TestPyPI/PyPI OIDC publish jobs for `webcompy-data` ordered after `webcompy`) and verify `python3 scripts/bump_version.py --check` passes.

## 2. Declarative Contracts, Binary Wrappers & `DataSource` DI (`contracts.py`, `types.py`, `tickets.py`, `datasource.py`)

- [x] 2.1 Implement `QueryContract[P, R]`, `MutationContract[P, R]`, and `StreamingQueryContract[P, Chunk]` in `packages/webcompy-data/src/webcompy_data/contracts.py` (composing `Procedure` / `StreamingProcedure`, enforcing reserved `__wcp_data__.*` prefix checks, and exposing zero raw-SQL client endpoints), plus `ArrowTableBytes` (with lazy optional `from_pyarrow`/`to_pyarrow`), `ParquetBytes`, and `DatasetTicket` in `types.py` and `tickets.py`.
- [x] 2.2 Implement `DataSource`, `ServerDataSource` (`"http"`, `"ws"`, or custom `RpcTransport`), `WorkerDataSource` (requiring a `WebWorker` descriptor, enforcing `shared=True`, acquiring a root `RenderContext`-lifetime pinned lease on `_WorkerClientPool` to prevent `WorkerPoolExecutor` idle/cancel collateral `PyWorker.terminate()`, and auto-routing via `inject_worker_peer(worker, shared=True)` inside workers), `provide_data_source()`, and `inject_data_source()` in `datasource.py`.
- [x] 2.3 Add CPython unit tests verifying zero external imports / zero top-level `sqlite3` import on `import webcompy_data`, contract validation, `ArrowTableBytes`/`ParquetBytes` WCPB & worker codec round-trips, `DataSource` DI shadowing, and `WorkerDataSource` root `shared=True` Pinning across `WorkerPoolExecutor` scale-down and `cancel(force=True)`.

## 3. SWR `ClientQueryCache`, `IndexedDBCachePersistence` & Reactive Hooks (`cache.py`, `cache_persistence.py`, `hooks.py`)

- [x] 3.1 Implement per-`DIScope` `ClientQueryCache` in `cache.py` supporting SHA-256-safe canonical parameter keying, singleflight in-flight deduplication, `stale_time` SWR, `gc_time` cleanup, tag and contract `invalidate()`, `get_query_data`/`set_query_data`, and SSR hydration coordination.
- [x] 3.2 Implement `IndexedDBCachePersistence` (`provide_cache_persistence`) in `cache_persistence.py` storing `persist=True` entries as raw `WCPB` binary frames via `inject(INDEXED_DB_PORT_KEY)` with prefix isolation, cold-start L2 hydration before network SWR, and graceful `StorageQuotaError` eviction/degradation.
- [x] 3.3 Implement `use_query`, `use_mutation`, and `use_streaming_query` in `hooks.py` supporting reactive `Signal`/`Computed`/callable `params` and `enabled` inputs, `keep_previous_data`, automatic post-mutation tag/contract invalidation, and deterministic `on_before_destroy` listener and stream cleanup, backed by unit tests with `FakeIndexedDBPort`.

## 4. `SqliteWorkerConnection`: 3-Layer Defense, 2-Tier Durability & Sync Snapshot (`sqlite_worker.py`)

- [x] 4.1 Implement `SqliteWorkerConnection` in `sqlite_worker.py` with lazy worker-only `import sqlite3`, `IndexedDBPort` startup snapshot restoration (`deserialize` + temp-file `backup` fallback) + idempotent `schema_sql` initialization, `bind_query` (enforcing `sqlite3.Connection.set_authorizer` read-only whitelist + `PRAGMA query_only = ON`), `bind_mutation`, and Leaf-Worker DAG guard against nested `WorkerPoolExecutor` calls.
- [x] 4.2 Implement `_conn_lock` SQLite connection serialization (covering `bind_query`, `bind_mutation`, `import_bytes`, and `reset`, with IndexedDB persistence running after lock release), synchronous `COMMIT`-turn `_capture_snapshot_sync()` (`conn.serialize()` before any `await`), 2-tier durability (`durability="immediate"` coalesced `IndexedDBPort.put` vs `durability="debounced"` timer + explicit `__wcp_data__.flush` / `await conn.flush()` RPC barrier), validated temporary-connection `export_bytes()` / `import_bytes()`, and the generic `leaf_worker_guard()` `ContextVar` hook in `packages/webcompy/src/webcompy/worker/_executor.py` checked by `WorkerPoolExecutor` / `use_worker_executor`.
- [x] 4.3 Add unit and `InProcessWorkerPort` integration tests covering `set_authorizer` write/ATTACH/PRAGMA denial (and `WITH RECURSIVE` allowance) inside `bind_query`, `leaf_worker_guard()` `RuntimeError` rejection of `WorkerPoolExecutor` inside SQLite handlers, concurrent `WorkerPoolExecutor` P2P reads/writes + `await source.flush()` durability barrier, synchronous `COMMIT`-turn snapshot isolation, `StorageQuotaError` propagation, and `.db` import/export validation.

## 5. `TableSyncSpec` (`replace` & `upsert`), Layer 3/4 Test Harnesses & Dual-Mode Browser Tests (`sync.py`, `testing.py`)

- [ ] 5.1 Implement `TableSyncSpec`, `SyncEngine`, `SqliteWorkerConnection.bind_table_sync`, and `use_table_sync` in `sync.py` and `hooks.py` supporting atomic `mode="replace"` and watermark `mode="upsert"` (`_webcompy_sync_meta` cursor tracking + tombstones inside `BEGIN IMMEDIATE ... COMMIT` + `flush()` + `ClientQueryCache.invalidate`).
- [ ] 5.2 Implement Layer 3 `FakeQueryClient` (`FakeDataSource`) and Layer 4 `SqliteTestHarness` (`build_seed_bytes`, `<1ms` between-test `deserialize()` reset, and `dump_to()` failure `.db` artifact export) in `testing.py`.
- [ ] 5.3 Add `TestRenderer` component tests (with both `FakeQueryClient` and `InProcessWorkerPort` + `SqliteWorkerConnection`) and dual-mode (`pyodide` and `micropython-worker`) real Chromium browser tests verifying `SqliteWorkerConnection` persistence across reloads, `TableSyncSpec` `replace`/`upsert`, `.db` export/import with `webcompy.files`, and `WorkerPoolExecutor` parallel P2P access.

## 6. Documentation, Spec Index Sync & Quality Verification

- [ ] 6.1 Update `scripts/generate_api_reference.py` to cover `webcompy_data`, introduce the initial `docs_app/documents/api_data_packages.md` skeleton (to be extended with `webcompy_data_server` clusters in Change 4 and cross-links/prose in Change 5), review and update `docs_app/llms_preamble.md`, and verify `python3 scripts/generate_api_reference.py --check`, `python3 scripts/check_llms_docs.py`, and `python3 scripts/check-docstrings.py` pass.
- [ ] 6.2 Update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` to add `webcompy-data-core` and `webcompy-data-local-sync` and update `package-topology`, `meta-package-extras`, `release-process`, and `web-workers` mappings and invariants, and run `pytest`, `pyright`, `ruff`, and distribution smoke checks.
