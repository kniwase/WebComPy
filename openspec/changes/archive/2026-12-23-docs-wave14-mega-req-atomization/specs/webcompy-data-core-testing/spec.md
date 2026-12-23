# Delta for webcompy-data-core-testing

## REMOVED Requirements

### Requirement: typed contracts and binary wrappers verification [TEST-DATA-001]
**Reason**: Split into `TEST-DATA-001`, `TEST-DATA-005`, and `TEST-DATA-006`.
**Migration**: Split across `TEST-DATA-001`, `TEST-DATA-005`, and `TEST-DATA-006`.

### Requirement: DataSource DI transport switching and worker pinning verification [TEST-DATA-002]
**Reason**: Split into `TEST-DATA-002` and `TEST-DATA-007`.
**Migration**: Split across `TEST-DATA-002` and `TEST-DATA-007`.

### Requirement: singleflight SWR cache and L2 persistence verification [TEST-DATA-003]
**Reason**: Split into `TEST-DATA-003` and `TEST-DATA-008`.
**Migration**: Split across `TEST-DATA-003` and `TEST-DATA-008`.

### Requirement: reactive hooks and FakeQueryClient verification [TEST-DATA-004]
**Reason**: Split into `TEST-DATA-004` and `TEST-DATA-009`.
**Migration**: Split across `TEST-DATA-004` and `TEST-DATA-009`.

## ADDED Requirements

### Requirement: Declarative data contract verification [TEST-DATA-001]

- **Traces**: `REQ-DATA-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid `QueryContract`/`MutationContract`/`StreamingQueryContract`, reserved `__wcp_data__` and `_webcompy` prefix rejection, zero raw-SQL endpoint
- **Pass-Criteria**: The traced behavior SHALL hold exactly: valid contracts preserve `stale_time`/`gc_time`/`tags`/`persist`/`invalidates_*`, and reserved prefixes raise `ValueError` naming the prefix.

#### Scenario: Traced requirement 001 holds

- **WHEN** valid and reserved-prefix contracts are constructed
- **THEN** metadata equality and `ValueError` SHALL hold with exact equality

### Requirement: DataSource DI switching verification [TEST-DATA-002]

- **Traces**: `REQ-DATA-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; `ServerDataSource` vs `WorkerDataSource`, named `"server"`/`"local"` `provide_data_source`/`inject_data_source`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: identical decoded results across `ServerDataSource` and `WorkerDataSource`, and independent resolution of named `"server"` and `"local"` sources.

#### Scenario: Traced requirement 002 holds

- **WHEN** `DataSource` bindings switch between server, worker, and named sources
- **THEN** results and resolved sources SHALL match expectations exactly

### Requirement: ClientQueryCache SWR and singleflight verification [TEST-DATA-003]

- **Traces**: `REQ-DATA-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `canonical_params_key`, concurrent singleflight deduplication, fresh `stale_time` hit, stale revalidation, tag invalidation, context isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: concurrent identical mounts issue `1` transport call, fresh reads issue `0` new calls, and tagged mutation triggers revalidation with updated results.

#### Scenario: Traced requirement 003 holds

- **WHEN** concurrent mounts, fresh/stale reads, and tagged mutations run against `ClientQueryCache`
- **THEN** call counts, isolation, and revalidated values SHALL hold with exact equality

### Requirement: Reactive data hooks lifecycle verification [TEST-DATA-004]

- **Traces**: `REQ-DATA-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; static/Signal/callable `params` & `enabled`, superseded `use_streaming_query`, `use_mutation` invalidation, post-unmount silence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: param changes record ordered calls and cancel superseded streams; post-unmount updates trigger zero calls; `QueryResult`/`StreamingQueryResult`/`MutationResult` reflect exact states.

#### Scenario: Traced requirement 004 holds

- **WHEN** `use_query`, `use_streaming_query`, and `use_mutation` run under signal updates and unmount
- **THEN** stream cancellation, result states, and post-unmount silence SHALL hold with exact equality

### Requirement: Columnar binary wrapper verification [TEST-DATA-005]

- **Traces**: `REQ-DATA-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; fresh interpreter import without `sqlite3`/`pyarrow`, `ArrowTableBytes`/`ParquetBytes` WCPB v1 and worker codec round-trips
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `sqlite3` and `pyarrow` stay absent from `sys.modules`, and binary payloads round-trip byte-for-byte without Base64 expansion.

#### Scenario: Traced requirement 005 holds

- **WHEN** a fresh interpreter constructs and round-trips `ArrowTableBytes` and `ParquetBytes`
- **THEN** `sys.modules` absence and exact payload bytes SHALL hold with exact equality

### Requirement: DatasetTicket verification [TEST-DATA-006]

- **Traces**: `REQ-DATA-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `DatasetTicket` and `DatasetFormat` construction in fresh interpreter without `sqlite3`/`pyarrow`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `DatasetTicket` preserves `url` and `DatasetFormat` with `sqlite3` and `pyarrow` absent from `sys.modules`.

#### Scenario: Traced requirement 006 holds

- **WHEN** `DatasetTicket` and `DatasetFormat` are constructed in a fresh interpreter
- **THEN** field values and absent modules SHALL hold with exact equality

### Requirement: Root WorkerDataSource pinning verification [TEST-DATA-007]

- **Traces**: `REQ-DATA-007`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; root `pin=True` survival across executor idle timeout, `shutdown()`, and forced cancel, in-worker P2P `shared=True` routing, last-owner close release
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `db_worker` remains callable with exact results across executor teardown and releases only on final owner close or context disposal.

#### Scenario: Traced requirement 007 holds

- **WHEN** root-pinned `WorkerDataSource` and P2P calls run across ephemeral executor lifecycle events in the browser harness
- **THEN** survival results and final disposal SHALL hold with exact equality

### Requirement: IndexedDBCachePersistence L2 cache verification [TEST-DATA-008]

- **Traces**: `REQ-DATA-008`
- **Tier**: `tier-2`
- **Boundary-Classes**: `contract`; `provide_cache_persistence`/`get_cache_persistence`, fresh-context reload with `from_cache=True`, stale background refresh, `StorageQuotaError` eviction-and-retry
- **Pass-Criteria**: The traced behavior SHALL hold exactly: reload returns `contract.result_type` with `from_cache == True`; stale entries revalidate; `StorageQuotaError` degrades to L1-only without raising.

#### Scenario: Traced requirement 008 holds

- **WHEN** L2 persistence saves, reloads in a fresh context, and hits `StorageQuotaError`
- **THEN** hydrated types, `from_cache`, revalidation, and non-raising quota fallback SHALL hold with exact equality

### Requirement: webcompy_data.testing doubles verification [TEST-DATA-009]

- **Traces**: `REQ-DATA-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `FakeQueryClient`, `FakeDataSource`, `RecordedCall` imports from `webcompy_data.testing`, call recording under `TestRenderer`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `FakeQueryClient`, `FakeDataSource`, and `RecordedCall` execute in-memory with zero workers/ASGI and record every invoked contract and params in order.

#### Scenario: Traced requirement 009 holds

- **WHEN** components run against `FakeQueryClient` and `FakeDataSource` under `TestRenderer`
- **THEN** decoded results and `RecordedCall` entries SHALL hold with exact equality
