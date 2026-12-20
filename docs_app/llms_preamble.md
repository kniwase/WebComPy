# WebComPy

> WebComPy is a Python frontend framework running entirely in the browser via PyScript/Emscripten with SSR and static site generation (SSG) in standard CPython from a single codebase.

**Core concepts**

- **Dual-environment execution**: The same Python `webcompy` core code renders live DOM nodes in the browser (PyScript/Pyodide) and HTML strings on the server (CPython or server-side Emscripten/Pyodide ASGI), separating active live-client lifecycle detection (`webcompy.utils.is_live_client()`, scoped per `RenderContext` via `RenderContext.is_live_client`) from main-thread PyScript FFI detection (`ENVIRONMENT == "pyscript"`), PyScript Web Workers (`IS_WORKER == True`, `ENVIRONMENT == "other"`), and Emscripten runtime mechanics (`IS_EMSCRIPTEN`, i.e., `platform.system() == "Emscripten"`) while switching ports via dependency injection (`RenderContext`).
- **Reactivity by default**: `Signal`, `Computed`, `ReactiveList`, and `ReactiveDict` track dependencies automatically and update bound DOM text, attributes, lists (`repeat`), and conditional branches (`switch`) without manual DOM orchestration.
- **Light DOM custom elements**: Components are Python functions decorated with `@define_component()` returning virtual element trees with props, slots, lifecycle hooks (`on_before_rendering`, `on_mounted`, `on_before_destroy`), and component-scoped CSS.
- **SSR hydration transfer**: State created inside component setup with `use_state`, `use_computed`, `use_reactive_list`, `use_reactive_dict`, and `use_async_result` (and `HttpClient` / `load_text` results) transfers cleanly from SSR/SSG HTML into the browser without flash or double-fetching.
- **ASGI coexistence**: WebComPy dev/prod servers are standard Starlette ASGI applications that can mount sub-apps (`WebComPyServerConfig.mounts`) or be embedded inside host FastAPI/Starlette applications, alongside typed JSON-RPC (`webcompy.rpc`).
- **Contract-first data layer & Local-First SQLite (`webcompy_data`, `webcompy_data_server`)**: Declare `QueryContract`, `MutationContract`, `StreamingQueryContract`, and zero-Base64 columnar containers (`ArrowTableBytes`, `ParquetBytes`, `DatasetTicket`) once in pure Python, inject transports via `DataSource` DI (`ServerDataSource`, `WorkerDataSource`), subscribe with `use_query` / `use_mutation` / `use_streaming_query` backed by per-context L1 SWR `ClientQueryCache` and L2 `IndexedDBCachePersistence`, and run Single-Writer `SqliteWorkerConnection` inside a PyScript `WebWorker` with `TableSyncSpec` (`replace`/`upsert`) atomic sync. On CPython servers, `webcompy_data_server` wraps any PEP 249 driver (`DBAPIConnection` / `SQLiteConnection`) or async client (`AsyncClientConnection`) through `DataServerPlugin` with optional 3-tier `connections.toml` + `WEBCOMPY_CONN_*` config, `SecretValue` masking, and fail-closed per-user `ServerCacheStore`.

**Important notes**

- Always call `@define_component()` with parentheses; omitting arguments derives the custom-element tag from the function name (`HomePage` -> `<home-page>`), and passing `"custom-tag"` overrides it explicitly.
- Create reactive state via `use_state` / `use_reactive_list` / `use_reactive_dict` inside component setup functions when SSR-to-browser value transfer is needed.
- No JavaScript build step or Node.js bundler is required for WebComPy applications.
- Keep server/build configuration (`WebComPyBuildConfig`, `WebComPyServerConfig`, `StaticRoute`, `ServerPlugin`, `allow_secret_like_files`) in `webcompy_config.py`; keep browser-visible runtime config (`WebComPyAppConfig`) in your app module so server-only code and credential files never enter browser wheels. Use `WebComPyBuildConfig.runtime_mode` (`"pyodide"` default, or `"micropython-worker"` for experimental opt-in MicroPython main-thread rendering paired with a Pyodide App Worker supporting `ThemeManager`, `I18nManager`, `PrePaintStyle`, storage, scroll restoration, `Transition`, `Teleport`, custom elements, `DomNodeRef` layout measurement, clipboard, and `File`/download transfers) or pass `--runtime-mode` on `start`, `generate`, `prebuild`, and `inspect serve`.
- Prefer typed RPC contracts (`Procedure`, `StreamingProcedure`, `Subscription` with optional `scope="connection"` or `partition_key=...` for tenant isolation) bound to `app.rpc` (`ProcedureRegistry`) and called via `RpcHttpClient` / `RpcWsClient` over ad-hoc untyped RPC endpoints; server handlers inspect request headers/cookies/state via `inject(RpcRequestContext)`, emit HTTP headers/cookies via `inject(RpcResponseMeta)`, and register lifecycle cleanup on `inject(contextlib.AsyncExitStack)` (unit-tested browserlessly with `test_rpc_context`). Use `webcompy.worker` (`WebWorker`, `use_worker`, `inject_worker_peer`, `run_worker`) registered via `app.workers.register(...)` (with `entrypoint="<module>:<attr>"` for automatic CLI/SSR/SSG/prebuild bootstrap generation under `/_webcompy-worker/`, `WebWorker.config` layered onto inherited page config by default via `inherit_config=True`, and `WorkerBuildConfig` in `WebComPyBuildConfig.workers` for per-worker `dependencies`, `dependencies_from`, or external `package_path` isolation) for background PyScript Web Worker RPC with zero-copy `bytes`/`bytearray`/`memoryview` transfers and `InProcessWorkerPort` (`register_entrypoint()` / `resolve_entrypoints=True` in `webcompy_testing`) in tests. For boilerplate-free parallel CPU tasks running with the calling app's own packages, use `WorkerPoolExecutor` (`use_worker_executor`, `as_completed`) backed by the automatically emitted built-in `"__webcompy_executor__"` worker.
- For database-backed apps, never expose raw-SQL RPC endpoints from browser clients: bind typed `QueryContract` / `MutationContract` / `StreamingQueryContract` handlers inside `SqliteWorkerConnection` (enforcing `set_authorizer` + `PRAGMA query_only = ON` and `leaf_worker_guard`) or on CPython via `DataServerPlugin` + `DBAPIConnection` / `AsyncClientConnection`. Always register `provide_data_source(WorkerDataSource(db_worker, pin=True), app=app)` on the root app when `WorkerPoolExecutor` tasks access the SQLite worker via `inject_worker_peer(db_worker, shared=True)` so pool scale-down cannot terminate the worker collaterally, and await `await source.flush()` before navigation or shutdown when `durability="debounced"`. Keep `connections.toml`, `.env*`, and key files outside `app_package_path` and `static_files_dir` so the CLI fail-closed secret guard never blocks builds.

**Minimal working example**

```python
from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.elements import DOMEvent, html
from webcompy.signal import use_computed, use_state


@define_component()
def CounterApp(context: ComponentContext[None]):
    count = use_state(lambda: 0)
    doubled = use_computed(lambda: count.value * 2)

    def increment(_ev: DOMEvent) -> None:
        count.value += 1

    return html.DIV(
        {},
        html.H1({}, "Counter"),
        html.P({}, "Count: ", count, " (doubled: ", doubled, ")"),
        html.BUTTON({"@click": increment}, "+1"),
    )


app = WebComPyApp(root_component=CounterApp)
```

Serve locally with `uv run python -m webcompy start --dev`, materialize deployable artifacts once with `uv run python -m webcompy prebuild` (and run `start --prebuilt`), or export static HTML and browser archives (`.zip`/wheels) with `uv run python -m webcompy generate` (browser-only standalone usage calls `app.run()`).

**Essential API cheat sheet**

| Area | Module | Core Public Symbols | Purpose |
|---|---|---|---|
| App & Components | `webcompy.app`, `webcompy.components`, `webcompy.utils` | `WebComPyApp`, `WebComPyAppConfig`, `WorkerAppRenderContext`, `boot_worker_app`, `run_app_worker`, `PluginScript`, `PrePaintStyle`, `pre_paint_vars`, `use_pre_paint_style`, `define_component`, `ComponentContext`, `on_before_rendering`, `on_mounted`, `on_before_destroy`, `is_live_client` | App bootstrap, worker app rendering, live-client detection, config, pre-paint scripts/styles, Light DOM components, lifecycle hooks |
| Reactive State | `webcompy.signal` | `Signal`, `Computed`, `ReactiveList`, `ReactiveDict`, `use_state`, `use_computed`, `use_reactive_list`, `use_reactive_dict`, `use_readonly_signal`, `effect` | Reactive state primitives, setup-scoped transfer state, tracked side effects |
| Elements & Flow | `webcompy.elements` | `html`, `DOMEvent`, `DomNodeRef`, `BoundingClientRect`, `repeat`, `switch`, `Suspense`, `ErrorBoundary`, `ClientOnly`, `Teleport`, `Transition` | Typed HTML builders, layout measurement (`get_bounding_client_rect()`), keyed list reconciliation, async/error/portal/animation boundaries |
| Templates & Assets | `webcompy.template`, `webcompy.resources`, `webcompy.files`, `webcompy.storage` | `render_template`, `load_markdown_document`, `css_text`, `load_text`, `load_bytes`, `LocalFile`, `use_blob_url`, `extract_files`, `matches_accept`, `download_bytes`, `download_text`, `use_local_storage`, `use_session_storage`, `use_indexed_db`, `IndexedDBState`, `get_indexed_db_port`, `StorageQuotaError` | HTML template interpolation, Markdown loading, package resource access, local files, `blob:` URLs, client downloads, and reactive local/session/IndexedDB persistence |
| Routing & DI | `webcompy.router`, `webcompy.di` | `Router`, `SubRouter`, `RouterLink`, `RouterView`, `RouterContext`, `use_router`, `lazy`, `InjectKey`, `provide`, `inject` | History/hash SPA routing, decorator & `SubRouter` composition, lazy routes, scoped dependency injection |
| Async, HTTP & Forms | `webcompy.components`, `webcompy.ajax`, `webcompy.forms` | `use_async_result`, `use_async`, `HttpClient`, `Response`, `from_json`, `Field`, `Form`, `use_field`, `use_form`, `required`, `email` | Async setup data, typed HTTP client, reactive fields and validation |
| Realtime & RPC | `webcompy.realtime`, `webcompy.rpc` | `use_event_source`, `use_websocket`, `Procedure`, `StreamingProcedure`, `Subscription`, `RpcHttpClient`, `RpcWsClient`, `ProcedureRegistry`, `RpcRequestContext`, `RpcResponseMeta`, `WCPB_FRAME_MEDIA_TYPE`, `WCPB_STREAM_MEDIA_TYPE`, `WcpbDecodeError`, `encode_wcpb`, `decode_wcpb`, `batch`, `notify` | Shared SSE/WebSocket composables and contract-first typed JSON-RPC / WCPB v1 binary transport with DI request/response metadata |
| Web Workers & Remote DOM | `webcompy.worker`, `webcompy.ports` | `WebWorker`, `WorkerRegistry`, `WorkerClient`, `WorkerServer`, `WorkerPoolExecutor`, `WorkerFuture`, `WorkerExecutionError`, `as_completed`, `leaf_worker_guard`, `use_worker`, `use_worker_executor`, `inject_worker_peer`, `run_worker`, `FetchPort`, `ByteFetchStream`, `WebSocketPort`, `StoragePort`, `STORAGE_PORT_KEY`, `IndexedDBPort`, `INDEXED_DB_PORT_KEY`, `BlobUrlPort`, `FilePort`, `DownloadPort`, `RemoteTransport`, `InMemoryRemoteTransport`, `RemoteDOMError` | PyScript Web Worker runtime, pooled executor composables, leaf-worker DAG guard, P2P worker channels, worker DI, injectable fetch/binary-stream/binary-WS/storage/IndexedDB/file/remote DOM ports |
| UI & i18n | `webcompy.ui`, `webcompy.ui.code_block`, `webcompy.i18n` | `CodeBlock`, `Input`, `FileInput`, `FileDropzone`, `Select`, `Modal`, `Drawer`, `Dropdown`, `Tabs`, `Alert`, `Card`, `Spinner`, `use_i18n`, `I18nManager` | First-party accessible UI primitives and SSR-consistent internationalization |
| Data Layer | `webcompy_data`, `webcompy_data.testing`, `webcompy_data_server`, `webcompy_data_server.testing` | `QueryContract`, `MutationContract`, `StreamingQueryContract`, `ArrowTableBytes`, `ParquetBytes`, `DatasetTicket`, `DataSource`, `ServerDataSource`, `WorkerDataSource`, `provide_data_source`, `inject_data_source`, `ClientQueryCache`, `IndexedDBCachePersistence`, `use_query`, `use_mutation`, `use_streaming_query`, `SqliteWorkerConnection`, `TableSyncSpec`, `SyncEngine`, `use_table_sync`, `FakeQueryClient`, `SqliteTestHarness`, `load_connections_config`, `SecretValue`, `ConnectorRegistry`, `register_connector`, `BaseConnection`, `ServerCacheStore`, `DataServerPlugin`, `inject_connection`, `bind_query`, `bind_mutation`, `bind_streaming_query`, `build_dataset_ticket`, `DBAPIConnection`, `SQLiteConnection`, `AsyncClientConnection`, `FakeConnection`, `InMemorySQLiteConnection`, `create_test_data_plugin` | Declarative data contracts, DataSource DI, L1/L2 SWR cache, browser SQLite & sync, CPython 3-tier `connections.toml` / `SecretValue` / fail-closed `ServerCacheStore` / `DataServerPlugin`, PEP 249 `DBAPIConnection` / `SQLiteConnection`, `AsyncClientConnection`, and Layer 1-4 testing doubles |
| Server, CLI & Testing | `webcompy_server`, `webcompy_cli`, `webcompy_cli.config`, `webcompy_testing` | `configure_server_context`, `generate_html`, `ServerPlugin`, `ServerRpcMiddleware`, `compose_server_lifespan`, `create_asgi_app`, `create_prebuilt_asgi_app`, `prebuild_app`, `generate_static_site`, `run_server`, `PrebuildManifest`, `WebComPyBuildConfig`, `WorkerBuildConfig`, `WebComPyServerConfig`, `StaticRoute`, `PWAConfig`, `TestRenderer`, `FakeStoragePort`, `FakeIndexedDBPort`, `FakeBlobUrlPort`, `FakeFilePort`, `FakeDownloadPort`, `InProcessWorkerPort`, `create_test_asgi_app`, `render_app_html`, `test_rpc_context` | ASGI embedding, server-only plugins/middleware, dev/prod/prebuilt server, SSG export, fail-closed secret guard, headless component, storage, IndexedDB, file, worker, RPC & ASGI testing |

**Context bundles and Markdown endpoints**

- Index only (overview, essential API cheat sheet, and `.md` page links — smallest file, tens of KB): https://webcompy.net/llms.txt
- Compact single-file bundle (smaller alternative to `llms-full.txt` with Getting Started, Basic Usage, and Server & Tooling inlined; larger than the index, hundreds of KB): https://webcompy.net/llms-small.txt
- Complete single-file bundle (all documentation pages with runnable demo sources inlined; ~1 MB+): https://webcompy.net/llms-full.txt
- Per-page raw Markdown: append `.md` to any documentation page URL (for example, https://webcompy.net/documents/basic/components.md).
