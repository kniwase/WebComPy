# Delta Specification: port-provisioning

## REMOVED Requirements

### Requirement: WorkerAppRenderContext shall provision remote UI ports and lazy worker-native ports
**Reason**: `WorkerAppRenderContext` and `webcompy.ports._remote` are removed.
**Migration**: Provision ports through `BrowserRenderContext`, `ServerRenderContext`, or `webcompy_testing` fakes.

### Requirement: WorkerAppRenderContext shall provision remote advanced ports for cookies, storage, media queries, host, transitions, custom elements, and resources
**Reason**: `WorkerAppRenderContext` and remote advanced port implementations are removed.
**Migration**: Use `Browser*` and `Server*` port implementations directly.

### Requirement: STORAGE_PORT_KEY shall be provisioned across browser, hybrid worker, server, and testing render contexts
**Reason**: Superseded to remove the retired hybrid worker render context from the requirement heading and body.
**Migration**: Provision `STORAGE_PORT_KEY` across `BrowserRenderContext`, `ServerRenderContext`, and `webcompy_testing` contexts.

### Requirement: INDEXED_DB_PORT_KEY shall provision lazily across BrowserRenderContext, WorkerAppRenderContext, ServerRenderContext, and WorkerServer
**Reason**: Superseded to remove the retired `WorkerAppRenderContext` from the requirement heading and body.
**Migration**: Provision `INDEXED_DB_PORT_KEY` across `BrowserRenderContext`, `ServerRenderContext`, and `WorkerServer`.

## MODIFIED Requirements

### Requirement: BLOB_URL_PORT_KEY, FILE_PORT_KEY, and DOWNLOAD_PORT_KEY shall live in core keys and provision lazily across all render contexts

`packages/webcompy/src/webcompy/ports/_keys.py` SHALL define `BLOB_URL_PORT_KEY: InjectKey[BlobUrlPort]`, `FILE_PORT_KEY: InjectKey[FilePort]`, and `DOWNLOAD_PORT_KEY: InjectKey[DownloadPort]`. `BrowserRenderContext._register_ports()` and `ServerRenderContext._register_ports()` SHALL register lazy callable factories for all three keys:
- `BrowserRenderContext`: `BrowserBlobUrlPort`, `BrowserFilePort`, and `BrowserDownloadPort`.
- `ServerRenderContext`: `ServerBlobUrlPort`, `ServerFilePort`, and `ServerDownloadPort`.

#### Scenario: Unused file and blob ports incur zero startup instantiation
- **WHEN** a `BrowserRenderContext` initializes without injecting `BLOB_URL_PORT_KEY`, `FILE_PORT_KEY`, or `DOWNLOAD_PORT_KEY`
- **THEN** none of the three port classes SHALL be instantiated during context startup, and injecting any key later SHALL instantiate and cache its port once per context

## ADDED Requirements

### Requirement: STORAGE_PORT_KEY shall be provisioned across browser, server, and testing render contexts

`packages/webcompy/src/webcompy/ports/_keys.py` SHALL define `STORAGE_PORT_KEY: InjectKey[StoragePort] = InjectKey("webcompy-port-storage")`. `BrowserRenderContext._register_ports()` SHALL lazily provision `BrowserStoragePort`, `ServerRenderContext._register_ports()` SHALL provision `ServerStoragePort` (`noop=True`), and `webcompy_testing` render helpers SHALL provision `FakeStoragePort` supporting deterministic in-memory storage and simulated cross-tab events.

#### Scenario: STORAGE_PORT_KEY resolves environment-appropriate implementations
- **WHEN** `inject(STORAGE_PORT_KEY)` is called inside `BrowserRenderContext`, `ServerRenderContext`, or a `webcompy_testing` context
- **THEN** it SHALL resolve to `BrowserStoragePort`, `ServerStoragePort`, or `FakeStoragePort` respectively without requiring `webcompy-server` to import browser modules

### Requirement: INDEXED_DB_PORT_KEY shall provision lazily across BrowserRenderContext, ServerRenderContext, and WorkerServer

`packages/webcompy/src/webcompy/ports/_keys.py` SHALL define `INDEXED_DB_PORT_KEY: InjectKey[IndexedDBPort]`. `BrowserRenderContext._register_ports()` and `run_worker()` (on `WorkerServer.di_scope`) SHALL register lazy callable factories producing `BrowserIndexedDBPort`; `ServerRenderContext._register_ports()` SHALL register a lazy factory producing `ServerIndexedDBPort`. Disposing a `RenderContext` or closing a `WorkerServer` SHALL invoke `port.close()` if and only if `INDEXED_DB_PORT_KEY` was materialized in that scope.

#### Scenario: Disposing an unused RenderContext does not instantiate IndexedDBPort
- **WHEN** a `BrowserRenderContext` is created and disposed without injecting `INDEXED_DB_PORT_KEY`
- **THEN** `BrowserIndexedDBPort` SHALL NOT be instantiated during startup or teardown
