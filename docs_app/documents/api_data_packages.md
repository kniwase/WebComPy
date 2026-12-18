---
title: Data Packages API
description: API reference for webcompy_data declarative contracts, DataSource DI, SWR cache, SqliteWorkerConnection, table sync, and testing harnesses.
---

# Data Packages API

<!-- author:start:intro -->
Reference for the pure-Python `webcompy-data` package: declarative data contracts, columnar byte wrappers, `DataSource` DI, SWR caching, `SqliteWorkerConnection`, atomic table sync, and Layer 3/4 testing utilities.
<!-- author:end:intro -->

<!-- generated:start -->

## Contracts, DataSource DI, SWR Cache & Local SQLite Sync

### ArrowTableBytes

```python
class ArrowTableBytes:
    data: bytes
    schema_hint: str = ''
    row_count: int | None = None
```

Key: `webcompy_data.types:ArrowTableBytes` · Exports: `from webcompy_data import ArrowTableBytes`

Zero-dependency container for Apache Arrow IPC stream bytes.

Because `data` is a raw `bytes` field on a dataclass, `WCPB` v1 RPC frames and Web Worker Transferable codecs transport it without Base64 expansion.

**Args:**

- `data`: Raw Arrow IPC stream bytes.
- `schema_hint`: Optional human-readable or application-defined schema descriptor string.
- `row_count`: Optional number of rows contained in the table.

**Attributes:**

- `data`: Raw Arrow IPC stream bytes.
- `schema_hint`: Optional schema descriptor string.
- `row_count`: Optional row count.

#### Members

**`from_pyarrow`** (method)

```python
@classmethod
def from_pyarrow(cls, table: Any, *, schema_hint: str = '') -> ArrowTableBytes
```

Serialize a `pyarrow.Table` into an `ArrowTableBytes` wrapper.

**Args:**

- `table`: A `pyarrow.Table` instance to serialize to Arrow IPC stream bytes.
- `schema_hint`: Optional schema descriptor override. Defaults to the string representation of `table.schema` when omitted.

**Returns:** An `ArrowTableBytes` containing the serialized IPC stream.

**Raises:**

- `ImportError`: If `pyarrow` is not installed in the active runtime.

**`to_pyarrow`** (method)

```python
def to_pyarrow(self) -> Any
```

Deserialize the Arrow IPC bytes into a `pyarrow.Table`.

**Returns:** A `pyarrow.Table` reconstructed from `self.data`.

**Raises:**

- `ImportError`: If `pyarrow` is not installed in the active runtime.

### CacheKey

```python
class CacheKey:
    source_name: str
    contract_name: str
    params_key: str
```

Key: `webcompy_data.cache:CacheKey` · Exports: `from webcompy_data import CacheKey`

Composite cache key identifying a cached query result.

**Args:**

- `source_name`: Logical `webcompy_data.DataSource` name.
- `contract_name`: `webcompy_data.QueryContract` name.
- `params_key`: Canonicalized parameter key string.

**Attributes:**

- `source_name`: Logical data source name.
- `contract_name`: Query contract name.
- `params_key`: Canonicalized parameter key string.

### canonical_params_key

```python
def canonical_params_key(params: Any) -> str
```

Key: `webcompy_data.cache:canonical_params_key` · Exports: `from webcompy_data import canonical_params_key`

Compute a deterministic, SHA-256-safe canonical cache key string for `params`.

Binary fields (`bytes`, `bytearray`, `memoryview`) are hashed via SHA-256 rather than Base64-encoded so multi-megabyte binary parameters stay compact in cache dictionaries.

**Args:**

- `params`: Dataclass or JSON-compatible query parameter object.

**Returns:** Deterministic canonical JSON string.

### ClientQueryCache

```python
class ClientQueryCache:
    def __init__(self) -> None
```

Key: `webcompy_data.cache:ClientQueryCache` · Exports: `from webcompy_data import ClientQueryCache`

Per-DIScope L1 SWR query cache with singleflight deduplication and tag invalidation.

Every `RenderContext` / `DIScope` owns its own isolated `ClientQueryCache` instance (zero module-level globals).

Cache keys are logical: `(source_name, contract.name, params_key)`. A subtree that shadows a logical source name with a different `DataSource` instance therefore shares L1 entries, singleflight fetches, and L2 persistence keys with the parent/sibling for identical contract and params under that name; shadowing changes which transport serves new fetches, not the cache namespace. Use a distinct logical source name when a subtree needs an independent cache namespace.

#### Members

**`clear`** (method)

```python
def clear(self) -> None
```

Remove all L1 cache entries without cancelling in-flight tasks or notifying subscribers.

**`fetch_query`** (async_method)

```python
async def fetch_query(
    self,
    contract: QueryContract[P, R],
    params: P,
    *,
    source: str = 'default',
    stale_time: float | None = None,
    force: bool = False,
) -> R
```

Fetch a query with singleflight deduplication and L1/L2 caching.

**Args:**

- `contract`: Query contract declaration.
- `params`: Query parameter dataclass instance.
- `source`: Logical data source name. Defaults to `"default"`.
- `stale_time`: Optional freshness window override in seconds.
- `force`: When `True`, bypass freshness checks and force a fetch.

**Returns:** The fresh or cached query result.

**`gc`** (method)

```python
def gc(self) -> int
```

Evict unsubscribed cache entries older than their `gc_time`.

**Returns:** Number of evicted entries.

**`get_query_data`** (method)

```python
def get_query_data(
    self,
    contract: QueryContract[P, R],
    params: P,
    *,
    source: str = 'default',
) -> R | None
```

Return cached data for `(source, contract, params)` or `None` on miss.

**Args:**

- `contract`: Query contract declaration.
- `params`: Query parameter dataclass instance.
- `source`: Logical data source name. Defaults to `"default"`.

**Returns:** Cached result value, or `None` if absent or expired.

**`invalidate`** (method)

```python
def invalidate(
    self,
    *,
    tags: Iterable[str] = (),
    contracts: Iterable[QueryContract[Any, Any]] = (),
    source: str | None = None,
) -> int
```

Mark matching cache entries stale and notify active subscribers.

**Args:**

- `tags`: Invalidation tags matching cached entries.
- `contracts`: `QueryContract` instances whose cached entries should be invalidated.
- `source`: Optional logical data source name filter.

**Returns:** Number of cache keys invalidated.

**`make_key`** (method)

```python
def make_key(
    self,
    contract: QueryContract[P, R],
    params: P,
    *,
    source: str = 'default',
) -> CacheKey
```

Build a `CacheKey` for `(source, contract, params)`.

**Args:**

- `contract`: Query contract declaration.
- `params`: Query parameter dataclass instance.
- `source`: Logical data source name. Defaults to `"default"`.

**Returns:** A deterministic `CacheKey`.

**`set_query_data`** (method)

```python
def set_query_data(
    self,
    contract: QueryContract[P, R],
    params: P,
    value: R,
    *,
    source: str = 'default',
    from_cache: bool = False,
    updated_at_ms: int | None = None,
) -> None
```

Insert or update cached data for `(source, contract, params)`.

**Args:**

- `contract`: Query contract declaration.
- `params`: Query parameter dataclass instance.
- `value`: Result value to cache.
- `source`: Logical data source name. Defaults to `"default"`.
- `from_cache`: Whether `value` was hydrated from L2 persistence.
- `updated_at_ms`: Optional wall-clock epoch millisecond timestamp.

**`subscribe`** (method)

```python
def subscribe(
    self,
    key: CacheKey,
    listener: Callable[[], None],
    *,
    tags: Iterable[str] = (),
    on_update: Callable[[], None] | None = None,
) -> Callable[[], None]
```

Register an invalidation and optional update listener for `key`.

**Args:**

- `key`: Target `CacheKey`.
- `listener`: Zero-argument callback invoked when `key` is invalidated.
- `tags`: Optional invalidation tags associated with the subscribed query so tag invalidation notifies active subscribers even before a cached entry exists.
- `on_update`: Optional zero-argument callback invoked when `key` is updated via `set_query_data` or fetch completion without forcing a refetch.

**Returns:** An idempotent unsubscribe callback.

### DatasetFormat

```python
DatasetFormat = Literal['arrow_ipc', 'parquet', 'csv', 'jsonl', 'sqlite_db']
```

Key: `webcompy_data.tickets:DatasetFormat` · Exports: `from webcompy_data import DatasetFormat`

Supported external dataset payload formats for `DatasetTicket`.

### DatasetTicket

```python
class DatasetTicket:
    url: str
    format: DatasetFormat
    row_count: int | None = None
    byte_size: int | None = None
    expires_at: str | None = None
    headers: tuple[tuple[str, str], ...] = field(default=(), repr=False)
```

Key: `webcompy_data.tickets:DatasetTicket` · Exports: `from webcompy_data import DatasetTicket`

Descriptor for a short-lived presigned dataset download URL.

Models direct object-storage or stage downloads (for example, S3, R2, GCS, or Snowflake stages) so large extracts bypass RPC proxy idle timeouts and download directly via `FetchPort`.

**Args:**

- `url`: Presigned or direct download URL.
- `format`: Payload format identifier (`"arrow_ipc"`, `"parquet"`, `"csv"`, `"jsonl"`, or `"sqlite_db"`).
- `row_count`: Optional number of rows in the dataset.
- `byte_size`: Optional expected payload size in bytes.
- `expires_at`: Optional ISO-8601 expiration timestamp string.
- `headers`: Optional tuple of `(header_name, header_value)` pairs to attach to the download request.

**Attributes:**

- `url`: Presigned or direct download URL.
- `format`: Payload format identifier.
- `row_count`: Optional row count.
- `byte_size`: Optional payload byte size.
- `expires_at`: Optional ISO-8601 expiration timestamp string.
- `headers`: Tuple of `(name, value)` HTTP header pairs.

### DataSource

```python
class DataSource(ABC):
    def __init__(self, *, name: str = 'default') -> None
```

Key: `webcompy_data.datasource:DataSource` · Exports: `from webcompy_data import DataSource`

Abstract transport adapter executing typed data contracts.

Subclasses decouple UI components and hooks from whether a contract runs against a server RPC endpoint (`ServerDataSource`), a local Web Worker (`WorkerDataSource`), or an in-memory test fake.

**Args:**

- `name`: Logical registration name for this data source (for example, `"default"`, `"server"`, or `"local"`).

**Attributes:**

- `name`: Logical registration name of this data source.

**Raises:**

- `ValueError`: If `name` is not a non-empty string.

#### Members

**`call_mutation`** (async_method)

```python
async def call_mutation(self, contract: MutationContract[P, R], params: P) -> R
```

Execute a `MutationContract` and return its decoded result.

**Args:**

- `contract`: Mutation contract declaration to execute.
- `params`: Dataclass parameter instance matching `contract.params_type`.

**Returns:** The decoded mutation result matching `contract.result_type`.

**`call_query`** (async_method)

```python
async def call_query(self, contract: QueryContract[P, R], params: P) -> R
```

Execute a `QueryContract` and return its decoded result.

**Args:**

- `contract`: Query contract declaration to execute.
- `params`: Dataclass parameter instance matching `contract.params_type`.

**Returns:** The decoded query result matching `contract.result_type`.

**`close`** (async_method)

```python
async def close(self) -> None
```

Release resources held by this data source in the active scope.

**`flush`** (async_method)

```python
async def flush(self) -> None
```

Flush any buffered local durability state if supported by the transport.

**`name`** (property)

```python
@property
def name(self) -> str
```

Return the logical registration name of this data source.

**`stream_query`** (method)

```python
def stream_query(
    self,
    contract: StreamingQueryContract[P, Chunk],
    params: P,
) -> RpcStream[Chunk]
```

Start a finite streaming query and return its `webcompy.rpc.RpcStream`.

**Args:**

- `contract`: Streaming query contract declaration.
- `params`: Dataclass parameter instance matching `contract.params_type`.

**Returns:** An `webcompy.rpc.RpcStream` yielding decoded chunks.

### DurabilityMode

```python
DurabilityMode = Literal['immediate', 'debounced']
```

Key: `webcompy_data.sqlite_worker:DurabilityMode` · Exports: `from webcompy_data import DurabilityMode`

Persistence durability mode for `SqliteWorkerConnection` writes.

### get_cache_persistence

```python
def get_cache_persistence() -> IndexedDBCachePersistence | None
```

Key: `webcompy_data.cache_persistence:get_cache_persistence` · Exports: `from webcompy_data import get_cache_persistence`

Return the active `IndexedDBCachePersistence` or `None` if unconfigured.

**Returns:** The registered `IndexedDBCachePersistence` in the active scope, or `None`.

### get_query_cache

```python
def get_query_cache() -> ClientQueryCache
```

Key: `webcompy_data.cache:get_query_cache` · Exports: `from webcompy_data import get_query_cache`

Resolve or lazily create the `ClientQueryCache` for the active DI scope.

Anchors newly created caches on the root `DIScope` of the active `RenderContext` so sibling components share one cache without leaking across separate applications or render contexts.

**Returns:** The per-context `ClientQueryCache` instance.

### IndexedDBCachePersistence

```python
class IndexedDBCachePersistence:
    def __init__(self, *, prefix: str = 'wcp-data-cache:', max_entries: int = 256) -> None
```

Key: `webcompy_data.cache_persistence:IndexedDBCachePersistence` · Exports: `from webcompy_data import IndexedDBCachePersistence`

L2 IndexedDB cache persistence storing `persist=True` entries as raw WCPB v1 frames.

Binary leaves (such as `webcompy_data.ArrowTableBytes` and `webcompy_data.ParquetBytes`) are stored zero-Base64 in WCPB v1 sidecar buffers. On `webcompy.storage.StorageQuotaError`, evicts the oldest cached entries under `prefix` once and degrades gracefully to L1-only caching if storage remains full.

**Args:**

- `prefix`: Key prefix isolating cache entries in `IndexedDBPort`. Defaults to `"wcp-data-cache:"`.
- `max_entries`: Maximum number of L2 entries retained under `prefix`. Defaults to `256`.

**Attributes:**

- `prefix`: Key prefix used in `IndexedDBPort`.
- `max_entries`: Maximum retained L2 entry count.

**Raises:**

- `ValueError`: If `prefix` is empty or `max_entries` is less than 1.

#### Members

**`clear`** (async_method)

```python
async def clear(self) -> None
```

Delete all L2 cache entries stored under `self.prefix`.

**`load`** (async_method)

```python
async def load(self, key: CacheKey, result_type: type[R]) -> tuple[R, int] | None
```

Load and reconstruct a typed cached value from L2 IndexedDB.

**Args:**

- `key`: Composite cache key to look up.
- `result_type`: Declared `QueryContract.result_type` used for schema-driven reconstruction.

**Returns:** `(decoded_value, updated_at_ms)` on cache hit, or `None` on miss, decode failure, or storage error.

**`max_entries`** (property)

```python
@property
def max_entries(self) -> int
```

Return the maximum number of retained L2 entries.

**`prefix`** (property)

```python
@property
def prefix(self) -> str
```

Return the storage key prefix.

**`save`** (async_method)

```python
async def save(
    self,
    key: CacheKey,
    value: Any,
    *,
    tags: tuple[str, ...] = (),
    updated_at_ms: int = 0,
) -> bool
```

Persist a query result into L2 IndexedDB as a raw WCPB v1 frame.

**Args:**

- `key`: Composite cache key.
- `value`: Query result value to persist.
- `tags`: Invalidation tags associated with the entry.
- `updated_at_ms`: Wall-clock epoch millisecond timestamp. When `0` (default), uses the current wall-clock time.

**Returns:** `True` when persisted, or `False` when skipped or degraded due to no-op port, persistent `StorageQuotaError`, or storage error.

**`storage_key`** (method)

```python
def storage_key(self, key: CacheKey) -> str
```

Map a `CacheKey` to a compact prefixed IndexedDB storage key.

**Args:**

- `key`: Composite L1 cache key.

**Returns:** Prefixed SHA-256 hex storage key string.

### inject_data_source

```python
def inject_data_source(name: str = 'default') -> DataSource
```

Key: `webcompy_data.datasource:inject_data_source` · Exports: `from webcompy_data import inject_data_source`

Resolve a named `DataSource` from the active DI scope chain.

If `name == "default"` and no explicit data source has been provided, lazily creates and caches a `ServerDataSource(name="default", transport="http")` on the active scope.

**Args:**

- `name`: Logical registration name to resolve. Defaults to `"default"`.

**Returns:** The resolved `DataSource`.

**Raises:**

- `LookupError`: If a non-default `name` is not registered in the active scope chain.

### INTERNAL_CONTROL_PREFIX

```python
INTERNAL_CONTROL_PREFIX = '__wcp_data__.'
```

Key: `webcompy_data.contracts:INTERNAL_CONTROL_PREFIX` · Exports: `from webcompy_data import INTERNAL_CONTROL_PREFIX`

Reserved RPC method prefix for internal webcompy-data control procedures.

### MutationContract

```python
class MutationContract:
    def __init__(
        self,
        name: str,
        params_type: type[P],
        result_type: type[R],
        *,
        invalidates_tags: Sequence[str] = (),
        invalidates_contracts: Sequence[QueryContract[Any, Any]] = (),
    ) -> None
```

Key: `webcompy_data.contracts:MutationContract` · Exports: `from webcompy_data import MutationContract`

Declarative state-changing mutation contract backed by a typed RPC `Procedure`.

Declares which cache tags and `QueryContract` instances should be invalidated automatically when the mutation succeeds.

**Args:**

- `name`: Unique contract/RPC method name. Cannot start with `_webcompy.` or `__wcp_data__.`.
- `params_type`: Dataclass type describing mutation parameters.
- `result_type`: Type describing the decoded mutation result.
- `invalidates_tags`: Sequence of cache tags invalidated on success.
- `invalidates_contracts`: Sequence of `QueryContract` instances invalidated on success.

**Attributes:**

- `name`: Contract and underlying RPC procedure name.
- `params_type`: Dataclass type of the mutation parameters.
- `result_type`: Result type of the mutation response.
- `procedure`: Underlying `webcompy.rpc.Procedure` instance.
- `invalidates_tags`: Deduplicated tuple of invalidated cache tags.
- `invalidates_contracts`: Tuple of invalidated `QueryContract` instances.

**Raises:**

- `TypeError`: If `name`, `params_type`, `result_type`, `invalidates_tags`, or `invalidates_contracts` has an invalid type.
- `ValueError`: If `name` uses a reserved prefix.

#### Members

**`invalidates_contracts`** (property)

```python
@property
def invalidates_contracts(self) -> tuple[QueryContract[Any, Any], ...]
```

Return the tuple of query contracts invalidated on success.

**`invalidates_tags`** (property)

```python
@property
def invalidates_tags(self) -> tuple[str, ...]
```

Return the tuple of tags invalidated when this mutation succeeds.

**`name`** (property)

```python
@property
def name(self) -> str
```

Return the contract and underlying RPC method name.

**`params_type`** (property)

```python
@property
def params_type(self) -> type[P]
```

Return the dataclass type of the mutation parameters.

**`procedure`** (property)

```python
@property
def procedure(self) -> Procedure[P, R]
```

Return the underlying `webcompy.rpc.Procedure`.

**`result_type`** (property)

```python
@property
def result_type(self) -> type[R]
```

Return the response type of the mutation.

### MutationResult

```python
class MutationResult:
    def __init__(
        self,
        *,
        data: Signal[R | None],
        error: Signal[Exception | None],
        state: Signal[AsyncState],
        mutate_fn: Callable[[P], Awaitable[R]],
    ) -> None
```

Key: `webcompy_data.hooks:MutationResult` · Exports: `from webcompy_data import MutationResult`

Reactive mutation handle returned by `use_mutation`.

**Args:**

- `data`: Reactive signal holding the latest mutation response or `None`.
- `error`: Reactive signal holding the latest exception or `None`.
- `state`: Reactive `webcompy.aio.AsyncState` signal.
- `mutate_fn`: Async callable executing the mutation.

**Attributes:**

- `data`: Reactive signal holding the latest mutation response or `None`.
- `error`: Reactive signal holding the latest exception or `None`.
- `state`: Reactive `webcompy.aio.AsyncState` signal.
- `is_pending`: Computed boolean signal, `True` while executing.

#### Members

**`mutate`** (async_method)

```python
async def mutate(self, params: P) -> R
```

Execute the mutation with `params` and invalidate declared cache targets.

**Args:**

- `params`: Dataclass parameter instance matching `contract.params_type`.

**Returns:** The decoded mutation result.

**`reset`** (method)

```python
def reset(self) -> None
```

Reset mutation `data`, `error`, and `state` back to `PENDING`.

### ParquetBytes

```python
class ParquetBytes:
    data: bytes
    row_count: int | None = None
    compression: str = ''
```

Key: `webcompy_data.types:ParquetBytes` · Exports: `from webcompy_data import ParquetBytes`

Zero-dependency container for Apache Parquet file bytes.

Travels zero-Base64 over `WCPB` v1 RPC frames and Web Worker Transferable codecs.

**Args:**

- `data`: Raw Parquet file bytes.
- `row_count`: Optional number of rows in the Parquet payload.
- `compression`: Optional compression codec label (for example, `"snappy"` or `"zstd"`).

**Attributes:**

- `data`: Raw Parquet file bytes.
- `row_count`: Optional row count.
- `compression`: Optional compression codec label.

### provide_cache_persistence

```python
def provide_cache_persistence(
    persistence: IndexedDBCachePersistence,
    *,
    app: WebComPyApp | None = None,
) -> IndexedDBCachePersistence
```

Key: `webcompy_data.cache_persistence:provide_cache_persistence` · Exports: `from webcompy_data import provide_cache_persistence`

Register L2 `IndexedDBCachePersistence` in the active DI scope or app.

**Args:**

- `persistence`: `IndexedDBCachePersistence` instance to register.
- `app`: Optional `webcompy.app.WebComPyApp` for application-level registration.

**Returns:** The registered `persistence` instance.

**Raises:**

- `TypeError`: If `persistence` is not an `IndexedDBCachePersistence`.

### provide_data_source

```python
def provide_data_source(
    source: DataSource,
    *,
    name: str | None = None,
    app: WebComPyApp | None = None,
) -> DataSource
```

Key: `webcompy_data.datasource:provide_data_source` · Exports: `from webcompy_data import provide_data_source`

Register a `DataSource` in the active DI scope or on a `WebComPyApp`.

When `app` is supplied, registers a context-init hook so every new `RenderContext` receives its own per-context registry entry and pins any `WorkerDataSource` with `pin=True` immediately on live-client startup. When `app` is omitted, registers `source` in the active `DIScope` (creating a child registry on component shadowing) and pins `WorkerDataSource` with `pin=True` when a non-noop worker port is available.

Registering under the same logical `name` in a subtree shadows the parent registration for new fetches in that subtree, but the `ClientQueryCache` keys entries by logical `(source_name, contract.name, params_key)`, so identical queries under the same name still share L1/L2 cache entries and singleflight fetches across the shadow boundary. Use a distinct `name` for an independent cache namespace.

**Args:**

- `source`: `DataSource` instance to register.
- `name`: Optional logical name override. Defaults to `source.name`.
- `app`: Optional `webcompy.app.WebComPyApp` for application-level registration before any `RenderContext` exists.

**Returns:** The registered `source` instance.

**Raises:**

- `TypeError`: If `source` is not a `DataSource`.
- `ValueError`: If the resolved registration name is empty.

### QueryContract

```python
class QueryContract:
    def __init__(
        self,
        name: str,
        params_type: type[P],
        result_type: type[R],
        *,
        stale_time: float = 0.0,
        gc_time: float = 300.0,
        tags: Sequence[str] = (),
        persist: bool = False,
    ) -> None
```

Key: `webcompy_data.contracts:QueryContract` · Exports: `from webcompy_data import QueryContract`

Declarative read-only query contract backed by a typed RPC `Procedure`.

Encapsulates cache freshness (`stale_time`), garbage-collection retention (`gc_time`), invalidation `tags`, and optional L2 IndexedDB persistence (`persist`) without exposing raw SQL strings over RPC.

**Args:**

- `name`: Unique contract/RPC method name. Cannot start with `_webcompy.` or `__wcp_data__.`.
- `params_type`: Dataclass type describing query parameters.
- `result_type`: Type describing the decoded query result.
- `stale_time`: Seconds a cached result remains fresh before background SWR revalidation. Defaults to `0.0`.
- `gc_time`: Seconds an unused cached entry is retained before eviction. Defaults to `300.0`.
- `tags`: Sequence of invalidation tag strings associated with this query.
- `persist`: Whether to persist results in L2 `IndexedDBCachePersistence` when configured. Defaults to `False`.

**Attributes:**

- `name`: Contract and underlying RPC procedure name.
- `params_type`: Dataclass type of the query parameters.
- `result_type`: Result type of the query response.
- `procedure`: Underlying `webcompy.rpc.Procedure` instance.
- `stale_time`: Configured freshness duration in seconds.
- `gc_time`: Configured unused-entry retention duration in seconds.
- `tags`: Deduplicated tuple of invalidation tags.
- `persist`: Whether L2 IndexedDB cache persistence is enabled.

**Raises:**

- `TypeError`: If `name`, `params_type`, `result_type`, `tags`, or `persist` has an invalid type.
- `ValueError`: If `name` uses a reserved prefix or timing values are negative or non-finite.

#### Members

**`gc_time`** (property)

```python
@property
def gc_time(self) -> float
```

Return the unused-entry retention duration in seconds.

**`name`** (property)

```python
@property
def name(self) -> str
```

Return the contract and underlying RPC method name.

**`params_type`** (property)

```python
@property
def params_type(self) -> type[P]
```

Return the dataclass type of the query parameters.

**`persist`** (property)

```python
@property
def persist(self) -> bool
```

Return whether L2 IndexedDB cache persistence is enabled.

**`procedure`** (property)

```python
@property
def procedure(self) -> Procedure[P, R]
```

Return the underlying `webcompy.rpc.Procedure`.

**`result_type`** (property)

```python
@property
def result_type(self) -> type[R]
```

Return the response type of the query.

**`stale_time`** (property)

```python
@property
def stale_time(self) -> float
```

Return the freshness window in seconds.

**`tags`** (property)

```python
@property
def tags(self) -> tuple[str, ...]
```

Return the tuple of invalidation tags.

### QueryResult

```python
class QueryResult:
    def __init__(
        self,
        *,
        data: Signal[R | None],
        error: Signal[Exception | None],
        state: Signal[AsyncState],
        is_fetching: Signal[bool],
        is_stale: Signal[bool],
        from_cache: Signal[bool],
        refetch_fn: Callable[[], Awaitable[R | None]],
    ) -> None
```

Key: `webcompy_data.hooks:QueryResult` · Exports: `from webcompy_data import QueryResult`

Reactive query state handle returned by `use_query`.

**Args:**

- `data`: Reactive signal holding the latest resolved data or `None`.
- `error`: Reactive signal holding the latest exception or `None`.
- `state`: Reactive `webcompy.aio.AsyncState` signal.
- `is_fetching`: Signal that is `True` while a fetch or background revalidation is in flight.
- `is_stale`: Signal that is `True` when the displayed value is stale.
- `from_cache`: Signal that is `True` when the displayed value was hydrated from L2 IndexedDB persistence.
- `refetch_fn`: Async callable triggering a forced refetch.

**Attributes:**

- `data`: Reactive signal holding the resolved query result or `None`.
- `error`: Reactive signal holding the latest exception or `None`.
- `state`: Reactive `webcompy.aio.AsyncState` signal.
- `is_loading`: Computed boolean signal, `True` during initial load.
- `is_fetching`: Signal indicating any active network/worker fetch.
- `is_stale`: Signal indicating whether the cached data is stale.
- `from_cache`: Signal indicating whether data came from L2 cache.

#### Members

**`refetch`** (async_method)

```python
async def refetch(self) -> R | None
```

Force a fresh fetch of the current query parameters.

**Returns:** The newly fetched query result, or `None` if disabled or disposed.

### ServerDataSource

```python
class ServerDataSource(DataSource):
    def __init__(
        self,
        *,
        name: str = 'default',
        transport: Literal['http', 'ws'] | RpcTransport = 'http',
        ws_url: str | None = None,
    ) -> None
```

Key: `webcompy_data.datasource:ServerDataSource` · Exports: `from webcompy_data import ServerDataSource`

DataSource backed by a server JSON-RPC / WCPB v1 transport.

Supports HTTP (`webcompy.rpc.RpcHttpClient`), WebSocket (`webcompy.rpc.RpcWsClient`), or any custom `webcompy.rpc.RpcTransport`.

**Args:**

- `name`: Logical registration name. Defaults to `"default"`.
- `transport`: Transport selector (`"http"` or `"ws"`) or an explicit `webcompy.rpc.RpcTransport` instance.
- `ws_url`: Optional WebSocket URL used when `transport="ws"`.

**Attributes:**

- `name`: Logical registration name of this data source.

**Raises:**

- `ValueError`: If `transport` is an unsupported string value.

#### Members

**`call_mutation`** (async_method)

```python
async def call_mutation(self, contract: MutationContract[P, R], params: P) -> R
```

Execute a mutation contract over the configured server RPC transport.

**Args:**

- `contract`: Mutation contract declaration.
- `params`: Mutation parameters dataclass instance.

**Returns:** Decoded mutation response.

**`call_query`** (async_method)

```python
async def call_query(self, contract: QueryContract[P, R], params: P) -> R
```

Execute a query contract over the configured server RPC transport.

**Args:**

- `contract`: Query contract declaration.
- `params`: Query parameters dataclass instance.

**Returns:** Decoded query response.

**`close`** (async_method)

```python
async def close(self) -> None
```

Close the underlying WebSocket transport if one was created.

**`stream_query`** (method)

```python
def stream_query(
    self,
    contract: StreamingQueryContract[P, Chunk],
    params: P,
) -> RpcStream[Chunk]
```

Start a streaming query over the configured server RPC transport.

**Args:**

- `contract`: Streaming query contract declaration.
- `params`: Streaming query parameters dataclass instance.

**Returns:** An `webcompy.rpc.RpcStream` yielding decoded chunks.

### SQLITE_HEADER_MAGIC

```python
SQLITE_HEADER_MAGIC = b'SQLite format 3\x00'
```

Key: `webcompy_data.sqlite_worker:SQLITE_HEADER_MAGIC` · Exports: `from webcompy_data import SQLITE_HEADER_MAGIC`

16-byte SQLite 3 database file header magic bytes.

### SqliteWorkerConnection

```python
class SqliteWorkerConnection:
    def __init__(
        self,
        worker: WebWorker,
        *,
        storage_key: str,
        schema_sql: str = '',
        durability: DurabilityMode = 'immediate',
        debounce_ms: int = 250,
    ) -> None
```

Key: `webcompy_data.sqlite_worker:SqliteWorkerConnection` · Exports: `from webcompy_data import SqliteWorkerConnection`

Single-Writer SQLite connection isolated inside a `webcompy.worker.WebWorker`.

Imports `sqlite3` lazily inside the worker, restores persisted bytes from `IndexedDBPort` before running `schema_sql`, enforces engine-level read-only queries via `set_authorizer` + `PRAGMA query_only = ON`, guards against nested `WorkerPoolExecutor` calls via `webcompy.worker.leaf_worker_guard`, serializes SQLite execution under `_conn_lock`, captures synchronous `COMMIT`-turn snapshots before releasing the lock, and supports `"immediate"` and `"debounced"` persistence with an explicit `flush()` barrier.

`sqlite3` is imported lazily inside the worker. In Pyodide browser deployments the `sqlite3` package is not bundled by default, so the worker deployment must make it available, for example with `WebWorker(..., config={"packages": ["sqlite3"]})` or an inherited runtime configuration that already includes `"sqlite3"` in its package list. In-process and CPython test transports provide `sqlite3` from the standard library.

**Args:**

- `worker`: Target `webcompy.worker.WebWorker` where handlers and internal control procedures are bound.
- `storage_key`: `IndexedDBPort` storage key for snapshot persistence.
- `schema_sql`: Idempotent SQL DDL executed on startup after restoring any persisted snapshot. Defaults to `""`.
- `durability`: Default write durability mode, `"immediate"` (default) or `"debounced"`.
- `debounce_ms`: Debounce window in milliseconds when `durability="debounced"`. Defaults to `250`.

**Attributes:**

- `worker`: Bound `webcompy.worker.WebWorker`.
- `storage_key`: `IndexedDBPort` key used for snapshot persistence.
- `durability`: Default durability mode.
- `debounce_ms`: Configured debounce delay in milliseconds.

**Raises:**

- `TypeError`: If `worker` is not a `webcompy.worker.WebWorker`.
- `ValueError`: If `storage_key`, `durability`, or `debounce_ms` is invalid.

#### Members

**`bind_mutation`** (method)

```python
def bind_mutation(
    self,
    contract: MutationContract[P, R],
    handler_or_sql: str | Callable[[sqlite3.Connection, P], R | Awaitable[R]] | None = None,
    *,
    durability: DurabilityMode | None = None,
    row_factory: Callable[[list[tuple[Any, ...]]], R] | None = None,
) -> Any
```

Bind a transactional `MutationContract` handler or SQL statement onto `worker.rpc`.

**Args:**

- `contract`: Mutation contract declaration to bind.
- `handler_or_sql`: SQL statement string (named `:name` placeholders only), callable `(conn, params) -> R`, or `None` to use as a decorator.
- `durability`: Optional per-route durability override (`"immediate"` or `"debounced"`).
- `row_factory`: Optional mapper transforming `cursor.fetchall()` rows when `handler_or_sql` is a SQL string.

**Returns:** `None` when bound directly, or a decorator when `handler_or_sql` is omitted.

**Raises:**

- `TypeError`: If `contract` is not a `MutationContract`.
- `ValueError`: If `durability` is invalid.

**`bind_query`** (method)

```python
def bind_query(
    self,
    contract: QueryContract[P, R],
    handler_or_sql: str | Callable[[sqlite3.Connection, P], R | Awaitable[R]] | None = None,
    *,
    row_factory: Callable[[list[tuple[Any, ...]]], R] | None = None,
) -> Any
```

Bind a read-only `QueryContract` handler or SQL query onto `worker.rpc`.

**Args:**

- `contract`: Query contract declaration to bind.
- `handler_or_sql`: SQL query string (named `:name` placeholders only), callable `(conn, params) -> R`, or `None` to use as a decorator.
- `row_factory`: Optional mapper transforming `cursor.fetchall()` rows into `contract.result_type` when `handler_or_sql` is a SQL string.

**Returns:** `None` when bound directly, or a decorator when `handler_or_sql` is omitted.

**Raises:**

- `TypeError`: If `contract` is not a `QueryContract`.

**`bind_table_sync`** (method)

```python
def bind_table_sync(
    self,
    contract: MutationContract[P, R],
    *,
    dataset: str,
    table: str,
    columns: Sequence[str],
    mode: SyncMode = 'replace',
    primary_key: str = 'id',
    rows_getter: Callable[[P], Sequence[Any]] | None = None,
    tombstones_getter: Callable[[P], Sequence[Any]] | None = None,
    cursor_getter: Callable[[P], str | None] | None = None,
    result_factory: Callable[[int, str | None], R] | None = None,
    durability: DurabilityMode = 'debounced',
) -> None
```

Bind an atomic `replace` or watermark `upsert` table-sync mutation handler.

**Args:**

- `contract`: Local `MutationContract` receiving sync batches.
- `dataset`: Logical dataset identifier stored in `_webcompy_sync_meta`.
- `table`: Target SQLite table name (must be a valid SQL identifier).
- `columns`: Ordered column names written for each row.
- `mode`: `"replace"` (default) or `"upsert"`.
- `primary_key`: Primary key column name used for `ON CONFLICT` and tombstone deletes in `mode="upsert"`. Defaults to `"id"`.
- `rows_getter`: Optional callable extracting rows from `params`. Defaults to treating `list`/`tuple` `params` directly as rows, or reading `params.rows`.
- `tombstones_getter`: Optional callable extracting deleted primary keys from `params`. Defaults to reading `params.deleted_ids` if present.
- `cursor_getter`: Optional callable extracting the watermark cursor from `params`. Defaults to reading `params.cursor` or `params.next_cursor`.
- `result_factory`: Optional callable `(row_count, cursor) -> R` constructing the mutation response.
- `durability`: Durability mode for each sync batch. Defaults to `"debounced"` so `SyncEngine` persists via `flush()`.

**Raises:**

- `TypeError`: If `result_factory` is omitted when `contract.result_type` requires positional/keyword arguments.
- `ValueError`: If `table`, `primary_key`, `columns`, `dataset`, or `mode` is invalid.

**`close`** (method)

```python
def close(self) -> None
```

Cancel any pending debounce timer and close the SQLite connection.

**`debounce_ms`** (property)

```python
@property
def debounce_ms(self) -> int
```

Return the configured debounce interval in milliseconds.

**`durability`** (property)

```python
@property
def durability(self) -> DurabilityMode
```

Return the default durability mode.

**`export_bytes`** (async_method)

```python
async def export_bytes(self) -> bytes
```

Export the live SQLite database as raw `.db` bytes.

**Returns:** Raw SQLite 3 database bytes suitable for `download_bytes()` or `import_bytes`.

**`flush`** (async_method)

```python
async def flush(self) -> None
```

Cancel any pending debounce timer and await full IndexedDB persistence.

**`get_sync_cursor`** (async_method)

```python
async def get_sync_cursor(self, dataset: str) -> str | None
```

Read the persisted watermark cursor for `dataset` from `_webcompy_sync_meta`.

**Args:**

- `dataset`: Logical dataset name.

**Returns:** The stored cursor string, or `None` if the dataset has not synced yet.

**`import_bytes`** (async_method)

```python
async def import_bytes(
    self,
    data: bytes | bytearray | memoryview,
    *,
    persist: bool = True,
) -> None
```

Validate and import a `.db` byte image into the live SQLite connection.

**Args:**

- `data`: Raw SQLite 3 database bytes.
- `persist`: Whether to persist the imported database to `IndexedDBPort` immediately. Defaults to `True`.

**Raises:**

- `ValueError`: If `data` lacks the SQLite 3 header or fails `PRAGMA quick_check(1)`.

**`reset_seed`** (async_method)

```python
async def reset_seed(
    self,
    data: bytes | bytearray | memoryview,
    *,
    persist: bool = False,
) -> None
```

Fast in-memory database reset from pre-built seed bytes via `deserialize()`.

**Args:**

- `data`: Pre-built valid SQLite 3 seed bytes.
- `persist`: Whether to also persist the reset image to `IndexedDBPort`. Defaults to `False`.

**Raises:**

- `ValueError`: If `data` lacks the 16-byte SQLite 3 header or fails `PRAGMA quick_check(1)`.

**`storage_key`** (property)

```python
@property
def storage_key(self) -> str
```

Return the `IndexedDBPort` storage key.

**`worker`** (property)

```python
@property
def worker(self) -> WebWorker
```

Return the bound `webcompy.worker.WebWorker`.

### StreamingQueryContract

```python
class StreamingQueryContract:
    def __init__(
        self,
        name: str,
        params_type: type[P],
        chunk_type: type[Chunk],
        *,
        tags: Sequence[str] = (),
    ) -> None
```

Key: `webcompy_data.contracts:StreamingQueryContract` · Exports: `from webcompy_data import StreamingQueryContract`

Declarative finite-stream query contract backed by `StreamingProcedure`.

**Args:**

- `name`: Unique contract/RPC method name. Cannot start with `_webcompy.` or `__wcp_data__.`.
- `params_type`: Dataclass type describing stream query parameters.
- `chunk_type`: Type describing each streamed chunk item.
- `tags`: Sequence of invalidation tag strings associated with this stream.

**Attributes:**

- `name`: Contract and underlying streaming RPC procedure name.
- `params_type`: Dataclass type of the query parameters.
- `chunk_type`: Type of each yielded chunk.
- `procedure`: Underlying `webcompy.rpc.StreamingProcedure`.
- `tags`: Deduplicated tuple of invalidation tags.

**Raises:**

- `TypeError`: If `name`, `params_type`, `chunk_type`, or `tags` has an invalid type.
- `ValueError`: If `name` uses a reserved prefix.

#### Members

**`chunk_type`** (property)

```python
@property
def chunk_type(self) -> type[Chunk]
```

Return the item type of each streamed chunk.

**`name`** (property)

```python
@property
def name(self) -> str
```

Return the contract and underlying streaming RPC method name.

**`params_type`** (property)

```python
@property
def params_type(self) -> type[P]
```

Return the dataclass type of the query parameters.

**`procedure`** (property)

```python
@property
def procedure(self) -> StreamingProcedure[P, Chunk]
```

Return the underlying `webcompy.rpc.StreamingProcedure`.

**`tags`** (property)

```python
@property
def tags(self) -> tuple[str, ...]
```

Return the tuple of invalidation tags.

### StreamingQueryResult

```python
class StreamingQueryResult:
    def __init__(
        self,
        *,
        chunks: ReactiveList[Chunk],
        latest: Signal[Chunk | None],
        error: Signal[Exception | None],
        state: Signal[RpcStreamState],
        close_fn: Callable[[], None],
        restart_fn: Callable[[], None],
    ) -> None
```

Key: `webcompy_data.hooks:StreamingQueryResult` · Exports: `from webcompy_data import StreamingQueryResult`

Reactive streaming query handle returned by `use_streaming_query`.

**Args:**

- `chunks`: `webcompy.signal.ReactiveList` accumulating received chunks.
- `latest`: Reactive signal holding the most recently received chunk.
- `error`: Reactive signal holding any stream error.
- `state`: Reactive `webcompy.rpc.RpcStreamState` signal.
- `close_fn`: Callback closing the active stream.
- `restart_fn`: Callback restarting the stream with current parameters.

**Attributes:**

- `chunks`: Reactive list of received stream chunks.
- `latest`: Reactive signal holding the latest chunk or `None`.
- `error`: Reactive signal holding the latest stream exception or `None`.
- `state`: Reactive `webcompy.rpc.RpcStreamState` signal.
- `is_streaming`: Computed boolean signal, `True` while stream is `OPEN`.

#### Members

**`close`** (method)

```python
def close(self) -> None
```

Close the active stream immediately.

**`restart`** (method)

```python
def restart(self) -> None
```

Cancel any active stream and start a fresh stream for the current parameters.

### SYNC_META_TABLE_SQL

```python
SYNC_META_TABLE_SQL = ...
```

Key: `webcompy_data.sync:SYNC_META_TABLE_SQL` · Exports: `from webcompy_data import SYNC_META_TABLE_SQL`

Idempotent DDL creating the `_webcompy_sync_meta` watermark cursor table.

### SyncEngine

```python
class SyncEngine:
    def __init__(
        self,
        *,
        server_source: DataSource | None = None,
        local_source: DataSource | None = None,
        server_source_name: str = 'server',
        local_source_name: str = 'local',
        cache: ClientQueryCache | None = None,
    ) -> None
```

Key: `webcompy_data.sync:SyncEngine` · Exports: `from webcompy_data import SyncEngine`

Coordinator pulling datasets from a server `DataSource` into a local worker.

**Args:**

- `server_source`: Optional explicit server `DataSource`. When omitted, resolved via `inject_data_source(server_source_name)`.
- `local_source`: Optional explicit local `DataSource`. When omitted, resolved via `inject_data_source(local_source_name)`.
- `server_source_name`: DI name of the server data source. Defaults to `"server"`.
- `local_source_name`: DI name of the local data source. Defaults to `"local"`.
- `cache`: Optional `ClientQueryCache` to invalidate after sync.

#### Members

**`sync`** (async_method)

```python
async def sync(
    self,
    spec: TableSyncSpec[P, BatchT, ApplyP, ApplyR],
    *,
    is_cancelled: Callable[[], bool] | None = None,
) -> SyncRunResult
```

Execute one synchronization pass for `spec`.

**Args:**

- `spec`: `TableSyncSpec` describing the dataset sync.
- `is_cancelled`: Optional zero-argument predicate checked between network/apply/flush phases to abort an unmounted sync.

**Returns:** A `SyncRunResult` summarizing the final cursor and batch count.

### SyncMode

```python
SyncMode = Literal['replace', 'upsert']
```

Key: `webcompy_data.sync:SyncMode` · Exports: `from webcompy_data import SyncMode`

Synchronization strategy for `TableSyncSpec` (`"replace"` or `"upsert"`).

### SyncRunResult

```python
class SyncRunResult:
    dataset: str
    cursor: str | None
    batches_applied: int
```

Key: `webcompy_data.sync:SyncRunResult` · Exports: `from webcompy_data import SyncRunResult`

Summary returned by `SyncEngine.sync`.

**Args:**

- `dataset`: Logical dataset name that was synchronized.
- `cursor`: Final watermark cursor after sync, or `None`.
- `batches_applied`: Number of batches applied to the local store.

**Attributes:**

- `dataset`: Logical dataset name.
- `cursor`: Final watermark cursor or `None`.
- `batches_applied`: Count of applied batches.

### TableSyncResult

```python
class TableSyncResult:
    def __init__(
        self,
        *,
        state: Signal[AsyncState],
        cursor: Signal[str | None],
        error: Signal[Exception | None],
        last_batches: Signal[int],
        sync_fn: Callable[[], Awaitable[SyncRunResult | None]],
    ) -> None
```

Key: `webcompy_data.hooks:TableSyncResult` · Exports: `from webcompy_data import TableSyncResult`

Reactive table synchronization handle returned by `use_table_sync`.

**Args:**

- `state`: Reactive `webcompy.aio.AsyncState` signal.
- `cursor`: Reactive signal holding the latest watermark cursor or `None`.
- `error`: Reactive signal holding the latest sync exception or `None`.
- `last_batches`: Reactive signal holding the last applied batch count.
- `sync_fn`: Async callable triggering a synchronization pass.

**Attributes:**

- `state`: Reactive `webcompy.aio.AsyncState` signal.
- `cursor`: Reactive signal holding the latest watermark cursor or `None`.
- `error`: Reactive signal holding the latest sync exception or `None`.
- `last_batches`: Reactive signal holding the last applied batch count.
- `is_syncing`: Computed boolean signal, `True` while a sync is running.

#### Members

**`sync`** (async_method)

```python
async def sync(self) -> SyncRunResult | None
```

Execute a synchronization pass and update reactive status signals.

**Returns:** The `webcompy_data.SyncRunResult` produced by `SyncEngine`, or `None` if the owning component has been destroyed.

### TableSyncSpec

```python
class TableSyncSpec:
    def __init__(
        self,
        dataset: str,
        query: QueryContract[P, BatchT] | StreamingQueryContract[P, BatchT],
        apply_worker_mutation: MutationContract[ApplyP, ApplyR],
        *,
        mode: SyncMode = 'replace',
        params_factory: Callable[[str | None], P],
        apply_params_factory: Callable[[BatchT], ApplyP] | None = None,
        cursor_extractor: Callable[[BatchT, ApplyR], str | None] | None = None,
        invalidates_tags: Sequence[str] = (),
    ) -> None
```

Key: `webcompy_data.sync:TableSyncSpec` · Exports: `from webcompy_data import TableSyncSpec`

Declarative specification for synchronizing a server dataset into local SQLite.

**Note:** When `query` is a `StreamingQueryContract` and `mode="replace"`, `SyncEngine` stages all streamed chunks in memory before calling `apply_worker_mutation` inside a single atomic transaction. For large datasets, prefer `mode="upsert"` watermark delta syncs or bulk snapshot downloads via `DatasetTicket` and `SqliteWorkerConnection.import_bytes()`.

**Args:**

- `dataset`: Unique logical dataset identifier (key in `_webcompy_sync_meta`).
- `query`: Server-side `QueryContract` or `StreamingQueryContract` supplying snapshot or delta batches.
- `apply_worker_mutation`: Local `MutationContract` bound on `SqliteWorkerConnection` applying each batch transactionally.
- `mode`: Sync strategy, `"replace"` (default) or `"upsert"`.
- `params_factory`: Callable `(cursor: str | None) -> P` constructing the server query parameters from the current watermark cursor.
- `apply_params_factory`: Optional callable `(batch: BatchT) -> ApplyP` adapting a fetched batch into the mutation parameters. Defaults to passing `batch` directly when `BatchT` matches `ApplyP`.
- `cursor_extractor`: Optional callable `(batch: BatchT, result: ApplyR) -> str | None` extracting the new watermark cursor. Defaults to checking `result.cursor`, `batch.cursor`, or `batch.next_cursor`.
- `invalidates_tags`: Cache tags invalidated on `ClientQueryCache` after `local_source.flush()` completes.

**Attributes:**

- `dataset`: Logical dataset identifier.
- `query`: Server query or streaming query contract.
- `apply_worker_mutation`: Local worker mutation contract.
- `mode`: Synchronization mode (`"replace"` or `"upsert"`).
- `params_factory`: Factory building server query parameters from cursor.
- `apply_params_factory`: Optional adapter from fetched batch to mutation params.
- `cursor_extractor`: Optional watermark cursor extractor.
- `invalidates_tags`: Tuple of cache tags invalidated after sync.

**Raises:**

- `TypeError`: If `query`, `apply_worker_mutation`, or `params_factory` has an invalid type.
- `ValueError`: If `dataset` is empty or `mode` is invalid.

### use_mutation

```python
def use_mutation(
    contract: MutationContract[P, R],
    *,
    source: str = 'default',
    invalidates_tags: Sequence[str] = (),
    on_success: Callable[[R], None] | None = None,
    on_error: Callable[[Exception], None] | None = None,
) -> MutationResult[P, R]
```

Key: `webcompy_data.hooks:use_mutation` · Exports: `from webcompy_data import use_mutation`

Create a reactive mutation handle with automatic post-success cache invalidation.

**Args:**

- `contract`: Mutation contract declaration.
- `source`: Logical `webcompy_data.DataSource` name. Defaults to `"default"`.
- `invalidates_tags`: Additional cache tags to invalidate on success beyond `contract.invalidates_tags`.
- `on_success`: Optional callback invoked with the resolved result. Exceptions raised by the callback are isolated: a `RuntimeWarning` is emitted and the successful result is still returned without changing the `SUCCESS` state.
- `on_error`: Optional callback invoked when the mutation raises. Exceptions raised by the callback are isolated: a `RuntimeWarning` is emitted and the original mutation exception is re-raised to the caller.

**Returns:** A reactive `MutationResult` handle.

### use_query

```python
def use_query(
    contract: QueryContract[P, R],
    params: ParamsInput[P],
    *,
    source: str = 'default',
    enabled: EnabledInput = True,
    stale_time: float | None = None,
    keep_previous_data: bool = False,
) -> QueryResult[R]
```

Key: `webcompy_data.hooks:use_query` · Exports: `from webcompy_data import use_query`

Subscribe a component to a `QueryContract` with SWR caching and L2 hydration.

Tracks reactive `params` and `enabled` inputs (static values, `webcompy.signal.SignalBase`, or zero-arg callables), deduplicates concurrent fetches via `webcompy_data.ClientQueryCache`, hydrates L2 `webcompy_data.IndexedDBCachePersistence` on cold starts when `contract.persist=True`, and detaches all subscriptions on component destruction.

**Args:**

- `contract`: Query contract declaration to execute.
- `params`: Static parameter dataclass, reactive signal, or callable returning the parameter dataclass.
- `source`: Logical `webcompy_data.DataSource` name. Defaults to `"default"`.
- `enabled`: Static boolean, reactive signal, or callable controlling whether fetching is active. Defaults to `True`.
- `stale_time`: Optional freshness window override in seconds.
- `keep_previous_data`: When `True`, retain the previous query's `data` while fetching new `params`. Defaults to `False`.

**Returns:** A reactive `QueryResult` handle.

### use_streaming_query

```python
def use_streaming_query(
    contract: StreamingQueryContract[P, Chunk],
    params: ParamsInput[P],
    *,
    source: str = 'default',
    enabled: EnabledInput = True,
) -> StreamingQueryResult[Chunk]
```

Key: `webcompy_data.hooks:use_streaming_query` · Exports: `from webcompy_data import use_streaming_query`

Bind a `StreamingQueryContract` to reactive signals with lifecycle cleanup.

Cancels any active stream when `params` or `enabled` changes or when the owning component unmounts.

**Args:**

- `contract`: Streaming query contract declaration.
- `params`: Static parameter dataclass, reactive signal, or callable returning the parameter dataclass.
- `source`: Logical `webcompy_data.DataSource` name. Defaults to `"default"`.
- `enabled`: Static boolean, reactive signal, or callable controlling whether the stream is active. Defaults to `True`.

**Returns:** A reactive `StreamingQueryResult` handle.

### use_table_sync

```python
def use_table_sync(
    spec: TableSyncSpec[Any, Any, Any, Any],
    *,
    server_source: str = 'server',
    local_source: str = 'local',
    immediate: bool = True,
) -> TableSyncResult
```

Key: `webcompy_data.hooks:use_table_sync` · Exports: `from webcompy_data import use_table_sync`

Bind a `webcompy_data.TableSyncSpec` to reactive component signals.

Pulls datasets from `server_source` into `local_source` via `webcompy_data.SyncEngine`, flushes local durability, and invalidates declared cache tags. Cancels pending updates cleanly on component destruction. Create at most one `use_table_sync` handle per dataset per screen: serialization is per engine, so handles for the same dataset from separate calls are not coordinated with each other.

**Args:**

- `spec`: `webcompy_data.TableSyncSpec` describing the dataset sync.
- `server_source`: Logical DI name of the server `DataSource`. Defaults to `"server"`.
- `local_source`: Logical DI name of the local `DataSource`. Defaults to `"local"`.
- `immediate`: Whether to schedule an initial sync pass during setup. Defaults to `True`.

**Returns:** A reactive `TableSyncResult` handle.

### WorkerDataSource

```python
class WorkerDataSource(DataSource):
    def __init__(self, worker: WebWorker, *, name: str = 'default', pin: bool = True) -> None
```

Key: `webcompy_data.datasource:WorkerDataSource` · Exports: `from webcompy_data import WorkerDataSource`

DataSource backed by a Single-Writer `webcompy.worker.WebWorker`.

Always acquires the target worker with `shared=True` to prevent split-writer races. When `pin=True` (default) and provided on a live-client `RenderContext` (or test scope with `InProcessWorkerPort`), eagerly acquires a context-lifetime refcounted pinned `shared=True` lease on `_WorkerClientPool` and schedules background connection warming so ephemeral `WorkerPoolExecutor` slots cannot collaterally terminate the worker on idle reclamation, shutdown, or `cancel(force=True)`. When `pin=False`, registration does not eagerly acquire a lease or warm the worker; a refcounted `shared=True` lease is acquired lazily on first call. Inside another Web Worker or `WorkerPoolExecutor` task, routes automatically via `inject_worker_peer(worker, shared=True)`.

**Args:**

- `worker`: Target `webcompy.worker.WebWorker` descriptor.
- `name`: Logical registration name. Defaults to `"default"`.
- `pin`: Whether to eagerly acquire a pinned shared worker lease and schedule background connection warming when provided on a live-client context. Defaults to `True`.

**Attributes:**

- `name`: Logical registration name of this data source.
- `worker`: Target `webcompy.worker.WebWorker` instance.
- `pin`: Whether eager worker pinning and background warming is enabled.

**Raises:**

- `TypeError`: If `worker` is not a `webcompy.worker.WebWorker` or `pin` is not a `bool`.

#### Members

**`call_mutation`** (async_method)

```python
async def call_mutation(self, contract: MutationContract[P, R], params: P) -> R
```

Execute a mutation contract against the shared worker.

**Args:**

- `contract`: Mutation contract declaration.
- `params`: Mutation parameters dataclass instance.

**Returns:** Decoded mutation response.

**`call_query`** (async_method)

```python
async def call_query(self, contract: QueryContract[P, R], params: P) -> R
```

Execute a query contract against the shared worker.

**Args:**

- `contract`: Query contract declaration.
- `params`: Query parameters dataclass instance.

**Returns:** Decoded query response.

**`close`** (async_method)

```python
async def close(self) -> None
```

Release any pinned shared worker lease held by this data source.

**`flush`** (async_method)

```python
async def flush(self) -> None
```

Await the worker's internal durability flush barrier.

**`pin`** (property)

```python
@property
def pin(self) -> bool
```

Return whether eager worker pinning and background warming is enabled.

**`stream_query`** (method)

```python
def stream_query(
    self,
    contract: StreamingQueryContract[P, Chunk],
    params: P,
) -> RpcStream[Chunk]
```

Start a streaming query against the shared worker.

**Args:**

- `contract`: Streaming query contract declaration.
- `params`: Streaming query parameters dataclass instance.

**Returns:** An `webcompy.rpc.RpcStream` yielding decoded chunks.

**`worker`** (property)

```python
@property
def worker(self) -> WebWorker
```

Return the target `webcompy.worker.WebWorker` descriptor.

## Data Testing Harnesses

### build_seed_bytes

```python
def build_seed_bytes(
    schema_sql: str,
    seed_fn: Callable[[sqlite3.Connection], None] | None = None,
) -> bytes
```

Key: `webcompy_data.testing:build_seed_bytes` · Exports: `from webcompy_data.testing import build_seed_bytes`

Pre-build a binary SQLite 3 seed image in memory for sub-millisecond test resets.

Imports `sqlite3` lazily inside the function body.

**Args:**

- `schema_sql`: SQL DDL script initializing tables and indexes.
- `seed_fn`: Optional callable receiving the open `sqlite3.Connection` to insert baseline fixture rows.

**Returns:** Raw SQLite 3 database bytes suitable for `SqliteTestHarness`.

### FakeQueryClient

```python
class FakeQueryClient(DataSource):
    def __init__(self, *, name: str = 'default') -> None
```

Key: `webcompy_data.testing:FakeQueryClient` · Exports: `from webcompy_data.testing import FakeDataSource`, `from webcompy_data.testing import FakeQueryClient`

Zero-worker in-memory `DataSource` fake for Layer 3 `TestRenderer` unit tests.

Records every query, mutation, and streaming invocation in `calls` and resolves responses from registered handlers or static values without spawning Web Workers or ASGI servers. The module also exports this class under the alias `FakeDataSource`.

**Args:**

- `name`: Logical data source name. Defaults to `"default"`.

**Attributes:**

- `name`: Logical registration name.
- `calls`: List of `RecordedCall` entries in invocation order.
- `flush_count`: Number of times `flush` was awaited.

#### Members

**`call_mutation`** (async_method)

```python
async def call_mutation(self, contract: MutationContract[P, R], params: P) -> R
```

Execute a mocked mutation contract and record the call.

**Args:**

- `contract`: Mutation contract declaration.
- `params`: Mutation parameter dataclass instance.

**Returns:** The mocked mutation result.

**Raises:**

- `KeyError`: If no handler was registered for `contract`.

**`call_query`** (async_method)

```python
async def call_query(self, contract: QueryContract[P, R], params: P) -> R
```

Execute a mocked query contract and record the call.

**Args:**

- `contract`: Query contract declaration.
- `params`: Query parameter dataclass instance.

**Returns:** The mocked query result.

**Raises:**

- `KeyError`: If no handler was registered for `contract`.

**`flush`** (async_method)

```python
async def flush(self) -> None
```

Record a flush invocation.

**`on_mutation`** (method)

```python
def on_mutation(
    self,
    contract: MutationContract[P, R],
    handler_or_value: R | Exception | Callable[[P], R | Awaitable[R]],
) -> FakeQueryClient
```

Register a mock result, exception, or handler for `contract`.

**Args:**

- `contract`: Target `MutationContract`.
- `handler_or_value`: Static result, exception instance to raise, or sync/async callable `(params) -> R`.

**Returns:** `self` for fluent chaining.

**`on_query`** (method)

```python
def on_query(
    self,
    contract: QueryContract[P, R],
    handler_or_value: R | Exception | Callable[[P], R | Awaitable[R]],
) -> FakeQueryClient
```

Register a mock result, exception, or handler for `contract`.

**Args:**

- `contract`: Target `QueryContract`.
- `handler_or_value`: Static result, exception instance to raise, or sync/async callable `(params) -> R`.

**Returns:** `self` for fluent chaining.

**`on_stream`** (method)

```python
def on_stream(
    self,
    contract: StreamingQueryContract[P, Chunk],
    chunks_or_factory: Iterable[Chunk] | Callable[[P], Iterable[Chunk] | RpcStream[Chunk]],
) -> FakeQueryClient
```

Register mock chunks or a stream factory for `contract`.

**Args:**

- `contract`: Target `StreamingQueryContract`.
- `chunks_or_factory`: Static iterable of chunks or callable returning an iterable of chunks or an `webcompy.rpc.RpcStream`.

**Returns:** `self` for fluent chaining.

**`stream_query`** (method)

```python
def stream_query(
    self,
    contract: StreamingQueryContract[P, Chunk],
    params: P,
) -> RpcStream[Chunk]
```

Start a mocked streaming query and record the call.

**Args:**

- `contract`: Streaming query contract declaration.
- `params`: Streaming query parameter dataclass instance.

**Returns:** An `webcompy.rpc.RpcStream` delivering the mocked chunks.

**Raises:**

- `KeyError`: If no handler was registered for `contract`.

### RecordedCall

```python
class RecordedCall:
    kind: Literal['query', 'mutation', 'stream']
    contract_name: str
    params: Any
```

Key: `webcompy_data.testing:RecordedCall` · Exports: `from webcompy_data.testing import RecordedCall`

Record of one contract invocation observed by `FakeQueryClient`.

**Args:**

- `kind`: Call type (`"query"`, `"mutation"`, or `"stream"`).
- `contract_name`: Name of the executed contract.
- `params`: Parameter dataclass instance supplied by the caller.

**Attributes:**

- `kind`: Call type.
- `contract_name`: Contract name.
- `params`: Supplied parameter instance.

### SqliteTestHarness

```python
class SqliteTestHarness:
    def __init__(
        self,
        target: WorkerDataSource | SqliteWorkerConnection,
        seed_bytes: bytes,
    ) -> None
```

Key: `webcompy_data.testing:SqliteTestHarness` · Exports: `from webcompy_data.testing import SqliteTestHarness`

Layer 4 testing harness providing sub-millisecond SQLite seed resets and `.db` failure dumps.

Works with either a `WorkerDataSource` (communicating over internal `__wcp_data__.*` worker control procedures) or directly with a `SqliteWorkerConnection`.

**Args:**

- `target`: Target `WorkerDataSource` or `SqliteWorkerConnection`.
- `seed_bytes`: Pre-built SQLite 3 seed image produced by `build_seed_bytes`.

**Attributes:**

- `seed_bytes`: Immutable baseline SQLite 3 seed image.

**Raises:**

- `TypeError`: If `target` is neither a `WorkerDataSource` nor a `SqliteWorkerConnection`.

#### Members

**`build_seed_bytes`** (method)

```python
@staticmethod
def build_seed_bytes(
    schema_sql: str,
    seed_fn: Callable[[sqlite3.Connection], None] | None = None,
) -> bytes
```

Build a binary SQLite 3 seed image from `schema_sql` and optional `seed_fn`.

**Args:**

- `schema_sql`: SQL DDL script initializing tables and indexes.
- `seed_fn`: Optional fixture seeder receiving the open connection.

**Returns:** Raw SQLite 3 database bytes.

**`dump_to`** (async_method)

```python
async def dump_to(self, path: str | Path) -> Path
```

Write the current live SQLite database image to `path` for offline inspection.

**Args:**

- `path`: Destination filesystem path for the `.db` dump file.

**Returns:** Resolved `pathlib.Path` of the written `.db` file.

**`export_bytes`** (async_method)

```python
async def export_bytes(self) -> bytes
```

Export the live SQLite database bytes from the target worker or connection.

**Returns:** Raw SQLite 3 `.db` bytes.

**`reset`** (async_method)

```python
async def reset(self, *, persist: bool = False) -> None
```

Reset the live SQLite worker state to `seed_bytes` via `deserialize()`.

**Args:**

- `persist`: Whether to also overwrite the persisted `IndexedDBPort` snapshot. Defaults to `False`.

<!-- generated:end -->

## Next steps

<!-- author:start:see-also -->
- Concept guides: [RPC Contracts](/documents/advanced/rpc-contracts), [Storage & Sync](/documents/basic/storage), and [Testing](/documents/server/testing).
<!-- author:end:see-also -->
