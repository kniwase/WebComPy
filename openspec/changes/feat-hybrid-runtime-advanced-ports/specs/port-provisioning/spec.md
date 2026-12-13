# Spec Delta

## ADDED Requirements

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
