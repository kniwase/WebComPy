# Spec Delta

## ADDED Requirements

### Requirement: Port registration shall use subclass polymorphism [REQ-PORTPROV-001]

- **Boundary**: `contract`

Each render-context subclass SHALL provision the port implementations for its own environment. The shared base and core package SHALL NOT import server port implementations, and the server package SHALL NOT import browser port implementations.

#### Scenario: [Contract] Core excludes server port implementations

- **WHEN** the core package is imported in a fresh interpreter
- **THEN** no server port implementation SHALL be loaded
- **AND** importing a server DOM port class from the core package SHALL raise `ModuleNotFoundError`

#### Scenario: [Contract] Server excludes browser port implementations

- **WHEN** the server package is imported in a fresh interpreter
- **THEN** only core modules and port abstract base classes SHALL be loaded for ports
- **AND** no browser port class SHALL be imported

### Requirement: DI keys shall remain in core [REQ-PORTPROV-002]

- **Boundary**: `contract`

All port injection keys SHALL be defined in core and re-exported from the public ports package. The server and testing packages SHALL import these keys from core and SHALL NOT define replacement keys for the same ports.

#### Scenario: [Contract] Keys importable from core without the server package

- **WHEN** a port injection key such as `DOM_PORT_KEY` is imported from the public ports package
- **THEN** the import SHALL succeed without the server package installed

#### Scenario: [Contract] Server contexts use core keys

- **WHEN** a server render context is created
- **THEN** its ports SHALL resolve under the same core keys used by browser contexts

### Requirement: Port ABCs and browser implementations shall remain in core [REQ-PORTPROV-003]

- **Boundary**: `contract`

Core SHALL define the port abstract base classes and the browser port implementations, and SHALL re-export the abstract base classes and injection keys from the public ports package.

#### Scenario: [Contract] Browser port classes importable and environment-guarded

- **WHEN** the browser DOM port class is imported from the core package and instantiated outside a browser main-thread environment
- **THEN** the import SHALL succeed
- **AND** instantiation SHALL raise `WebComPyException`

### Requirement: Server port implementations shall live in webcompy-server [REQ-PORTPROV-004]

- **Boundary**: `contract`

The server package SHALL provide the server port implementations and the server virtual-DOM node and event classes. A server cookie port SHALL receive the render context cookie header when it is created.

#### Scenario: [Contract] Server port classes importable from the server package

- **WHEN** a server port class such as `ServerDOMPort` is imported from the server ports package
- **THEN** the class SHALL be importable
- **AND** a server cookie port created for a context SHALL parse the cookies in that context cookie header

#### Scenario: [Contract] Virtual-DOM classes importable from the server package

- **WHEN** the server virtual-DOM node and event classes are imported from the server ports package
- **THEN** both classes SHALL be importable

### Requirement: Plugin-provided ports shall integrate with subclass-based provisioning [REQ-PORTPROV-005]

- **Boundary**: `contract`

After a render context provisions its subclass ports, plugin context initialization SHALL run. A port supplied by a plugin for an injection key SHALL replace the subclass-provided port for that key in that context.

#### Scenario: [Contract] Plugin overrides a port after subclass provisioning

- **WHEN** a plugin supplies a custom DOM port during context initialization
- **THEN** injecting the DOM port key in that context SHALL return the plugin-supplied port

### Requirement: ASYNC_SCHEDULER_PORT_KEY shall be provisioned in all RenderContext DI scopes [REQ-PORTPROV-006]

- **Boundary**: `contract`

Core SHALL define `ASYNC_SCHEDULER_PORT_KEY`. Browser contexts SHALL provide a browser async-scheduler port, server contexts SHALL provide a server async-scheduler port unless a test scheduler override is set, and testing renders SHALL provide a fake async-scheduler port.

#### Scenario: [Contract] ASYNC_SCHEDULER_PORT_KEY importable from core

- **WHEN** `ASYNC_SCHEDULER_PORT_KEY` is imported from the public ports package
- **THEN** the import SHALL succeed without the server package installed

#### Scenario: [Contract] Server context provisions the server scheduler port

- **WHEN** a server render context is created without a test scheduler override
- **THEN** `ASYNC_SCHEDULER_PORT_KEY` SHALL resolve to the server async-scheduler port in that context

#### Scenario: [Contract] Browser and testing contexts provision their scheduler ports

- **WHEN** a browser render context is created and a testing render runs
- **THEN** `ASYNC_SCHEDULER_PORT_KEY` SHALL resolve to the browser async-scheduler port in the browser context
- **AND** it SHALL resolve to the fake async-scheduler port in the testing render

### Requirement: CUSTOM_ELEMENT_PORT_KEY shall live in core keys [REQ-PORTPROV-007]

- **Boundary**: `contract`

`CUSTOM_ELEMENT_PORT_KEY` SHALL be defined in core and re-exported from the public ports package, importable without the server package.

#### Scenario: [Contract] CUSTOM_ELEMENT_PORT_KEY importable from core

- **WHEN** `CUSTOM_ELEMENT_PORT_KEY` is imported from the public ports package
- **THEN** the import SHALL succeed without the server package installed

### Requirement: All render contexts shall provision a CustomElementPort [REQ-PORTPROV-008]

- **Boundary**: `contract`

Browser contexts SHALL provide a browser custom-element port under `CUSTOM_ELEMENT_PORT_KEY`. Server contexts SHALL provide a no-op custom-element port. Testing renders SHALL provide a fake custom-element port.

#### Scenario: [Contract] Browser context provisions the browser port

- **WHEN** a browser render context is created
- **THEN** `CUSTOM_ELEMENT_PORT_KEY` SHALL resolve to a browser custom-element port that can define and bind custom elements

#### Scenario: [Contract] Server context provisions a no-op port

- **WHEN** a server render context is created
- **THEN** `CUSTOM_ELEMENT_PORT_KEY` SHALL resolve to a no-op port whose registration and binding methods do not access browser APIs and do not raise

#### Scenario: [Contract] Testing path provisions a fake port

- **WHEN** a testing render provisions ports
- **THEN** `CUSTOM_ELEMENT_PORT_KEY` SHALL resolve to a fake implementation and the test SHALL run without a browser runtime

### Requirement: EVENT_SOURCE_PORT_KEY shall live in core keys [REQ-PORTPROV-009]

- **Boundary**: `contract`

`EVENT_SOURCE_PORT_KEY` SHALL be defined in core and re-exported from the public ports package, importable without the server package.

#### Scenario: [Contract] EVENT_SOURCE_PORT_KEY importable from core

- **WHEN** `EVENT_SOURCE_PORT_KEY` is imported from the public ports package
- **THEN** the import SHALL succeed without the server package installed

### Requirement: All render contexts shall provision an EventSourcePort [REQ-PORTPROV-010]

- **Boundary**: `contract`

Browser contexts SHALL provide a browser event-source port under `EVENT_SOURCE_PORT_KEY`. Server contexts SHALL provide a no-op event-source port marked with `noop` true. Testing renders SHALL provide a fake event-source port.

#### Scenario: [Contract] Browser context provisions the browser port

- **WHEN** a browser render context is created
- **THEN** `EVENT_SOURCE_PORT_KEY` SHALL resolve to a browser event-source port that can open native event-source connections

#### Scenario: [Contract] Server context provisions a no-op port

- **WHEN** a server render context is created
- **THEN** `EVENT_SOURCE_PORT_KEY` SHALL resolve to a no-op port with `noop` true whose open method does not access browser APIs and returns a no-op cleanup callback

#### Scenario: [Contract] Testing path provisions a fake port

- **WHEN** a testing render provisions ports
- **THEN** `EVENT_SOURCE_PORT_KEY` SHALL resolve to a fake implementation that records subscriptions and delivers scripted events

### Requirement: WEBSOCKET_PORT_KEY shall live in core keys [REQ-PORTPROV-011]

- **Boundary**: `contract`

`WEBSOCKET_PORT_KEY` SHALL be defined in core and re-exported from the public ports package, importable without the server package.

#### Scenario: [Contract] WEBSOCKET_PORT_KEY importable from core

- **WHEN** `WEBSOCKET_PORT_KEY` is imported from the public ports package
- **THEN** the import SHALL succeed without the server package installed

### Requirement: All render contexts shall provision a WebSocketPort [REQ-PORTPROV-012]

- **Boundary**: `contract`

Browser contexts SHALL provide a browser WebSocket port under `WEBSOCKET_PORT_KEY`. Server contexts SHALL provide a no-op WebSocket port. Testing renders SHALL provide a fake WebSocket port.

#### Scenario: [Contract] Browser context provisions the browser port

- **WHEN** a browser render context is created
- **THEN** `WEBSOCKET_PORT_KEY` SHALL resolve to a browser WebSocket port that can open native WebSocket connections

#### Scenario: [Contract] Server context provisions a no-op port

- **WHEN** a server render context is created
- **THEN** `WEBSOCKET_PORT_KEY` SHALL resolve to a no-op port whose open, send, and close methods do not access browser APIs and do not raise

#### Scenario: [Contract] Testing path provisions a fake port

- **WHEN** a testing render provisions ports
- **THEN** `WEBSOCKET_PORT_KEY` SHALL resolve to a fake implementation that records connections and delivers scripted messages

### Requirement: Optional render-context ports shall instantiate lazily on first injection [REQ-PORTPROV-013]

- **Boundary**: `contract`

Browser and server contexts MAY register non-boot-critical ports in the DI scope as callable factories. A factory SHALL import and construct its port on first injection and the scope SHALL cache that instance for later injections in the same context.

#### Scenario: [Contract] Browser startup skips unused optional port construction

- **WHEN** a browser render context is created for an application that does not use markdown, WebSocket, event source, worker, transition, media query, custom element, cookie, resource, storage, blob URL, file, download, or IndexedDB ports, and no hydration fetch data is present
- **THEN** none of those optional port implementations SHALL be imported or instantiated during context creation

#### Scenario: [Contract] Lazy port instantiates once and caches on first injection

- **WHEN** a lazily registered port key such as `WEBSOCKET_PORT_KEY` or `WORKER_PORT_KEY` is injected more than once in the same context
- **THEN** the port SHALL be constructed on the first injection
- **AND** every later injection in that context SHALL return the identical cached instance

#### Scenario: [Contract] Plugin overrides take precedence over lazy port providers

- **WHEN** a plugin registers a custom port for a key after the context registers its lazy factory
- **THEN** injection SHALL return the plugin-supplied port without invoking the replaced factory

### Requirement: WebComPyApp shall expose a lazy WorkerRegistry via app.workers [REQ-PORTPROV-014]

- **Boundary**: `contract`

`WebComPyApp` SHALL expose `app.workers` returning a `WorkerRegistry` scoped to that application. The registry SHALL be constructed and cached on first access to `app.workers`.

#### Scenario: [Contract] Unaccessed app.workers skips registry creation

- **WHEN** a `WebComPyApp` is constructed in a fresh interpreter without accessing `app.workers`
- **THEN** no `WorkerRegistry` SHALL be constructed for that application during construction

#### Scenario: [Contract] Repeated app.workers access returns the same registry

- **WHEN** `app.workers` is accessed more than once on the same application
- **THEN** each access SHALL return the identical `WorkerRegistry` instance scoped to that application

### Requirement: RenderContext.dispose shall clean up DI-scoped worker connection pools [REQ-PORTPROV-015]

- **Boundary**: `contract`

Each render context SHALL provide its worker client pool lazily inside its own DI scope. Disposing a context SHALL dispose that pool only if the pool was materialized, and SHALL NOT instantiate the pool during disposal.

#### Scenario: [Contract] Disposal closes a materialized worker pool

- **WHEN** a render context has materialized its worker client pool and the context is disposed
- **THEN** every worker connection managed by that pool SHALL be closed by the disposal

#### Scenario: [Contract] Disposing an unused context does not instantiate a worker pool

- **WHEN** a render context is disposed without ever resolving its worker client pool
- **THEN** the worker client pool SHALL NOT be instantiated during disposal

### Requirement: Async task scheduling inside Web Workers shall route through the worker scheduler [REQ-PORTPROV-016]

- **Boundary**: `contract`

Inside a Web Worker, task scheduling SHALL use the injected async-scheduler port when a live-client context provides one. Otherwise it SHALL create a tracked task on the running loop, return `None` when no loop is running, and emit no missing-context warning.

#### Scenario: [Contract] Worker scheduling uses the scheduler port or a tracked task

- **WHEN** a coroutine is scheduled inside a Web Worker with a live-client scheduler available
- **THEN** the scheduler port SHALL receive the coroutine
- **WHEN** no scheduler is available and an event loop is running
- **THEN** a task SHALL be created and tracked until it completes
- **WHEN** no event loop is running and no scheduler is available
- **THEN** the result SHALL be `None`

### Requirement: STORAGE_PORT_KEY shall be provisioned across browser, server, and testing render contexts [REQ-PORTPROV-017]

- **Boundary**: `contract`

`STORAGE_PORT_KEY` SHALL be defined in core with the name `webcompy-port-storage`. Browser contexts SHALL lazily provide a browser storage port, server contexts SHALL lazily provide a no-op server storage port, and testing renders SHALL provide a fake storage port when no parent scope provides the key.

#### Scenario: [Contract] STORAGE_PORT_KEY resolves environment-appropriate implementations

- **WHEN** `STORAGE_PORT_KEY` is injected in a browser context, a server context, and a testing render, and no parent testing scope already provides the key
- **THEN** it SHALL resolve to the browser, server, and fake storage ports respectively
- **AND** the server resolution SHALL NOT import browser port implementations

### Requirement: BLOB_URL_PORT_KEY, FILE_PORT_KEY, and DOWNLOAD_PORT_KEY shall live in core keys and provision lazily across all render contexts [REQ-PORTPROV-018]

- **Boundary**: `contract`

`BLOB_URL_PORT_KEY`, `FILE_PORT_KEY`, and `DOWNLOAD_PORT_KEY` SHALL be defined in core. Browser and server contexts SHALL register lazy callable factories for all three keys, and testing renders SHALL provide fake implementations for keys no parent scope provides.

#### Scenario: [Contract] Unused blob, file, and download ports are not constructed at startup

- **WHEN** a browser render context is created without injecting `BLOB_URL_PORT_KEY`, `FILE_PORT_KEY`, or `DOWNLOAD_PORT_KEY`
- **THEN** none of the three port implementations SHALL be instantiated during context creation
- **WHEN** any of the three keys is injected later in that context
- **THEN** its port SHALL be instantiated once and cached for that context

### Requirement: INDEXED_DB_PORT_KEY shall provision lazily across BrowserRenderContext, ServerRenderContext, and WorkerServer [REQ-PORTPROV-019]

- **Boundary**: `contract`

`INDEXED_DB_PORT_KEY` SHALL be defined in core. Browser contexts and worker servers SHALL lazily provide a browser IndexedDB port and server contexts SHALL lazily provide a server IndexedDB port. Disposal or closing SHALL close the port only if it was materialized in that scope.

#### Scenario: [Contract] IndexedDB port is lazy and closed only when materialized

- **WHEN** a browser context is created and disposed without injecting `INDEXED_DB_PORT_KEY`
- **THEN** the browser IndexedDB port SHALL NOT be instantiated during creation or disposal
- **WHEN** the key is injected and the owning context or worker server is then disposed or closed
- **THEN** the materialized port `close` method SHALL be invoked exactly once for that scope

## REMOVED Requirements

### Requirement: Port registration shall use subclass polymorphism
**Reason**: Refreshed with a REQ-PORTPROV identifier, a contract Boundary, and observable subclass provisioning without private method names.
**Migration**: Replaced by REQ-PORTPROV-001 in the ADDED Requirements of this delta.

### Requirement: DI keys shall remain in core
**Reason**: Refreshed for the expanded core key set and public re-export; the earlier seven-key enumeration is stale.
**Migration**: Replaced by REQ-PORTPROV-002 in the ADDED Requirements of this delta.

### Requirement: Port ABCs and browser implementations shall remain in core
**Reason**: Refreshed for the expanded port set and public re-export; the earlier seven-plus-seven enumeration is stale.
**Migration**: Replaced by REQ-PORTPROV-003 in the ADDED Requirements of this delta.

### Requirement: Server port implementations shall live in webcompy-server
**Reason**: Refreshed for the expanded server port set and removal of source paths and change-history references.
**Migration**: Replaced by REQ-PORTPROV-004 in the ADDED Requirements of this delta.

### Requirement: Plugin-provided ports shall integrate with subclass-based provisioning
**Reason**: Refreshed as observable provision-then-plugin ordering without private method names.
**Migration**: Replaced by REQ-PORTPROV-005 in the ADDED Requirements of this delta.

### Requirement: ASYNC_SCHEDULER_PORT_KEY shall be provisioned in all RenderContext DI scopes
**Reason**: Refreshed with the verified test scheduler override and testing-render fake; no testing render-context class is assumed.
**Migration**: Replaced by REQ-PORTPROV-006 in the ADDED Requirements of this delta.

### Requirement: CUSTOM_ELEMENT_PORT_KEY shall live in core keys
**Reason**: Refreshed with a REQ-PORTPROV identifier, a contract Boundary, and public import language.
**Migration**: Replaced by REQ-PORTPROV-007 in the ADDED Requirements of this delta.

### Requirement: All render contexts shall provision a CustomElementPort
**Reason**: Refreshed as lazy browser, no-op server, and fake testing provisioning.
**Migration**: Replaced by REQ-PORTPROV-008 in the ADDED Requirements of this delta.

### Requirement: EVENT_SOURCE_PORT_KEY shall live in core keys
**Reason**: Refreshed with a REQ-PORTPROV identifier, a contract Boundary, and public import language.
**Migration**: Replaced by REQ-PORTPROV-009 in the ADDED Requirements of this delta.

### Requirement: All render contexts shall provision an EventSourcePort
**Reason**: Refreshed as lazy browser, marked no-op server, and fake testing provisioning.
**Migration**: Replaced by REQ-PORTPROV-010 in the ADDED Requirements of this delta.

### Requirement: WEBSOCKET_PORT_KEY shall live in core keys
**Reason**: Refreshed with a REQ-PORTPROV identifier, a contract Boundary, and public import language.
**Migration**: Replaced by REQ-PORTPROV-011 in the ADDED Requirements of this delta.

### Requirement: All render contexts shall provision a WebSocketPort
**Reason**: Refreshed as lazy browser, no-op server, and fake testing provisioning.
**Migration**: Replaced by REQ-PORTPROV-012 in the ADDED Requirements of this delta.

### Requirement: Optional render-context ports shall instantiate lazily on first injection
**Reason**: Refreshed with verified eager-versus-lazy registration and hydration-fetch materialization.
**Migration**: Replaced by REQ-PORTPROV-013 in the ADDED Requirements of this delta.

### Requirement: WebComPyApp shall expose a lazy WorkerRegistry via app.workers
**Reason**: Refreshed without private attribute names while preserving first-access construction and caching.
**Migration**: Replaced by REQ-PORTPROV-014 in the ADDED Requirements of this delta.

### Requirement: RenderContext.dispose shall clean up DI-scoped worker connection pools
**Reason**: Refreshed without private pool-key names and without vague disposal wording.
**Migration**: Replaced by REQ-PORTPROV-015 in the ADDED Requirements of this delta.

### Requirement: Async task scheduling inside Web Workers shall route through _aio_run_task
**Reason**: Title and body refreshed to observable scheduler routing; the earlier body omitted the live-client scheduler path and the no-loop `None` result.
**Migration**: Replaced by REQ-PORTPROV-016 in the ADDED Requirements of this delta.

### Requirement: STORAGE_PORT_KEY shall be provisioned across browser, server, and testing render contexts
**Reason**: Refreshed with verified lazy browser and server registration and parent-scope-aware testing provisioning.
**Migration**: Replaced by REQ-PORTPROV-017 in the ADDED Requirements of this delta.

### Requirement: BLOB_URL_PORT_KEY, FILE_PORT_KEY, and DOWNLOAD_PORT_KEY shall live in core keys and provision lazily across all render contexts
**Reason**: Refreshed with verified testing-render fakes in addition to browser and server lazy factories.
**Migration**: Replaced by REQ-PORTPROV-018 in the ADDED Requirements of this delta.

### Requirement: INDEXED_DB_PORT_KEY shall provision lazily across BrowserRenderContext, ServerRenderContext, and WorkerServer
**Reason**: Refreshed with the materialized-only close contract for contexts and worker servers.
**Migration**: Replaced by REQ-PORTPROV-019 in the ADDED Requirements of this delta.
