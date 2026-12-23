# Delta for indexed-db-storage

## REMOVED Requirements

### Requirement: BrowserIndexedDBPort shall persist binary buffers across main-thread and worker runtimes with StorageQuotaError normalization [REQ-IDB-001]
**Reason**: Split into atomic port persistence contract (`REQ-IDB-001`, fixing synchronous `close()` signature) and DI helper contract (`REQ-IDB-003`).
**Migration**: Replaced by `IndexedDBPort and BrowserIndexedDBPort persist binary buffers with synchronous close [REQ-IDB-001]`.

### Requirement: use_indexed_db shall provide race-safe, coalesced reactive persistence without blocking hydration [REQ-IDB-002]
**Reason**: Mega-requirement combining `use_indexed_db` / `IndexedDBState` API, write coalescing / race resolution, and quota / SSR fallback.
**Migration**: Split across `REQ-IDB-002`, `REQ-IDB-004`, and `REQ-IDB-005`.

## ADDED Requirements

### Requirement: IndexedDBPort and BrowserIndexedDBPort persist binary buffers with synchronous close [REQ-IDB-001]

- **Boundary**: `contract`

`IndexedDBPort` (with `INDEXED_DB_PORT_KEY`) and `BrowserIndexedDBPort` SHALL lazily open one IndexedDB store (`webcompy-storage`/`kv` defaults) across main-thread Direct Pyodide and Compute Workers, persisting exact bytes via async `put`, `get`, `delete`, `keys`, and `clear`, plus synchronous `close() -> None`. Over-quota `put` SHALL raise `StorageQuotaError` without mutation.

#### Scenario: [Contract] Binary round-trip and prefix filtering

- **WHEN** `put("ds:a", b"\x00\xff\x10")`, `put("ds:b", b"123")`, and `put("other:c", b"999")` complete and `close()` is called synchronously
- **THEN** `get("ds:a")` SHALL equal `b"\x00\xff\x10"`, `keys(prefix="ds:")` SHALL equal `["ds:a", "ds:b"]`, `clear(prefix="ds:")` SHALL leave `["other:c"]`, and `close()` SHALL return `None` synchronously

#### Scenario: [Contract] Quota-exceeded put raises StorageQuotaError and stores nothing

- **WHEN** a `put` exceeds the store quota
- **THEN** `put` SHALL raise `StorageQuotaError`, `get` of an absent key SHALL stay `None`, and any prior value under that key SHALL remain byte-identical

### Requirement: use_indexed_db exposes IndexedDBState signals and codec validation [REQ-IDB-002]

- **Boundary**: `api`

`use_indexed_db` SHALL return `IndexedDBState` exposing `value` (`Signal`), `ready`, `saving`, `error` (`ReadonlySignal`), and async `save()`, `remove()`, and `reload()` methods. Supplying only one of `encode`/`decode` SHALL raise `ValueError`. Background loads and saves SHALL schedule with `render=False` so hydration is never blocked.

#### Scenario: [API] IndexedDBState signals and single-codec validation

- **WHEN** `use_indexed_db("prefs", {"count": 0})` is created, and separately called with only `encode=...` or only `decode=...`
- **THEN** valid calls SHALL return `IndexedDBState` with reactive signals and async methods without blocking render, while single-codec calls SHALL raise `ValueError`

### Requirement: get_indexed_db_port resolves the active IndexedDBPort from DI [REQ-IDB-003]

- **Boundary**: `api`

`get_indexed_db_port()` (exported from `webcompy` and `webcompy.storage`) SHALL resolve the active `IndexedDBPort` via `INDEXED_DB_PORT_KEY` in the active DI scope, raising `WebComPyException` when no scope is active or no port is registered.

#### Scenario: [API] Resolving and missing IndexedDBPort via get_indexed_db_port

- **WHEN** `get_indexed_db_port()` runs inside a scope with `INDEXED_DB_PORT_KEY` provided vs. without an active scope or provider
- **THEN** the bound port SHALL be returned in the provisioned case and `WebComPyException` SHALL be raised in the missing case

### Requirement: use_indexed_db coalesces concurrent writes and preserves early mutations [REQ-IDB-004]

- **Boundary**: `contract`

`use_indexed_db` SHALL serialize background writes (`saving` true while in flight) and coalesce bursts so only the latest dirty value persists after the active write completes. A mutation applied before the delayed initial `get()` resolves SHALL win over the stored value and trigger a background save.

#### Scenario: [Contract] Early user mutation wins over delayed initial read and bursts coalesce

- **WHEN** a delayed initial `get("prefs")` resolves after `state.value.value` was set to `{"count": 42}`, followed by burst mutations during an in-flight write
- **THEN** `state.value.value` SHALL remain `{"count": 42}`, concurrent `put` calls SHALL never exceed `1`, and stored bytes SHALL settle to the latest value

### Requirement: use_indexed_db surfaces StorageQuotaError and falls back in SSR [REQ-IDB-005]

- **Boundary**: `api`

When persistence raises `StorageQuotaError`, `state.error.value` SHALL hold that exception, `state.saving.value` SHALL clear to `False`, and in-memory `state.value.value` SHALL stay intact. Under a no-op server port, `use_indexed_db` SHALL seed `default` with `ready == False` and schedule zero background tasks.

#### Scenario: [API] Quota failure and SSR no-op fallback

- **WHEN** `state.value.value` updates under a quota-exceeded port and separately `use_indexed_db` runs with a `noop` port
- **THEN** `state.error.value` SHALL hold `StorageQuotaError` with `saving == False`, while the `noop` port SHALL seed `default` with `ready == False` and zero tasks
