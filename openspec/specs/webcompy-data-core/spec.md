# WebComPy Data Core Specification

## Purpose

Defines the pure-Python `webcompy-data` (`webcompy_data`) client data layer: declarative typed query, mutation, and streaming contracts, zero-dependency columnar binary wrappers and dataset tickets, transport-agnostic `DataSource` dependency injection with root `shared=True` worker pinning, per-context singleflight SWR caching with IndexedDB L2 persistence, reactive data hooks, and deterministic zero-worker testing harnesses.

## Requirements

### Requirement: webcompy_data SHALL provide typed QueryContract, MutationContract, StreamingQueryContract, and zero-dependency binary wrappers

`webcompy_data` SHALL export `QueryContract[P, R]` (`stale_time`, `gc_time`, `tags`, `persist`), `MutationContract[P, R]` (`invalidates_tags`, `invalidates_contracts`), `StreamingQueryContract[P, Chunk]` (`tags`), `ArrowTableBytes`, `ParquetBytes`, and `DatasetTicket` using only `webcompy` and the Python standard library. Contracts SHALL wrap `Procedure`/`StreamingProcedure`, reject `_webcompy.*` and `__wcp_data__.*` names, and expose zero raw-SQL client endpoints.

#### Scenario: Declaring contracts and binary wrappers without importing sqlite3 or pyarrow

- **WHEN** application or schema code imports `webcompy_data` and constructs `QueryContract`, `MutationContract`, `StreamingQueryContract`, `ArrowTableBytes(data=b"...")`, `ParquetBytes(data=b"...")`, and `DatasetTicket(url="...", format="parquet")`
- **THEN** neither `sqlite3` nor `pyarrow` SHALL be imported into `sys.modules`
- **AND** `ArrowTableBytes` and `ParquetBytes` SHALL round-trip their `bytes` payloads zero-Base64 through `WCPB` v1 and Web Worker Transferable codecs

#### Scenario: Reserved internal contract prefixes are rejected at construction

- **WHEN** `QueryContract("__wcp_data__.flush", EmptyParams, int)` or `MutationContract("_webcompy.exec", EmptyParams, int)` is constructed
- **THEN** `ValueError` SHALL be raised identifying the reserved prefix

### Requirement: DataSource DI SHALL decouple server and worker transports with root shared=True Pinning

`webcompy_data` SHALL provide `DataSource`, `ServerDataSource` (`"http"`, `"ws"`, or custom `RpcTransport`), `WorkerDataSource(worker: WebWorker, *, name="default", pin=True)`, `provide_data_source()`, and `inject_data_source()`. `WorkerDataSource` SHALL require a `WebWorker` instance, enforce `shared=True`, acquire a `RenderContext`-lifetime pinned lease (`refs >= 1`) when provided in a `RenderContext`, and route automatically via `inject_worker_peer(worker, shared=True)` inside Web Workers.

#### Scenario: Switching a UI component between ServerDataSource and WorkerDataSource via DI

- **WHEN** a component uses `use_query(list_orders, params)` and the root `RenderContext` provides `ServerDataSource()` in production or `WorkerDataSource(db_worker)` in Local-First / E2E tests
- **THEN** the component SHALL execute unchanged against either transport, and multi-source screens calling `use_query(..., source="server")` and `use_query(..., source="local")` SHALL resolve each named `DataSource` independently

#### Scenario: Root WorkerDataSource Pinning prevents WorkerPoolExecutor scale-down from terminating the SQLite worker

- **WHEN** `provide_data_source(WorkerDataSource(db_worker, pin=True))` is registered on a `RenderContext` and ephemeral `WorkerPoolExecutor` tasks acquire P2P connections via `inject_worker_peer(db_worker)` and subsequently hit `idle_timeout`, `shutdown()`, or `cancel(force=True)`
- **THEN** `db_worker`'s shared reference count on `_WorkerClientPool` SHALL remain `>= 1` and `db_worker` SHALL NOT be terminated until `RenderContext.dispose()` or `await source.close()`

### Requirement: ClientQueryCache and IndexedDBCachePersistence SHALL provide per-context singleflight SWR caching and L2 persistence

`ClientQueryCache` SHALL be scoped per `DIScope` (zero module globals), deduplicating concurrent in-flight queries by `(source_name, contract.name, canonical_params_key)`, serving fresh entries within `stale_time`, revalidating stale or tag-invalidated entries in the background, and coordinating with SSR hydration. `IndexedDBCachePersistence` SHALL persist `persist=True` entries as raw `WCPB` bytes via `inject(INDEXED_DB_PORT_KEY)`, reconstruct cached values against `contract.result_type` via the schema-driven `from_json` / RPC type-allowlist decoder on L2 reads, and degrade safely to L1 on `StorageQuotaError`.

#### Scenario: Singleflight deduplication, SWR stale revalidation, and tag invalidation

- **WHEN** two sibling components mount concurrently with `use_query(get_summary, SummaryParams(region="jp"))`
- **THEN** only one underlying transport call SHALL execute and both components SHALL receive the result
- **WHEN** a `MutationContract(..., invalidates_tags=("orders",))` succeeds via `use_mutation`
- **THEN** all active `use_query` hooks tagged `"orders"` SHALL revalidate automatically

#### Scenario: L2 IndexedDBCachePersistence hydrates offline/reload state and survives StorageQuotaError

- **WHEN** `IndexedDBCachePersistence` is provided and a `QueryContract(..., persist=True)` with a typed dataclass or `ArrowTableBytes` result resolves once and a fresh `RenderContext` mounts over the same `IndexedDBPort`
- **THEN** `use_query` SHALL populate immediately from L2 `IndexedDBPort` bytes (`from_cache == True`) reconstructed as the declared `contract.result_type` before background revalidation, and a `StorageQuotaError` on `put()` SHALL evict/degrade cleanly without crashing rendering

### Requirement: Reactive hooks and FakeQueryClient SHALL support component lifecycle cleanup and zero-worker Layer 3 testing

`webcompy_data` SHALL export `use_query`, `use_mutation`, `use_streaming_query`, and `webcompy_data.testing.FakeQueryClient`. Hooks SHALL accept static, `Signal`/`Computed`, or callable `params` and `enabled` values, cancel superseded streams, and detach subscriptions on `on_before_destroy`. `FakeQueryClient` SHALL implement `DataSource` for deterministic `TestRenderer` assertions without spawning workers or ASGI servers.

#### Scenario: Reactive signal parameters and component unmount clean up query and streaming subscriptions

- **WHEN** `filter_sig = use_state(FilterParams("open"))` drives `use_query` and `use_streaming_query` under `TestRenderer` with `FakeQueryClient`
- **THEN** updating `filter_sig.value = FilterParams("closed")` SHALL cancel/supersede the prior stream, record the new call on `FakeQueryClient`, update reactive signals, and detach all listeners on unmount
