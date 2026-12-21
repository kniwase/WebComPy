# Delta Specification: indexed-db-storage

## MODIFIED Requirements

### Requirement: BrowserIndexedDBPort shall persist binary buffers across main-thread and worker runtimes with StorageQuotaError normalization

`BrowserIndexedDBPort` SHALL operate via `globalThis.indexedDB` in any Emscripten main-thread or Compute Worker environment (`IS_EMSCRIPTEN and (is_live_client() or IS_WORKER)`), lazily opening a single ObjectStore (`db_name="webcompy-storage"`, `store_name="kv"` by default) without schema version migrations. `put(key, value)` SHALL store `bytes`, `bytearray`, or `memoryview` values as raw binary `Uint8Array` records and normalize DOM `QuotaExceededError` failures into `StorageQuotaError(WebComPyException)`. `get(key)` SHALL return `bytes` when present and `None` when absent. `keys(prefix="")` and `clear(prefix="")` SHALL filter by exact string prefix (`""` matching all keys). `close()` SHALL release any open `IDBDatabase` handle and FFI proxies.

#### Scenario: Binary round-trip and prefix filtering preserve exact bytes
- **WHEN** `await port.put("ds:a", b"\x00\xff\x10")`, `await port.put("ds:b", b"123")`, and `await port.put("other:c", b"999")` are executed
- **THEN** `await port.get("ds:a")` SHALL return `b"\x00\xff\x10"`, `await port.keys(prefix="ds:")` SHALL return `["ds:a", "ds:b"]`, and after `await port.clear(prefix="ds:")`, `await port.keys()` SHALL return `["other:c"]`
