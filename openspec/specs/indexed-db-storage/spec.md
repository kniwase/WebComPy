# indexed-db-storage Specification

## Purpose

Asynchronous binary key-value persistence across main-thread PyScript, App Workers, Compute Workers, SSR, and browserless tests via `IndexedDBPort`, `StorageQuotaError`, `get_indexed_db_port`, and the race-safe `use_indexed_db` (`IndexedDBState[T]`) composable.

## Requirements

### Requirement: BrowserIndexedDBPort shall persist binary buffers across main-thread and worker runtimes with StorageQuotaError normalization

`BrowserIndexedDBPort` SHALL operate via `globalThis.indexedDB` in any Emscripten main-thread, App Worker, or Compute Worker environment (`IS_EMSCRIPTEN and (is_live_client() or IS_WORKER)`), lazily opening a single ObjectStore (`db_name="webcompy-storage"`, `store_name="kv"` by default) without schema version migrations. `put(key, value)` SHALL store `bytes`, `bytearray`, or `memoryview` values as raw binary `Uint8Array` records and normalize DOM `QuotaExceededError` failures into `StorageQuotaError(WebComPyException)`. `get(key)` SHALL return `bytes` when present and `None` when absent. `keys(prefix="")` and `clear(prefix="")` SHALL filter by exact string prefix (`""` matching all keys). `close()` SHALL release any open `IDBDatabase` handle and FFI proxies.

#### Scenario: Binary round-trip and prefix filtering preserve exact bytes
- **WHEN** `await port.put("ds:a", b"\x00\xff\x10")`, `await port.put("ds:b", b"123")`, and `await port.put("other:c", b"999")` are executed
- **THEN** `await port.get("ds:a")` SHALL return `b"\x00\xff\x10"`, `await port.keys(prefix="ds:")` SHALL return `["ds:a", "ds:b"]`, and after `await port.clear(prefix="ds:")`, `await port.keys()` SHALL return `["other:c"]`

### Requirement: use_indexed_db shall provide race-safe, coalesced reactive persistence without blocking hydration

`webcompy.storage` SHALL export `use_indexed_db(key, default, *, auto_save=True, encode=None, decode=None) -> IndexedDBState[T]` where `IndexedDBState[T]` exposes `value: Signal[T]`, `ready: ReadonlySignal[bool]`, `saving: ReadonlySignal[bool]`, `error: ReadonlySignal[Exception | None]`, `async save() -> None`, `async remove() -> None`, and `async reload() -> None`. Supplying only one of `encode` or `decode` SHALL raise `ValueError`. Background initial loads and `auto_save` writes SHALL schedule with `render=False` on `AsyncSchedulerPort`. If `state.value.value` is mutated by user code before the initial `get(key)` resolves, the late initial `get(key)` result SHALL NOT overwrite the newer value. Rapid mutations while a `put()` is in flight SHALL coalesce in a single serialized write loop so the final persisted bytes always match the latest `state.value.value`. During SSR (`port.noop == True`), `use_indexed_db` SHALL return `state.value` seeded with `default` and `state.ready.value == False` without scheduling I/O.

#### Scenario: Early user mutation wins over a delayed initial IndexedDB read
- **WHEN** `state = use_indexed_db("prefs", {"count": 0})` starts an async initial `get("prefs")` (which has stored `{"count": 1}`) and user code sets `state.value.value = {"count": 42}` before that initial `get` completes
- **THEN** after pending tasks settle, `state.value.value` SHALL remain `{"count": 42}`, `state.ready.value` SHALL be `True`, and the persisted entry for `"prefs"` SHALL decode to `{"count": 42}`

#### Scenario: Quota failure surfaces on state.error without crashing the component
- **WHEN** `state.value.value` is updated under a port whose quota is exceeded (`StorageQuotaError`)
- **THEN** `state.error.value` SHALL be an instance of `StorageQuotaError` and `state.saving.value` SHALL return to `False`
