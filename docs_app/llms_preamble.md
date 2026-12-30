# WebComPy

> WebComPy is a Python frontend framework running entirely in the browser via direct Pyodide/Emscripten (with a prebuilt TypeScript host runtime) alongside SSR and static site generation (SSG) in standard CPython from a single codebase.

**Core concepts**

- **Dual-environment execution**: The same Python `webcompy` core code renders live DOM nodes in the browser (Pyodide) and HTML strings on the server (CPython or server-side Emscripten/Pyodide ASGI), separating active live-client lifecycle detection (`webcompy.utils.is_live_client()`, scoped per `RenderContext` via `RenderContext.is_live_client`) from the 3-value `ENVIRONMENT` (`"browser-main" | "browser-worker" | "server"`), convenience flags (`IS_BROWSER`, `IS_BROWSER_MAIN`, `IS_WORKER`, `IS_SERVER`), and Emscripten runtime mechanics (`IS_EMSCRIPTEN`, i.e., `platform.system() == "Emscripten"`) while switching ports via dependency injection (`RenderContext`).
- **Reactivity by default**: `Signal`, `Computed`, `ReactiveList`, and `ReactiveDict` track dependencies automatically and update bound DOM text, attributes, lists, and conditional branches inside `webcompy.elements` and `with reactive_view:` without manual DOM orchestration.
- **Light DOM custom elements**: Components are Python functions decorated with `@define_component()` returning virtual element trees with props, slots, lifecycle hooks (`on_before_rendering`, `on_mounted`, `on_before_destroy`), and `cls` / `webcompy.css` styling in `@layer app`.
- **SSR hydration transfer**: State created inside component setup with `use_state`, `use_computed`, `use_reactive_list`, `use_reactive_dict`, and `use_async_result` (and `HttpClient` / `load_text` results) transfers cleanly from SSR/SSG HTML into the browser without flash or double-fetching.
- **ASGI coexistence**: WebComPy dev/prod servers are standard Starlette ASGI applications that can mount sub-apps (`WebComPyServerConfig.mounts`) or be embedded inside host FastAPI/Starlette applications, alongside typed JSON-RPC (`webcompy.rpc`).
- **Contract-first data layer & Local-First SQLite (`webcompy.data`, `webcompy_server.data`)**: Declare `QueryContract`, `MutationContract`, `StreamingQueryContract`, and zero-Base64 columnar containers (`ArrowTableBytes`, `ParquetBytes`, `DatasetTicket`) once in pure Python, inject transports via `DataSource` DI (`ServerDataSource`, `WorkerDataSource`), subscribe with `use_query` / `use_mutation` / `use_streaming_query` backed by per-context L1 SWR `ClientQueryCache` and L2 `IndexedDBCachePersistence`, and run Single-Writer `SqliteWorkerConnection` inside a Pyodide `WebWorker` with `TableSyncSpec` (`replace`/`upsert`) atomic sync. On CPython servers, `webcompy_server.data` wraps any PEP 249 driver (`DBAPIConnection` / `SQLiteConnection`) or async client (`AsyncClientConnection`) through `DataServerPlugin` with optional 3-tier `connections.toml` + `WEBCOMPY_CONN_*` config, `SecretValue` masking, and fail-closed per-user `ServerCacheStore`.

**Important notes**

- Always call `@define_component()` with parentheses; omitting arguments derives the custom-element tag from the function name (`HomePage` -> `<home-page>`), and passing `"custom-tag"` overrides it explicitly.
- Author views with lowercase tag factories and `slot()` from `webcompy.elements` (`tag(**attrs)[children]`, `tag[children]`, `cls`/`style` dicts, `on_*`, `bind=`, `ref=`, `key=`, `input_`/`del_`/`map_`/`object_`, and `RouterLink[...]`). Use `/documents/advanced/programmatic-elements` for `webcompy.elements.raw` dict-based APIs (`DIV`, `create_element`, `event`, `noderef`, `break_line`), `ElementFactory`, `Element`, `switch`, `repeat`, `slots={...}`, custom hyphenated/colon DOM events, or non-`.py` environments.
- Always import `reactive_view` from `webcompy.reactive_view` (it is not re-exported from `webcompy` or `webcompy.elements`). Inside `with reactive_view:` (final statement, return mode), `with reactive_view() as h:` (handle mode), or `@reactive_view` helpers, only `if`/`elif`/`else`, single-name assignment, `pass`, and `return expr` / `h.set(expr)` are allowed; every path must terminate in one `return` or `h.set(...)`. Loops, attribute/subscript mutations, `def`/`class`/`with`/`try`, `:=`, `await`, `yield`, async comprehensions, nested `with reactive_view` blocks, and handle reassignment are rejected outside `lambda` bodies (`lambda` bodies stay untransformed). Functions using `reactive_view` require importable `.py` source files (no REPL/`exec()`/`.pyc`-only); functions without `reactive_view` take the zero-parse fast path.
- Create reactive state via `use_state` / `use_reactive_list` / `use_reactive_dict` inside component setup functions when SSR-to-browser value transfer is needed.
- No JavaScript build step or Node.js bundler is required for WebComPy applications.
- Keep server/build configuration (`WebComPyBuildConfig`, `WebComPyServerConfig`, `StaticRoute`, `ServerPlugin`, `allow_secret_like_files`) in `webcompy_config.py`; keep browser-visible runtime config (`WebComPyAppConfig`) in your app module so server-only code and credential files never enter browser wheels.
- Prefer typed RPC contracts (`Procedure`, `StreamingProcedure`, `Subscription` with optional `scope="connection"` or `partition_key=...` for tenant isolation) bound to `app.rpc` (`ProcedureRegistry`) and called via `RpcHttpClient` / `RpcWsClient` over ad-hoc untyped RPC endpoints; server handlers inspect request headers/cookies/state via `inject(RpcRequestContext)`, emit HTTP headers/cookies via `inject(RpcResponseMeta)`, and register lifecycle cleanup on `inject(contextlib.AsyncExitStack)` (unit-tested browserlessly with `test_rpc_context`). Use `webcompy.worker` (`WebWorker`, `use_worker`, `inject_worker_peer`, `run_worker`) registered via `app.workers.register(...)` (with `entrypoint="<module>:<attr>"` for automatic CLI/SSR/SSG/prebuild bootstrap generation under `/_webcompy-worker/`, `WebWorker.config` layered onto inherited page config by default via `inherit_config=True`, and `WorkerBuildConfig` in `WebComPyBuildConfig.workers` for per-worker `dependencies`, `dependencies_from`, or external `package_path` isolation) for background Pyodide Web Worker RPC with zero-copy `bytes`/`bytearray`/`memoryview` transfers and `InProcessWorkerPort` (`register_entrypoint()` / `resolve_entrypoints=True` in `webcompy_testing`) in tests. For boilerplate-free parallel CPU tasks running with the calling app's own packages, use `WorkerPoolExecutor` (`use_worker_executor`, `as_completed`) backed by the built-in `"__webcompy_executor__"` worker role in the host runtime.
- For database-backed apps, never expose raw-SQL RPC endpoints from browser clients: bind typed `QueryContract` / `MutationContract` / `StreamingQueryContract` handlers inside `SqliteWorkerConnection` (enforcing `set_authorizer` + `PRAGMA query_only = ON` and `leaf_worker_guard`) or on CPython via `DataServerPlugin` + `DBAPIConnection` / `AsyncClientConnection`. Always register `provide_data_source(WorkerDataSource(db_worker, pin=True), app=app)` on the root app when `WorkerPoolExecutor` tasks access the SQLite worker via `inject_worker_peer(db_worker, shared=True)` so pool scale-down cannot terminate the worker collaterally, and await `await source.flush()` before navigation or shutdown when `durability="debounced"`. Keep `connections.toml`, `.env*`, and key files outside `app_package_path` and `static_files_dir` so the CLI fail-closed secret guard never blocks builds.

**Minimal working example**

```python
from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.elements import DOMEvent, button, div, h1, h2, p, section, slot
from webcompy.reactive_view import reactive_view
from webcompy.signal import use_computed, use_state


@define_component()
def PanelCard(context: ComponentContext[None]):
    return section[
        context.slots("header"),
        div[context.slots("default")],
    ]


@define_component()
def CounterApp(context: ComponentContext[None]):
    count = use_state(lambda: 0)
    doubled = use_computed(lambda: count.value * 2)

    def increment(_ev: DOMEvent) -> None:
        count.value += 1

    with reactive_view:
        return PanelCard[
            slot("header")[h1["Counter"]],
            h2[f"Count: {count.value}"],
            p[f"Doubled: {doubled.value}"] if count.value > 0 else p["Click +1 to start."],
            button(type="button", on_click=increment)["+1"],
        ]


app = WebComPyApp(root_component=CounterApp)
```

Serve locally with `uv run python -m webcompy start --dev`, materialize deployable artifacts once with `uv run python -m webcompy prebuild` (and run `start --prebuilt`), or export static HTML and browser archives (`.zip`/wheels) with `uv run python -m webcompy generate` (or `uv run python -m webcompy generate --single-file` for a self-contained single `index.html` using CDN Pyodide with hash or routerless routing; browser-only standalone usage calls `app.run()`).

**Essential API cheat sheet**

| Area | Module | Core Public Symbols | Purpose |
|---|---|---|---|
| App & Components | `webcompy.app`, `webcompy.components`, `webcompy.utils` | `WebComPyApp`, `WebComPyAppConfig`, `PluginScript`, `PrePaintStyle`, `pre_paint_vars`, `use_pre_paint_style`, `define_component`, `ComponentContext`, `on_before_rendering`, `on_mounted`, `on_before_destroy`, `is_live_client` | App bootstrap, live-client detection, config, pre-paint scripts/styles, Light DOM components, lifecycle hooks |
| Reactive State | `webcompy.signal` | `Signal`, `Computed`, `ReactiveList`, `ReactiveDict`, `use_state`, `use_computed`, `use_reactive_list`, `use_reactive_dict`, `use_readonly_signal`, `effect` | Reactive state primitives, setup-scoped transfer state, tracked side effects |
| Elements & Flow | `webcompy.elements`, `webcompy.elements.raw`, `webcompy.reactive_view` | `div`, `slot`, `ElementFactory`, `DOMEvent`, `DomNodeRef`, `BoundingClientRect`, `repeat`, `switch`, `DIV`, `create_element`, `event`, `noderef`, `break_line`, `reactive_view`, `ReactiveViewSlot`, `Suspense`, `ErrorBoundary`, `ClientOnly`, `Teleport`, `Transition` | Typed HTML DSL, lazy dict-based raw builders, `with reactive_view:` AST desugaring, layout measurement, keyed reconciliation, async/error/portal/animation boundaries |
| Styling | `webcompy.css`, `webcompy.elements` | `css`, `CssClass`, `StyleSheet`, `GlobalStyleSheet`, `keyframes`, `ClassValue` | Pure-Python hashed CSS authoring, stylesheet/keyframe compilation, `@layer app` critical CSS, and recursive `cls` values |
| Templates & Assets | `webcompy.template`, `webcompy.resources`, `webcompy.files`, `webcompy.storage` | `render_template`, `load_markdown_document`, `load_text`, `load_bytes`, `LocalFile`, `use_blob_url`, `extract_files`, `matches_accept`, `download_bytes`, `download_text`, `use_local_storage`, `use_session_storage`, `use_indexed_db`, `IndexedDBState`, `get_indexed_db_port`, `StorageQuotaError` | HTML template interpolation, Markdown loading, package resource access, local files, `blob:` URLs, client downloads, and reactive local/session/IndexedDB persistence |
| Routing & DI | `webcompy.router`, `webcompy.di` | `Router`, `SubRouter`, `RouterLink`, `RouterView`, `RouterContext`, `use_router`, `lazy`, `InjectKey`, `provide`, `inject` | History/hash SPA routing, decorator & `SubRouter` composition, lazy routes, scoped dependency injection |
| Async, HTTP & Forms | `webcompy.components`, `webcompy.ajax`, `webcompy.forms` | `use_async_result`, `use_async`, `HttpClient`, `Response`, `from_json`, `Field`, `Form`, `use_field`, `use_form`, `required`, `email` | Async setup data, typed HTTP client, reactive fields and validation |
| Realtime & RPC | `webcompy.realtime`, `webcompy.rpc` | `use_event_source`, `use_websocket`, `Procedure`, `StreamingProcedure`, `Subscription`, `RpcHttpClient`, `RpcWsClient`, `ProcedureRegistry`, `RpcRequestContext`, `RpcResponseMeta`, `WCPB_FRAME_MEDIA_TYPE`, `WCPB_STREAM_MEDIA_TYPE`, `WcpbDecodeError`, `encode_wcpb`, `decode_wcpb`, `batch`, `notify` | Shared SSE/WebSocket composables and contract-first typed JSON-RPC / WCPB v1 binary transport with DI request/response metadata |
| Web Workers & Ports | `webcompy.worker`, `webcompy.ports` | `WebWorker`, `WorkerRegistry`, `WorkerClient`, `WorkerServer`, `WorkerPoolExecutor`, `WorkerFuture`, `WorkerExecutionError`, `as_completed`, `leaf_worker_guard`, `use_worker`, `use_worker_executor`, `inject_worker_peer`, `run_worker`, `FetchPort`, `ByteFetchStream`, `WebSocketPort`, `StoragePort`, `STORAGE_PORT_KEY`, `IndexedDBPort`, `INDEXED_DB_PORT_KEY`, `MediaQueryPort`, `ClipboardPort`, `CLIPBOARD_PORT_KEY`, `BlobUrlPort`, `FilePort`, `DownloadPort` | Pyodide Web Worker runtime, pooled executor composables, leaf-worker DAG guard, P2P worker channels, worker DI, injectable fetch/binary-stream/binary-WS/storage/IndexedDB/file/media-query/clipboard ports |
| UI & i18n | `webcompy.ui`, `webcompy.ui.headless`, `webcompy.ui.components`, `webcompy.ui.composables`, `webcompy.ui.tokens`, `webcompy.ui.theme`, `webcompy.ui.code_block`, `webcompy.ui.math`, `webcompy.i18n` | `Tokens`, `ThemePreset`, `Density`, `AppShell`, `Sidebar`, `Container`, `Stack`, `Grid`, `Divider`, `Heading`, `Text`, `Code`, `Kbd`, `Avatar`, `Button`, `IconButton`, `ButtonGroup`, `ThemeSwitch`, `CodeBlock`, `Input`, `FileInput`, `FileDropzone`, `Select`, `Modal`, `Drawer`, `Dropdown`, `Tabs`, `Alert`, `Card`, `Spinner`, `Slider`, `SelectSlider`, `NumberInput`, `SegmentedControl`, `DateInput`, `DateRangeInput`, `ColorInput`, `ParameterForm`, `CopyButton`, `DownloadButton`, `Tooltip`, `Popover`, `SplitPane`, `DataTable`, `ColumnConfig`, `Pagination`, `Stat`, `KeyValue`, `EmptyState`, `Chip`, `Figure`, `Math`, `MathRenderer`, `MATH_RENDERER_KEY`, `Markdown`, `JsonViewer`, `StatusBox`, `Combobox`, `RangeSlider`, `TreeView`, `Breadcrumb`, `Stepper`, `CodeInput`, `ChatMessage`, `ChatInput`, `ChatThread`, `use_id`, `use_outside_click`, `use_focus_trap`, `use_media_query`, `use_i18n`, `I18nManager` | First-party accessible UI primitives, design tokens, theme presets/density, interactive parameter/action controls, contextual overlays, workbench/data exploration components, scientific & rich-view components, advanced navigation/input controls (`Combobox`, `RangeSlider`, `TreeView`, `Breadcrumb`, `Stepper`, `CodeInput`), streaming chat UI (`ChatMessage`, `ChatInput`, `ChatThread`), lifecycle-safe UI composables, and SSR-consistent internationalization |
| Data Layer | `webcompy.data`, `webcompy.data.testing`, `webcompy_server.data`, `webcompy_server.data.testing` | `QueryContract`, `MutationContract`, `StreamingQueryContract`, `ArrowTableBytes`, `ParquetBytes`, `DatasetTicket`, `DataSource`, `ServerDataSource`, `WorkerDataSource`, `provide_data_source`, `inject_data_source`, `ClientQueryCache`, `IndexedDBCachePersistence`, `use_query`, `use_mutation`, `use_streaming_query`, `SqliteWorkerConnection`, `TableSyncSpec`, `SyncEngine`, `use_table_sync`, `FakeQueryClient`, `SqliteTestHarness`, `load_connections_config`, `SecretValue`, `ConnectorRegistry`, `register_connector`, `BaseConnection`, `ServerCacheStore`, `DataServerPlugin`, `inject_connection`, `bind_query`, `bind_mutation`, `bind_streaming_query`, `build_dataset_ticket`, `DBAPIConnection`, `SQLiteConnection`, `AsyncClientConnection`, `FakeConnection`, `InMemorySQLiteConnection`, `create_test_data_plugin` | Declarative data contracts, DataSource DI, L1/L2 SWR cache, browser SQLite & sync, CPython 3-tier `connections.toml` / `SecretValue` / fail-closed `ServerCacheStore` / `DataServerPlugin`, PEP 249 `DBAPIConnection` / `SQLiteConnection`, `AsyncClientConnection`, and Layer 1-4 testing doubles |
| Server, CLI & Testing | `webcompy_server`, `webcompy_cli`, `webcompy_cli.config`, `webcompy_testing` | `configure_server_context`, `generate_html`, `ServerPlugin`, `ServerRpcMiddleware`, `compose_server_lifespan`, `create_asgi_app`, `create_prebuilt_asgi_app`, `prebuild_app`, `generate_static_site`, `run_server`, `PrebuildManifest`, `WebComPyBuildConfig`, `WorkerBuildConfig`, `WebComPyServerConfig`, `StaticRoute`, `PWAConfig`, `TestRenderer`, `FakeStoragePort`, `FakeIndexedDBPort`, `FakeBlobUrlPort`, `FakeFilePort`, `FakeDownloadPort`, `FakeClipboardPort`, `FakeMediaQueryPort`, `InProcessWorkerPort`, `create_test_asgi_app`, `render_app_html`, `test_rpc_context` | ASGI embedding, server-only plugins/middleware, dev/prod/prebuilt server, SSG export, fail-closed secret guard, headless component, storage, IndexedDB, file, media-query, clipboard, worker, RPC & ASGI testing |

**Context bundles and Markdown endpoints**

- Index only (overview, essential API cheat sheet, and `.md` page links — smallest file, tens of KB): https://webcompy.net/llms.txt
- Compact single-file bundle (smaller alternative to `llms-full.txt` with Getting Started, Basic Usage, and Server & Tooling inlined; larger than the index, hundreds of KB): https://webcompy.net/llms-small.txt
- Complete single-file bundle (all documentation pages with runnable demo sources inlined; ~1 MB+): https://webcompy.net/llms-full.txt
- Per-page raw Markdown: append `.md` to any documentation page URL (for example, https://webcompy.net/documents/basic/components.md).
