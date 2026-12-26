---
title: Data Packages API
description: API reference for webcompy.data client contracts, DataSource DI, SWR cache, local SQLite sync, and webcompy_server.data Pure Glue configuration, caching, DataServerPlugin, PEP 249 DBAPIConnection, and AsyncClientConnection.
---

# Data Packages API

<!-- author:start:intro -->
Reference for `webcompy.data` (built into `webcompy`, lazily loaded via PEP 562) and `webcompy_server.data` (built into `webcompy-server`): declarative data contracts, columnar byte wrappers, `DataSource` DI, SWR caching, `SqliteWorkerConnection`, atomic table sync, optional 3-tier `connections.toml`, `SecretValue`, `ServerCacheStore`, `DataServerPlugin`, PEP 249 `DBAPIConnection` / `SQLiteConnection`, `AsyncClientConnection`, and Layer 1-4 testing utilities.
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

Key: `webcompy.data.types:ArrowTableBytes` · Exports: `from webcompy.data import ArrowTableBytes`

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

Key: `webcompy.data.cache:CacheKey` · Exports: `from webcompy.data import CacheKey`

Composite cache key identifying a cached query result.

**Args:**

- `source_name`: Logical `webcompy.data.DataSource` name.
- `contract_name`: `webcompy.data.QueryContract` name.
- `params_key`: Canonicalized parameter key string.

**Attributes:**

- `source_name`: Logical data source name.
- `contract_name`: Query contract name.
- `params_key`: Canonicalized parameter key string.

### canonical_params_key

```python
def canonical_params_key(params: Any) -> str
```

Key: `webcompy.data.cache:canonical_params_key` · Exports: `from webcompy.data import canonical_params_key`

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

Key: `webcompy.data.cache:ClientQueryCache` · Exports: `from webcompy.data import ClientQueryCache`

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

Key: `webcompy.data.tickets:DatasetFormat` · Exports: `from webcompy.data import DatasetFormat`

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

Key: `webcompy.data.tickets:DatasetTicket` · Exports: `from webcompy.data import DatasetTicket`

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

Key: `webcompy.data.datasource:DataSource` · Exports: `from webcompy.data import DataSource`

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

Key: `webcompy.data.sqlite_worker:DurabilityMode` · Exports: `from webcompy.data import DurabilityMode`

Persistence durability mode for `SqliteWorkerConnection` writes.

### get_cache_persistence

```python
def get_cache_persistence() -> IndexedDBCachePersistence | None
```

Key: `webcompy.data.cache_persistence:get_cache_persistence` · Exports: `from webcompy.data import get_cache_persistence`

Return the active `IndexedDBCachePersistence` or `None` if unconfigured.

**Returns:** The registered `IndexedDBCachePersistence` in the active scope, or `None`.

### get_query_cache

```python
def get_query_cache() -> ClientQueryCache
```

Key: `webcompy.data.cache:get_query_cache` · Exports: `from webcompy.data import get_query_cache`

Resolve or lazily create the `ClientQueryCache` for the active DI scope.

Anchors newly created caches on the root `DIScope` of the active `RenderContext` so sibling components share one cache without leaking across separate applications or render contexts.

**Returns:** The per-context `ClientQueryCache` instance.

### IndexedDBCachePersistence

```python
class IndexedDBCachePersistence:
    def __init__(self, *, prefix: str = 'wcp-data-cache:', max_entries: int = 256) -> None
```

Key: `webcompy.data.cache_persistence:IndexedDBCachePersistence` · Exports: `from webcompy.data import IndexedDBCachePersistence`

L2 IndexedDB cache persistence storing `persist=True` entries as raw WCPB v1 frames.

Binary leaves (such as `webcompy.data.ArrowTableBytes` and `webcompy.data.ParquetBytes`) are stored zero-Base64 in WCPB v1 sidecar buffers. On `webcompy.storage.StorageQuotaError`, evicts the oldest cached entries under `prefix` once and degrades gracefully to L1-only caching if storage remains full.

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

Key: `webcompy.data.datasource:inject_data_source` · Exports: `from webcompy.data import inject_data_source`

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

Key: `webcompy.data.contracts:INTERNAL_CONTROL_PREFIX` · Exports: `from webcompy.data import INTERNAL_CONTROL_PREFIX`

Reserved RPC method prefix for internal `webcompy.data` control procedures.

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

Key: `webcompy.data.contracts:MutationContract` · Exports: `from webcompy.data import MutationContract`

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

Key: `webcompy.data.hooks:MutationResult` · Exports: `from webcompy.data import MutationResult`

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

Key: `webcompy.data.types:ParquetBytes` · Exports: `from webcompy.data import ParquetBytes`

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

Key: `webcompy.data.cache_persistence:provide_cache_persistence` · Exports: `from webcompy.data import provide_cache_persistence`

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

Key: `webcompy.data.datasource:provide_data_source` · Exports: `from webcompy.data import provide_data_source`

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

Key: `webcompy.data.contracts:QueryContract` · Exports: `from webcompy.data import QueryContract`

Declarative read-only query contract backed by a typed RPC `Procedure`.

Encapsulates cache freshness (`stale_time`), garbage-collection retention (`gc_time`), invalidation `tags`, and optional L2 IndexedDB persistence (`persist`) without exposing raw SQL strings over RPC.

See https://webcompy.net/llms.txt for LLM-readable data-layer docs.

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

Key: `webcompy.data.hooks:QueryResult` · Exports: `from webcompy.data import QueryResult`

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

Key: `webcompy.data.datasource:ServerDataSource` · Exports: `from webcompy.data import ServerDataSource`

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

Key: `webcompy.data.sqlite_worker:SQLITE_HEADER_MAGIC` · Exports: `from webcompy.data import SQLITE_HEADER_MAGIC`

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

Key: `webcompy.data.sqlite_worker:SqliteWorkerConnection` · Exports: `from webcompy.data import SqliteWorkerConnection`

Single-Writer SQLite connection isolated inside a `webcompy.worker.WebWorker`.

Imports `sqlite3` lazily inside the worker, restores persisted bytes from `IndexedDBPort` before running `schema_sql`, enforces engine-level read-only queries via `set_authorizer` + `PRAGMA query_only = ON`, guards against nested `WorkerPoolExecutor` calls via `webcompy.worker.leaf_worker_guard`, serializes SQLite execution under `_conn_lock`, captures synchronous `COMMIT`-turn snapshots before releasing the lock, and supports `"immediate"` and `"debounced"` persistence with an explicit `flush()` barrier.

`sqlite3` is imported lazily inside the worker. Current Pyodide releases (such as Pyodide `314.0.3`) already bundle `sqlite3` in `python_stdlib.zip`, so browser workers run with zero extra packages. On older unvendored Pyodide runtimes, pass `WebWorker(..., config={"packages": ["sqlite3"]})` or inherit a runtime configuration that already includes `"sqlite3"`. In-process and CPython test transports provide `sqlite3` from the standard library.

See https://webcompy.net/llms.txt for LLM-readable data-layer docs.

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

Key: `webcompy.data.contracts:StreamingQueryContract` · Exports: `from webcompy.data import StreamingQueryContract`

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

Key: `webcompy.data.hooks:StreamingQueryResult` · Exports: `from webcompy.data import StreamingQueryResult`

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

Key: `webcompy.data.sync:SYNC_META_TABLE_SQL` · Exports: `from webcompy.data import SYNC_META_TABLE_SQL`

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

Key: `webcompy.data.sync:SyncEngine` · Exports: `from webcompy.data import SyncEngine`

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

Key: `webcompy.data.sync:SyncMode` · Exports: `from webcompy.data import SyncMode`

Synchronization strategy for `TableSyncSpec` (`"replace"` or `"upsert"`).

### SyncRunResult

```python
class SyncRunResult:
    dataset: str
    cursor: str | None
    batches_applied: int
```

Key: `webcompy.data.sync:SyncRunResult` · Exports: `from webcompy.data import SyncRunResult`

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

Key: `webcompy.data.hooks:TableSyncResult` · Exports: `from webcompy.data import TableSyncResult`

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

**Returns:** The `webcompy.data.SyncRunResult` produced by `SyncEngine`, or `None` if the owning component has been destroyed.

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

Key: `webcompy.data.sync:TableSyncSpec` · Exports: `from webcompy.data import TableSyncSpec`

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

Key: `webcompy.data.hooks:use_mutation` · Exports: `from webcompy.data import use_mutation`

Create a reactive mutation handle with automatic post-success cache invalidation.

**Args:**

- `contract`: Mutation contract declaration.
- `source`: Logical `webcompy.data.DataSource` name. Defaults to `"default"`.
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

Key: `webcompy.data.hooks:use_query` · Exports: `from webcompy.data import use_query`

Subscribe a component to a `QueryContract` with SWR caching and L2 hydration.

Tracks reactive `params` and `enabled` inputs (static values, `webcompy.signal.SignalBase`, or zero-arg callables), deduplicates concurrent fetches via `webcompy.data.ClientQueryCache`, hydrates L2 `webcompy.data.IndexedDBCachePersistence` on cold starts when `contract.persist=True`, and detaches all subscriptions on component destruction.

**Args:**

- `contract`: Query contract declaration to execute.
- `params`: Static parameter dataclass, reactive signal, or callable returning the parameter dataclass.
- `source`: Logical `webcompy.data.DataSource` name. Defaults to `"default"`.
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

Key: `webcompy.data.hooks:use_streaming_query` · Exports: `from webcompy.data import use_streaming_query`

Bind a `StreamingQueryContract` to reactive signals with lifecycle cleanup.

Cancels any active stream when `params` or `enabled` changes or when the owning component unmounts.

**Args:**

- `contract`: Streaming query contract declaration.
- `params`: Static parameter dataclass, reactive signal, or callable returning the parameter dataclass.
- `source`: Logical `webcompy.data.DataSource` name. Defaults to `"default"`.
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

Key: `webcompy.data.hooks:use_table_sync` · Exports: `from webcompy.data import use_table_sync`

Bind a `webcompy.data.TableSyncSpec` to reactive component signals.

Pulls datasets from `server_source` into `local_source` via `webcompy.data.SyncEngine`, flushes local durability, and invalidates declared cache tags. Cancels pending updates cleanly on component destruction. Create at most one `use_table_sync` handle per dataset per screen: serialization is per engine, so handles for the same dataset from separate calls are not coordinated with each other.

**Args:**

- `spec`: `webcompy.data.TableSyncSpec` describing the dataset sync.
- `server_source`: Logical DI name of the server `DataSource`. Defaults to `"server"`.
- `local_source`: Logical DI name of the local `DataSource`. Defaults to `"local"`.
- `immediate`: Whether to schedule an initial sync pass during setup. Defaults to `True`.

**Returns:** A reactive `TableSyncResult` handle.

### WorkerDataSource

```python
class WorkerDataSource(DataSource):
    def __init__(self, worker: WebWorker, *, name: str = 'default', pin: bool = True) -> None
```

Key: `webcompy.data.datasource:WorkerDataSource` · Exports: `from webcompy.data import WorkerDataSource`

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

## Server Config, Secrets, Registry, Cache & DataServerPlugin

### BaseConnection

```python
class BaseConnection(ABC, Generic[TClient]):
    def __init__(
        self,
        *,
        name: str = 'default',
        scope: ConnectionScope = 'singleton',
        default_ttl: float = 0.0,
        cache_scope: CacheScope = 'user',
        timeout_seconds: float = 30.0,
        strict_permissions: bool = False,
    ) -> None
```

Key: `webcompy_server.data.connection:BaseConnection` · Exports: `from webcompy_server.data import BaseConnection`

Abstract base class for server-side database adapters and connectors.

Manages connection metadata, `singleton` vs `request` lifecycle leasing via `contextlib.AsyncExitStack`, `cache_scope` validation, timeout enforcement, and typed contract binding onto `webcompy.rpc.ProcedureRegistry`.

**Args:**

- `name`: Logical connection name.
- `scope`: Connection lifecycle scope (`"singleton"` or `"request"`).
- `default_ttl`: Default query cache TTL in seconds. Defaults to `0.0`.
- `cache_scope`: Default query cache scope (`"global"`, `"user"`, or `"none"`). Defaults to `"user"`.
- `timeout_seconds`: Per-call timeout in seconds. Defaults to `30.0`.
- `strict_permissions`: Whether strict POSIX secret-file permissions apply.

**Attributes:**

- `name`: Logical connection name.
- `scope`: Connection lifecycle scope.
- `default_ttl`: Default query cache TTL in seconds.
- `cache_scope`: Default query cache scope.
- `timeout_seconds`: Per-call timeout in seconds.
- `strict_permissions`: Strict POSIX secret-file permission flag.

**Raises:**

- `ConnectionConfigError`: If any lifecycle, timeout, or `cache_scope` invariant is violated.

#### Members

**`acquire_client`** (async_method)

```python
async def acquire_client(self) -> TClient
```

Return the client handle for the active call, leasing request-scoped clients on `AsyncExitStack`.

**Returns:** The connector's singleton or request-isolated `TClient` handle.

**Raises:**

- `ConnectionConfigError`: If `scope == "request"` and no active `contextlib.AsyncExitStack` is available in DI.

**`bind_mutation`** (method)

```python
def bind_mutation(
    self,
    registry: ProcedureRegistry,
    contract: MutationContract[P, R],
    handler_or_sql: str | Callable[[TClient, P], R | Awaitable[R]] | None = None,
    *,
    invalidates_tags: Sequence[str] = (),
    row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], R] | None = None,
    **sql_kwargs: Any,
) -> Any
```

Bind a `webcompy.data.MutationContract` onto `registry` backed by this connection.

**Args:**

- `registry`: Target `webcompy.rpc.ProcedureRegistry`.
- `contract`: Mutation contract declaration.
- `handler_or_sql`: SQL mutation string, callable `(client, params) -> R`, or `None` to use as a decorator.
- `invalidates_tags`: Additional cache tags invalidated upon success.
- `row_factory`: Optional mapper for SQL string results.
- `**sql_kwargs`: Additional connector-specific SQL execution options.

**Returns:** `None` when bound directly, or a decorator when `handler_or_sql` is omitted.

**Raises:**

- `TypeError`: If `contract` is not a `webcompy.data.MutationContract`.

**`bind_query`** (method)

```python
def bind_query(
    self,
    registry: ProcedureRegistry,
    contract: QueryContract[P, R],
    handler_or_sql: str | Callable[[TClient, P], R | Awaitable[R]] | None = None,
    *,
    ttl: float | None = None,
    cache_scope: CacheScope | None = None,
    row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], R] | None = None,
    **sql_kwargs: Any,
) -> Any
```

Bind a `webcompy.data.QueryContract` onto `registry` backed by this connection.

**Args:**

- `registry`: Target `webcompy.rpc.ProcedureRegistry`.
- `contract`: Query contract declaration.
- `handler_or_sql`: SQL query string, callable `(client, params) -> R`, or `None` to use as a decorator.
- `ttl`: Optional per-route cache TTL override in seconds.
- `cache_scope`: Optional per-route cache scope override.
- `row_factory`: Optional mapper for SQL string results.
- `**sql_kwargs`: Additional connector-specific SQL execution options.

**Returns:** `None` when bound directly, or a decorator when `handler_or_sql` is omitted.

**Raises:**

- `TypeError`: If `contract` is not a `webcompy.data.QueryContract`.
- `ConnectionConfigError`: If `cache_scope` is invalid or forbidden on this connection.

**`bind_streaming_query`** (method)

```python
def bind_streaming_query(
    self,
    registry: ProcedureRegistry,
    contract: StreamingQueryContract[P, Chunk],
    handler_or_sql: str | Callable[[TClient, P], AsyncIterator[Chunk]] | None = None,
    *,
    chunk_size: int | None = None,
    **sql_kwargs: Any,
) -> Any
```

Bind a `webcompy.data.StreamingQueryContract` onto `registry` backed by this connection.

**Args:**

- `registry`: Target `webcompy.rpc.ProcedureRegistry`.
- `contract`: Streaming query contract declaration.
- `handler_or_sql`: SQL query string, async generator callable `(client, params) -> AsyncIterator[Chunk]`, or `None` to use as a decorator.
- `chunk_size`: Optional maximum rows per streamed chunk.
- `**sql_kwargs`: Additional connector-specific SQL execution options.

**Returns:** `None` when bound directly, or a decorator when `handler_or_sql` is omitted.

**Raises:**

- `TypeError`: If `contract` is not a `webcompy.data.StreamingQueryContract`.

**`close`** (async_method)

```python
async def close(self) -> None
```

Release all connection pools, clients, and executors.

**`collect_secrets`** (method)

```python
def collect_secrets(self) -> tuple[SecretValue, ...]
```

Return any `SecretValue` instances held by this connection for log redaction.

**Returns:** Tuple of `SecretValue` objects to scrub from server error logs.

**`execute_mutation_sql`** (async_method)

```python
async def execute_mutation_sql(
    self,
    sql: str,
    params: Mapping[str, Any],
    result_type: Any,
    *,
    row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
    **kwargs: Any,
) -> Any
```

Execute a transactional SQL mutation string for `bind_mutation`.

**Args:**

- `sql`: SQL statement string passed through to the underlying driver.
- `params`: Parameter mapping derived from contract params.
- `result_type`: Target Python result type declared on the contract.
- `row_factory`: Optional callable converting `(columns, rows)` to `result_type`.
- `**kwargs`: Connector-specific options.

**Returns:** Mutation result coerced to `result_type`.

**Raises:**

- `NotImplementedError`: If the connector does not implement SQL string execution.

**`execute_query_sql`** (async_method)

```python
async def execute_query_sql(
    self,
    sql: str,
    params: Mapping[str, Any],
    result_type: Any,
    *,
    row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
    **kwargs: Any,
) -> Any
```

Execute a read-only SQL query string for `bind_query`.

**Args:**

- `sql`: SQL query string passed through to the underlying driver.
- `params`: Parameter mapping derived from contract params.
- `result_type`: Target Python result type declared on the contract.
- `row_factory`: Optional callable converting `(columns, rows)` to `result_type`.
- `**kwargs`: Connector-specific options.

**Returns:** Query result coerced to `result_type`.

**Raises:**

- `NotImplementedError`: If the connector does not implement SQL string execution.

**`healthcheck`** (async_method)

```python
async def healthcheck(self) -> bool
```

Verify that the underlying database is reachable.

**Returns:** `True` when the connection is healthy.

**`open`** (async_method)

```python
async def open(self) -> None
```

Initialize connection resources during plugin startup.

**`requires_user_scoped_cache`** (property)

```python
@property
def requires_user_scoped_cache(self) -> bool
```

Return whether this connection forbids `cache_scope="global"`.

**Returns:** `True` when `scope == "request"` or a subclass enforces per-request isolation.

**`stream_query_sql`** (async_method)

```python
async def stream_query_sql(
    self,
    sql: str,
    params: Mapping[str, Any],
    chunk_type: Any,
    *,
    chunk_size: int | None = None,
    **kwargs: Any,
) -> AsyncIterator[Any]
```

Stream results of a SQL query string for `bind_streaming_query`.

**Args:**

- `sql`: SQL query string passed through to the underlying driver.
- `params`: Parameter mapping derived from contract params.
- `chunk_type`: Target Python chunk type declared on the contract.
- `chunk_size`: Optional maximum rows per emitted chunk.
- `**kwargs`: Connector-specific options.

**Yields:** Any: Streamed result chunks matching `chunk_type`.

**Raises:**

- `NotImplementedError`: If the connector does not implement SQL streaming.

**`uses_request_exit_stack`** (property)

```python
@property
def uses_request_exit_stack(self) -> bool
```

Return whether this connection registers per-request cleanup on `AsyncExitStack`.

**Returns:** `True` when `scope == "request"` or a subclass attaches cleanup callbacks to the active request `AsyncExitStack`.

**`validate_cache_scope`** (method)

```python
def validate_cache_scope(self, cache_scope: CacheScope | None, *, context: str = '') -> None
```

Validate that `cache_scope` is permitted for this connection.

**Args:**

- `cache_scope`: Candidate cache scope override or connection default.
- `context`: Optional diagnostic context (such as a contract name).

**Raises:**

- `ConnectionConfigError`: If `cache_scope` is unknown or `"global"` on a connection requiring user-scoped caching.

### bind_mutation

```python
def bind_mutation(
    registry: ProcedureRegistry,
    contract: MutationContract[P, R],
    handler_or_sql: str | Callable[[Any, P], R | Awaitable[R]] | None = None,
    *,
    connection: str = 'default',
    invalidates_tags: Sequence[str] = (),
    row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], R] | None = None,
    **sql_kwargs: Any,
) -> Any
```

Key: `webcompy_server.data.connection:bind_mutation` · Exports: `from webcompy_server.data import bind_mutation`

Declaratively bind a `webcompy.data.MutationContract` at import time.

**Args:**

- `registry`: Target `webcompy.rpc.ProcedureRegistry`.
- `contract`: Mutation contract declaration.
- `handler_or_sql`: SQL string, callable `(client, params) -> R`, or `None` to use as a decorator.
- `connection`: Logical connection name resolved via DI. Defaults to `"default"`.
- `invalidates_tags`: Additional cache tags invalidated upon success.
- `row_factory`: Optional mapper for SQL string results.
- `**sql_kwargs`: Additional connector-specific SQL execution options.

**Returns:** `None` when bound directly, or a decorator when `handler_or_sql` is omitted.

**Raises:**

- `TypeError`: If `contract` is not a `webcompy.data.MutationContract`.

### bind_query

```python
def bind_query(
    registry: ProcedureRegistry,
    contract: QueryContract[P, R],
    handler_or_sql: str | Callable[[Any, P], R | Awaitable[R]] | None = None,
    *,
    connection: str = 'default',
    ttl: float | None = None,
    cache_scope: CacheScope | None = None,
    row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], R] | None = None,
    **sql_kwargs: Any,
) -> Any
```

Key: `webcompy_server.data.connection:bind_query` · Exports: `from webcompy_server.data import bind_query`

Declaratively bind a `webcompy.data.QueryContract` at import time.

Resolves `inject_connection(connection)` on each RPC invocation and records a `DeclarativeBinding` on `registry` so `DataServerPlugin.on_startup` validates connection existence and `cache_scope` invariants fail-closed at startup.

**Args:**

- `registry`: Target `webcompy.rpc.ProcedureRegistry`.
- `contract`: Query contract declaration.
- `handler_or_sql`: SQL string, callable `(client, params) -> R`, or `None` to use as a decorator.
- `connection`: Logical connection name resolved via DI. Defaults to `"default"`.
- `ttl`: Optional per-route cache TTL override in seconds.
- `cache_scope`: Optional per-route cache scope override.
- `row_factory`: Optional mapper for SQL string results.
- `**sql_kwargs`: Additional connector-specific SQL execution options.

**Returns:** `None` when bound directly, or a decorator when `handler_or_sql` is omitted.

**Raises:**

- `TypeError`: If `contract` is not a `webcompy.data.QueryContract`.
- `ConnectionConfigError`: If `cache_scope` is invalid.

### bind_streaming_query

```python
def bind_streaming_query(
    registry: ProcedureRegistry,
    contract: StreamingQueryContract[P, Chunk],
    handler_or_sql: str | Callable[[Any, P], AsyncIterator[Chunk]] | None = None,
    *,
    connection: str = 'default',
    chunk_size: int | None = None,
    **sql_kwargs: Any,
) -> Any
```

Key: `webcompy_server.data.connection:bind_streaming_query` · Exports: `from webcompy_server.data import bind_streaming_query`

Declaratively bind a `webcompy.data.StreamingQueryContract` at import time.

**Args:**

- `registry`: Target `webcompy.rpc.ProcedureRegistry`.
- `contract`: Streaming query contract declaration.
- `handler_or_sql`: SQL string, async generator callable, or `None` to use as a decorator.
- `connection`: Logical connection name resolved via DI. Defaults to `"default"`.
- `chunk_size`: Optional maximum rows per streamed chunk.
- `**sql_kwargs`: Additional connector-specific SQL execution options.

**Returns:** `None` when bound directly, or a decorator when `handler_or_sql` is omitted.

**Raises:**

- `TypeError`: If `contract` is not a `webcompy.data.StreamingQueryContract`.

### build_dataset_ticket

```python
def build_dataset_ticket(
    url: str,
    *,
    format: DatasetFormat,
    row_count: int | None = None,
    byte_size: int | None = None,
    ttl_seconds: float = 300.0,
    headers: Sequence[tuple[str, str]] = (),
    now: datetime | None = None,
) -> DatasetTicket
```

Key: `webcompy_server.data.tickets:build_dataset_ticket` · Exports: `from webcompy_server.data import build_dataset_ticket`

Construct a `webcompy.data.DatasetTicket` with an ISO-8601 expiration timestamp.

**Args:**

- `url`: Presigned or direct download URL.
- `format`: Dataset format identifier (`"arrow_ipc"`, `"parquet"`, `"csv"`, `"jsonl"`, or `"sqlite_db"`).
- `row_count`: Optional row count metadata.
- `byte_size`: Optional byte size metadata.
- `ttl_seconds`: Positive lifetime in seconds used to compute `expires_at`. Defaults to `300.0`.
- `headers`: Optional sequence of `(header_name, header_value)` pairs.
- `now`: Optional UTC reference timestamp for deterministic testing.

**Returns:** A validated `webcompy.data.DatasetTicket`.

**Raises:**

- `ValueError`: If `ttl_seconds` is not a finite positive number.

### CacheEntry

```python
class CacheEntry:
    value: Any
    expires_at: float
    tags: tuple[str, ...] = ()
```

Key: `webcompy_server.data.cache:CacheEntry` · Exports: `from webcompy_server.data import CacheEntry`

Cached query value with expiration timestamp and invalidation metadata.

**Args:**

- `value`: Stored query response value.
- `expires_at`: Monotonic deadline timestamp after which the entry expires.
- `tags`: Deduplicated tuple of cache invalidation tags.

**Attributes:**

- `value`: Stored query response value.
- `expires_at`: Monotonic expiration timestamp.
- `tags`: Invalidation tags associated with this entry.

### CacheScope

```python
CacheScope = Literal['global', 'user', 'none']
```

Key: `webcompy_server.data.config:CacheScope` · Exports: `from webcompy_server.data import CacheScope`

Server-side query cache isolation scope.

### CONN_ENV_PREFIX

```python
CONN_ENV_PREFIX: Final[str] = 'WEBCOMPY_CONN_'
```

Key: `webcompy_server.data.config:CONN_ENV_PREFIX` · Exports: `from webcompy_server.data import CONN_ENV_PREFIX`

Environment variable prefix for per-connection flat overrides.

### ConnectionConfigError

```python
class ConnectionConfigError(WebComPyException)
```

Key: `webcompy_server.data.secrets:ConnectionConfigError` · Exports: `from webcompy_server.data import ConnectionConfigError`

Raised when connection configuration, secrets, or cache policies are invalid.

### ConnectionEntryConfig

```python
class ConnectionEntryConfig:
    name: str
    type: str
    options: Mapping[str, Any] = field(default_factory=dict)
    source_dir: Path = field(default_factory=Path.cwd)
```

Key: `webcompy_server.data.config:ConnectionEntryConfig` · Exports: `from webcompy_server.data import ConnectionEntryConfig`

Resolved, validated configuration for a single named database connection.

**Args:**

- `name`: Logical connection name.
- `type`: Registered connector type identifier (for example, `"sqlite"`).
- `options`: Resolved connector options with secrets wrapped in `SecretValue`.
- `source_dir`: Base directory used to resolve relative paths.

**Attributes:**

- `name`: Logical connection name.
- `type`: Registered connector type identifier.
- `options`: Resolved option mapping.
- `source_dir`: Base directory used to resolve relative paths.

### CONNECTIONS_FILE_ENV

```python
CONNECTIONS_FILE_ENV: Final[str] = 'WEBCOMPY_CONNECTIONS_FILE'
```

Key: `webcompy_server.data.config:CONNECTIONS_FILE_ENV` · Exports: `from webcompy_server.data import CONNECTIONS_FILE_ENV`

Environment variable overriding the `connections.toml` discovery path.

### ConnectionsConfig

```python
class ConnectionsConfig:
    defaults: ConnectionsDefaults = field(default_factory=ConnectionsDefaults)
    connections: Mapping[str, ConnectionEntryConfig] = field(default_factory=dict)
    source_file: Path | None = None
```

Key: `webcompy_server.data.config:ConnectionsConfig` · Exports: `from webcompy_server.data import ConnectionsConfig`

Top-level resolved configuration loaded from `connections.toml`, env, and kwargs.

**Args:**

- `defaults`: Parsed `[defaults]` table values.
- `connections`: Mapping of connection name to `ConnectionEntryConfig`.
- `source_file`: Resolved path to the loaded `connections.toml`, or `None`.

**Attributes:**

- `defaults`: Parsed defaults section.
- `connections`: Mapping of connection name to resolved configuration.
- `source_file`: Path to the loaded TOML file, if any.

### ConnectionScope

```python
ConnectionScope = Literal['singleton', 'request']
```

Key: `webcompy_server.data.config:ConnectionScope` · Exports: `from webcompy_server.data import ConnectionScope`

Connection lifecycle scope managed by `DataServerPlugin`.

### ConnectionsDefaults

```python
class ConnectionsDefaults:
    default_ttl: float = 0.0
    cache_scope: CacheScope = 'user'
    timeout_seconds: float = 30.0
    strict_permissions: bool = False
```

Key: `webcompy_server.data.config:ConnectionsDefaults` · Exports: `from webcompy_server.data import ConnectionsDefaults`

Default connection settings parsed from the `[defaults]` TOML table.

**Args:**

- `default_ttl`: Default query cache TTL in seconds. Defaults to `0.0`.
- `cache_scope`: Default cache scope (`"global"`, `"user"`, or `"none"`).
- `timeout_seconds`: Default per-call timeout in seconds. Defaults to `30.0`.
- `strict_permissions`: Whether overly permissive POSIX secret files fail startup.

**Attributes:**

- `default_ttl`: Default query cache TTL in seconds.
- `cache_scope`: Default cache scope literal.
- `timeout_seconds`: Default per-call timeout in seconds.
- `strict_permissions`: Strict POSIX permission enforcement flag.

### CONNECTOR_ENTRY_POINT_GROUP

```python
CONNECTOR_ENTRY_POINT_GROUP: Final[str] = 'webcompy_server.data.connectors'
```

Key: `webcompy_server.data.registry:CONNECTOR_ENTRY_POINT_GROUP` · Exports: `from webcompy_server.data import CONNECTOR_ENTRY_POINT_GROUP`

Python packaging entry-point group name for third-party database connectors.

### ConnectorRegistry

```python
class ConnectorRegistry:
    def __init__(
        self,
        connectors: Mapping[str, type[BaseConnection[Any]] | str] | None = None,
        *,
        include_builtins: bool = True,
        discover_entry_points: bool = True,
    ) -> None
```

Key: `webcompy_server.data.registry:ConnectorRegistry` · Exports: `from webcompy_server.data import ConnectorRegistry`

Registry mapping connector type names to `BaseConnection` subclasses.

Built-in connectors (`"sqlite"`, `"dbapi"`, `"async_client"`) are registered by lazy dotted import path so importing `webcompy_server.data` does not load optional third-party libraries. Third-party connectors are discovered lazily via `importlib.metadata.entry_points` under the `webcompy_server.data.connectors` group or registered programmatically.

**Args:**

- `connectors`: Optional initial mapping of connector type name to class or dotted `"module:Class"` path.
- `include_builtins`: Whether to pre-populate lazy built-in connector paths. Defaults to `True`.
- `discover_entry_points`: Whether to inspect `importlib.metadata.entry_points(group="webcompy_server.data.connectors")` when a connector type is not registered locally. Defaults to `True`.

#### Members

**`available_types`** (method)

```python
def available_types(self) -> tuple[str, ...]
```

Return sorted known connector type names including entry points.

**Returns:** Sorted tuple of registered and discovered connector type names.

**`copy`** (method)

```python
def copy(self) -> ConnectorRegistry
```

Create an isolated shallow copy of this registry.

**Returns:** A new `ConnectorRegistry` with the same target mappings.

**`create`** (method)

```python
def create(self, name: str, type_name: str, **options: Any) -> BaseConnection[Any]
```

Instantiate a connector registered under `type_name`.

**Args:**

- `name`: Logical connection name.
- `type_name`: Connector type identifier.
- `**options`: Keyword arguments forwarded to the connector constructor.

**Returns:** An initialized `BaseConnection` instance.

**`register`** (method)

```python
def register(self, type_name: str, connector_cls: type[BaseConnection[Any]] | str) -> None
```

Register a connector class or lazy dotted path under `type_name`.

**Args:**

- `type_name`: Logical connector type identifier (for example, `"clickhouse"`).
- `connector_cls`: `BaseConnection` subclass or dotted `"module:Class"` string.

**Raises:**

- `ConnectionConfigError`: If `type_name` is empty or `connector_cls` is neither a class nor a non-empty dotted path string.

**`resolve`** (method)

```python
def resolve(self, type_name: str) -> type[BaseConnection[Any]]
```

Resolve `type_name` to its `BaseConnection` subclass.

**Args:**

- `type_name`: Connector type identifier to resolve.

**Returns:** The resolved `BaseConnection` subclass.

**Raises:**

- `ConnectionConfigError`: If no connector is registered or discovered for `type_name`.

### DATA_CONNECTIONS_KEY

```python
DATA_CONNECTIONS_KEY: InjectKey[dict[str, BaseConnection[Any]]] = InjectKey('webcompy_server.data.connections')
```

Key: `webcompy_server.data.connection:DATA_CONNECTIONS_KEY` · Exports: `from webcompy_server.data import DATA_CONNECTIONS_KEY`

DI key providing the server-scoped mapping of named `BaseConnection` instances.

### DataServerPlugin

```python
class DataServerPlugin(ServerPlugin):
    def __init__(
        self,
        *,
        connections: Mapping[str, BaseConnection[Any] | Mapping[str, Any]] | None = None,
        file_path: str | Path | EllipsisType | None = ...,
        base_dir: str | Path | None = None,
        load_env: bool = True,
        environ: Mapping[str, str] | None = None,
        registry: ConnectorRegistry | None = None,
        rpc_registries: Sequence[ProcedureRegistry] = (),
        principal_resolver: PrincipalResolver | None = None,
        cache_backend: ServerCacheBackend | None = None,
        verify_on_startup: bool = False,
    ) -> None
```

Key: `webcompy_server.data.plugin:DataServerPlugin` · Exports: `from webcompy_server.data import DataServerPlugin`

Server-only lifecycle plugin managing database connections, caching, and error sanitization.

Loads `connections.toml` and environment overrides during `on_startup`, instantiates configured `BaseConnection` objects via `ConnectorRegistry`, validates all declarative contract bindings, provisions connections and `ServerCacheStore` into `server_scope`, sanitizes non-`RpcError` database exceptions through server RPC middleware, and closes all connections in reverse startup order on `on_shutdown`.

See https://webcompy.net/llms.txt for LLM-readable data-server docs.

**Args:**

- `connections`: Optional mapping of logical connection name to either a pre-constructed `BaseConnection` instance or an explicit option mapping overriding `connections.toml` / environment values.
- `file_path`: Explicit path to `connections.toml`, `None` to disable file discovery, or `...` to auto-discover.
- `base_dir`: Base directory for TOML discovery and relative paths.
- `load_env`: Whether to read `WEBCOMPY_CONNECTIONS_FILE` and `WEBCOMPY_CONN_*` environment variables. Defaults to `True`.
- `environ`: Optional environment mapping overriding `os.environ`.
- `registry`: Optional `ConnectorRegistry` override. Defaults to the default registry.
- `rpc_registries`: Optional sequence of `webcompy.rpc.ProcedureRegistry` instances whose declarative bindings are validated at startup.
- `principal_resolver`: Optional callable resolving an authenticated principal key from `webcompy.rpc.RpcRequestContext`.
- `cache_backend`: Optional custom `ServerCacheBackend`.
- `verify_on_startup`: When `True`, invokes `await conn.healthcheck()` on every configured connection during `on_startup`.

**Attributes:**

- `name`: Human-readable plugin name (`"webcompy-data-server"`).
- `config`: Loaded `ConnectionsConfig` after startup, or `None`.
- `cache_store`: Active `ServerCacheStore` instance.
- `connections`: Mapping of active `BaseConnection` instances by name.

**Raises:**

- `ConnectionConfigError`: If an entry in `connections` is neither a `BaseConnection` nor a configuration mapping.

#### Members

**`bind_mutation`** (method)

```python
def bind_mutation(
    self,
    registry: ProcedureRegistry,
    contract: MutationContract[P, R],
    handler_or_sql: str | Callable[[Any, P], R | Awaitable[R]] | None = None,
    *,
    connection: str = 'default',
    invalidates_tags: Sequence[str] = (),
    row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], R] | None = None,
    **sql_kwargs: Any,
) -> Any
```

Declaratively bind a `webcompy.data.MutationContract` validated by this plugin at startup.

**Args:**

- `registry`: Target `webcompy.rpc.ProcedureRegistry`.
- `contract`: Mutation contract declaration.
- `handler_or_sql`: SQL string, callable `(client, params) -> R`, or `None` to use as a decorator.
- `connection`: Logical connection name. Defaults to `"default"`.
- `invalidates_tags`: Additional cache tags invalidated on success.
- `row_factory`: Optional mapper for SQL string results.
- `**sql_kwargs`: Additional connector-specific SQL execution options.

**Returns:** `None` when bound directly, or a decorator when `handler_or_sql` is omitted.

**`bind_query`** (method)

```python
def bind_query(
    self,
    registry: ProcedureRegistry,
    contract: QueryContract[P, R],
    handler_or_sql: str | Callable[[Any, P], R | Awaitable[R]] | None = None,
    *,
    connection: str = 'default',
    ttl: float | None = None,
    cache_scope: CacheScope | None = None,
    row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], R] | None = None,
    **sql_kwargs: Any,
) -> Any
```

Declaratively bind a `webcompy.data.QueryContract` validated by this plugin at startup.

**Args:**

- `registry`: Target `webcompy.rpc.ProcedureRegistry`.
- `contract`: Query contract declaration.
- `handler_or_sql`: SQL string, callable `(client, params) -> R`, or `None` to use as a decorator.
- `connection`: Logical connection name. Defaults to `"default"`.
- `ttl`: Optional per-route cache TTL override in seconds.
- `cache_scope`: Optional per-route cache scope override.
- `row_factory`: Optional mapper for SQL string results.
- `**sql_kwargs`: Additional connector-specific SQL execution options.

**Returns:** `None` when bound directly, or a decorator when `handler_or_sql` is omitted.

**`bind_streaming_query`** (method)

```python
def bind_streaming_query(
    self,
    registry: ProcedureRegistry,
    contract: StreamingQueryContract[P, Chunk],
    handler_or_sql: str | Callable[[Any, P], AsyncIterator[Chunk]] | None = None,
    *,
    connection: str = 'default',
    chunk_size: int | None = None,
    **sql_kwargs: Any,
) -> Any
```

Declaratively bind a `webcompy.data.StreamingQueryContract` validated by this plugin at startup.

**Args:**

- `registry`: Target `webcompy.rpc.ProcedureRegistry`.
- `contract`: Streaming query contract declaration.
- `handler_or_sql`: SQL string, async generator callable, or `None` to use as a decorator.
- `connection`: Logical connection name. Defaults to `"default"`.
- `chunk_size`: Optional maximum rows per streamed chunk.
- `**sql_kwargs`: Additional connector-specific SQL execution options.

**Returns:** `None` when bound directly, or a decorator when `handler_or_sql` is omitted.

**`connections`** (property)

```python
@property
def connections(self) -> Mapping[str, BaseConnection[Any]]
```

Return a read-only view of initialized connections by logical name.

**`get_server_rpc_middlewares`** (method)

```python
def get_server_rpc_middlewares(self) -> Sequence[ServerRpcMiddleware]
```

Return the credential-sanitizing server RPC middleware for this plugin.

**Returns:** Single-element tuple containing the data server RPC middleware.

**`on_shutdown`** (async_method)

```python
async def on_shutdown(self, scope: DIScope) -> None
```

Close all managed connections in reverse startup order and clear cache.

**Args:**

- `scope`: Application-owned server `webcompy.di.DIScope`.

**`on_startup`** (async_method)

```python
async def on_startup(self, scope: DIScope) -> None
```

Load config, instantiate and validate connections, open pools, and provision DI.

**Args:**

- `scope`: Application-owned server `webcompy.di.DIScope`.

**Raises:**

- `ConnectionConfigError`: If configuration loading, declarative binding validation, or startup healthchecks fail.

### DeclarativeBinding

```python
class DeclarativeBinding:
    kind: Literal['query', 'mutation', 'stream']
    contract_name: str
    connection_name: str
    cache_scope: CacheScope | None = None
```

Key: `webcompy_server.data.connection:DeclarativeBinding` · Exports: `from webcompy_server.data import DeclarativeBinding`

Metadata recorded for an import-time declarative contract binding.

**Args:**

- `kind`: Operation kind (`"query"`, `"mutation"`, or `"stream"`).
- `contract_name`: Registered contract / RPC method name.
- `connection_name`: Target logical connection name resolved via DI.
- `cache_scope`: Optional per-binding cache scope override.

**Attributes:**

- `kind`: Operation kind literal.
- `contract_name`: Registered contract name.
- `connection_name`: Target logical connection name.
- `cache_scope`: Optional cache scope override.

### get_default_registry

```python
def get_default_registry() -> ConnectorRegistry
```

Key: `webcompy_server.data.registry:get_default_registry` · Exports: `from webcompy_server.data import get_default_registry`

Return the process default `ConnectorRegistry`.

**Returns:** The default `ConnectorRegistry` instance containing built-in lazy paths and programmatic registrations.

### get_registry_bindings

```python
def get_registry_bindings(registry: ProcedureRegistry) -> tuple[DeclarativeBinding, ...]
```

Key: `webcompy_server.data.connection:get_registry_bindings` · Exports: `from webcompy_server.data import get_registry_bindings`

Return all declarative data-server bindings attached to `registry`.

**Args:**

- `registry`: Target `webcompy.rpc.ProcedureRegistry`.

**Returns:** Tuple of `DeclarativeBinding` descriptors registered on `registry`.

### get_server_cache_store

```python
def get_server_cache_store() -> ServerCacheStore | None
```

Key: `webcompy_server.data.connection:get_server_cache_store` · Exports: `from webcompy_server.data import get_server_cache_store`

Resolve the active `ServerCacheStore` from DI, or `None` if absent.

**Returns:** The provisioned `ServerCacheStore`, or `None` outside a `DataServerPlugin` scope.

### GLOBAL_PRINCIPAL_KEY

```python
GLOBAL_PRINCIPAL_KEY: Final[str] = '__global__'
```

Key: `webcompy_server.data.cache:GLOBAL_PRINCIPAL_KEY` · Exports: `from webcompy_server.data import GLOBAL_PRINCIPAL_KEY`

Synthetic principal key used exclusively for explicitly `cache_scope="global"` entries.

### inject_connection

```python
def inject_connection(name: str = 'default') -> BaseConnection[Any]
```

Key: `webcompy_server.data.connection:inject_connection` · Exports: `from webcompy_server.data import inject_connection`

Resolve a named `BaseConnection` from the active server or request DI scope.

**Args:**

- `name`: Logical connection name configured on `DataServerPlugin`. Defaults to `"default"`.

**Returns:** The registered `BaseConnection` instance.

**Raises:**

- `ConnectionConfigError`: If no `DataServerPlugin` connections are provisioned in the active DI scope or `name` is not registered.

### InMemoryServerCacheBackend

```python
class InMemoryServerCacheBackend:
    def __init__(self, *, max_entries: int = 1024) -> None
```

Key: `webcompy_server.data.cache:InMemoryServerCacheBackend` · Exports: `from webcompy_server.data import InMemoryServerCacheBackend`

Bounded LRU + TTL in-memory implementation of `ServerCacheBackend`.

**Args:**

- `max_entries`: Maximum number of cached entries retained before LRU eviction. Defaults to `1024`.

**Raises:**

- `ValueError`: If `max_entries` is not a positive integer.

#### Members

**`clear`** (method)

```python
def clear(self) -> None
```

Remove all cached entries from memory.

**`get`** (method)

```python
def get(self, key: ServerCacheKey, *, now: float) -> CacheEntry | None
```

Return the cached entry if present and not expired, updating LRU order.

**Args:**

- `key`: Composite `ServerCacheKey`.
- `now`: Current monotonic timestamp.

**Returns:** Valid `CacheEntry` or `None`.

**`invalidate`** (method)

```python
def invalidate(
    self,
    *,
    tags: Iterable[str] = (),
    contracts: Iterable[str] = (),
    conn_name: str | None = None,
) -> int
```

Evict entries matching `tags`, `contracts`, or `conn_name`.

**Args:**

- `tags`: Invalidation tag names to match.
- `contracts`: Contract names to match.
- `conn_name`: Optional connection name filter.

**Returns:** Count of removed cache entries.

**`set`** (method)

```python
def set(self, key: ServerCacheKey, entry: CacheEntry) -> None
```

Insert or update `key` and evict least-recently-used entries if over capacity.

**Args:**

- `key`: Composite `ServerCacheKey`.
- `entry`: Entry to store.

### is_secret_field

```python
def is_secret_field(field_name: str) -> bool
```

Key: `webcompy_server.data.secrets:is_secret_field` · Exports: `from webcompy_server.data import is_secret_field`

Return whether `field_name` classifies as a secret configuration field.

**Args:**

- `field_name`: Configuration field name to classify.

**Returns:** `True` when the field holds secret material and should be wrapped in `SecretValue`.

### load_connections_config

```python
def load_connections_config(
    *,
    file_path: str | Path | EllipsisType | None = ...,
    base_dir: str | Path | None = None,
    load_env: bool = True,
    environ: Mapping[str, str] | None = None,
    overrides: Mapping[str, Mapping[str, Any]] | None = None,
    registry: ConnectorRegistry | None = None,
    schemas: Mapping[str, Mapping[str, type[Any]]] | None = None,
) -> ConnectionsConfig
```

Key: `webcompy_server.data.config:load_connections_config` · Exports: `from webcompy_server.data import load_connections_config`

Load and validate connection configurations using 3-tier precedence.

Optional discovery order when `file_path` is omitted (`...`):

1. `WEBCOMPY_CONNECTIONS_FILE` environment variable (empty string disables file loading; nonexistent explicit path raises `ConnectionConfigError`). 2. `./connections.toml` relative to `base_dir` (if absent, starts cleanly in programmatic/env-only mode).

Passing `file_path=None` disables file discovery completely.

Precedence order from highest to lowest:

1. Explicit Python keyword overrides (`overrides`). 2. `WEBCOMPY_CONN_<NAME_UPPER>__<FIELD_UPPER>` flat environment variables (when `load_env=True`). 3. `[connections.<name>]` merged over `[defaults]` in `connections.toml`, falling back to connector schema defaults.

**Args:**

- `file_path`: Explicit TOML file path, `None` to disable file loading, or `...` to auto-discover.
- `base_dir`: Base directory for file discovery and env-relative paths. Defaults to `Path.cwd`.
- `load_env`: Whether to read `WEBCOMPY_CONNECTIONS_FILE` and `WEBCOMPY_CONN_*` environment variables. Defaults to `True`.
- `environ`: Optional environment mapping overriding `os.environ`.
- `overrides`: Optional mapping of connection name to explicit Python keyword overrides (tier 1).
- `registry`: Optional `ConnectorRegistry` used to resolve connector schemas.
- `schemas`: Optional explicit mapping of connector type name to allowed field-type mapping.

**Returns:** A validated `ConnectionsConfig` instance.

**Raises:**

- `ConnectionConfigError`: If TOML parsing fails, an unknown key or invalid connection name is encountered, a required `${ENV}` variable is unset, a type coercion fails, or a `*_file` secret check fails.

### load_secret_file

```python
def load_secret_file(
    path: str | Path,
    *,
    strict_permissions: bool = False,
    preserve_newlines: bool = False,
) -> SecretValue
```

Key: `webcompy_server.data.secrets:load_secret_file` · Exports: `from webcompy_server.data import load_secret_file`

Read a mounted secret file into a `SecretValue` with POSIX permission checks.

On POSIX systems, files readable or writable by group or others (`st_mode & 0o077 != 0`) emit a `SecurityWarning` and warning log by default, or raise `ConnectionConfigError` when `strict_permissions=True`.

**Args:**

- `path`: Filesystem path to the secret file.
- `strict_permissions`: When `True`, reject group- or world-accessible POSIX secret files with `ConnectionConfigError`.
- `preserve_newlines`: When `True`, preserve trailing newlines (for example, PEM-encoded private keys). When `False`, strip trailing `\r` and `\n` characters.

**Returns:** A `SecretValue` wrapping the loaded secret contents.

**Raises:**

- `ConnectionConfigError`: If the file does not exist, cannot be read, or violates `strict_permissions`.

### PresignedUrlProvider

```python
class PresignedUrlProvider(Protocol)
```

Key: `webcompy_server.data.tickets:PresignedUrlProvider` · Exports: `from webcompy_server.data import PresignedUrlProvider`

Protocol for generating short-lived presigned dataset download URLs.

#### Members

**`create_presigned_url`** (method)

```python
def create_presigned_url(
    self,
    object_key: str,
    *,
    ttl_seconds: float = 300.0,
) -> Awaitable[str] | str
```

Generate a presigned download URL for `object_key`.

**Args:**

- `object_key`: Storage object path or stage location.
- `ttl_seconds`: Desired expiration lifetime in seconds.

**Returns:** A presigned URL string (or an awaitable yielding one).

### PrincipalResolver

```python
PrincipalResolver = Callable[[RpcRequestContext], str | None]
```

Key: `webcompy_server.data.cache:PrincipalResolver` · Exports: `from webcompy_server.data import PrincipalResolver`

Callable extracting an authenticated principal identifier from `RpcRequestContext`.

### redact_dsn

```python
def redact_dsn(value: str) -> str
```

Key: `webcompy_server.data.secrets:redact_dsn` · Exports: `from webcompy_server.data import redact_dsn`

Mask embedded passwords inside DSN or URL strings.

**Args:**

- `value`: Arbitrary string or DSN that may contain `scheme://user:pass@host`.

**Returns:** A copy of `value` with URL password segments replaced by `"***"`.

### register_connector

```python
def register_connector(
    type_name: str,
    connector_cls: type[BaseConnection[Any]] | str,
) -> None
```

Key: `webcompy_server.data.registry:register_connector` · Exports: `from webcompy_server.data import register_connector`

Register a custom connector class on the default `ConnectorRegistry`.

**Args:**

- `type_name`: Logical connector type identifier (for example, `"clickhouse"`).
- `connector_cls`: `BaseConnection` subclass or dotted `"module:Class"` path.

### sanitize_error_message

```python
def sanitize_error_message(message: str, secrets: Iterable[SecretValue | str] = ()) -> str
```

Key: `webcompy_server.data.secrets:sanitize_error_message` · Exports: `from webcompy_server.data import sanitize_error_message`

Scrub DSN passwords and known secret strings from an error message.

**Args:**

- `message`: Raw log or exception text.
- `secrets`: Optional iterable of `SecretValue` instances or raw secret strings to redact in addition to DSN passwords.

**Returns:** The sanitized string with credentials masked as `"***"`.

### SecretValue

```python
class SecretValue:
    def __init__(self, value: str | bytes) -> None
```

Key: `webcompy_server.data.secrets:SecretValue` · Exports: `from webcompy_server.data import SecretValue`

Wrapper holding sensitive string or bytes material without accidental exposure.

`str()`, `repr()`, and `format()` always render a masked placeholder, `json.dumps()` raises `TypeError`, and equality comparisons use constant-time digests via `hmac.compare_digest`.

**Args:**

- `value`: Sensitive `str` or `bytes` payload to protect.

**Raises:**

- `TypeError`: If `value` is neither `str` nor `bytes`.

#### Members

**`get_secret_bytes`** (method)

```python
def get_secret_bytes(self) -> bytes
```

Return the underlying secret encoded as UTF-8 bytes.

**Returns:** The unwrapped secret as `bytes`.

**`get_secret_str`** (method)

```python
def get_secret_str(self) -> str
```

Return the underlying secret decoded as UTF-8 text.

**Returns:** The unwrapped secret as a `str`.

**`get_secret_value`** (method)

```python
def get_secret_value(self) -> str | bytes
```

Return the underlying raw secret string or bytes.

**Returns:** The unwrapped secret `str` or `bytes` value.

### SecurityWarning

```python
class SecurityWarning(UserWarning)
```

Key: `webcompy_server.data.secrets:SecurityWarning` · Exports: `from webcompy_server.data import SecurityWarning`

Warning emitted when a mounted secret file has permissive POSIX permissions.

### SERVER_CACHE_STORE_KEY

```python
SERVER_CACHE_STORE_KEY: InjectKey[ServerCacheStore] = InjectKey('webcompy_server.data.cache_store')
```

Key: `webcompy_server.data.connection:SERVER_CACHE_STORE_KEY` · Exports: `from webcompy_server.data import SERVER_CACHE_STORE_KEY`

DI key providing the server-scoped `ServerCacheStore` instance.

### ServerCacheBackend

```python
class ServerCacheBackend(Protocol)
```

Key: `webcompy_server.data.cache:ServerCacheBackend` · Exports: `from webcompy_server.data import ServerCacheBackend`

Pluggable storage backend protocol for `ServerCacheStore`.

#### Members

**`clear`** (method)

```python
def clear(self) -> None
```

Remove all stored cache entries.

**`get`** (method)

```python
def get(self, key: ServerCacheKey, *, now: float) -> CacheEntry | None
```

Retrieve a non-expired entry for `key`, or `None`.

**Args:**

- `key`: Composite `ServerCacheKey`.
- `now`: Current monotonic timestamp.

**Returns:** Matching `CacheEntry` if present and unexpired, else `None`.

**`invalidate`** (method)

```python
def invalidate(
    self,
    *,
    tags: Iterable[str] = (),
    contracts: Iterable[str] = (),
    conn_name: str | None = None,
) -> int
```

Remove entries matching any supplied tag, contract name, or connection.

**Args:**

- `tags`: Invalidation tag names.
- `contracts`: Contract names to evict.
- `conn_name`: Optional connection name filter.

**Returns:** Number of evicted entries.

**`set`** (method)

```python
def set(self, key: ServerCacheKey, entry: CacheEntry) -> None
```

Store `entry` under `key`.

**Args:**

- `key`: Composite `ServerCacheKey`.
- `entry`: Entry to store.

### ServerCacheKey

```python
class ServerCacheKey:
    conn_name: str
    contract_name: str
    principal_key: str
    params_hash: str
```

Key: `webcompy_server.data.cache:ServerCacheKey` · Exports: `from webcompy_server.data import ServerCacheKey`

Composite cache key partitioning server query results by connection, contract, principal, and params.

**Args:**

- `conn_name`: Logical database connection name.
- `contract_name`: `webcompy.data.QueryContract` name.
- `principal_key`: Authenticated principal identifier or `"__global__"`.
- `params_hash`: SHA-256 hex digest of canonicalized query parameters.

**Attributes:**

- `conn_name`: Logical database connection name.
- `contract_name`: Query contract name.
- `principal_key`: Principal partition key.
- `params_hash`: Canonical parameter digest.

### ServerCacheStore

```python
class ServerCacheStore:
    def __init__(
        self,
        *,
        backend: ServerCacheBackend | None = None,
        principal_resolver: PrincipalResolver | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None
```

Key: `webcompy_server.data.cache:ServerCacheStore` · Exports: `from webcompy_server.data import ServerCacheStore`

Fail-closed per-app server query cache with singleflight deduplication.

Enforces strict principal partitioning when `cache_scope == "user"` (the default, and mandatory for `scope="request"`): if no active `RpcRequestContext` or verified non-empty principal key is available, queries bypass the cache entirely instead of sharing an anonymous bucket.

**Args:**

- `backend`: Optional `ServerCacheBackend` implementation. Defaults to `InMemoryServerCacheBackend`.
- `principal_resolver`: Optional callable mapping `RpcRequestContext` to an authenticated principal key string (or `None`).
- `clock`: Optional monotonic clock function returning seconds as `float`.

**Attributes:**

- `principal_resolver`: Configured principal resolver callable, or `None`.

#### Members

**`bind_server_scope`** (method)

```python
def bind_server_scope(self, scope: DIScope | None) -> None
```

Associate the long-lived server `DIScope` used to parent singleflight task scopes.

**Args:**

- `scope`: Application-owned server `webcompy.di.DIScope`, or `None` to detach on shutdown.

**`clear`** (method)

```python
def clear(self) -> None
```

Clear all cached entries and cancel tracked in-flight tasks.

**`get_or_execute`** (async_method)

```python
async def get_or_execute(
    self,
    conn: BaseConnection[Any],
    contract: QueryContract[Any, R],
    params: Any,
    fetcher: Callable[[], Awaitable[R]],
    *,
    ttl: float | None = None,
    cache_scope: CacheScope | None = None,
    extra_tags: Sequence[str] = (),
) -> R
```

Return a cached query result or execute `fetcher` with singleflight deduplication.

**Args:**

- `conn`: Active `BaseConnection` executing the query.
- `contract`: `webcompy.data.QueryContract` being executed.
- `params`: Decoded query parameter object.
- `fetcher`: Zero-argument async callable executing the underlying query.
- `ttl`: Optional per-query TTL override in seconds.
- `cache_scope`: Optional per-query cache scope override.
- `extra_tags`: Optional additional invalidation tags.

**Returns:** The cached or freshly computed query result.

**Raises:**

- `ConnectionConfigError`: If `cache_scope="global"` is requested on a connection requiring user-scoped caching.

**`invalidate`** (method)

```python
def invalidate(
    self,
    *,
    tags: Iterable[str] = (),
    contracts: Iterable[str] = (),
    conn_name: str | None = None,
) -> int
```

Invalidate cached entries matching `tags`, `contracts`, or `conn_name`.

**Args:**

- `tags`: Invalidation tag names.
- `contracts`: Contract names to invalidate.
- `conn_name`: Optional connection name filter.

**Returns:** Number of invalidated entries.

**`principal_resolver`** (property)

```python
@property
def principal_resolver(self) -> PrincipalResolver | None
```

Return the configured principal resolver callable, if any.

## PEP 249 DBAPIConnection & AsyncClientConnection Adapters

### AsyncClientConnection

```python
class AsyncClientConnection(BaseConnection[TClient], Generic[TClient]):
    def __init__(
        self,
        open_fn: AsyncOpenFn[TClient],
        *,
        name: str = 'default',
        close_fn: AsyncCloseFn[TClient] | None = None,
        healthcheck_fn: AsyncHealthcheckFn[TClient] | None = None,
        request_scope_fn: AsyncRequestScopeFn[TClient] | None = None,
        scope: ConnectionScope = 'singleton',
        default_ttl: float = 0.0,
        cache_scope: CacheScope = 'user',
        timeout_seconds: float = 30.0,
        strict_permissions: bool = False,
    ) -> None
```

Key: `webcompy_server.data.async_client:AsyncClientConnection` · Exports: `from webcompy_server.data import AsyncClientConnection`

Generic `BaseConnection` wrapper for async-native database and HTTP clients.

Integrates libraries such as `SQLAlchemy AsyncEngine`, `asyncpg`, `psycopg.AsyncConnection`, or `httpx.AsyncClient` (for Cloudflare D1 or internal REST services) into `DataServerPlugin` without adding third-party dependencies to `webcompy-server`. Bound handlers receive `(client, params)` directly and automatically inherit `ServerCacheStore`, timeout enforcement, `AsyncExitStack` teardown, and credential-safe error sanitization.

See https://webcompy.net/llms.txt for LLM-readable data-server docs.

**Args:**

- `open_fn`: Sync or async callable creating and returning the underlying client/pool during `on_startup` (or lazily on first use).
- `name`: Logical connection name. Defaults to `"default"`.
- `close_fn`: Optional sync or async callable disposing the client during `on_shutdown`.
- `healthcheck_fn`: Optional sync or async callable checking client health.
- `request_scope_fn`: Optional async hook `(client, req_ctx, exit_stack) -> scoped_client` invoked once per request `AsyncExitStack` to open per-request sessions, transactions, or RLS contexts and register cleanup on `exit_stack`.
- `scope`: Connection lifecycle scope (`"singleton"` or `"request"`). When `request_scope_fn` is used for per-user isolation (such as RLS), set `scope="request"` to forbid `cache_scope="global"`.
- `default_ttl`: Default query cache TTL in seconds. Defaults to `0.0`.
- `cache_scope`: Default query cache scope. Defaults to `"user"`.
- `timeout_seconds`: Per-call timeout in seconds. Defaults to `30.0`.
- `strict_permissions`: Strict POSIX secret-file permission flag.

**Attributes:**

- `client`: Initialized base async client handle (available after `open`).

**Raises:**

- `ConnectionConfigError`: If `open_fn` is not callable or base connection invariants fail.

#### Members

**`acquire_client`** (async_method)

```python
async def acquire_client(self) -> TClient
```

Return the base async client or invoke `request_scope_fn` bound to `AsyncExitStack`.

**Returns:** The singleton or per-request scoped `TClient` handle.

**`client`** (property)

```python
@property
def client(self) -> TClient
```

Return the initialized base async client.

**Returns:** The opened `TClient` instance.

**Raises:**

- `ConnectionConfigError`: If the connection has not been opened yet.

**`close`** (async_method)

```python
async def close(self) -> None
```

Dispose the wrapped async client via `close_fn` if configured.

**`healthcheck`** (async_method)

```python
async def healthcheck(self) -> bool
```

Verify client health via `healthcheck_fn` (or return `True` when unset).

**Returns:** `True` when the client is healthy.

**`open`** (async_method)

```python
async def open(self) -> None
```

Initialize the wrapped async client via `open_fn`.

**`uses_request_exit_stack`** (property)

```python
@property
def uses_request_exit_stack(self) -> bool
```

Return `True` when `scope="request"` or `request_scope_fn` is configured.

### AsyncCloseFn

```python
AsyncCloseFn = Callable[[TClient], Awaitable[None] | None]
```

Key: `webcompy_server.data.async_client:AsyncCloseFn` · Exports: `from webcompy_server.data import AsyncCloseFn`

Optional callable closing an async-native database or HTTP client.

### AsyncHealthcheckFn

```python
AsyncHealthcheckFn = Callable[[TClient], Awaitable[bool] | bool]
```

Key: `webcompy_server.data.async_client:AsyncHealthcheckFn` · Exports: `from webcompy_server.data import AsyncHealthcheckFn`

Optional callable verifying health of an async-native client.

### AsyncOpenFn

```python
AsyncOpenFn = Callable[[], Awaitable[TClient] | TClient]
```

Key: `webcompy_server.data.async_client:AsyncOpenFn` · Exports: `from webcompy_server.data import AsyncOpenFn`

Callable initializing an async-native database or HTTP client.

### AsyncRequestScopeFn

```python
AsyncRequestScopeFn = ...
```

Key: `webcompy_server.data.async_client:AsyncRequestScopeFn` · Exports: `from webcompy_server.data import AsyncRequestScopeFn`

Optional async hook deriving a per-request client/session and registering cleanup on `AsyncExitStack`.

### DBAPIBorrow

```python
DBAPIBorrow = Callable[[], AbstractContextManager[DBAPIConnectionProto]]
```

Key: `webcompy_server.data.dbapi:DBAPIBorrow` · Exports: `from webcompy_server.data import DBAPIBorrow`

Callable returning a context manager that checks out a PEP 249 connection from an external pool.

### DBAPIConnection

```python
class DBAPIConnection(BaseConnection[DBAPIConnectionProto]):
    def __init__(
        self,
        *,
        name: str = 'default',
        factory: DBAPIFactory | None = None,
        borrow: DBAPIBorrow | None = None,
        max_workers: int = 4,
        chunk_size: int = 1000,
        scope: ConnectionScope = 'singleton',
        default_ttl: float = 0.0,
        cache_scope: CacheScope = 'user',
        timeout_seconds: float = 30.0,
        strict_permissions: bool = False,
    ) -> None
```

Key: `webcompy_server.data.dbapi:DBAPIConnection` · Exports: `from webcompy_server.data import DBAPIConnection`

Universal off-loop PEP 249 (DB-API 2.0) database adapter with zero driver dependencies.

Executes synchronous PEP 249 drivers (such as `sqlite3`, `duckdb`, `psycopg`, `PyMySQL`, `snowflake-connector-python`, `oracledb`, or ADBC) inside a dedicated bounded `concurrent.futures.ThreadPoolExecutor` so blocking calls never stall the ASGI event loop. SQL strings and parameters pass through verbatim without rewriting driver-native `paramstyle`. When a contract declares `webcompy.data.ArrowTableBytes` and the cursor exposes Arrow methods (`fetch_arrow_table`, `fetch_arrow_all`, `fetch_record_batch`, `fetch_arrow_batches`), extracts Arrow IPC bytes directly via a lazy `pyarrow` import.

See https://webcompy.net/llms.txt for LLM-readable data-server docs.

**Args:**

- `name`: Logical connection name. Defaults to `"default"`.
- `factory`: Callable returning a new PEP 249 connection. Under `scope="request"`, may accept one `RpcRequestContext` argument. Mutually exclusive with `borrow`.
- `borrow`: Callable returning a context manager that checks out a PEP 249 connection from an external pool (for example, `psycopg_pool.ConnectionPool.connection`). Mutually exclusive with `factory`.
- `max_workers`: Maximum worker threads in the dedicated executor pool. Defaults to `4`.
- `chunk_size`: Default batch size for streaming queries. Defaults to `1000`.
- `scope`: Connection lifecycle scope (`"singleton"` or `"request"`).
- `default_ttl`: Default query cache TTL in seconds. Defaults to `0.0`.
- `cache_scope`: Default query cache scope. Defaults to `"user"`.
- `timeout_seconds`: Per-call timeout in seconds. Defaults to `30.0`.
- `strict_permissions`: Strict POSIX secret-file permission flag.

**Raises:**

- `ConnectionConfigError`: If neither or both of `factory` and `borrow` are provided, or if `max_workers` / `chunk_size` is non-positive.

#### Members

**`close`** (async_method)

```python
async def close(self) -> None
```

Drain worker threads before closing any managed singleton connection.

**`execute_mutation_sql`** (async_method)

```python
async def execute_mutation_sql(
    self,
    sql: str,
    params: Mapping[str, Any],
    result_type: Any,
    *,
    row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
    **kwargs: Any,
) -> Any
```

Execute a SQL mutation off-loop, committing on success and rolling back on error.

**Args:**

- `sql`: Driver-native SQL mutation string passed unmodified to `cursor.execute`.
- `params`: Parameter mapping passed unmodified to `cursor.execute`.
- `result_type`: Declared contract result type.
- `row_factory`: Optional custom mapper transforming `(columns, rows)`.
- `**kwargs`: Unused additional options.

**Returns:** Mutation result coerced to `result_type` (or `rowcount` for `int`).

**`execute_query_sql`** (async_method)

```python
async def execute_query_sql(
    self,
    sql: str,
    params: Mapping[str, Any],
    result_type: Any,
    *,
    row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
    **kwargs: Any,
) -> Any
```

Execute a read-only SQL query off-loop with transparent SQL/parameter passthrough.

**Args:**

- `sql`: Driver-native SQL query string passed unmodified to `cursor.execute`.
- `params`: Parameter mapping passed unmodified to `cursor.execute`.
- `result_type`: Declared contract result type.
- `row_factory`: Optional custom mapper transforming `(columns, rows)`.
- `**kwargs`: Unused additional options.

**Returns:** Query result matching `result_type` (including duck-typed `webcompy.data.ArrowTableBytes` when supported by the cursor).

**`healthcheck`** (async_method)

```python
async def healthcheck(self) -> bool
```

Execute `SELECT 1` off-loop to verify database reachability.

**Returns:** `True` when `SELECT 1` succeeds (or when a context-dependent request factory cannot be instantiated outside a request).

**`open`** (async_method)

```python
async def open(self) -> None
```

Initialize the thread-pool executor and singleton factory connection.

**`stream_query_sql`** (async_method)

```python
async def stream_query_sql(
    self,
    sql: str,
    params: Mapping[str, Any],
    chunk_type: Any,
    *,
    chunk_size: int | None = None,
    **kwargs: Any,
) -> AsyncIterator[Any]
```

Stream PEP 249 query results off-loop via duck-typed Arrow batches or `fetchmany`.

**Args:**

- `sql`: Driver-native SQL query string passed unmodified to `cursor.execute`.
- `params`: Parameter mapping passed unmodified to `cursor.execute`.
- `chunk_type`: Declared contract chunk type.
- `chunk_size`: Maximum rows per yielded chunk. Defaults to the connection's `chunk_size`.
- `**kwargs`: Unused additional options.

**Yields:** Any: Streamed `webcompy.data.ArrowTableBytes` batches or chunks coerced to `chunk_type`.

**`uses_request_exit_stack`** (property)

```python
@property
def uses_request_exit_stack(self) -> bool
```

Return `True` when `scope="request"` or `borrow` is configured.

### DBAPIConnectionProto

```python
class DBAPIConnectionProto(Protocol)
```

Key: `webcompy_server.data.dbapi:DBAPIConnectionProto` · Exports: `from webcompy_server.data import DBAPIConnectionProto`

Structural PEP 249 (DB-API 2.0) connection protocol requiring zero third-party imports.

#### Members

**`close`** (method)

```python
def close(self) -> Any
```

Close the database connection.

**`commit`** (method)

```python
def commit(self) -> Any
```

Commit any pending transaction to the database.

**`cursor`** (method)

```python
def cursor(self) -> DBAPICursorProto
```

Return a new PEP 249 cursor bound to this connection.

**`rollback`** (method)

```python
def rollback(self) -> Any
```

Roll back any pending transaction.

### DBAPICursorProto

```python
class DBAPICursorProto(Protocol)
```

Key: `webcompy_server.data.dbapi:DBAPICursorProto` · Exports: `from webcompy_server.data import DBAPICursorProto`

Structural PEP 249 (DB-API 2.0) cursor protocol requiring zero third-party imports.

#### Members

**`close`** (method)

```python
def close(self) -> Any
```

Close the cursor immediately.

**`description`** (property)

```python
@property
def description(self) -> Sequence[Sequence[Any]] | None
```

Column metadata sequence for the active result set, or `None`.

**`execute`** (method)

```python
def execute(self, operation: str, parameters: Any = ...) -> Any
```

Execute a database statement with optional driver-native parameters.

**Args:**

- `operation`: SQL statement string.
- `parameters`: Optional driver-native parameter sequence or mapping.

**Returns:** Driver-specific cursor or execution result.

**`fetchall`** (method)

```python
def fetchall(self) -> Sequence[Sequence[Any]]
```

Fetch all remaining rows of the query result set.

**`fetchmany`** (method)

```python
def fetchmany(self, size: int = ...) -> Sequence[Sequence[Any]]
```

Fetch the next set of rows of the query result set.

**Args:**

- `size`: Maximum number of rows to fetch.

**Returns:** Sequence of fetched rows.

**`fetchone`** (method)

```python
def fetchone(self) -> Sequence[Any] | None
```

Fetch the next row of the query result set, or `None`.

**`rowcount`** (property)

```python
@property
def rowcount(self) -> int
```

Number of rows affected or returned by the last operation.

### DBAPIFactory

```python
DBAPIFactory = ...
```

Key: `webcompy_server.data.dbapi:DBAPIFactory` · Exports: `from webcompy_server.data import DBAPIFactory`

Factory callable creating a PEP 249 connection (optionally receiving `RpcRequestContext`).

### SQLiteConnection

```python
class SQLiteConnection(DBAPIConnection):
    def __init__(
        self,
        *,
        name: str = 'default',
        path: str = ':memory:',
        read_only: bool = False,
        pragmas: Mapping[str, Any] | None = None,
        schema_sql: str = '',
        max_workers: int = 1,
        chunk_size: int = 500,
        scope: ConnectionScope = 'singleton',
        default_ttl: float = 0.0,
        cache_scope: CacheScope = 'user',
        timeout_seconds: float = 30.0,
        strict_permissions: bool = False,
    ) -> None
```

Key: `webcompy_server.data.dbapi:SQLiteConnection` · Exports: `from webcompy_server.data import SQLiteConnection`

Thin stdlib `sqlite3` preset of `DBAPIConnection` (`type = "sqlite"`).

**Args:**

- `name`: Logical connection name. Defaults to `"default"`.
- `path`: SQLite database file path or `":memory:"` (default).
- `read_only`: When `True`, opens file-backed SQLite databases in read-only URI mode and sets `PRAGMA query_only = ON`.
- `pragmas`: Optional mapping of validated SQLite `PRAGMA` settings.
- `schema_sql`: Optional SQL DDL/seed script applied when opening the connection.
- `max_workers`: Maximum worker threads. Defaults to `1`.
- `chunk_size`: Default streaming chunk size. Defaults to `500`.
- `scope`: Connection lifecycle scope. Defaults to `"singleton"`.
- `default_ttl`: Default query cache TTL in seconds. Defaults to `0.0`.
- `cache_scope`: Default query cache scope. Defaults to `"user"`.
- `timeout_seconds`: Per-call timeout in seconds. Defaults to `30.0`.
- `strict_permissions`: Strict POSIX secret-file permission flag.

**Attributes:**

- `path`: Configured SQLite database file path or `":memory:"`.
- `read_only`: Whether the database is opened in read-only mode.
- `pragmas`: Validated mapping of SQLite `PRAGMA` settings.

## Data Testing Harnesses & Server Doubles

### build_seed_bytes

```python
def build_seed_bytes(
    schema_sql: str,
    seed_fn: Callable[[sqlite3.Connection], None] | None = None,
) -> bytes
```

Key: `webcompy.data.testing:build_seed_bytes` · Exports: `from webcompy.data.testing import build_seed_bytes`

Pre-build a binary SQLite 3 seed image in memory for sub-millisecond test resets.

Imports `sqlite3` lazily inside the function body.

**Args:**

- `schema_sql`: SQL DDL script initializing tables and indexes.
- `seed_fn`: Optional callable receiving the open `sqlite3.Connection` to insert baseline fixture rows.

**Returns:** Raw SQLite 3 database bytes suitable for `SqliteTestHarness`.

### create_test_data_plugin

```python
def create_test_data_plugin(
    *,
    connections: Mapping[str, BaseConnection[Any] | Mapping[str, Any]] | None = None,
    file_path: str | None = None,
    load_env: bool = False,
    environ: Mapping[str, str] | None = None,
    registry: ConnectorRegistry | None = None,
    rpc_registries: Sequence[ProcedureRegistry] = (),
    principal_resolver: PrincipalResolver | None = None,
    cache_backend: ServerCacheBackend | None = None,
    verify_on_startup: bool = False,
) -> DataServerPlugin
```

Key: `webcompy_server.data.testing:create_test_data_plugin` · Exports: `from webcompy_server.data.testing import create_test_data_plugin`

Create a host-isolated `DataServerPlugin` for Layer 1 and Layer 2 tests.

Defaults to `file_path=None` and `load_env=False` so unit and ASGI tests never read developer workstation `connections.toml` files or ambient `WEBCOMPY_CONN_*` environment variables.

**Args:**

- `connections`: Mapping of connection names to test doubles or options.
- `file_path`: Optional TOML file path override. Defaults to `None`.
- `load_env`: Whether to load environment variables. Defaults to `False`.
- `environ`: Optional synthetic environment mapping.
- `registry`: Optional isolated `ConnectorRegistry`.
- `rpc_registries`: Optional RPC registries to validate on startup.
- `principal_resolver`: Optional principal resolver callable.
- `cache_backend`: Optional custom cache backend.
- `verify_on_startup`: Whether to run startup healthchecks.

**Returns:** Configured `DataServerPlugin` isolated from host state.

### FakeConnection

```python
class FakeConnection(BaseConnection['FakeConnection']):
    def __init__(
        self,
        *,
        name: str = 'default',
        scope: ConnectionScope = 'singleton',
        default_ttl: float = 0.0,
        cache_scope: CacheScope = 'user',
        timeout_seconds: float = 30.0,
        query_results: Mapping[str, Any] | None = None,
        mutation_results: Mapping[str, Any] | None = None,
        stream_results: Mapping[str, Any] | None = None,
        healthy: bool = True,
    ) -> None
```

Key: `webcompy_server.data.testing:FakeConnection` · Exports: `from webcompy_server.data.testing import FakeConnection`

In-memory scriptable `BaseConnection` double for Layer 1 unit tests.

Records all executed queries, mutations, streams, parameters, and active `webcompy.rpc.RpcRequestContext` headers without requiring any SQL engine or external database.

**Args:**

- `name`: Logical connection name. Defaults to `"default"`.
- `scope`: Connection lifecycle scope. Defaults to `"singleton"`.
- `default_ttl`: Default cache TTL in seconds. Defaults to `0.0`.
- `cache_scope`: Default cache scope. Defaults to `"user"`.
- `timeout_seconds`: Per-call timeout in seconds. Defaults to `30.0`.
- `query_results`: Optional mapping of SQL string to scripted result or callable `(params) -> result`.
- `mutation_results`: Optional mapping of SQL string to scripted result or callable `(params) -> result`.
- `stream_results`: Optional mapping of SQL string to scripted iterable of chunks or callable `(params) -> iterable`.
- `healthy`: Value returned by `healthcheck`. Defaults to `True`.

**Attributes:**

- `calls`: List of `RecordedCall` objects recorded by this double.
- `opened`: Number of times `open` was awaited.
- `closed`: Number of times `close` was awaited.
- `request_opens`: Number of request-scoped client leases opened.
- `request_closes`: Number of request-scoped client leases closed.

#### Members

**`close`** (async_method)

```python
async def close(self) -> None
```

Record close call.

**`execute_mutation_sql`** (async_method)

```python
async def execute_mutation_sql(
    self,
    sql: str,
    params: Mapping[str, Any],
    result_type: Any,
    *,
    row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
    **kwargs: Any,
) -> Any
```

Record a mutation call and return its scripted result.

**Args:**

- `sql`: SQL string executed.
- `params`: Named parameter mapping.
- `result_type`: Declared contract result type.
- `row_factory`: Unused optional mapper.
- `**kwargs`: Unused connector options.

**Returns:** Scripted result value.

**Raises:**

- `KeyError`: If no scripted response exists for `sql`.

**`execute_query_sql`** (async_method)

```python
async def execute_query_sql(
    self,
    sql: str,
    params: Mapping[str, Any],
    result_type: Any,
    *,
    row_factory: Callable[[Sequence[str], Sequence[Sequence[Any]]], Any] | None = None,
    **kwargs: Any,
) -> Any
```

Record a query call and return its scripted result.

**Args:**

- `sql`: SQL string executed.
- `params`: Named parameter mapping.
- `result_type`: Declared contract result type.
- `row_factory`: Unused optional mapper.
- `**kwargs`: Unused connector options.

**Returns:** Scripted result value.

**Raises:**

- `KeyError`: If no scripted response exists for `sql`.

**`healthcheck`** (async_method)

```python
async def healthcheck(self) -> bool
```

Return configured health status.

**Returns:** Boolean healthcheck result.

**`open`** (async_method)

```python
async def open(self) -> None
```

Record singleton open call.

**`stream_query_sql`** (async_method)

```python
async def stream_query_sql(
    self,
    sql: str,
    params: Mapping[str, Any],
    chunk_type: Any,
    *,
    chunk_size: int | None = None,
    **kwargs: Any,
) -> AsyncIterator[Any]
```

Record a streaming query call and yield scripted chunks.

**Args:**

- `sql`: SQL string executed.
- `params`: Named parameter mapping.
- `chunk_type`: Declared contract chunk type.
- `chunk_size`: Unused optional chunk size.
- `**kwargs`: Unused connector options.

**Yields:** Any: Scripted stream chunks.

**Raises:**

- `KeyError`: If no scripted stream exists for `sql`.

**`when_mutation`** (method)

```python
def when_mutation(self, sql: str, result: Any) -> None
```

Script the return value or callable for a SQL mutation string.

**Args:**

- `sql`: Exact SQL mutation string to match.
- `result`: Return value or callable `(params) -> result`.

**`when_query`** (method)

```python
def when_query(self, sql: str, result: Any) -> None
```

Script the return value or callable for a SQL query string.

**Args:**

- `sql`: Exact SQL query string to match.
- `result`: Return value or callable `(params) -> result`.

**`when_stream`** (method)

```python
def when_stream(self, sql: str, chunks: Any) -> None
```

Script streamed chunks or a callable for a streaming SQL string.

**Args:**

- `sql`: Exact SQL query string to match.
- `chunks`: Sequence/iterable of chunks or callable `(params) -> iterable`.

### FakeQueryClient

```python
class FakeQueryClient(DataSource):
    def __init__(self, *, name: str = 'default') -> None
```

Key: `webcompy.data.testing:FakeQueryClient` · Exports: `from webcompy.data.testing import FakeDataSource`, `from webcompy.data.testing import FakeQueryClient`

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

### InMemorySQLiteConnection

```python
class InMemorySQLiteConnection(SQLiteConnection):
    def __init__(
        self,
        *,
        name: str = 'default',
        schema_sql: str = '',
        pragmas: Mapping[str, Any] | None = None,
        scope: ConnectionScope = 'singleton',
        default_ttl: float = 0.0,
        cache_scope: CacheScope = 'user',
        timeout_seconds: float = 30.0,
    ) -> None
```

Key: `webcompy_server.data.testing:InMemorySQLiteConnection` · Exports: `from webcompy_server.data.testing import InMemorySQLiteConnection`

In-memory preset of `SQLiteConnection` for Layer 1 and Layer 2 server tests.

**Args:**

- `name`: Logical connection name. Defaults to `"default"`.
- `schema_sql`: Optional SQL DDL/seed script executed on `open`.
- `pragmas`: Optional validated SQLite pragmas.
- `scope`: Connection lifecycle scope. Defaults to `"singleton"`.
- `default_ttl`: Default query cache TTL in seconds. Defaults to `0.0`.
- `cache_scope`: Default cache scope. Defaults to `"user"`.
- `timeout_seconds`: Per-call timeout in seconds. Defaults to `30.0`.

### testing.RecordedCall

```python
class RecordedCall:
    kind: Literal['query', 'mutation', 'stream']
    contract_name: str
    params: Any
```

Key: `webcompy.data.testing:RecordedCall` · Exports: `from webcompy.data.testing import RecordedCall`

Record of one contract invocation observed by `FakeQueryClient`.

**Args:**

- `kind`: Call type (`"query"`, `"mutation"`, or `"stream"`).
- `contract_name`: Name of the executed contract.
- `params`: Parameter dataclass instance supplied by the caller.

**Attributes:**

- `kind`: Call type.
- `contract_name`: Contract name.
- `params`: Supplied parameter instance.

### testing.RecordedCall

```python
class RecordedCall:
    kind: str
    sql: str
    params: dict[str, Any]
    headers: dict[str, str]
```

Key: `webcompy_server.data.testing:RecordedCall` · Exports: `from webcompy_server.data.testing import RecordedCall`

Recorded invocation captured by `FakeConnection`.

**Args:**

- `kind`: Operation kind (`"query"`, `"mutation"`, or `"stream"`).
- `sql`: SQL string executed (or `""` when invoked via callable handler).
- `params`: Parameter mapping captured for the call.
- `headers`: Snapshot of active `webcompy.rpc.RpcRequestContext` headers, if available.

**Attributes:**

- `kind`: Operation kind literal.
- `sql`: SQL string executed.
- `params`: Parameter mapping captured for the call.
- `headers`: Snapshot of active request headers.

### SqliteTestHarness

```python
class SqliteTestHarness:
    def __init__(
        self,
        target: WorkerDataSource | SqliteWorkerConnection,
        seed_bytes: bytes,
    ) -> None
```

Key: `webcompy.data.testing:SqliteTestHarness` · Exports: `from webcompy.data.testing import SqliteTestHarness`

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
- Concept guides: [Data Contracts & SWR Cache](/documents/advanced/data-contracts-and-cache), [Local SQLite Worker & Table Sync](/documents/advanced/local-sqlite-and-sync), [Database Connections](/documents/server/database-connections), [Deployment Templates](/documents/server/deployment-templates), [Local SQLite & Parallel Analytics](/documents/examples/local-sqlite-analytics), [RPC Contracts](/documents/advanced/rpc-contracts), and [Testing](/documents/server/testing).
<!-- author:end:see-also -->
