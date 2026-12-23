# Delta for webcompy-data-core

## REMOVED Requirements

### Requirement: webcompy_data SHALL provide typed QueryContract, MutationContract, StreamingQueryContract, and zero-dependency binary wrappers [REQ-DATA-001]
**Reason**: Split contracts (`REQ-DATA-001`), binary wrappers (`REQ-DATA-005`), and `DatasetTicket` (`REQ-DATA-006`) into separate atomic requirements.
**Migration**: Split across `REQ-DATA-001`, `REQ-DATA-005`, and `REQ-DATA-006`.

### Requirement: DataSource DI SHALL decouple server and worker transports with root shared=True Pinning [REQ-DATA-002]
**Reason**: Split `DataSource` DI (`REQ-DATA-002`) from root `WorkerDataSource(..., pin=True)` pinning & P2P routing (`REQ-DATA-007`).
**Migration**: Split across `REQ-DATA-002` and `REQ-DATA-007`.

### Requirement: ClientQueryCache and IndexedDBCachePersistence SHALL provide per-context singleflight SWR caching and L2 persistence [REQ-DATA-003]
**Reason**: Split L1 `ClientQueryCache` (`REQ-DATA-003`) from L2 `IndexedDBCachePersistence` (`REQ-DATA-008`).
**Migration**: Split across `REQ-DATA-003` and `REQ-DATA-008`.

### Requirement: Reactive hooks and FakeQueryClient SHALL support component lifecycle cleanup and zero-worker Layer 3 testing [REQ-DATA-004]
**Reason**: Split public reactive hooks (`REQ-DATA-004`) from `webcompy_data.testing` test doubles (`REQ-DATA-009`).
**Migration**: Split across `REQ-DATA-004` and `REQ-DATA-009`.

## ADDED Requirements

### Requirement: Declarative data contracts enforce typed schemas and reject reserved prefixes [REQ-DATA-001]

- **Boundary**: `api`

`webcompy_data` SHALL export `QueryContract` (`stale_time`, `gc_time`, `tags`, `persist`), `MutationContract` (`invalidates_tags`, `invalidates_contracts`), `StreamingQueryContract` (`tags`), and `INTERNAL_CONTROL_PREFIX`, wrapping `Procedure`/`StreamingProcedure` with zero raw-SQL endpoints. Names starting with `INTERNAL_CONTROL_PREFIX` or `_webcompy` SHALL raise `ValueError`.

#### Scenario: [API] Valid contracts declare schemas and reserved prefixes are rejected

- **WHEN** `QueryContract`, `MutationContract`, and `StreamingQueryContract` construct valid contracts and separately use `__wcp_data__` or `_webcompy` prefixes
- **THEN** valid contracts SHALL preserve metadata and reserved-prefix names SHALL raise `ValueError`

### Requirement: DataSource DI decouples server and worker transports [REQ-DATA-002]

- **Boundary**: `contract`

`webcompy_data` SHALL export `DataSource`, `ServerDataSource` (`"http"`, `"ws"`, or custom `RpcTransport`), `WorkerDataSource`, `provide_data_source()`, and `inject_data_source()`, allowing components to switch transports transparently via named or default DI bindings.

#### Scenario: [Contract] Switching between ServerDataSource and WorkerDataSource via DI

- **WHEN** `use_query(list_orders, params)` runs with `ServerDataSource()` vs. `WorkerDataSource(db_worker)` provided (including named `"server"` / `"local"` sources)
- **THEN** the component SHALL execute without code changes and resolve each named source independently

### Requirement: ClientQueryCache provides per-context singleflight SWR caching [REQ-DATA-003]

- **Boundary**: `contract`

`ClientQueryCache`, `get_query_cache()`, `CacheKey`, and `canonical_params_key()` SHALL scope L1 cache per context root DI scope, key by `(source_name, contract.name, canonical_params_key)`, deduplicate concurrent fetches, serve fresh entries within `stale_time`, and revalidate stale or invalidated entries (`gc_time`).

#### Scenario: [Contract] Singleflight deduplication, SWR revalidation, and tag invalidation

- **WHEN** concurrent mounts query the same `(source, contract, params)` and a `MutationContract` invalidates matching tags
- **THEN** only one transport call SHALL run concurrently and tagged queries SHALL revalidate on mutation success

### Requirement: Reactive data hooks manage component lifecycles and typed results [REQ-DATA-004]

- **Boundary**: `api`

`use_query`, `use_streaming_query`, and `use_mutation` (returning `QueryResult`, `StreamingQueryResult`, and `MutationResult`) SHALL accept static, `Signal`/`Computed`, or callable `params`/`enabled`, cancel superseded streams, invalidate declared tags/contracts on mutation success, and detach subscriptions on component destroy.

#### Scenario: [API] Reactive parameters supersede streams and unmount detaches subscriptions

- **WHEN** a `Signal` updates parameters on `use_query` and `use_streaming_query`, then the component unmounts
- **THEN** prior streams SHALL cancel, results SHALL update to new params, and post-unmount signal changes SHALL trigger zero calls

### Requirement: Zero-dependency binary wrappers transport columnar payloads without pyarrow or sqlite3 [REQ-DATA-005]

- **Boundary**: `api`

`webcompy_data` SHALL export `ArrowTableBytes` and `ParquetBytes` with zero `sqlite3` or `pyarrow` imports on package import or construction, round-tripping exact `bytes` payloads without Base64 expansion through WCPB v1 and Web Worker Transferable codecs.

#### Scenario: [API] Importing and round-tripping columnar wrappers without heavy deps

- **WHEN** `webcompy_data` imports and constructs `ArrowTableBytes` and `ParquetBytes` and transfers them across WCPB v1 and worker codecs
- **THEN** `sqlite3` and `pyarrow` SHALL remain absent from `sys.modules` and exact `bytes` payloads SHALL round-trip

### Requirement: DatasetTicket and DatasetFormat describe out-of-band columnar datasets [REQ-DATA-006]

- **Boundary**: `api`

`webcompy_data` SHALL export `DatasetTicket` and `DatasetFormat`, representing out-of-band dataset fetch descriptors (`url`, `format`, metadata) constructible with zero heavy database or Arrow dependencies.

#### Scenario: [API] DatasetTicket construction stays dependency-free

- **WHEN** `DatasetTicket(url="...", format="parquet")` is constructed
- **THEN** fields SHALL retain exact values with `sqlite3` and `pyarrow` absent from `sys.modules`

### Requirement: Root WorkerDataSource pinning and P2P routing survive ephemeral worker teardown [REQ-DATA-007]

- **Boundary**: `contract`

`WorkerDataSource(worker, pin=True)` SHALL hold a `shared=True` worker lease pinned at the root context and route calls from inside other workers peer-to-peer with `shared=True`, keeping the target worker alive across ephemeral executor `shutdown()`, idle timeout, or forced cancel until final owner close or context disposal.

#### Scenario: [Contract] Root WorkerDataSource pinning survives ephemeral executor lifecycle events

- **WHEN** `provide_data_source(WorkerDataSource(db_worker, pin=True))` is registered and ephemeral `WorkerPoolExecutor` tasks reach `db_worker`, then shut down or cancel
- **THEN** `db_worker` SHALL remain callable with exact results until the last pinned owner closes or the context disposes

### Requirement: IndexedDBCachePersistence hydrates L2 cache and degrades on quota errors [REQ-DATA-008]

- **Boundary**: `contract`

`IndexedDBCachePersistence`, `get_cache_persistence()`, and `provide_cache_persistence()` SHALL persist `persist=True` entries to `IndexedDBPort`, hydrate fresh contexts as `contract.result_type` with `from_cache == True` (revalidating if stale), and fall back to L1-only after one eviction-and-retry on `StorageQuotaError`.

#### Scenario: [Contract] L2 persistence hydrates fresh context and survives StorageQuotaError

- **WHEN** a `persist=True` query resolves, reloads in a fresh context, and encounters `StorageQuotaError`
- **THEN** reload SHALL yield `from_cache == True` and `StorageQuotaError` SHALL still return the L1 result without raising

### Requirement: webcompy_data.testing provides zero-worker Layer 3 test doubles [REQ-DATA-009]

- **Boundary**: `api`

`webcompy_data.testing` SHALL export `FakeQueryClient`, `FakeDataSource`, and `RecordedCall` implementing `DataSource` in memory without workers or ASGI servers, recording invoked calls for component tests under `TestRenderer`.

#### Scenario: [API] FakeQueryClient and FakeDataSource record calls without workers

- **WHEN** components using `use_query`, `use_streaming_query`, and `use_mutation` run under `TestRenderer` with `FakeQueryClient`
- **THEN** handlers SHALL execute in memory and `RecordedCall` entries SHALL record all invoked calls
