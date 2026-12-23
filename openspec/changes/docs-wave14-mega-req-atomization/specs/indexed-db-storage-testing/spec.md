# Delta for indexed-db-storage-testing

## REMOVED Requirements

### Requirement: IndexedDB port binary persistence verification [TEST-IDB-001]
**Reason**: Refreshed with synchronous `close()` check and concrete `Boundary-Classes`.
**Migration**: Replaced by `IndexedDBPort and BrowserIndexedDBPort persistence verification [TEST-IDB-001]`.

### Requirement: use_indexed_db coalesced persistence verification [TEST-IDB-002]
**Reason**: Split into `TEST-IDB-002`, `TEST-IDB-004`, and `TEST-IDB-005` matching atomized behavior requirements.
**Migration**: Replaced by `TEST-IDB-002`, `TEST-IDB-004`, and `TEST-IDB-005`.

## ADDED Requirements

### Requirement: IndexedDBPort and BrowserIndexedDBPort persistence verification [TEST-IDB-001]

- **Traces**: `REQ-IDB-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; typed bytes (`bytes`/`bytearray`/`memoryview`), prefix `keys`/`clear`, absent/deleted `get`, synchronous `close() -> None`, quota overflow preservation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: typed puts read back byte-equal; `keys(prefix="ds:")` equals `["ds:a", "ds:b"]`; after prefix clear keys equal `["other:c"]`; absent/deleted `get` equals `None`; `close()` returns `None` synchronously; over-quota `put` raises `StorageQuotaError` without mutation.

#### Scenario: Traced requirement 001 holds

- **WHEN** a fake port receives typed puts, prefix clear, delete, absent get, synchronous `close()`, and an over-quota put
- **THEN** every stated byte value, key list, `None`, and `StorageQuotaError` SHALL hold with exact equality

### Requirement: IndexedDBState signals and codec validation verification [TEST-IDB-002]

- **Traces**: `REQ-IDB-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid `use_indexed_db` state signals, `render=False` background scheduling, single `encode` without `decode`, single `decode` without `encode`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `use_indexed_db` returns `IndexedDBState` with `value`/`ready`/`saving`/`error` signals and `save`/`remove`/`reload` methods scheduling with `render=False`; passing only `encode` or only `decode` raises `ValueError`.

#### Scenario: Traced requirement 002 holds

- **WHEN** `use_indexed_db` runs with valid defaults and with incomplete `encode`/`decode` pairs
- **THEN** signals, async scheduling flag `render=False`, and `ValueError` SHALL hold with exact equality

### Requirement: get_indexed_db_port DI lookup verification [TEST-IDB-003]

- **Traces**: `REQ-IDB-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; provisioned scope lookup, no active DI scope, active scope missing `INDEXED_DB_PORT_KEY`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `get_indexed_db_port()` returns the bound port inside a provisioned scope and raises `WebComPyException` when no scope is active or `INDEXED_DB_PORT_KEY` is unregistered.

#### Scenario: Traced requirement 003 holds

- **WHEN** `get_indexed_db_port()` runs inside a provisioned scope, outside any scope, and in an empty scope
- **THEN** the port identity and `WebComPyException` errors SHALL hold with exact equality

### Requirement: Write coalescing and early mutation verification [TEST-IDB-004]

- **Traces**: `REQ-IDB-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; early mutation racing delayed initial `get`, burst mutations during in-flight `put`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: early `{"count": 42}` mutation wins over delayed initial get (`value == {"count": 42}`, `ready == True`, persisted `{"count": 42}`); burst writes execute with max concurrent `put` count `1` and settle to the latest value.

#### Scenario: Traced requirement 004 holds

- **WHEN** a delayed initial `get` races an early mutation and burst mutations run during an in-flight `put`
- **THEN** final value, `ready`, persisted decode, and concurrent-put maximum `1` SHALL hold with exact equality

### Requirement: Quota error surfacing and SSR fallback verification [TEST-IDB-005]

- **Traces**: `REQ-IDB-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `StorageQuotaError` write failure retaining in-memory value, `noop` server port fallback
- **Pass-Criteria**: The traced behavior SHALL hold exactly: quota overflow sets `state.error.value` to `StorageQuotaError`, sets `saving == False`, and retains `state.value.value`; a `noop` port seeds `default` with `ready == False` and schedules zero background tasks.

#### Scenario: Traced requirement 005 holds

- **WHEN** a quota-exceeded update settles and `use_indexed_db` runs under a `noop` port
- **THEN** `error` type, `saving`, retained `value`, `ready == False`, and zero scheduled tasks SHALL hold with exact equality
