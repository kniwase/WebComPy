# Spec Delta

## ADDED Requirements

### Requirement: webcompy_data SHALL provide typed QueryContract, MutationContract, StreamingQueryContract, and zero-dependency binary wrappers [REQ-DATA-001]

- **Boundary**: `api`

`webcompy_data` SHALL export `QueryContract` (`stale_time`, `gc_time`, `tags`, `persist`), `MutationContract` (`invalidates_tags`, `invalidates_contracts`), and `StreamingQueryContract` (`tags`) wrapping `Procedure`/`StreamingProcedure`, plus `ArrowTableBytes`, `ParquetBytes`, and `DatasetTicket`, with no raw-SQL client endpoint.

#### Scenario: [API] Declaring contracts and binary wrappers without importing sqlite3 or pyarrow

- **WHEN** application code imports `webcompy_data` and constructs `QueryContract`, `MutationContract`, `StreamingQueryContract`, `ArrowTableBytes(data=b"...")`, `ParquetBytes(data=b"...")`, and `DatasetTicket(url="...", format="parquet")`
- **THEN** neither `sqlite3` nor `pyarrow` SHALL be present in `sys.modules`
- **AND** `ArrowTableBytes` and `ParquetBytes` SHALL round-trip exact `bytes` payloads without Base64 expansion through WCPB v1 and Web Worker Transferable codecs

#### Scenario: [API] Reserved internal contract prefixes are rejected at construction

- **WHEN** `QueryContract("__wcp_data__.flush", EmptyParams, int)` or `MutationContract("_webcompy.exec", EmptyParams, int)` is constructed
- **THEN** `ValueError` SHALL be raised identifying the reserved prefix

### Requirement: DataSource DI SHALL decouple server and worker transports with root shared=True Pinning [REQ-DATA-002]

- **Boundary**: `contract`

`DataSource`, `ServerDataSource` (`"http"`, `"ws"`, or custom `RpcTransport`), `WorkerDataSource(worker, pin=True)`, `provide_data_source()`, and `inject_data_source()` SHALL be exported. `WorkerDataSource` calls SHALL use `shared=True` leases, and calls from inside another worker SHALL route peer-to-peer with `shared=True`.

#### Scenario: [Contract] Switching between ServerDataSource and WorkerDataSource via DI

- **WHEN** a component uses `use_query(list_orders, params)` with `ServerDataSource()` provided at root in production or `WorkerDataSource(db_worker)` provided at root in tests
- **THEN** the component SHALL execute without code changes against either transport
- **AND** `use_query(..., source="server")` and `use_query(..., source="local")` SHALL resolve named sources independently

#### Scenario: [Contract] Root WorkerDataSource pinning survives ephemeral executor lifecycle events

- **WHEN** `provide_data_source(WorkerDataSource(db_worker, pin=True))` is registered at root and ephemeral `WorkerPoolExecutor` peer tasks reach `db_worker`, followed by idle timeout, `shutdown()`, or forced cancel
- **THEN** `db_worker` SHALL remain callable through the pinned source with exact results
- **AND** `db_worker` SHALL NOT terminate until the last pinned owner closes or the render context is disposed

### Requirement: ClientQueryCache and IndexedDBCachePersistence SHALL provide per-context singleflight SWR caching and L2 persistence [REQ-DATA-003]

- **Boundary**: `contract`

`ClientQueryCache` SHALL be scoped to the root DI scope of each context, keyed by `(source_name, contract.name, canonical_params_key)`, deduplicate concurrent fetches, serve fresh entries during `stale_time`, and revalidate stale or invalidated entries. `IndexedDBCachePersistence` SHALL persist `persist=True` entries to L2 for reload.

#### Scenario: [Contract] Singleflight deduplication, SWR stale revalidation, and tag invalidation

- **WHEN** two sibling components mount concurrently with `use_query(get_summary, SummaryParams(region="jp"))`
- **THEN** exactly one transport call SHALL execute and both components SHALL receive the same result
- **WHEN** a `MutationContract(..., invalidates_tags=("orders",))` succeeds through `use_mutation`
- **THEN** active `use_query` hooks tagged `"orders"` SHALL revalidate

#### Scenario: [Contract] L2 persistence hydrates a fresh context and survives StorageQuotaError

- **WHEN** a `QueryContract(..., persist=True)` result resolves with persistence provided, then a fresh context mounts over the same IndexedDB port
- **THEN** `use_query` SHALL expose the L2 value reconstructed as `contract.result_type` with `from_cache` `True`, and SHALL revalidate in the background when the entry is stale
- **AND** a `StorageQuotaError` from the IndexedDB port SHALL NOT fail the fetch; the L1 result SHALL be returned
- **AND** after one eviction-and-retry attempt, persistent quota failure SHALL degrade persistence to L1-only for that save

### Requirement: Reactive hooks and FakeQueryClient SHALL support component lifecycle cleanup and zero-worker Layer 3 testing [REQ-DATA-004]

- **Boundary**: `api`

`use_query` and `use_streaming_query` SHALL accept static, `Signal`/`Computed`, or callable `params` and `enabled`, cancel superseded streams, and detach subscriptions on destroy. `use_mutation` SHALL invalidate declared tags and contracts on success. `FakeQueryClient` SHALL implement `DataSource` in memory without workers or ASGI servers.

#### Scenario: [API] Reactive parameters supersede streams and unmount detaches subscriptions

- **WHEN** a `Signal` drives `use_query` and `use_streaming_query` under `TestRenderer` with `FakeQueryClient`, then the signal value changes
- **THEN** the prior stream SHALL be superseded, the new call SHALL be recorded on `FakeQueryClient`, and hook signals SHALL update to the new result
- **AND** component unmount SHALL detach query and streaming subscriptions

## REMOVED Requirements

### Requirement: webcompy_data SHALL provide typed QueryContract, MutationContract, StreamingQueryContract, and zero-dependency binary wrappers
**Reason**: Replaced by refreshed `REQ-DATA-001` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-DATA-001` in ADDED Requirements above.

### Requirement: DataSource DI SHALL decouple server and worker transports with root shared=True Pinning
**Reason**: Replaced by refreshed `REQ-DATA-002` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-DATA-002` in ADDED Requirements above.

### Requirement: ClientQueryCache and IndexedDBCachePersistence SHALL provide per-context singleflight SWR caching and L2 persistence
**Reason**: Replaced by refreshed `REQ-DATA-003` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-DATA-003` in ADDED Requirements above.

### Requirement: Reactive hooks and FakeQueryClient SHALL support component lifecycle cleanup and zero-worker Layer 3 testing
**Reason**: Replaced by refreshed `REQ-DATA-004` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-DATA-004` in ADDED Requirements above.
