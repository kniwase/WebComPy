# Port Provisioning

## Purpose

Port provisioning — registering browser or server port implementations into the DI scope — is moved out of `RenderContext.__init__`'s monolithic `if/else` block into subclass-specific `_register_ports()` methods. This ensures core never imports server-side port implementations, and server-side packages can register their own ports without modifying core.

## Requirements

### Requirement: Port registration shall use subclass polymorphism

The `_register_ports()` abstract method on `RenderContext` SHALL be the single extension point for port provisioning. Subclasses SHALL import and provide their environment-specific port implementations. Core SHALL NOT import any `Server*Port` class. `webcompy-server` SHALL NOT import any `Browser*Port` class.

#### Scenario: Core does not import ServerDOMPort
- **WHEN** `webcompy` is imported in any environment
- **THEN** `webcompy.ports._server` SHALL not exist
- **AND** attempting `from webcompy.ports._server import ServerDOMPort` SHALL raise `ModuleNotFoundError`

#### Scenario: Server does not import BrowserDOMPort
- **WHEN** `webcompy_server` is imported
- **THEN** it SHALL only import core modules and port ABCs
- **AND** no `Browser*Port` class SHALL be imported

### Requirement: DI keys shall remain in core

All seven `InjectKey` constants (`DOM_PORT_KEY`, `FFI_PORT_KEY`, `FETCH_PORT_KEY`, `COOKIE_PORT_KEY`, `HISTORY_PORT_KEY`, `HOST_PORT_KEY`, `MEDIA_QUERY_PORT_KEY`) SHALL remain in `packages/webcompy/src/webcompy/ports/_keys.py`. Server and testing packages SHALL import these keys from core.

#### Scenario: Keys importable from core
- **WHEN** a developer writes `from webcompy.ports._keys import DOM_PORT_KEY`
- **THEN** the key SHALL be importable without installing `webcompy-server`

#### Scenario: Server uses core keys
- **WHEN** `ServerRenderContext._register_ports()` is called
- **THEN** it SHALL use `from webcompy.ports._keys import DOM_PORT_KEY, ...` to look up keys

### Requirement: Port ABCs and browser implementations shall remain in core

All seven port ABCs (`DOMPort`, `FetchPort`, `FFIPort`, `HistoryPort`, `HostPort`, `CookiePort`, `MediaQueryPort`) and all seven browser implementations (`BrowserDOMPort`, `BrowserFetchPort`, `BrowserFFIPort`, `BrowserHistoryPort`, `BrowserHostPort`, `BrowserCookiePort`, `BrowserMediaQueryPort`) SHALL remain in `webcompy/ports/` and `webcompy/ports/_browser/` respectively.

#### Scenario: Browser port classes importable from core
- **WHEN** a developer writes `from webcompy.ports._browser._dom import BrowserDOMPort`
- **THEN** the class SHALL be importable
- **AND** it SHALL raise `WebComPyException` if instantiated outside the browser environment

### Requirement: Server port implementations shall live in webcompy-server

All seven server port implementations (`ServerDOMPort`, `ServerFetchPort`, `ServerFFIPort`, `ServerHistoryPort`, `ServerHostPort`, `ServerCookiePort`, `ServerMediaQueryPort`) and the `VirtualDOMNode`/`VirtualDOMEvent` classes SHALL live in `webcompy_server/ports/`. The `_server` suffix SHALL be removed from the path since the package name already disambiguates. `ServerCookiePort` SHALL accept a `cookie_header` string parameter (added in main #178) that is forwarded from `RenderContext.__init__`'s `self._cookie_header`.

#### Scenario: Server port classes importable from webcompy-server
- **WHEN** a developer writes `from webcompy_server.ports import ServerDOMPort`
- **THEN** the class SHALL be importable

#### Scenario: VirtualDOMNode importable from webcompy-server
- **WHEN** a developer writes `from webcompy_server.ports import VirtualDOMNode, VirtualDOMEvent`
- **THEN** both classes SHALL be importable

### Requirement: Plugin-provided ports shall integrate with subclass-based provisioning

Plugins registered via `WebComPyAppConfig.plugins` that provide additional port implementations or override existing ones SHALL continue to work. `PluginManager.init_render_context()` SHALL be called in `RenderContext.__init__` AFTER `_register_ports()`, allowing plugins to override or augment ports provided by the subclass.

#### Scenario: Plugin overrides a port after subclass provision
- **WHEN** a plugin's `init_render_context()` provides a custom `DOMPort`
- **AND** `RenderContext.__init__` calls `_register_ports()` then `init_render_context()`
- **THEN** the plugin's `DOMPort` SHALL override the one provided by `_register_ports()`

### Requirement: ASYNC_SCHEDULER_PORT_KEY shall be provisioned in all RenderContext DI scopes

`ASYNC_SCHEDULER_PORT_KEY: InjectKey[AsyncSchedulerPort]` SHALL be defined in `packages/webcompy/src/webcompy/ports/_keys.py` alongside the existing port keys. The `ServerRenderContext._register_ports()` method SHALL provide a `ServerAsyncSchedulerPort` instance via this key. The browser render context SHALL provide a `BrowserAsyncSchedulerPort` instance via this key. The `FakeRenderContext` or equivalent in `webcompy_testing` SHALL provide a `FakeAsyncSchedulerPort` instance.

#### Scenario: ASYNC_SCHEDULER_PORT_KEY in core keys
- **WHEN** a developer writes `from webcompy.ports._keys import ASYNC_SCHEDULER_PORT_KEY`
- **THEN** the key SHALL be importable without installing `webcompy-server`

#### Scenario: Server context provisions ServerAsyncSchedulerPort
- **WHEN** `ServerRenderContext._register_ports()` is called
- **THEN** a `ServerAsyncSchedulerPort` instance SHALL be provided via `ASYNC_SCHEDULER_PORT_KEY` in the DI scope

#### Scenario: Browser context provisions BrowserAsyncSchedulerPort
- **WHEN** the browser render context is initialized
- **THEN** a `BrowserAsyncSchedulerPort` instance SHALL be provided via `ASYNC_SCHEDULER_PORT_KEY` in the DI scope

### Requirement: CUSTOM_ELEMENT_PORT_KEY shall live in core keys

The framework SHALL define `CUSTOM_ELEMENT_PORT_KEY: InjectKey[CustomElementPort]` in `packages/webcompy/src/webcompy/ports/_keys.py` alongside the existing port keys.

#### Scenario: Key importable from core
- **WHEN** a developer writes `from webcompy.ports._keys import CUSTOM_ELEMENT_PORT_KEY`
- **THEN** the key SHALL be importable without installing `webcompy-server`

### Requirement: All render contexts shall provision a CustomElementPort

The browser render context SHALL provide a browser `CustomElementPort` implementation via `CUSTOM_ELEMENT_PORT_KEY`. The server render context SHALL provide a no-op implementation that never accesses browser APIs or creates FFI proxies. The testing render path SHALL provide a fake implementation that records or no-ops registration and binding.

#### Scenario: Browser context provisions the browser port
- **WHEN** a `BrowserRenderContext` is created
- **THEN** `CUSTOM_ELEMENT_PORT_KEY` SHALL resolve to a browser custom-element port
- **AND** the port SHALL be able to define and bind custom elements

#### Scenario: Server context provisions a no-op port
- **WHEN** a `ServerRenderContext` is created
- **THEN** `CUSTOM_ELEMENT_PORT_KEY` SHALL resolve to a no-op port
- **AND** calling its registration or binding methods SHALL not access browser APIs or raise

#### Scenario: Testing path provisions a fake port
- **WHEN** the testing render path provisions ports
- **THEN** `CUSTOM_ELEMENT_PORT_KEY` SHALL resolve to a fake implementation
- **AND** unit tests SHALL run without a browser or PyScript runtime

### Requirement: EVENT_SOURCE_PORT_KEY shall live in core keys

The framework SHALL define `EVENT_SOURCE_PORT_KEY: InjectKey[EventSourcePort]` in `packages/webcompy/src/webcompy/ports/_keys.py` alongside the existing port keys.

#### Scenario: Key importable from core
- **WHEN** a developer writes `from webcompy.ports._keys import EVENT_SOURCE_PORT_KEY`
- **THEN** the key SHALL be importable without installing `webcompy-server`

### Requirement: All render contexts shall provision an EventSourcePort

The browser render context SHALL provide a browser `EventSourcePort` implementation via `EVENT_SOURCE_PORT_KEY`. The server render context SHALL provide a no-op implementation that never accesses browser APIs or creates FFI proxies. The testing render path SHALL provide a fake implementation that records subscriptions and delivers scripted events.

#### Scenario: Browser context provisions the browser port
- **WHEN** a `BrowserRenderContext` is created
- **THEN** `EVENT_SOURCE_PORT_KEY` SHALL resolve to a browser event-source port
- **AND** the port SHALL be able to open native `EventSource` connections

#### Scenario: Server context provisions a no-op port
- **WHEN** a `ServerRenderContext` is created
- **THEN** `EVENT_SOURCE_PORT_KEY` SHALL resolve to a no-op port
- **AND** calling its open method SHALL not access browser APIs and SHALL return a no-op cleanup
- **AND** the port SHALL be marked no-op (`noop`) so the composable can distinguish it from real ports (e.g., testing fakes) resolved outside the browser

#### Scenario: Testing path provisions a fake port
- **WHEN** the testing render path provisions ports
- **THEN** `EVENT_SOURCE_PORT_KEY` SHALL resolve to a fake implementation
- **AND** unit tests SHALL run without a browser or PyScript runtime

### Requirement: WEBSOCKET_PORT_KEY shall live in core keys

The framework SHALL define `WEBSOCKET_PORT_KEY: InjectKey[WebSocketPort]` in `packages/webcompy/src/webcompy/ports/_keys.py` alongside the existing port keys.

#### Scenario: Key importable from core
- **WHEN** a developer writes `from webcompy.ports._keys import WEBSOCKET_PORT_KEY`
- **THEN** the key SHALL be importable without installing `webcompy-server`

### Requirement: All render contexts shall provision a WebSocketPort

The browser render context SHALL provide a browser `WebSocketPort` implementation via `WEBSOCKET_PORT_KEY`. The server render context SHALL provide a no-op implementation that never accesses browser APIs or creates FFI proxies. The testing render path SHALL provide a fake implementation that records connections and delivers scripted messages.

#### Scenario: Browser context provisions the browser port
- **WHEN** a `BrowserRenderContext` is created
- **THEN** `WEBSOCKET_PORT_KEY` SHALL resolve to a browser websocket port
- **AND** the port SHALL be able to open native `WebSocket` connections

#### Scenario: Server context provisions a no-op port
- **WHEN** a `ServerRenderContext` is created
- **THEN** `WEBSOCKET_PORT_KEY` SHALL resolve to a no-op port
- **AND** its open/send/close methods SHALL not access browser APIs and SHALL be safe to call

#### Scenario: Testing path provisions a fake port
- **WHEN** the testing render path provisions ports
- **THEN** `WEBSOCKET_PORT_KEY` SHALL resolve to a fake implementation
- **AND** unit tests SHALL run without a browser or PyScript runtime

### Requirement: Optional render-context ports shall instantiate lazily on first injection

`BrowserRenderContext._register_ports()` and `ServerRenderContext._register_ports()` MAY register non-boot-critical ports into `DIScope` using callable factories that import and instantiate the port once on first `inject()`. On the browser, optional ports (`MARKDOWN_PORT_KEY`, `WORKER_PORT_KEY`, realtime, transition, media-query, custom-element, cookie, resource, and deferred `FETCH_PORT_KEY` when hydration `fetches` is empty) SHALL defer construction until first use while preserving `PluginManager.init_render_context()` overrides.

#### Scenario: Static browser startup skips importing unused optional port implementations
- **WHEN** a `BrowserRenderContext` initializes for an application without Markdown (`MARKDOWN_PORT_KEY`), WebSocket (`WEBSOCKET_PORT_KEY`), EventSource (`EVENT_SOURCE_PORT_KEY`), Worker (`WORKER_PORT_KEY`), Transition (`TRANSITION_PORT_KEY`), MediaQuery (`MEDIA_QUERY_PORT_KEY`), CustomElement (`CUSTOM_ELEMENT_PORT_KEY`), cookies (`COOKIE_PORT_KEY`), external resources (`RESOURCE_PORT_KEY`), or hydrated fetches
- **THEN** unused optional port modules (`DefaultMarkdownParser`, `BrowserWebSocketPort`, `BrowserEventSourcePort`, `BrowserWorkerPort`, `BrowserTransitionPort`, `BrowserFetchPort`, etc.) SHALL NOT be imported or instantiated during `RenderContext.__init__`

#### Scenario: Lazy port instantiates once and caches on first inject
- **WHEN** application or framework code resolves a lazily registered port key such as `inject(WEBSOCKET_PORT_KEY)` or `inject(WORKER_PORT_KEY)` multiple times within the same `RenderContext`
- **THEN** the provider factory SHALL import and instantiate the port on the first `inject()` call
- **AND** subsequent `inject()` calls on that `RenderContext` SHALL return the exact same cached port instance

#### Scenario: Plugin overrides take precedence over lazy port providers
- **WHEN** a plugin registers a custom port implementation for a port key during `PluginManager.init_render_context()` after `_register_ports()`
- **THEN** `inject()` SHALL return the plugin-supplied port instance without invoking the replaced lazy factory

### Requirement: WebComPyApp shall expose a lazy WorkerRegistry via app.workers

`WebComPyApp` SHALL expose an `app.workers` property returning a per-app `WorkerRegistry` instance scoped to that application. Accessing `app.workers` SHALL construct and cache the registry lazily on first access so applications that do not define Web Workers incur zero worker-module import overhead during initialization.

#### Scenario: Unused app.workers skips worker registry creation
- **WHEN** a `WebComPyApp` is instantiated without accessing `app.workers`
- **THEN** `app._worker_registry` SHALL remain `None` and `webcompy.worker` SHALL NOT be imported during `WebComPyApp.__init__`

#### Scenario: Repeated app.workers access returns the same WorkerRegistry
- **WHEN** `app.workers` is accessed multiple times on the same `WebComPyApp`
- **THEN** each access SHALL return the identical `WorkerRegistry` instance isolated to that app

### Requirement: RenderContext.dispose shall clean up DI-scoped worker connection pools

Each `RenderContext` SHALL provide `_WORKER_CLIENT_POOL_KEY` lazily within its own `DIScope` rather than via module-level globals. `RenderContext.dispose()` SHALL inspect whether `_WORKER_CLIENT_POOL_KEY` was materialized and dispose all active worker sessions owned by that `RenderContext` explicitly without relying on `__del__`.

#### Scenario: RenderContext disposal closes materialized worker pools
- **WHEN** a `RenderContext` materializes `_WORKER_CLIENT_POOL_KEY` via `use_worker` and `RenderContext.dispose()` is invoked
- **THEN** all worker connections managed by that pool SHALL close cleanly

#### Scenario: Disposing an unused RenderContext does not instantiate worker pools
- **WHEN** `RenderContext.dispose()` runs on a context that never resolved `_WORKER_CLIENT_POOL_KEY`
- **THEN** `_WORKER_CLIENT_POOL_KEY` SHALL NOT be instantiated during teardown

### Requirement: Async task scheduling inside Web Workers shall route through _aio_run_task

When executing inside a PyScript Web Worker (`IS_WORKER == True`), `_aio_run_task(coro)` in `webcompy.aio._aio` SHALL schedule the coroutine as an `asyncio.Task` tracked in `_aio_run_worker_tasks` via the worker runner without attempting main-thread `RenderContext` resolution or emitting missing-context warnings.

#### Scenario: _aio_run_task schedules tracked worker tasks when IS_WORKER is True
- **WHEN** `_aio_run_task(coro)` is called while `IS_WORKER == True`
- **THEN** an `asyncio.Task` SHALL be created and tracked in `_aio_run_worker_tasks` without consulting `RenderContext` or logging missing-scheduler warnings

### Requirement: WorkerAppRenderContext shall provision remote UI ports and lazy worker-native ports

`WorkerAppRenderContext._register_ports()` SHALL provision `WorkerAsyncSchedulerPort` (`ASYNC_SCHEDULER_PORT_KEY`), `RemoteDOMPort` (`DOM_PORT_KEY`), `WorkerFFIPort` (`FFI_PORT_KEY`), `RemoteHistoryPort` (`HISTORY_PORT_KEY`), `WorkerHostPort` (`HOST_PORT_KEY`), and lazy factories for `RemoteCustomElementPort` (`CUSTOM_ELEMENT_PORT_KEY`), `BrokeredWorkerPort` (`WORKER_PORT_KEY`), `DefaultMarkdownParser` (`MARKDOWN_PORT_KEY`), `BrowserFetchPort` (`FETCH_PORT_KEY`), `BrowserWebSocketPort` (`WEBSOCKET_PORT_KEY`), `BrowserEventSourcePort` (`EVENT_SOURCE_PORT_KEY`), `FetchMiddlewareRegistry` (`FETCH_MIDDLEWARE_KEY`), `RpcMiddlewareRegistry` (`RPC_MIDDLEWARE_KEY`), and baseline remote `COOKIE_PORT_KEY`, `MEDIA_QUERY_PORT_KEY`, `TRANSITION_PORT_KEY`, and `RESOURCE_PORT_KEY` implementations without importing `webcompy_server`, while preserving `PluginManager.init_render_context()` overrides.

#### Scenario: Headless CPython WorkerAppRenderContext initializes without importing browser-only network globals
- **WHEN** `WorkerAppRenderContext` initializes on CPython over `InMemoryRemoteTransport` for an application that does not invoke real network ports (or overrides `FETCH_PORT_KEY` via a plugin or `app.provide`)
- **THEN** optional worker-native network ports (`BrowserFetchPort`, `BrowserWebSocketPort`, `BrowserEventSourcePort`) SHALL remain uninstantiated lazy factories and initialization SHALL succeed without importing `js` or `webcompy_server`

### Requirement: STORAGE_PORT_KEY shall be provisioned across browser, hybrid worker, server, and testing render contexts

`packages/webcompy/src/webcompy/ports/_keys.py` SHALL define `STORAGE_PORT_KEY: InjectKey[StoragePort] = InjectKey("webcompy-port-storage")`. `BrowserRenderContext._register_ports()` SHALL lazily provision `BrowserStoragePort`, `WorkerAppRenderContext._register_ports()` SHALL lazily provision `RemoteStoragePort` seeded from `boot_app["local_storage"]` and `boot_app["session_storage"]`, `ServerRenderContext._register_ports()` SHALL provision `ServerStoragePort` (`noop=True`), and `webcompy_testing` render helpers SHALL provision `FakeStoragePort` supporting deterministic in-memory storage and simulated cross-tab events.

#### Scenario: STORAGE_PORT_KEY resolves environment-appropriate implementations
- **WHEN** `inject(STORAGE_PORT_KEY)` is called inside `BrowserRenderContext`, `WorkerAppRenderContext`, `ServerRenderContext`, or a `webcompy_testing` context
- **THEN** it SHALL resolve to `BrowserStoragePort`, `RemoteStoragePort`, `ServerStoragePort`, or `FakeStoragePort` respectively without requiring `webcompy-server` to import browser modules

### Requirement: WorkerAppRenderContext shall provision remote advanced ports for cookies, storage, media queries, host, transitions, custom elements, and resources

`WorkerAppRenderContext._register_ports()` SHALL provision `COOKIE_PORT_KEY` (`RemoteCookiePort`), `STORAGE_PORT_KEY` (`RemoteStoragePort`), `MEDIA_QUERY_PORT_KEY` (`RemoteMediaQueryPort`), `HOST_PORT_KEY` (`RemoteHostPort`), `TRANSITION_PORT_KEY` (`RemoteTransitionPort`), `CUSTOM_ELEMENT_PORT_KEY` (`RemoteCustomElementPort`), and `RESOURCE_PORT_KEY` (`BrowserResourcePort` configured with `base_url` and `<head>` `meta[name="webcompy-resource-version"]`, paired with `RESOURCE_DATA_KEY` from the hydration payload), registering non-boot-critical ports via lazy provider factories so `PluginManager.init_render_context()` overrides continue to take precedence.

#### Scenario: WorkerAppRenderContext resolves all advanced ports and honors plugin overrides
- **WHEN** a component running inside `WorkerAppRenderContext` injects `COOKIE_PORT_KEY`, `STORAGE_PORT_KEY`, `MEDIA_QUERY_PORT_KEY`, `HOST_PORT_KEY`, `TRANSITION_PORT_KEY`, `CUSTOM_ELEMENT_PORT_KEY`, or `RESOURCE_PORT_KEY`
- **THEN** each key SHALL resolve to its remote/worker-compatible port instance cached per `WorkerAppRenderContext`, and any custom port provided by a plugin during `PluginManager.init_render_context()` SHALL override the default factory


### Requirement: BLOB_URL_PORT_KEY, FILE_PORT_KEY, and DOWNLOAD_PORT_KEY shall live in core keys and provision lazily across all render contexts

`packages/webcompy/src/webcompy/ports/_keys.py` SHALL define `BLOB_URL_PORT_KEY: InjectKey[BlobUrlPort]`, `FILE_PORT_KEY: InjectKey[FilePort]`, and `DOWNLOAD_PORT_KEY: InjectKey[DownloadPort]`. `BrowserRenderContext._register_ports()`, `WorkerAppRenderContext._register_ports()`, and `ServerRenderContext._register_ports()` SHALL register lazy callable factories for all three keys:
- `BrowserRenderContext`: `BrowserBlobUrlPort`, `BrowserFilePort`, and `BrowserDownloadPort`.
- `WorkerAppRenderContext`: `BrowserBlobUrlPort`, `BrowserFilePort`, and `RemoteDownloadPort`.
- `ServerRenderContext`: `ServerBlobUrlPort`, `ServerFilePort`, and `ServerDownloadPort`.

#### Scenario: Unused file and blob ports incur zero startup instantiation
- **WHEN** a `BrowserRenderContext` or `WorkerAppRenderContext` initializes without injecting `BLOB_URL_PORT_KEY`, `FILE_PORT_KEY`, or `DOWNLOAD_PORT_KEY`
- **THEN** none of the three port classes SHALL be instantiated during context startup, and injecting any key later SHALL instantiate and cache its port once per context

### Requirement: INDEXED_DB_PORT_KEY shall provision lazily across BrowserRenderContext, WorkerAppRenderContext, ServerRenderContext, and WorkerServer

`packages/webcompy/src/webcompy/ports/_keys.py` SHALL define `INDEXED_DB_PORT_KEY: InjectKey[IndexedDBPort]`. `BrowserRenderContext._register_ports()`, `WorkerAppRenderContext._register_ports()`, and `run_worker()` (on `WorkerServer.di_scope`) SHALL register lazy callable factories producing `BrowserIndexedDBPort`; `ServerRenderContext._register_ports()` SHALL register a lazy factory producing `ServerIndexedDBPort`. Disposing a `RenderContext` or closing a `WorkerServer` SHALL invoke `port.close()` if and only if `INDEXED_DB_PORT_KEY` was materialized in that scope.

#### Scenario: Disposing an unused RenderContext does not instantiate IndexedDBPort
- **WHEN** a `BrowserRenderContext` or `WorkerAppRenderContext` is created and disposed without injecting `INDEXED_DB_PORT_KEY`
- **THEN** `BrowserIndexedDBPort` SHALL NOT be instantiated during startup or teardown
