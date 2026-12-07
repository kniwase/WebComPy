## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Optional render-context ports shall instantiate lazily on first injection

`BrowserRenderContext._register_ports()` and `ServerRenderContext._register_ports()` MAY register optional ports into `DIScope` via callable factories that import and instantiate the port once on first `inject()`. Browser optional ports (`MARKDOWN_PORT_KEY`, `WORKER_PORT_KEY`, realtime, transition, media-query, custom-element, cookie, resource, and empty `FETCH_PORT_KEY`) SHALL defer construction until first use while preserving plugin overrides.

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
