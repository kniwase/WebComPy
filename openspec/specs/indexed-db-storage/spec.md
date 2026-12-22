# indexed-db-storage Specification

## Purpose

Asynchronous binary key-value persistence across main-thread Direct Pyodide, Compute Workers, SSR, and browserless tests via `IndexedDBPort`, `StorageQuotaError`, `get_indexed_db_port`, and the race-safe `use_indexed_db` (`IndexedDBState[T]`) composable.

## Requirements

### Requirement: BrowserIndexedDBPort shall persist binary buffers across main-thread and worker runtimes with StorageQuotaError normalization [REQ-IDB-001]

- **Boundary**: `contract`

`BrowserIndexedDBPort` SHALL lazily open one IndexedDB store (defaults `webcompy-storage`/`kv`), usable from the browser main thread and Compute Workers when resolved through DI, and SHALL persist exact binary bytes via async `put`, `get`, `delete`, `keys`, `clear`, and `close`. A quota-exceeded `put` SHALL raise `StorageQuotaError` without storing the rejected value.

#### Scenario: [Contract] Binary round-trip and prefix filtering

- **WHEN** `put("ds:a", b"\x00\xff\x10")`, `put("ds:b", b"123")`, and `put("other:c", b"999")` complete
- **THEN** `get("ds:a")` SHALL equal `b"\x00\xff\x10"` and `keys(prefix="ds:")` SHALL equal `["ds:a", "ds:b"]`
- **AND** after `clear(prefix="ds:")`, `keys()` SHALL equal `["other:c"]`; `get("missing")` SHALL be `None`; after `delete("other:c")`, `get("other:c")` SHALL be `None`

#### Scenario: [Contract] Quota-exceeded put raises StorageQuotaError and stores nothing

- **WHEN** a `put` exceeds the store quota
- **THEN** the `put` SHALL raise `StorageQuotaError`
- **AND** `get` of that key SHALL be `None` and any prior value under that key SHALL remain byte-identical

### Requirement: use_indexed_db shall provide race-safe, coalesced reactive persistence without blocking hydration [REQ-IDB-002]

- **Boundary**: `api`

`use_indexed_db` SHALL return `IndexedDBState` with `value`, `ready`, `saving`, `error` signals and async `save`, `remove`, `reload` methods. Exactly one of `encode`/`decode` SHALL raise `ValueError`. Background I/O SHALL NOT block rendering; writes SHALL coalesce serialized to the latest value; a pre-load mutation SHALL win; a no-op port SHALL seed `default` with `ready == False`.

#### Scenario: [API] Early user mutation wins over delayed initial read

- **WHEN** `use_indexed_db("prefs", {"count": 0})` starts a delayed initial `get("prefs")` (stored `{"count": 1}`) and `state.value.value` is set to `{"count": 42}` before it resolves
- **THEN** `state.value.value` SHALL remain `{"count": 42}` and `state.ready.value` SHALL be `True`
- **AND** the persisted `"prefs"` entry SHALL decode to `{"count": 42}`

#### Scenario: [API] Quota failure surfaces on state.error

- **WHEN** `state.value.value` updates under a quota-exceeded port
- **THEN** `state.error.value` SHALL be a `StorageQuotaError` instance and `state.saving.value` SHALL be `False`
