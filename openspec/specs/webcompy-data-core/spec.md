# WebComPy Data Core Specification

## Purpose

Defines the pure-Python `webcompy.data` client data layer (built into `webcompy` and loaded lazily via PEP 562): declarative typed query, mutation, and streaming contracts, zero-dependency columnar binary wrappers and dataset tickets, transport-agnostic `DataSource` dependency injection with root `shared=True` worker pinning, per-context singleflight SWR caching with IndexedDB L2 persistence, reactive data hooks, and deterministic zero-worker testing harnesses.

## Requirements

### Requirement: Declarative data contracts enforce typed schemas and reject reserved prefixes [REQ-DATA-001]

- **Boundary**: `api`

`webcompy.data` SHALL export `QueryContract` (`stale_time`, `gc_time`, `tags`, `persist`), `MutationContract` (`invalidates_tags`, `invalidates_contracts`), `StreamingQueryContract` (`tags`), and `INTERNAL_CONTROL_PREFIX`, wrapping `Procedure`/`StreamingProcedure` with zero raw-SQL endpoints. Names starting with `INTERNAL_CONTROL_PREFIX` or `_webcompy` SHALL raise `ValueError`.

#### Scenario: [API] Valid contracts declare schemas and reserved prefixes are rejected

- **WHEN** `QueryContract`, `MutationContract`, and `StreamingQueryContract` construct valid contracts and separately use `__wcp_data__` or `_webcompy` prefixes
- **THEN** valid contracts SHALL preserve metadata and reserved-prefix names SHALL raise `ValueError`

### Requirement: DataSource DI decouples server and worker transports [REQ-DATA-002]

- **Boundary**: `contract`

`webcompy.data` SHALL export `DataSource`, `ServerDataSource` (`"http"`, `"ws"`, or custom `RpcTransport`), `WorkerDataSource`, `provide_data_source()`, and `inject_data_source()`, allowing components to switch transports transparently via named or default DI bindings.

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

`webcompy.data` SHALL export `ArrowTableBytes` and `ParquetBytes` with zero `sqlite3` or `pyarrow` imports on package import or construction, round-tripping exact `bytes` payloads without Base64 expansion through WCPB v1 and Web Worker Transferable codecs.

#### Scenario: [API] Importing and round-tripping columnar wrappers without heavy deps

- **WHEN** `webcompy.data` imports and constructs `ArrowTableBytes` and `ParquetBytes` and transfers them across WCPB v1 and worker codecs
- **THEN** `sqlite3` and `pyarrow` SHALL remain absent from `sys.modules` and exact `bytes` payloads SHALL round-trip

### Requirement: DatasetTicket and DatasetFormat describe out-of-band columnar datasets [REQ-DATA-006]

- **Boundary**: `api`

`webcompy.data` SHALL export `DatasetTicket` and `DatasetFormat`, representing out-of-band dataset fetch descriptors (`url`, `format`, metadata) constructible with zero heavy database or Arrow dependencies.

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

### Requirement: webcompy.data.testing provides zero-worker Layer 3 test doubles [REQ-DATA-010]

- **Boundary**: `api`

`webcompy.data.testing` SHALL export `FakeQueryClient`, `FakeDataSource`, and `RecordedCall` implementing `DataSource` in memory without workers or ASGI servers, recording invoked calls for component tests under `TestRenderer`.

#### Scenario: [API] FakeQueryClient and FakeDataSource record calls without workers

- **WHEN** components using `use_query`, `use_streaming_query`, and `use_mutation` run under `TestRenderer` with `FakeQueryClient`
- **THEN** handlers SHALL execute in memory and `RecordedCall` entries SHALL record all invoked calls
