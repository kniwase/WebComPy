# webcompy-data-core-testing Specification

## Purpose

Verification specification for `webcompy-data-core`: each requirement traces exactly one `REQ-DATA-*` requirement to deterministic pass criteria. `TEST-DATA-002` is `tier-2` because root worker pinning and peer routing require a real worker. `TEST-DATA-003` is `tier-2` because L2 reload and quota handling require a real IndexedDB port. `TEST-DATA-001` and `TEST-DATA-004` are `tier-1` on CPython with fake ports and `TestRenderer`. No pass criterion uses a wall-clock threshold.

## Requirements

### Requirement: typed contracts and binary wrappers verification [TEST-DATA-001]

- **Traces**: `REQ-DATA-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in a fresh interpreter, constructing all three contracts, both binary wrappers, and `DatasetTicket` leaves `sqlite3` and `pyarrow` absent from `sys.modules`; payloads decode byte-for-byte after WCPB and worker-codec round-trips; reserved-prefix names raise `ValueError` naming the prefix.

#### Scenario: Traced requirement 001 holds

- **WHEN** a fresh interpreter imports `webcompy_data`, constructs valid values, round-trips binary payloads, and constructs reserved-prefix names
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: DataSource DI transport switching and worker pinning verification [TEST-DATA-002]

- **Traces**: `REQ-DATA-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: equal decoded results via `ServerDataSource` and real-worker `WorkerDataSource`; distinct named `"server"`/`"local"` instances; exact in-worker peer result; exact pinned result after executor idle timeout, shutdown, and forced cancel; lease release only after last-owner close or context disposal.

#### Scenario: Traced requirement 002 holds

- **WHEN** server and worker switching, named-source resolution, in-worker peer routing, ephemeral executor lifecycle events, and final owner close are exercised in a browser harness with a real worker
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: singleflight SWR cache and L2 persistence verification [TEST-DATA-003]

- **Traces**: `REQ-DATA-003`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: exactly one transport call for two concurrent identical mounts with equal results; a tagged mutation records one revalidation fetch and equal new results; `persist=True` reloads from real IndexedDB as `result_type` with `from_cache` `True` and revalidates when stale; quota-failing put returns the transport result without raising.

#### Scenario: Traced requirement 003 holds

- **WHEN** concurrent mounts, tagged mutation invalidation, fresh-context L2 reload over a real IndexedDB port, and a quota-failing put are exercised in a browser harness
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: reactive hooks and FakeQueryClient verification [TEST-DATA-004]

- **Traces**: `REQ-DATA-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: signal change records query and stream calls with exact new params in order, the superseded stream appends no chunks, and hook values equal new results; mutation returns the handler result and is recorded; post-unmount signal change records nothing and appends nothing.

#### Scenario: Traced requirement 004 holds

- **WHEN** signal-driven query and streaming hooks and a mutation run under `TestRenderer` with `FakeQueryClient`, the signal changes, and the component unmounts before another signal change
- **THEN** every stated pass criterion SHALL hold with exact value equality
