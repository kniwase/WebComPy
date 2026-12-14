# Spec Delta

## ADDED Requirements

### Requirement: INDEXED_DB_PORT_KEY shall provision lazily across BrowserRenderContext, WorkerAppRenderContext, ServerRenderContext, and WorkerServer

`packages/webcompy/src/webcompy/ports/_keys.py` SHALL define `INDEXED_DB_PORT_KEY: InjectKey[IndexedDBPort]`. `BrowserRenderContext._register_ports()`, `WorkerAppRenderContext._register_ports()`, and `run_worker()` (on `WorkerServer.di_scope`) SHALL register lazy callable factories producing `BrowserIndexedDBPort`; `ServerRenderContext._register_ports()` SHALL register a lazy factory producing `ServerIndexedDBPort`. Disposing a `RenderContext` or closing a `WorkerServer` SHALL invoke `port.close()` if and only if `INDEXED_DB_PORT_KEY` was materialized in that scope.

#### Scenario: Disposing an unused RenderContext does not instantiate IndexedDBPort
- **WHEN** a `BrowserRenderContext` or `WorkerAppRenderContext` is created and disposed without injecting `INDEXED_DB_PORT_KEY`
- **THEN** `BrowserIndexedDBPort` SHALL NOT be instantiated during startup or teardown
