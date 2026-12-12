# Spec Delta

## ADDED Requirements

### Requirement: WorkerAppRenderContext shall provision remote UI ports and lazy worker-native ports

`WorkerAppRenderContext._register_ports()` SHALL provision `WorkerAsyncSchedulerPort` (`ASYNC_SCHEDULER_PORT_KEY`), `RemoteDOMPort` (`DOM_PORT_KEY`), `WorkerFFIPort` (`FFI_PORT_KEY`), `RemoteHistoryPort` (`HISTORY_PORT_KEY`), `WorkerHostPort` (`HOST_PORT_KEY`), and lazy factories for `RemoteCustomElementPort` (`CUSTOM_ELEMENT_PORT_KEY`), `BrokeredWorkerPort` (`WORKER_PORT_KEY`), `DefaultMarkdownParser` (`MARKDOWN_PORT_KEY`), `BrowserFetchPort` (`FETCH_PORT_KEY`), `BrowserWebSocketPort` (`WEBSOCKET_PORT_KEY`), `BrowserEventSourcePort` (`EVENT_SOURCE_PORT_KEY`), `FetchMiddlewareRegistry` (`FETCH_MIDDLEWARE_KEY`), `RpcMiddlewareRegistry` (`RPC_MIDDLEWARE_KEY`), and baseline remote `COOKIE_PORT_KEY`, `MEDIA_QUERY_PORT_KEY`, `TRANSITION_PORT_KEY`, and `RESOURCE_PORT_KEY` implementations without importing `webcompy_server`, while preserving `PluginManager.init_render_context()` overrides.

#### Scenario: Headless CPython WorkerAppRenderContext initializes without importing browser-only network globals
- **WHEN** `WorkerAppRenderContext` initializes on CPython over `InMemoryRemoteTransport` for an application that does not invoke real network ports (or overrides `FETCH_PORT_KEY` via a plugin or `app.provide`)
- **THEN** optional worker-native network ports (`BrowserFetchPort`, `BrowserWebSocketPort`, `BrowserEventSourcePort`) SHALL remain uninstantiated lazy factories and initialization SHALL succeed without importing `js` or `webcompy_server`
