# Design: Main-Thread and Worker-Native IndexedDB Binary Port and Reactive Composable

## Context

WebComPy now executes Python across three live client environments—Pyodide main thread (`BrowserRenderContext`), Pyodide App Worker (`WorkerAppRenderContext`), and Pyodide Compute Workers (`WorkerServer` via `run_worker()`)—all sharing `DIScope`-based dependency injection (`#352`–`#354`). Browser `IndexedDB` is natively exposed via `globalThis.indexedDB` in every one of these environments without COOP/COEP headers and stores structured-cloned `Uint8Array` values directly in binary form.

Providing a minimal, rock-solid binary KVS port (`IndexedDBPort`) in `webcompy` core satisfies two major use cases simultaneously:
1. Application developers persisting large structured or binary state reactively via `use_indexed_db`.
2. `webcompy-data` (`SqliteWorkerConnection` and `IndexedDBCachePersistence`) persisting serialized SQLite `.db` images and cached RPC payloads directly from inside a dedicated worker via `inject(INDEXED_DB_PORT_KEY)`.

## Goals / Non-Goals

**Goals:**
- Keep `IndexedDBPort` pure binary (`bytes` out, `bytes | bytearray | memoryview` in) and schema-migration-free via a single fixed ObjectStore (`"kv"`) and string key prefixes.
- Unify DI resolution via `inject(INDEXED_DB_PORT_KEY)` across `BrowserRenderContext`, `WorkerAppRenderContext`, `WorkerServer`, `ServerRenderContext`, `TestRenderer`, and `InProcessWorkerPort`.
- Normalize browser `QuotaExceededError` failures into a typed `StorageQuotaError(WebComPyException)` testable in CPython via `FakeIndexedDBPort(quota_bytes=...)`.
- Make `use_indexed_db` immune to initial-read/early-write races, concurrent write ordering bugs, and hydration hangs.

**Non-Goals:**
- SQLite engine bundling in `webcompy` core (handled in `webcompy-data`).
- Multi-store relational querying over IndexedDB indexes.

## Decisions

### Decision 1: Single Fixed ObjectStore (`db_name="webcompy-storage"`, `store_name="kv"`) with Prefix Range Scanning

**Choice**:
- `BrowserIndexedDBPort(db_name: str = "webcompy-storage", store_name: str = "kv")` opens database version `1` lazily on the first operation, creating ObjectStore `store_name` in `onupgradeneeded` if absent, and caches the open `IDBDatabase` Future/handle on the port instance.
- Logical isolation uses string key prefixes (e.g., `"cache:users"`, `"sqlite:main.db"`).
- `keys(prefix="")`: When `prefix == ""`, calls `store.getAllKeys()`; when `prefix != ""`, constructs `IDBKeyRange.bound(prefix, prefix + "\uffff", False, False)` and filters `str(k).startswith(prefix)` (UTF-16 surrogate pairs `0xD800–0xDFFF` already sort below `0xFFFF`, while keys starting with `prefix + "\uffff" + <suffix>` exceed the inclusive bound; the `startswith(prefix)` post-filter guarantees exact prefix semantics within the bounded scan).
- `clear(prefix="")`: When `prefix == ""`, calls `store.clear()`; when `prefix != ""`, deletes matching keys within a single `"readwrite"` transaction.
- Attaches an `onversionchange` listener that closes the cached `IDBDatabase` handle and clears the cached reference so another tab or cleanup request is never blocked; `close()` explicitly closes any materialized `IDBDatabase` and destroys FFI proxies.

**Rationale**: Dynamic ObjectStore creation in IndexedDB requires incrementing integer DB versions and coordinating `onblocked` / `onversionchange` across open connections. A single `"kv"` ObjectStore with `IDBKeyRange` prefix scans eliminates schema migration bugs completely while delivering O(log N + K) prefix lookup.

### Decision 2: Direct `Uint8Array` Binary Storage and `StorageQuotaError` Normalization

**Choice**:
- `put(key, value)` accepts `bytes | bytearray | memoryview`, converts to a JS `Uint8Array` slice of exact byte length, and stores it via `store.put(u8, key)`.
- `get(key)` reads the stored value; if `None` / `js.undefined`, returns `None`; if a `Uint8Array` or `ArrayBuffer`, converts back to Python `bytes` via `Uint8Array.new(val).to_bytes()`.
- When an `IDBRequest` or `IDBTransaction` rejects/aborts with `error.name == "QuotaExceededError"` (in either `request.onerror` or `transaction.onabort`, since Safari/Firefox often surface quota failure on transaction abort), `BrowserIndexedDBPort` raises `StorageQuotaError(WebComPyException)`. Other DOM errors raise `WebComPyException`.

**Rationale**: Storing raw `Uint8Array` avoids UTF-16 / Base64 overhead and round-trips arbitrary binary files (PNGs, Parquet, SQLite `.db` snapshots) byte-for-byte. Catching `QuotaExceededError` on both request error and transaction abort handles cross-browser IndexedDB differences reliably.

### Decision 3: Unified 3-Runtime Provisioning and Materialized Disposal

**Choice**:
- Guard `BrowserIndexedDBPort.__init__` with `if not (IS_EMSCRIPTEN and (is_live_client() or IS_WORKER)): raise WebComPyException(...)` and resolve `indexedDB` / `IDBKeyRange` from `js` (`globalThis`).
- Register lazy factories for `INDEXED_DB_PORT_KEY` in:
  1. `BrowserRenderContext._register_ports()`
  2. `WorkerAppRenderContext._register_ports()`
  3. `run_worker()` inside `packages/webcompy/src/webcompy/worker/_runtime.py` on `server.di_scope` (registering `port.close` via `server._add_close_hook` only when the lazy factory actually materializes!).
- On `RenderContext.dispose()`, inspect `self._di_scope._providers.get(INDEXED_DB_PORT_KEY)` without invoking an unmaterialized callable factory; if materialized, call `port.close()`.
- In `TestRenderer`, register `FakeIndexedDBPort`; because `InProcessWorkerPort` (`#353`) inherits the active `DIScope` as `parent_scope` for spawned `WorkerServer`s, worker handlers calling `inject(INDEXED_DB_PORT_KEY)` in unit tests automatically share the exact `FakeIndexedDBPort` instance as the component tree!

**Rationale**: Zero overhead for apps that never touch IndexedDB, zero JSONL main-thread relay in `micropython-worker` mode, and seamless Main ↔ Worker persistence testing in pure CPython.

### Decision 4: Race-Safe, Coalesced `use_indexed_db` Composable

**Choice**:
- Signature:
  ```python
  def use_indexed_db(
      key: str,
      default: T | Callable[[], T],
      *,
      auto_save: bool = True,
      encode: Callable[[T], bytes] | None = None,
      decode: Callable[[bytes], T] | None = None,
  ) -> IndexedDBState[T]: ...
  ```
- Serialization:
  - Either both `encode` and `decode` are supplied, or neither (supplying only one raises `ValueError`).
  - Default codec uses `webcompy.hydration._codec` (`encode_value` / `decode_value` serialized as compact UTF-8 JSON `bytes`), which already preserves `bytes`, `datetime`, `UUID`, `Enum`, `set`, `tuple`, and registered dataclasses with full type fidelity. Corrupted bytes during `decode` log a warning, populate `error`, keep the default value, and do not crash rendering.
- Concurrency & Hydration Invariants:
  1. **Generation guard**: Maintain `mutation_gen: int = 0`. Every user write to `state.value.value` increments `mutation_gen`. Initial `get(key)` records `start_gen = mutation_gen` before awaiting; if `mutation_gen != start_gen` when `get(key)` resolves, the stale loaded value is discarded so the user's newer edit wins, while `ready` still transitions to `True`.
  2. **Suppressing echo write-back**: Applying a value loaded by initial `get()` or `reload()` or reset by `remove()` sets an internal `applying_external = True` guard so `auto_save` does not redundantly re-write the just-loaded value back to IndexedDB.
  3. **Serialized write loop with latest-value coalescing**: Maintain `dirty_pending: bool` and `write_task: asyncio.Task | None`. When `auto_save=True` observes a `state.value.value` update, it marks `dirty_pending = True` and starts `_drain_writes()` if not already running. `_drain_writes()` loops `while dirty_pending:`, snapshots `state.value.value`, clears `dirty_pending = False`, sets `saving = True`, awaits `port.put(key, encode(snapshot))`, and updates `error` (`None` on success, caught `Exception` on failure). Because `on_before_destroy` detaches the signal listener immediately, no new mutations are queued after unmount, while any pre-unmount `dirty_pending` mutation still completes one final flush. Ten synchronous mutations while one `put()` is in flight result in at most two `put()` calls (the in-flight one and one coalesced write of the 10th value).
  4. **Non-render scheduling**: Background initial load and auto-save tasks schedule through `AsyncSchedulerPort.schedule(coro, render=False)` so SSR hydration reveal is never delayed by IndexedDB startup latency.

## Risks / Trade-offs

- **[Risk] Private browsing / strict iframe CSP disabling `globalThis.indexedDB` (`indexedDB is None` or `SecurityError` on `open()`)** → **Mitigation**: `BrowserIndexedDBPort` converts missing/blocked `indexedDB` into a `WebComPyException`, which `use_indexed_db` captures into `state.error` while marking `state.ready == True` and keeping `state.value` functional in memory.
- **[Risk] Component unmounts while an `auto_save` write is queued or in flight** → **Mitigation**: Detach signal listeners on `on_before_destroy` so destroyed components cannot queue new writes, while allowing an already-queued `dirty_pending` or in-flight final `put()` to finish draining (preventing lost last-moment saves).
