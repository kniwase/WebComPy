---
title: Data Contracts & SWR Cache
description: Declare typed QueryContract, MutationContract, and StreamingQueryContract schemas, transport Arrow/Parquet bytes over WCPB v1, decouple transports with DataSource DI, and enable L1/L2 SWR caching with IndexedDB persistence.
---

# Data Contracts & SWR Cache

`webcompy.data` (built into `webcompy`, lazily loaded via PEP 562) gives WebComPy applications a contract-first, transport-agnostic data layer. Instead of scattering raw `HttpClient` URLs or raw SQL strings across UI components, you declare typed `QueryContract`, `MutationContract`, and `StreamingQueryContract` objects once in a pure-Python module, resolve transports through `DataSource` dependency injection (`ServerDataSource` or `WorkerDataSource`), and subscribe components with `use_query()`, `use_mutation()`, and `use_streaming_query()` backed by per-context L1 SWR caching and optional L2 IndexedDB persistence.

## When to use

- **Shared typed schemas across server, worker, and UI** — declare contracts once in pure Python without importing `sqlite3`, `pyarrow`, or server database drivers into the browser bundle.
- **Transport-agnostic screens** — write a component once against `use_query()` / `use_mutation()` and switch between `ServerDataSource` (production server), `WorkerDataSource` (Local-First SQLite worker), or `FakeQueryClient` (unit tests) via DI.
- **SWR caching & offline reload hydration** — deduplicate concurrent requests (singleflight), revalidate stale data in the background, invalidate by tags on mutations, and persist `persist=True` payloads across reloads in `IndexedDBPort`.
- **Zero-Base64 columnar payloads** — transport `ArrowTableBytes`, `ParquetBytes`, or object-storage `DatasetTicket` descriptors over `WCPB` v1 binary RPC and Web Worker `Transferable` channels.

## Setup

Use `webcompy.data` (built into `webcompy`) and `webcompy_server.data` (built into `webcompy-server` on CPython servers) and keep contract modules strictly pure-Python (`webcompy.data` + `dataclasses` + stdlib):

```python
# my_app/contracts.py — safe for browser, Web Worker, and CPython server
from dataclasses import dataclass

from webcompy.data import (
    ArrowTableBytes,
    MutationContract,
    QueryContract,
    StreamingQueryContract,
)


@dataclass(frozen=True)
class OrderFilter:
    region: str = "all"


@dataclass(frozen=True)
class OrderRow:
    id: int
    region: str
    amount_cents: int


@dataclass(frozen=True)
class OrderList:
    items: list[OrderRow]


@dataclass(frozen=True)
class CreateOrderParams:
    region: str
    amount_cents: int


@dataclass(frozen=True)
class CreateOrderAck:
    id: int


list_orders = QueryContract(
    "orders.list",
    OrderFilter,
    OrderList,
    stale_time=15.0,
    gc_time=300.0,
    tags=("orders",),
    persist=True,
)

create_order = MutationContract(
    "orders.create",
    CreateOrderParams,
    CreateOrderAck,
    invalidates_tags=("orders",),
)

stream_metrics = StreamingQueryContract(
    "orders.stream_metrics",
    OrderFilter,
    ArrowTableBytes,
    tags=("orders",),
)
```

Register your `DataSource` (and optional L2 `IndexedDBCachePersistence`) on the application at startup so every `RenderContext` receives isolated DI instances with zero module-level globals:

```python
# my_app/app.py
from webcompy.app import WebComPyApp
from webcompy.data import (
    IndexedDBCachePersistence,
    ServerDataSource,
    provide_cache_persistence,
    provide_data_source,
)

app = WebComPyApp(root_component=Root)
provide_data_source(ServerDataSource(transport="http"), app=app)
provide_cache_persistence(IndexedDBCachePersistence(prefix="my-app-cache:", max_entries=256), app=app)
```

## Recipes

### 1. Subscribe with `use_query()` and mutate with `use_mutation()`

`use_query()` accepts static parameters, a `Signal` / `Computed`, or a zero-argument callable, automatically re-running when reactive parameters or `enabled` change and cleaning up subscriptions on unmount:

```python
from webcompy.components import ComponentContext, define_component
from webcompy.elements import button, div, p
from webcompy.reactive_view import reactive_view
from webcompy.signal import use_state
from webcompy.data import use_mutation, use_query

from my_app.contracts import CreateOrderParams, OrderFilter, create_order, list_orders


@define_component()
def OrdersPanel(_: ComponentContext[None]):
    region = use_state(lambda: "jp")
    orders = use_query(list_orders, lambda: OrderFilter(region=region.value))
    creator = use_mutation(create_order)

    async def add_sample(_ev) -> None:
        await creator.mutate(CreateOrderParams(region=region.value, amount_cents=2500))
        # All active queries tagged "orders" revalidate automatically

    with reactive_view:
        return div[
            button(
                type="button",
                on_click=add_sample,
                disabled=creator.is_pending.value,
            )["Add Order"],
            p["Loading orders..."]
            if orders.is_loading.value
            else p[
                f"Rows: {len(orders.data.value.items) if orders.data.value else 0} "
                f"(stale={orders.is_stale.value}, from_cache={orders.from_cache.value})"
            ],
        ]
```

### 2. Multi-source screens (`source="server"` and `source="local"`)

Register multiple named `DataSource` instances on `app` so one screen can read remote server aggregates alongside local Web Worker data:

```python
provide_data_source(ServerDataSource(name="server", transport="http"), name="server", app=app)
provide_data_source(WorkerDataSource(db_worker, name="local", pin=True), name="local", app=app)

# Inside a component:
remote_summary = use_query(server_summary, OrderFilter(), source="server")
local_rows = use_query(local_orders, OrderFilter(), source="local")
```

Calling `provide_data_source(WorkerDataSource(db_worker, pin=True), app=app)` also pins a `RenderContext`-lifetime `shared=True` lease on `_WorkerClientPool` so background worker pools cannot terminate the database worker on idle reclamation. See [Local SQLite Worker & Table Sync](/documents/advanced/local-sqlite-and-sync) for details.

### 3. Stream columnar `ArrowTableBytes`, `ParquetBytes`, and `DatasetTicket`

`ArrowTableBytes` and `ParquetBytes` are pure-Python `@dataclass(frozen=True)` wrappers around raw `bytes`. Over `WCPB` v1 HTTP/WebSocket RPC and Web Worker `MessageChannel`s, their `bytes` fields travel as zero-Base64 binary buffers:

```python
from webcompy.elements import button, div, p
from webcompy.signal import use_computed
from webcompy.data import DatasetTicket, use_streaming_query

from my_app.contracts import OrderFilter, stream_metrics


@define_component()
def StreamMonitor(_: ComponentContext[None]):
    stream = use_streaming_query(stream_metrics, OrderFilter(region="us"))
    total_rows = use_computed(lambda: sum(chunk.row_count or 0 for chunk in stream.chunks))

    return div[
        p[
            use_computed(
                lambda: f"Streamed rows: {total_rows.value} (streaming={stream.is_streaming.value})"
            )
        ],
        button(type="button", on_click=lambda _ev: stream.close())["Stop"],
    ]
```

For multi-hundred-megabyte extracts hosted in S3, R2, GCS, or warehouse stages, return a short-lived `DatasetTicket(url=..., format="parquet", row_count=..., expires_at=...)` from a `QueryContract` (via `build_dataset_ticket()` on the server) and fetch `ticket.url` directly with `HttpClient` / `FetchPort` instead of streaming through an ASGI proxy.

## Behavior notes

- **Reserved contract names**: `QueryContract`, `MutationContract`, and `StreamingQueryContract` reject names beginning with `_webcompy.` or `__wcp_data__.` with `ValueError`, and `webcompy.data` never exposes raw-SQL RPC endpoints.
- **Zero eager `sqlite3` / `pyarrow` imports**: Importing `webcompy.data` imports only `webcompy` and stdlib modules. `ArrowTableBytes.from_pyarrow()` / `.to_pyarrow()` import `pyarrow` lazily inside the method body.
- **Per-`DIScope` L1 `ClientQueryCache`**: Each `RenderContext` / `DIScope` owns an isolated `ClientQueryCache` anchored on the context root (zero module globals). Concurrent identical `(source_name, contract.name, params_key)` calls share a single in-flight future (singleflight).
- **SWR & L2 IndexedDB persistence**: When `IndexedDBCachePersistence` is provided and `contract.persist=True`, cold starts hydrate immediately from `IndexedDBPort` (`from_cache=True`) using schema-driven `from_json` / RPC type-allowlist decoding, then revalidate in the background if stale. `StorageQuotaError` triggers oldest-entry eviction under `prefix` and degrades cleanly to L1-only caching.
- **SSR hydration transfer**: During server rendering with `ServerDataSource`, `use_query()` awaits render-scoped fetches and transfers the initial snapshot via `use_state` inside `<script id="__webcompy_data__">`, avoiding duplicate client fetches at hydration. Note that non-textual `WCPB` binary responses (`application/vnd.webcompy.rpc-frame+bin`) are excluded from `FetchPort` SSR baking.

## Testing

Use `FakeQueryClient` (also exported as `FakeDataSource`) from `webcompy.data.testing` for deterministic Layer 3 `TestRenderer` unit tests without spawning Web Workers or ASGI servers:

```python
from webcompy.di import DIScope
from webcompy.data import provide_data_source
from webcompy.data.testing import FakeQueryClient
from webcompy_testing import TestRenderer, VirtualDOMEvent

from my_app.contracts import CreateOrderAck, OrderList, OrderRow, create_order, list_orders


def test_orders_panel_with_fake_query_client() -> None:
    fake = (
        FakeQueryClient()
        .on_query(list_orders, OrderList(items=[OrderRow(1, "jp", 1200)]))
        .on_mutation(create_order, CreateOrderAck(id=2))
    )
    scope = DIScope()
    with scope:
        provide_data_source(fake)
        with TestRenderer.render(OrdersPanel, parent_scope=scope) as result:
            assert "Rows: 1" in result.to_html()
            assert len(fake.calls) == 1
```

## Pitfalls

- **Passing `DataSource` outside a `DIScope` / without `app=app`**: Calling `provide_data_source(source)` at module top level without `app=app` fails because no active `DIScope` exists. Always pass `app=app` at bootstrap or register inside a component setup / `DIScope` context.
- **Mutating `QueryResult.data` in place**: Treat decoded query results as immutable dataclasses (`@dataclass(frozen=True)`); issue a `MutationContract` or `cache.set_query_data()` / `refetch()` to update state.
- **Using `source_name` collision for isolated subtrees**: `ClientQueryCache` keys entries by `(source_name, contract.name, params_key)`. Shadowing `"default"` in a child subtree changes which `DataSource` executes new fetches, not the cache key namespace; give an independent source a distinct `name` if it needs a separate cache bucket.
- **Returning raw `bytes` in `params` without considering key size**: `canonical_params_key()` hashes binary fields (`bytes`, `bytearray`, `memoryview`) with SHA-256 automatically so large binary parameters never bloat cache keys.

## Next steps

- Run an in-browser Single-Writer SQLite database inside a Pyodide Web Worker in [Local SQLite Worker & Table Sync](/documents/advanced/local-sqlite-and-sync).
- Compare client storage and cross-tab sync mechanisms in [Persistence Patterns](/documents/advanced/persistence-patterns).
- Wire server database connectors (`DBAPIConnection`, `AsyncClientConnection`, `DataServerPlugin`) in [Database Connections](/documents/server/database-connections).
- See a full live browser showcase in [Local SQLite & Parallel Analytics](/documents/examples/local-sqlite-analytics).
- Review underlying RPC contracts and binary framing in [RPC Contracts](/documents/advanced/rpc-contracts) and [Web Workers](/documents/advanced/web-workers).
- Full API: [Data Packages API](/documents/api/data-packages).
