# Design: Pure-Python `webcompy-data` Package — Declarative Data Contracts, `DataSource` DI, SWR Cache, `SqliteWorkerConnection`, and Local Sync

## Context

WebComPy's architecture strictly separates zero-dependency browser/shared runtime code from server-only CPython integrations while keeping `webcompy` core focused on reactive DOM/Remote-DOM rendering, ports, DI, and RPC/Worker transport. Creating `packages/webcompy-data` as a pure-Python workspace package (`dependencies = ["webcompy==<version>"]`, zero third-party packages) preserves:

1. **MicroPython main-thread purity**: `webcompy._mpy_renderer` stays tiny and unaffected; `webcompy_data` runs inside Pyodide (main thread in `pyodide` mode, App Worker in `micropython-worker` mode, and dedicated Pyodide SQLite / Compute Workers) as well as CPython servers and tests.
2. **Zero-`micropip` startup**: Because `webcompy-data` has zero external PyPI dependencies, `webcompy-cli`'s pure-Python dependency bundler packs `webcompy_data` directly into the app `.zip` / `.whl` archive, while `sqlite3` is loaded lazily (`config={"packages": ["sqlite3"]}`) only inside the dedicated SQLite `WebWorker` when spawned.
3. **Database-agnostic client portability**: A single UI component written against `QueryContract` / `MutationContract` and `use_query` / `use_mutation` talks unchanged to PostgreSQL, MySQL, AWS Aurora, Cloudflare D1, DuckDB, or Snowflake via `ServerDataSource`, or to browser-resident SQLite via `WorkerDataSource(db_worker)` (including zero-container Layer 4 Playwright E2E tests).

## Goals / Non-Goals

### Goals

- Provide strongly typed `QueryContract`, `MutationContract`, and `StreamingQueryContract` declarations that compose directly over WebComPy `Procedure` and `StreamingProcedure` contracts (inheriting `WCPB` v1 binary transport automatically).
- Make `DataSource` switching (`ServerDataSource` vs `WorkerDataSource`, plus named multi-source setups like `source="server"` and `source="local"`) seamless via `DIScope` across UI components, `WorkerPoolExecutor` tasks, and `WebWorker` handlers.
- Guarantee Single-Writer safety, `WorkerPoolExecutor` Pinning safety, engine-level read-only query enforcement, and synchronous `COMMIT`-turn `IndexedDBPort` snapshot consistency in `SqliteWorkerConnection`.
- Deliver L1 in-memory SWR caching + L2 `IndexedDBCachePersistence`, atomic `TableSyncSpec` (`replace` and watermark `upsert`), `FakeQueryClient`, and `<1ms` `SqliteTestHarness` test resets.

### Non-Goals

- Server-side `connections.toml`, `ServerCacheStore`, or external DB drivers (implemented in Change 4, `packages/webcompy-data-server`).
- Arbitrary dynamic SQL string transmission from client components to workers or servers.

## Architecture & Decisions

### 1. Declarative Contracts & Zero-Dependency Columnar Wrappers (`contracts.py`, `types.py`, `tickets.py`)

- **Contract composition over `webcompy.rpc`**:
  - `QueryContract[P, R](name, params_type, result_type, *, stale_time: float = 0.0, gc_time: float = 300.0, tags: Sequence[str] = (), persist: bool = False)` constructs and exposes `.procedure: Procedure[P, R]`.
  - `MutationContract[P, R](name, params_type, result_type, *, invalidates_tags: Sequence[str] = (), invalidates_contracts: Sequence[QueryContract[Any, Any]] = ())` exposes `.procedure: Procedure[P, R]`.
  - `StreamingQueryContract[P, Chunk](name, params_type, chunk_type, *, tags: Sequence[str] = ())` exposes `.procedure: StreamingProcedure[P, Chunk]`.
  - Reserved prefix rule: User contract names continue to forbid `_webcompy.*` (enforced by `Procedure`), and `webcompy-data` reserves `__wcp_data__.*` for internal control procedures on `SqliteWorkerConnection` (`__wcp_data__.flush`, `__wcp_data__.export_db`, `__wcp_data__.import_db`, `__wcp_data__.reset_seed`), rejecting user `QueryContract`/`MutationContract` names starting with `__wcp_data__.`.
- **Binary payload wrappers & `DatasetTicket`**:
  - `ArrowTableBytes(data: bytes, schema_hint: str = "", row_count: int | None = None)` and `ParquetBytes(data: bytes, row_count: int | None = None, compression: str = "")` are frozen dataclasses holding raw `bytes`. Because `webcompy.rpc._binary_codec._FrameBuilder` (Change 2) extracts `bytes` fields from any dataclass automatically, `ArrowTableBytes` and `ParquetBytes` travel zero-Base64 over `WCPB` v1 (HTTP/WS) and zero-copy `Transferable` `ArrayBuffer`s over `WorkerClient` / `inject_worker_peer` with zero special-case wire code!
  - Optional lazy helpers `ArrowTableBytes.from_pyarrow(table)` and `.to_pyarrow()` import `pyarrow` lazily inside the method body (raising an actionable `ImportError` if `pyarrow` is not installed), keeping `webcompy_data` 100% stdlib-only.
  - `DatasetTicket(url: str, format: Literal["arrow_ipc", "parquet", "csv", "jsonl", "sqlite_db"], row_count: int | None = None, byte_size: int | None = None, expires_at: str | None = None, headers: tuple[tuple[str, str], ...] = ())` models short-lived presigned object-storage URLs (S3, R2, GCS, Snowflake stage) so massive extracts bypass RPC proxy idle timeouts and download directly inside a Web Worker via `FetchPort`.

### 2. `DataSource` DI, Root `shared=True` Pinning & Worker P2P Routing (`datasource.py`)

- **Registry in `DIScope`**:
  - `_DATA_SOURCE_REGISTRY_KEY = InjectKey[_DataSourceRegistry]("webcompy-data-sources")` holds named `DataSource` instances (`"default"`, `"server"`, `"local"`, etc.) per `DIScope` (inheriting from parent scopes and overriding locally when shadowed).
  - `provide_data_source(source: DataSource, *, name: str | None = None)` registers `source` under `name or source.name` in the active `DIScope` (or via `app.provide(...)` when passed `app=` at app setup time!). When `inject_data_source("default")` finds no explicit registration, it lazily creates and caches a default `ServerDataSource(name="default", transport="http")` on the active scope.
- **`WorkerDataSource` Pinning against `WorkerPoolExecutor` collateral termination**:
  - In WebComPy (`worker/_composable.py`), `_WorkerClientPool` reference-counts `shared=True` workers (`entry[2]`) and calls `session.close_sync()` → `PyWorker.terminate()` synchronously the instant `refs` drops to `0`.
  - `WorkerPoolExecutor` (`min_workers=0`, `idle_timeout=60.0`) spawns ephemeral worker slots on demand; if only executor slots held `inject_worker_peer(db_worker, shared=True)` leases (`refs == K`), then as soon as those slots finish and hit `idle_timeout` (or `executor.shutdown()` / `future.cancel(force=True)`), `refs` would drop to `0` and **terminate `db_worker`**, destroying any un-flushed in-memory state and forcing cold Pyodide + SQLite re-boot!
  - **Design**:
    1. `WorkerDataSource(worker: WebWorker, *, name: str = "default", pin: bool = True)` requires a `WebWorker` instance (not a bare string, guaranteeing consistent `entrypoint`/`config` metadata and contract registry access) and **always acquires with `shared=True`** (offering no `shared=False` option so two components or workers can never spawn two competing writers over the same IndexedDB key).
    2. When `provide_data_source(WorkerDataSource(db_worker))` runs inside a live-client `RenderContext` (or `TestRenderer` with `InProcessWorkerPort`), a root `shared=True` `WorkerClient` lease is acquired from `_WORKER_CLIENT_POOL_KEY` (`refs >= 1` for the lifetime of that `RenderContext`, released when `RenderContext.dispose()` disposes `_WORKER_CLIENT_POOL_KEY` or `await source.close()` runs). Because `app.provide(...)` runs before any `RenderContext` exists and `DIScope.dispose()` has no generic cleanup-hook registry, app-level registration via `provide_data_source(..., app=app)` hooks `RenderContext` startup (via a lightweight `WebComPyPlugin` / context-init hook on the app) to acquire the pinned lease on `_DataSourceRegistry` as soon as a live-client `RenderContext` starts—ensuring `refs >= 1` before any `WorkerPoolExecutor` task can run—while keeping the `WorkerDataSource` instance itself stateless across concurrent SSR requests and repeated `TestRenderer.render()` runs. With `pin=True` (default), it also schedules non-render background `ensure_connected()` so the Single-Writer worker stays warm and pinned at `refs >= 1` regardless of `WorkerPoolExecutor` scaling or `cancel(force=True)`!
    3. When `WorkerDataSource.call_query` / `call_mutation` / `stream_query` / `flush` is invoked **inside another Web Worker or `WorkerPoolExecutor` task** (where `_WORKER_PEER_POOL_KEY` is active on `WorkerServer.di_scope`), it automatically acquires `inject_worker_peer(self.worker, shared=True)` (synchronous, returning a lazy-connecting `WorkerClient`)—routing directly over a P2P `MessageChannel` to the pinned Single-Writer `db_worker` with zero main-thread or MicroPython binary relay!

### 3. Per-Context `ClientQueryCache`, `IndexedDBCachePersistence` & Reactive Hooks (`cache.py`, `cache_persistence.py`, `hooks.py`)

- **Deterministic cache key**:
  - `_canonical_params_key(params)` encodes dataclass `params` via `encode_with_meta` with sorted JSON keys (hashing any `bytes` leaves via SHA-256 hex digest rather than Base64-encoding megabytes into a dictionary key!).
  - Full entry key: `CacheKey(source_name: str, contract_name: str, params_key: str)`.
- **Singleflight + SWR + Tag Index**:
  - `ClientQueryCache` maintains `_entries: dict[CacheKey, _CacheEntry]`, `_in_flight: dict[CacheKey, asyncio.Task[Any]]`, and `_tag_index: dict[str, set[CacheKey]]`.
  - If an entry exists and `(now - entry.updated_at) < effective_stale_time` and `not entry.invalidated`, `fetch_query` returns `entry.value` immediately with zero RPC call.
  - If an entry exists but is stale (or `invalidated`), `use_query` keeps displaying `entry.value` (`is_stale=True`, `is_fetching=True`, `state=AsyncState.SUCCESS`) while deduplicating a background revalidation `Task` in `_in_flight[key]`.
  - `cache.invalidate(*, tags: Iterable[str] = (), contracts: Iterable[QueryContract[Any, Any]] = (), source: str | None = None)` marks matching entries `invalidated = True` and notifies active `use_query` subscribers to revalidate immediately; entries with zero active subscribers are evicted lazily or after `gc_time`.
- **L2 `IndexedDBCachePersistence`**:
  - Opt-in per `QueryContract(..., persist=True)` when `provide_cache_persistence(IndexedDBCachePersistence(prefix="wcp-data-cache:", max_entries=256))` is active in `DIScope`.
  - Serializes `(updated_at_epoch_ms, tags, result_value)` using `encode_wcpb` (re-exported from `webcompy.rpc`) into raw `bytes` stored via `IndexedDBPort.put(f"{prefix}{hashed_key}", raw_bytes)`! Using `encode_wcpb` means even `ArrowTableBytes` or `ParquetBytes` cached in L2 IndexedDB are stored zero-Base64 as raw binary frames!
  - On cold start / offline reload, `use_query` checks L1 first; on L1 miss for `persist=True`, loads L2 from `IndexedDBPort.get(...)`, decodes the `WCPB` frame via `decode_wcpb`, reconstructs `result_value` against `contract.result_type` via WebComPy's schema-driven `from_json` / RPC type-allowlist decoder (preserving typed dataclasses, `ArrowTableBytes`, and `ParquetBytes` rather than raw `dict`s), populates L1 immediately (`from_cache=True`), and triggers background network SWR revalidation if stale. `StorageQuotaError` during L2 write evicts oldest L2 cache keys under `prefix` once and degrades cleanly to L1-only with a warning if quota remains full.
- **Reactive Hooks**:
  - `use_query` accepts static `P`, `SignalBase[P]`, or `Callable[[], P]` (tracked via `Effect` / `Computed` so changing filter signals automatically cancels superseded UI subscriptions, retains previous data when `keep_previous_data=True`, and fetches the new key, scheduling initial SSR tasks with `render=True` on `ServerDataSource` and background client revalidations with `render=False`).
  - `use_mutation` executes `MutationContract` against the target `DataSource` and, upon resolution, invalidates `contract.invalidates_tags`, `contract.invalidates_contracts`, and hook-level `invalidates_tags` on `ClientQueryCache`.
  - `use_streaming_query` binds `StreamingQueryContract` (`RpcStream`) to reactive `chunks: ReactiveList[Chunk]` and `latest: Signal[Chunk | None]`, closing any active stream on parameter change or `on_before_destroy`.

### 4. `SqliteWorkerConnection`: 3-Layer Defense, 2-Tier Durability & Sync Snapshot (`sqlite_worker.py`)

- **Lazy `sqlite3` & Snapshot Initialization**:
  - `import sqlite3` executes exclusively inside `await conn._ensure_open()` on the worker thread.
  - On first open inside a worker: resolves `port = inject(INDEXED_DB_PORT_KEY, default=None)`. If `port` is non-noop and `await port.get(storage_key)` returns non-empty bytes `saved_bytes`, restores the database in memory via `sqlite_conn.deserialize(saved_bytes)` (or temp-file restore fallback) BEFORE running idempotent `schema_sql` migrations; otherwise initializes a fresh `:memory:` connection and executes `schema_sql`.
- **3-Layer Defense**:
  1. **Handler encapsulation**: `conn.bind_query(contract, handler_or_sql, *, row_factory=...)` and `conn.bind_mutation(contract, handler_or_sql, *, durability=None)` bind typed contracts onto `worker.rpc`. Handlers receive `(sqlite_conn: sqlite3.Connection, params: P)` (or execute parameterized SQL `SELECT ... WHERE tenant = :tenant` converting dataclass `params` via `dataclasses.asdict(params)` shallowly for DB-API named parameters). No generic `exec_sql` procedure exists.
  2. **Engine-level Read-Only Guard on `bind_query`**: Inside `self._conn_lock`, before running any `bind_query` handler, `SqliteWorkerConnection` installs `sqlite_conn.set_authorizer(_readonly_authorizer)` and `PRAGMA query_only = ON`, and removes/restores them in `finally:`. `_readonly_authorizer` allows `SQLITE_SELECT`, `SQLITE_READ`, `SQLITE_FUNCTION`, `SQLITE_RECURSIVE` (enabling `WITH RECURSIVE` CTEs), and read-only `SQLITE_PRAGMA`s (`table_info`, `index_list`, `query_only`, `compile_options`, etc.) and returns `sqlite3.SQLITE_DENY` for every write/DDL/attach action (`SQLITE_INSERT`, `SQLITE_UPDATE`, `SQLITE_DELETE`, `SQLITE_CREATE_*`, `SQLITE_DROP_*`, `SQLITE_ALTER_TABLE`, `SQLITE_ATTACH`, `SQLITE_DETACH`, `SQLITE_TRANSACTION` write). Any accidental write inside a `QueryContract` raises `sqlite3.DatabaseError("not authorized")` immediately!
  3. **Leaf-Worker DAG Enforcement**: Uses a generic `ContextVar`-backed `leaf_worker_guard(reason: str = ...)` context manager provided by `webcompy.worker` (`packages/webcompy/src/webcompy/worker/_executor.py`), checked by `WorkerPoolExecutor` (`__init__` / `submit` / `map`) and `use_worker_executor`. `SqliteWorkerConnection` enters `leaf_worker_guard("SqliteWorkerConnection")` around every handler execution, so any attempt to spawn or call `WorkerPoolExecutor` from inside a SQLite handler raises `RuntimeError` immediately without introducing any reverse dependency from `webcompy` to `webcompy_data`.
- **Connection Serialization (`_conn_lock`), Synchronous `COMMIT`-Turn `serialize()`, and 2-Tier Durability**:
  - Every `bind_query`, `bind_mutation`, `import_bytes`, and `reset` acquires `async with self._conn_lock:` around SQLite connection execution. Serializing `bind_query` alongside mutations prevents connection-global `set_authorizer` / `PRAGMA query_only` toggles or uncommitted transaction state from interleaving across `await` boundaries in async handlers.
  - Inside `self._conn_lock` for writes:
    - Runs handler inside an explicit SQLite transaction (`BEGIN IMMEDIATE` → `COMMIT`, or `ROLLBACK` on exception).
    - **Crucial concurrency invariant**: Immediately after `COMMIT` returns and **before releasing `self._conn_lock` or hitting any `await`**, captures `self._latest_snapshot = self._capture_snapshot_sync()` (`sqlite_conn.serialize()`, falling back to MEMFS temp-file `sqlite_conn.backup()` if `serialize` is absent) and increments `self._snapshot_gen += 1`. Because no `await` occurs between `COMMIT` and `_capture_snapshot_sync()`, concurrent RPC messages queued on the worker event loop can **never** interleave half-written state into the snapshot!
  - Durability resolution (`effective_durability = route_durability or self._durability`):
    - `"immediate"` (default for single mutations): calls `await self._persist_latest_coalesced()` **after** releasing `_conn_lock` (so read queries can proceed concurrently while IndexedDB I/O finishes, while coalescing multiple rapid `"immediate"` snapshots so at most one in-flight `IndexedDBPort.put` and one trailing coalesced `put` run, and every caller awaits persistence of at least its own `target_gen` before its RPC returns!).
    - `"debounced"` (for `WorkerPoolExecutor` parallel ingestion or `TableSyncSpec` batches): schedules/resets a `debounce_ms` timer task via `_aio_run_task` and returns the RPC response immediately after in-memory `COMMIT` + sync `_capture_snapshot_sync()`.
    - Explicit `await conn.flush()` / `await worker_source.flush()` barrier: cancels any pending debounce sleep and awaits `self._persist_latest_coalesced()` up to the current `_snapshot_gen`, guaranteeing 100% IndexedDB durability at the end of a parallel batch job!
- **`.db` Import / Export**:
  - `export_bytes()` returns `self._capture_snapshot_sync()` (transferred zero-copy out of the worker to `download_bytes(db_bytes, "backup.db")`).
  - `import_bytes(data: bytes, *, persist: bool = True)` validates `len(data) >= 100 and data[:16] == b"SQLite format 3\x00"` (raising `ValueError` on non-SQLite files), acquires `_conn_lock`, first deserializes `data` into a temporary `:memory:` `sqlite3.Connection` and verifies `PRAGMA quick_check(1)` returns `"ok"` (closing the temporary connection and raising `ValueError` without touching active state if corrupt), and only after `quick_check(1)` succeeds deserializes/swaps `data` into the active connection and persists to `IndexedDBPort` when `persist=True`.

### 5. `TableSyncSpec` (`replace` & Watermark `upsert`) and Layer 3/4 Test Harnesses (`sync.py`, `testing.py`)

- **`TableSyncSpec` & `SyncEngine`**:
  - `TableSyncSpec(dataset: str, query: QueryContract[P, BatchT] | StreamingQueryContract[P, BatchT], apply_worker_mutation: MutationContract[ApplyP, ApplyR], *, mode: Literal["replace", "upsert"] = "replace", params_factory: Callable[[str | None], P], invalidates_tags: Sequence[str] = ())` (plus built-in helper `conn.bind_table_sync(...)` on `SqliteWorkerConnection` that auto-creates `_webcompy_sync_meta(dataset TEXT PRIMARY KEY, cursor TEXT NOT NULL, synced_at TEXT NOT NULL)`, executes `DELETE + INSERT` for `mode="replace"` or `INSERT ... ON CONFLICT(...) DO UPDATE` + tombstone `DELETE` + cursor update inside one `BEGIN IMMEDIATE ... COMMIT` transaction for `mode="upsert"`, and calls `await local_source.flush()` + `ClientQueryCache.invalidate(tags=...)`).
- **Layer 3 (`FakeQueryClient`) & Layer 4 (`SqliteTestHarness`)**:
  - `FakeQueryClient` implements `DataSource`, letting `TestRenderer` unit tests mock `QueryContract`, `MutationContract`, and `StreamingQueryContract` outcomes, inspect `client.calls`, and trigger reactive UI transitions synchronously in CPython without spawning any worker or SQLite instance.
  - `SqliteTestHarness` pre-builds a binary SQLite seed image (`build_seed_bytes(schema_sql, seed_fn)`), injects it into `SqliteWorkerConnection` (`await harness.reset()` using `deserialize(bytearray(seed_bytes))` in `<1ms` per test!), and provides `await harness.dump_to(path)` to save the live `.db` file as a CI debugging artifact when a Playwright or integration test fails.

## Risks / Trade-offs

- **[Risk] `sqlite3.Connection.serialize()` availability across custom CPython builds** → Mitigated by feature-detecting ` hasattr(conn, "serialize")`: uses zero-file C-level `serialize()`/`deserialize()` by default (supported in Pyodide's SQLite build and standard Python 3.11+ builds) and falls back transparently to a temporary file + `sqlite3.Connection.backup()` when compiled without `SQLITE_ENABLE_SERIALIZE`.
- **[Risk] Lockstep workspace version guard (`bump_version.py --check`) in CI** → Mitigated by initializing `packages/webcompy-data/pyproject.toml` at the current workspace version (`packages/webcompy/pyproject.toml`) without bumping versions on the feature branch, and updating `bump_version.py`, `verify_built_distributions.py`, `check-docstrings.py`, `_api_surface.py`, `ci.yml`, and `release.yml` in the same change.
