# Proposal: Pure-Python `webcompy-data` Package — Declarative Data Contracts, `DataSource` DI, SWR Cache, `SqliteWorkerConnection`, and Local Sync

## Why

With Server RPC request context/security (`feat-server-rpc-context-and-security`), `WCPB` v1 binary transport & streaming (`feat-rpc-binary-transport-and-streaming`), Worker DI / P2P `MessageChannel`s (`#353`), `WorkerPoolExecutor` (`#357`), and Local-First `webcompy.files` + `IndexedDBPort` (`feat-blob-and-file-ports`, `feat-indexeddb-storage`) in place, WebComPy has all low-level transport, worker, and binary persistence primitives needed for high-performance data applications. However, building production CRUD + analytical applications against arbitrary databases (PostgreSQL, MySQL, AWS Aurora, Cloudflare D1, DuckDB, Snowflake, or browser-resident SQLite) directly on raw `Procedure` contracts still requires every team to hand-roll five complex layers:

1. **Transport-coupled data fetching & missing SWR cache**: Components calling `RpcHttpClient` or `WorkerClient` directly must hardcode whether data comes from a server DB or a local Web Worker, duplicate in-flight requests across sibling components, manage stale-time revalidation and post-mutation invalidation manually, and lack L2 `IndexedDBPort` persistence for instant reload and offline rendering.
2. **Browser-side SQLite safety, Single-Writer coordination, and `WorkerPoolExecutor` lifecycle hazards**: Running `sqlite3` inside Pyodide without a dedicated Single-Writer abstraction risks exposing raw SQL strings over RPC, mutating state inside read queries, corrupting snapshots across concurrent `await` yields, or suffering collateral `PyWorker.terminate()` teardown when ephemeral `WorkerPoolExecutor` slots (`min_workers=0`, `idle_timeout=60.0`) release their last P2P peer lease to a shared SQLite worker.
3. **Server DB → Browser SQLite synchronization**: Offloading interactive filtering, sorting, aggregation, and FTS5 search from server databases (Aurora read replicas, Cloudflare D1, Snowflake warehouses) to local browser SQLite requires atomic snapshot (`replace`) and watermark cursor (`upsert`) synchronization integrated with cache tag invalidation.
4. **External-DB-free stateful E2E testing**: UI component unit tests need a zero-worker `FakeQueryClient`, while real-browser Dual-mode (`pyodide` / `micropython-worker`) Playwright E2E tests need a drop-in SQLite `WorkerDataSource` that runs real SQL state transitions (`create → filter → mutate → re-aggregate`) with `<1ms` in-memory `deserialize()` resets between tests and `.db` dump artifacts on failure—without standing up external database containers.
5. **Core purity (`webcompy`)**: Keeping `webcompy` core free of SQL/ORM/SQLite concerns and MicroPython-compatible while preserving zero-`micropip` browser startup requires housing these capabilities in an official zero-third-party-dependency pure-Python workspace package (`packages/webcompy-data`).

## What Changes

- **New Pure-Python Workspace Package (`packages/webcompy-data`, `webcompy[data]`)**:
  - Add `packages/webcompy-data` (`webcompy_data`) depending strictly on `webcompy` and the Python 3.12+ standard library (zero external PyPI dependencies; lazy `sqlite3` import strictly inside worker/test connections so main-thread and App Worker startup pay zero `sqlite3` or `micropip` cost). Wire `webcompy-data` into workspace config, `webcompy[data]` / `webcompy[full]` extras, lockstep versioning, docstring/API-surface gates, and CI/release workflows.
- **Declarative Data Contracts, Columnar Byte Wrappers & Dataset Tickets (`webcompy_data.contracts`, `types`, `tickets`)**:
  - Introduce `QueryContract[P, R]` (`stale_time`, `gc_time`, `tags`, `persist`), `MutationContract[P, R]` (`invalidates_tags`, `invalidates_contracts`), and `StreamingQueryContract[P, Chunk]` (`tags`) backed by typed `Procedure` / `StreamingProcedure` contracts—with **zero raw-SQL client RPC surface**—plus zero-dependency `ArrowTableBytes`, `ParquetBytes`, and `DatasetTicket` (for presigned S3 / Cloudflare R2 / GCS / stage URLs).
- **`DataSource` DI with Root `shared=True` Pinning & Worker P2P Auto-Routing (`webcompy_data.datasource`)**:
  - Add `DataSource`, `ServerDataSource` (`"http"` / `"ws"` / custom `RpcTransport`), `WorkerDataSource(worker: WebWorker, *, name="default", pin=True)`, `provide_data_source()`, and `inject_data_source()`.
  - Enforce `shared=True` (rejecting `shared=False` Split-Writer configurations) and hold a root `RenderContext`-lifetime `shared=True` lease (`refs >= 1`) when `WorkerDataSource` is provided at the app/context root so `WorkerPoolExecutor` idle scale-down, `shutdown()`, or `cancel(force=True)` never triggers collateral `PyWorker.terminate()` on the SQLite worker; inside other Web Workers or `WorkerPoolExecutor` tasks, route automatically via `inject_worker_peer(worker, shared=True)`.
- **Per-Context SWR `ClientQueryCache`, `IndexedDBCachePersistence` & Reactive Hooks (`webcompy_data.cache`, `cache_persistence`, `hooks`)**:
  - Implement per-`DIScope` `ClientQueryCache` (singleflight in-flight deduplication, `stale_time` SWR, `gc_time` eviction, tag & contract `invalidate()`, optimistic `set_query_data`, SSR hydration integration), `IndexedDBCachePersistence` (L2 binary cache on `INDEXED_DB_PORT_KEY` with graceful `StorageQuotaError` fallback), and `use_query`, `use_mutation`, `use_streaming_query`, and `use_table_sync`.
- **`SqliteWorkerConnection` with 3-Layer Defense, 2-Tier Durability & Sync Snapshot (`webcompy_data.sqlite_worker`)**:
  - Implement `SqliteWorkerConnection` isolating SQL strings and schema DDL inside the worker, enforcing DB-API parameter binding and engine-level read-only `bind_query` execution (`sqlite3.Connection.set_authorizer` + `PRAGMA query_only = ON`), serializing mutations under an `asyncio.Lock`, capturing `conn.serialize()` (with temp-file `backup()` fallback) synchronously in the exact `COMMIT` event-loop turn before any `await`, supporting `durability="immediate"` (coalesced `IndexedDBPort.put` before RPC return) and `durability="debounced"` + explicit `await flush()` RPC barrier, and providing validated `.db` `export_bytes()` / `import_bytes()`.
- **Table Synchronization Engine & Layer 3/4 Testing Utilities (`webcompy_data.sync`, `testing`)**:
  - Implement `TableSyncSpec` and `SyncEngine` supporting atomic `mode="replace"` snapshot replacement and `mode="upsert"` watermark delta sync (`_webcompy_sync_meta` cursor tracking + tombstones inside `BEGIN IMMEDIATE ... COMMIT` + `flush()` + tag invalidation).
  - Provide `FakeQueryClient` / `FakeDataSource` for zero-worker `TestRenderer` unit tests (Layer 3) and `SqliteTestHarness` for `.db` seed loading, `<1ms` in-memory `deserialize()` resets between E2E tests, and failure `.db` artifact dumps (Layer 4).

## Capabilities

### New Capabilities

- `webcompy-data-core`: Declarative `QueryContract`/`MutationContract`/`StreamingQueryContract`, `ArrowTableBytes`/`ParquetBytes`/`DatasetTicket`, `DataSource` DI (`ServerDataSource`, `WorkerDataSource` with root `shared=True` Pinning and worker P2P routing), per-context `ClientQueryCache` + `IndexedDBCachePersistence`, reactive hooks (`use_query`, `use_mutation`, `use_streaming_query`), and Layer 3 `FakeQueryClient`.
- `webcompy-data-local-sync`: `SqliteWorkerConnection` (lazy `sqlite3`, raw-SQL isolation, `set_authorizer` + `query_only` read-only enforcement, 2-tier `immediate`/`debounced` durability + `flush()` barrier, synchronous `COMMIT`-turn `serialize()`, `.db` import/export), `TableSyncSpec` / `SyncEngine` / `use_table_sync` (`replace` and watermark `upsert`), and Layer 4 `SqliteTestHarness`.

### Modified Capabilities

- `package-topology`: Add `packages/webcompy-data` (`webcompy_data`) as a pure-Python uv workspace member depending exclusively on `webcompy` and the Python standard library.
- `meta-package-extras`: Add `webcompy[data]` extra installing `webcompy-data` and include `webcompy-data` in `webcompy[full]`.
- `release-process`: Register `webcompy-data` in lockstep version validation (`scripts/bump_version.py`), distribution verification (`scripts/verify_built_distributions.py`), CI checks, and OIDC PyPI/TestPyPI publishing jobs.
- `web-workers`: Add a generic `leaf_worker_guard()` `ContextVar` guard in `webcompy.worker` checked by `WorkerPoolExecutor` and `use_worker_executor` so leaf Single-Writer workers (such as `SqliteWorkerConnection`) prevent cyclic worker-pool deadlocks deterministically.

## Known Issues Addressed

- **No New Globals / Multi-App Isolation (`_app_di_scope`, `_app_instance`)**: `ClientQueryCache`, `DataSource` registries, and `IndexedDBCachePersistence` handles live strictly inside per-`RenderContext` / per-worker `DIScope`s with zero module-level global caches.
- **Explicit Resource Disposal (`BrowserHistoryPort.__del__` anti-pattern)**: `use_query`, `use_streaming_query`, `use_table_sync`, `WorkerDataSource` pinned leases, and `SqliteWorkerConnection` debounce timers detach and close deterministically via `on_before_destroy`, `RenderContext.dispose()`, and `WorkerServer` close hooks without relying on `__del__`.
- **Unaddressed known issues**: Element-level `ReactiveList`/`ReactiveDict` granularity, MD5 component IDs, general VDOM diffing, and `BrowserHistoryPort.__del__` itself remain out of scope.

## Non-goals

- Server-only external database drivers (`sqlalchemy`, `asyncpg`, `snowflake-connector-python`, `duckdb`, Cloudflare D1 HTTP connector) and `connections.toml` loading, which live in CPython-only `packages/webcompy-data-server` (Change 4, `feat-webcompy-data-server-and-connectors`).
- Exposing arbitrary client-supplied SQL strings over RPC (`exec_sql(sql: str)` is intentionally excluded by design to uphold WebComPy's defense-in-depth security model).
- Multi-writer CRDT conflict resolution across offline peers (local sync targets server-authoritative `replace` snapshots, watermark `upsert` deltas, and explicit `MutationContract` commands).
- Full `docs_app` guide pages and deployment templates (consolidated into Change 5, `feat-docs-webcompy-data-and-templates`, though API docstrings and `--check` script parity are maintained here).

## Impact

- **Prerequisite**: Change 2 (`feat-rpc-binary-transport-and-streaming`) and Local-First Track 2 (`feat-blob-and-file-ports` and `feat-indexeddb-storage` for `webcompy.files` and `INDEXED_DB_PORT_KEY`).
- `packages/webcompy-data` (new): `pyproject.toml`, `README.md`, `LICENSE`, `src/webcompy_data/{__init__.py, py.typed, contracts.py, types.py, tickets.py, datasource.py, cache.py, cache_persistence.py, hooks.py, sqlite_worker.py, sync.py, testing.py}`.
- `packages/webcompy`: Update `pyproject.toml` (`[project.optional-dependencies]` `data` and `full`) and add generic `leaf_worker_guard()` `ContextVar` check in `src/webcompy/worker/_executor.py` / `src/webcompy/worker/__init__.py`.
- Workspace, CI & Scripts: Update root `pyproject.toml`, `uv.lock`, `scripts/bump_version.py`, `scripts/verify_built_distributions.py`, `scripts/check-docstrings.py`, `scripts/_api_surface.py`, `scripts/generate_api_reference.py`, `.github/workflows/ci.yml`, and `.github/workflows/release.yml`.
- `tests/` & `openspec/`: Unit tests, `TestRenderer` + `InProcessWorkerPort` + `WorkerPoolExecutor` integration tests, dual-mode browser tests for `SqliteWorkerConnection`, and `SPEC_INDEX.md` / review skill updates.
