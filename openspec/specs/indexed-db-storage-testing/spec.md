# indexed-db-storage-testing Specification

## Purpose

Verification specification for `indexed-db-storage`: each requirement traces exactly one `REQ-IDB-*` requirement to deterministic tier-1 pass criteria on CPython with `FakeIndexedDBPort` (exact byte equality, prefix filtering, configured-quota overflow) and fake scheduling, without a browser or wall-clock thresholds. Real-browser main-thread/worker round-trip sharing is already traced by `REQ-BPROBES-006` in `browser-probes`; forcing a real origin quota overflow is not required for deterministic verification.

## Requirements

### Requirement: IndexedDB port binary persistence verification [TEST-IDB-001]

- **Traces**: `REQ-IDB-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: typed (`bytearray`/`memoryview`) puts read back byte-equal; `keys(prefix="ds:")` equals `["ds:a", "ds:b"]`; after prefix clear keys equal `["other:c"]`; absent and post-delete `get` equal `None`; an over-quota `put` raises `StorageQuotaError` storing nothing, prior value unchanged.

#### Scenario: Traced requirement 001 holds

- **WHEN** a fake port receives the stated typed puts, prefix clear, delete, absent get, and one over-quota put
- **THEN** every stated byte value, key list, `None`, and the `StorageQuotaError` SHALL equal the stated values exactly

### Requirement: use_indexed_db coalesced persistence verification [TEST-IDB-002]

- **Traces**: `REQ-IDB-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: early `{"count": 42}` mutation wins over delayed initial get (value/persisted `{"count": 42}`, `ready == True`); burst writes serialize at max concurrent `1` to latest value; quota overflow: `StorageQuotaError` error, `saving == False`; no-op port: `default` seeded, `ready == False`, zero tasks; lone codec raises `ValueError`.

#### Scenario: Traced requirement 002 holds

- **WHEN** a delayed initial get races an early mutation, burst mutations run during an in-flight put, a quota-exceeded update settles, a no-op port seeds state, and each single-codec call is made
- **THEN** the final value, `ready`, persisted decode, concurrent-put maximum, `error` type, `saving`, scheduled-task count, and raised `ValueError` SHALL equal the stated values exactly
