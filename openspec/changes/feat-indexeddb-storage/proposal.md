# Proposal: Main-Thread and Worker-Native IndexedDB Binary Port and Reactive Composable

## Why

`webcompy.storage` currently offers only synchronous string-backed `use_local_storage` and `use_session_storage` (~5 MB browser quota, UTF-16 JSON serialization, main-thread `window` coupling). Local-First scientific tools, offline PWAs, and the upcoming `webcompy-data` package (`SqliteWorkerConnection` `.db` snapshot persistence and `IndexedDBCachePersistence` L2 SWR cache) require an asynchronous, binary-native persistent key-value store that:

1. **Stores multi-megabyte binary buffers without Base64 expansion**: Persisting raw `Uint8Array` / `ArrayBuffer` payloads directly in IndexedDB avoids 33% Base64 inflation and JSON parse stalls.
2. **Works identically across Main Thread, App Worker, Compute Workers, and Browserless Tests without COOP/COEP**: IndexedDB (`globalThis.indexedDB`) is available natively on both `Window` and `DedicatedWorkerGlobalScope` across Chromium, Firefox, and Safari without Cross-Origin Isolation headers. With hierarchical `WorkerServer.di_scope` (`#353`) and `WorkerAppRenderContext` (`#354`) already merged on `main`, a single `BrowserIndexedDBPort` can be injected via `inject(INDEXED_DB_PORT_KEY)` everywhere with zero JSONL main-thread relay.
3. **Prevents subtle async persistence bugs in reactive UI components**: Unlike synchronous `localStorage`, reactive IndexedDB state (`use_indexed_db`) must guard against initial-load vs early-user-write races, out-of-order concurrent `put()` completions on rapid signal updates, and hydration reveal deadlocks (`AsyncSchedulerPort.schedule(..., render=False)`).

## What Changes

- **Introduce `IndexedDBPort` ABC, `StorageQuotaError`, and `INDEXED_DB_PORT_KEY` (`webcompy.ports`)**:
  - Add `StorageQuotaError(WebComPyException)` and `IndexedDBPort` (`ports/_indexed_db.py`) defining `noop: bool = False`, `async get(key: str) -> bytes | None`, `async put(key: str, value: BufferLike) -> None`, `async delete(key: str) -> None`, `async keys(prefix: str = "") -> list[str]`, `async clear(prefix: str = "") -> None`, and `close() -> None`.
  - Add `INDEXED_DB_PORT_KEY: InjectKey[IndexedDBPort]` in `ports/_keys.py`.
- **Implement `BrowserIndexedDBPort`, `ServerIndexedDBPort`, and `FakeIndexedDBPort`**:
  - `BrowserIndexedDBPort` (`ports/_browser/_indexed_db.py`): Uses `globalThis.indexedDB` under `IS_EMSCRIPTEN and (is_live_client() or IS_WORKER)` with a single fixed ObjectStore (`db_name="webcompy-storage"`, `store_name="kv"`, customizable per instance) to eliminate schema version migration complexity, bounded prefix range scans (`IDBKeyRange.bound(prefix, prefix + "\uffff")`), `QuotaExceededError` normalization into `StorageQuotaError`, `onversionchange` safe handle release, and explicit `close()` FFI proxy cleanup.
  - Provision lazy `BrowserIndexedDBPort` factories in `BrowserRenderContext._register_ports()`, `WorkerAppRenderContext._register_ports()`, and `run_worker()`'s `WorkerServer.di_scope` (disposing on context/server teardown).
  - `ServerIndexedDBPort` (`webcompy_server/ports/_indexed_db.py`): `noop = True` (`get` returns `None`, `keys` returns `[]`, writes/deletes/clears are no-ops).
  - `FakeIndexedDBPort` (`webcompy_testing/_ports.py`): Deterministic in-memory `dict[str, bytes]` implementation with optional `quota_bytes: int | None = None` enforcing `StorageQuotaError`, automatically provisioned in `TestRenderer` (`TestRendererResult.indexed_db_port`) and inherited by `InProcessWorkerPort` child worker scopes.
- **Add `get_indexed_db_port()` and `use_indexed_db()` (`webcompy.storage`)**:
  - `get_indexed_db_port() -> IndexedDBPort`: Resolves `INDEXED_DB_PORT_KEY` from the active `DIScope` (covering Main, App Worker, Compute Worker, SSR, `TestRenderer`, and `InProcessWorkerPort`).
  - `use_indexed_db(key, default, *, auto_save=True, encode=None, decode=None) -> IndexedDBState[T]`: Returns a handle exposing `value: Signal[T]`, `ready: ReadonlySignal[bool]`, `saving: ReadonlySignal[bool]`, `error: ReadonlySignal[Exception | None]`, `async save()`, `async remove()`, and `async reload()`.
  - Default codec reuses `webcompy.hydration._codec` (`transfer-codec` UTF-8 JSON bytes preserving Python types including `bytes`, `datetime`, `dataclass`, `set`, etc.), with optional custom `encode` / `decode` callables for raw binary passthrough.
  - Includes three async safety invariants: (1) generation counter preventing late initial `get()` completion from overwriting earlier user mutations, (2) single serialized write loop coalescing burst updates to the latest value, and (3) `AsyncSchedulerPort.schedule(..., render=False)` so background IndexedDB I/O never blocks SSR/hydration reveal.
- **PEP 562 lazy top-level exports, browser probes, and documentation**:
  - Export `IndexedDBState`, `StorageQuotaError`, `get_indexed_db_port`, and `use_indexed_db` from `webcompy.storage` and lazily from `webcompy`, backed by main-thread + `PyWorker` Chromium probes and unit tests.

## Capabilities

### New Capabilities

- `indexed-db-storage`: Asynchronous binary key-value persistence via `IndexedDBPort`, `StorageQuotaError`, `get_indexed_db_port`, and the race-safe `use_indexed_db` (`IndexedDBState[T]`) composable across main-thread and worker runtimes.

### Modified Capabilities

- `port-abstraction`: Add `IndexedDBPort` ABC, `StorageQuotaError`, `BrowserIndexedDBPort`, and `ServerIndexedDBPort` (`noop=True`).
- `port-provisioning`: Add `INDEXED_DB_PORT_KEY` and register lazy factories (with deterministic `close()` disposal) across `BrowserRenderContext`, `WorkerAppRenderContext`, `ServerRenderContext`, and `WorkerServer` (`run_worker()`).
- `architecture`: Add PEP 562 lazy top-level re-exports for `use_indexed_db`, `IndexedDBState`, `get_indexed_db_port`, and `StorageQuotaError` in `webcompy/__init__.py`.
- `testing-module`: Add `FakeIndexedDBPort` (with `quota_bytes` simulation) and `TestRendererResult.indexed_db_port`, inherited automatically by `InProcessWorkerPort`.
- `browser-probes`: Add real PyScript browser probes exercising `BrowserIndexedDBPort` binary CRUD, prefix key scans, and cross-context persistence on both the main thread and inside a `PyWorker`.
- `docs-site-documents`: Document `use_indexed_db`, `IndexedDBPort`, worker usage, quota error handling, and comparison with `use_local_storage`.

## Known Issues Addressed

- **Explicit proxy/connection disposal (`BrowserHistoryPort.__del__` anti-pattern)**: `BrowserIndexedDBPort.close()` explicitly closes the open `IDBDatabase` handle and destroys `onversionchange` FFI proxies during `RenderContext.dispose()` and `WorkerServer.close()` without relying on `__del__`.
- **Module-level single-app fallbacks**: `IndexedDBPort` instances are scoped strictly to `DIScope` (`RenderContext` and `WorkerServer.di_scope`) with zero module-level mutable globals.
- **Unaddressed known issues**: `ReactiveList` element-level granularity, MD5 component IDs, general VDOM diffing, and `BrowserHistoryPort.__del__` remain unchanged.

## Non-goals

- Dynamic multi-ObjectStore schema migrations, secondary indexes, or cursor query DSLs (relational queries, SQLite `.db` snapshot persistence, and L2 SWR query caching belong to `webcompy-data`'s `SqliteWorkerConnection` and `IndexedDBCachePersistence`).
- Origin Private File System (`OPFSPort` / `createSyncAccessHandle`), deferred to a future dedicated specification if random-access multi-hundred-MB VFS storage is needed.
- Cross-tab live `BroadcastChannel` synchronization on `use_indexed_db` in this initial change (can be layered cleanly as an opt-in `sync_tabs` option later).

## Impact

- **Prerequisite**: Merged PRs `#352` (`is_live_client()`), `#353` (`WorkerServer.di_scope` & `InProcessWorkerPort` `parent_scope` inheritance), and `#354` (`WorkerAppRenderContext`). Can be implemented in parallel with or immediately after `feat-blob-and-file-ports` and `feat-ui-file-controls`.
- `packages/webcompy`: New `ports/_indexed_db.py`, `ports/_browser/_indexed_db.py`, `storage/_indexed_db.py`; updates to `ports/_keys.py`, `ports/__init__.py`, `ports/_browser/_raw.pyi`, `app/_render_context.py`, `app/_worker_context.py`, `worker/_runtime.py`, `storage/__init__.py`, and `__init__.py`.
- `packages/webcompy-server`: New `ports/_indexed_db.py`; updates to `ports/__init__.py` and `_context.py`.
- `packages/webcompy-testing`: Updates to `_ports.py`, `_renderer.py`, and `__init__.py`.
- `docs_app/`, `tests/`, & `scripts/`: New unit tests, PyScript main + worker probes, storage guide updates, API reference regeneration, and `llms.txt` sync.
