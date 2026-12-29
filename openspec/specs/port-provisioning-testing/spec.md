# port-provisioning-testing Specification

## Purpose

Verification specification for `port-provisioning`: each requirement traces exactly one `REQ-PORTPROV-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable with CPython unit tests using constructed contexts, registries, and fake ports, without a browser or network access where the traced requirement permits.

## Requirements

### Requirement: subclass polymorphism verification [TEST-PORTPROV-001]

- **Traces**: `REQ-PORTPROV-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; core import excluding server ports, ModuleNotFoundError on server DOM import from core, server import excluding browser ports
- **Pass-Criteria**: The traced behavior SHALL hold exactly: importing the core package loads no server port implementation and a server DOM port import from core raises `ModuleNotFoundError`; importing the server package imports no browser port class.

#### Scenario: Traced requirement 001 holds

- **WHEN** both packages are imported in fresh interpreters and a server DOM port is sought from core
- **THEN** core SHALL expose no server port implementation, the sought import SHALL raise `ModuleNotFoundError`, and no browser port class SHALL be loaded by the server import

### Requirement: core DI keys verification [TEST-PORTPROV-002]

- **Traces**: `REQ-PORTPROV-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; core port keys importable without server package, shared key resolution across browser and server contexts, no replacement keys
- **Pass-Criteria**: SHALL hold: every port injection key imports from the public ports package without the server package installed; browser and server contexts resolve ports under identical core keys.

#### Scenario: Traced requirement 002 holds

- **WHEN** the public port keys are imported with the server package unavailable and one key is injected in browser and server contexts
- **THEN** every import SHALL succeed and both injections SHALL resolve under the same core key
- **AND** No replacement key is defined by the server or testing package for the same port.

### Requirement: core ABCs and browser implementations verification [TEST-PORTPROV-003]

- **Traces**: `REQ-PORTPROV-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; public port ABC/key imports, core browser DOM port import, non-browser-main instantiation WebComPyException
- **Pass-Criteria**: The traced behavior SHALL hold exactly: port abstract base classes and keys import from the public ports package; the browser DOM port class imports from core and instantiation outside a browser main-thread environment raises `WebComPyException`.

#### Scenario: Traced requirement 003 holds

- **WHEN** the public port names are imported and the browser DOM port class is instantiated outside a browser main-thread environment
- **THEN** every import SHALL succeed and instantiation SHALL raise `WebComPyException`

### Requirement: server port implementations verification [TEST-PORTPROV-004]

- **Traces**: `REQ-PORTPROV-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; server port and virtual-DOM class imports from server ports package, server cookie port header parsing
- **Pass-Criteria**: The traced behavior SHALL hold exactly: server port classes and the server virtual-DOM node and event classes import from the server ports package; a server cookie port created for a context parses the cookies in that context cookie header.

#### Scenario: Traced requirement 004 holds

- **WHEN** the server ports package is imported and a server context with a cookie header creates its cookie port
- **THEN** every named class SHALL be importable and the cookie port SHALL expose exactly the cookies from that header

### Requirement: plugin port integration verification [TEST-PORTPROV-005]

- **Traces**: `REQ-PORTPROV-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; post-subclass plugin context initialization order, plugin DOM port override precedence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: plugin context initialization runs after subclass provisioning, and a plugin-supplied DOM port replaces the subclass-provided DOM port for injection in that context.

#### Scenario: Traced requirement 005 holds

- **WHEN** a plugin supplies a custom DOM port during context initialization
- **THEN** injection of the DOM port key SHALL return the identical plugin-supplied port

### Requirement: async scheduler provisioning verification [TEST-PORTPROV-006]

- **Traces**: `REQ-PORTPROV-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; ASYNC_SCHEDULER_PORT_KEY core import without server package, server vs browser vs fake scheduler port resolution
- **Pass-Criteria**: SHALL hold: `ASYNC_SCHEDULER_PORT_KEY` imports from the public ports package without the server package.

#### Scenario: Traced requirement 006 holds

- **WHEN** the key is imported with the server package unavailable and injected in server, browser, and testing contexts
- **THEN** the resolved types SHALL equal the server, browser, and fake scheduler ports respectively
- **AND** A server context without a test override resolves the server scheduler port, a browser context resolves the browser scheduler port, and a testing render resolves the fake scheduler port.

### Requirement: CUSTOM_ELEMENT_PORT_KEY core definition verification [TEST-PORTPROV-007]

- **Traces**: `REQ-PORTPROV-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; CUSTOM_ELEMENT_PORT_KEY core import without server package, identical key object across browser/server/testing
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `CUSTOM_ELEMENT_PORT_KEY` imports from the public ports package without the server package installed and is the identical key object used by browser, server, and testing provisioning.

#### Scenario: Traced requirement 007 holds

- **WHEN** `CUSTOM_ELEMENT_PORT_KEY` is imported with the server package unavailable and compared across the three provisioning paths
- **THEN** the import SHALL succeed and every path SHALL use the identical key object

### Requirement: CustomElementPort provisioning verification [TEST-PORTPROV-008]

- **Traces**: `REQ-PORTPROV-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser custom-element port vs server no-op port vs testing fake port resolution
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a browser context resolves a browser custom-element port that defines and binds elements, a server context resolves a no-op port whose methods do not raise or access browser APIs, and a testing render resolves a fake port without a browser runtime.

#### Scenario: Traced requirement 008 holds

- **WHEN** `CUSTOM_ELEMENT_PORT_KEY` is injected in browser, server, and testing contexts and registration and binding are called on the server port
- **THEN** the resolved types SHALL match the three environments and the server calls SHALL complete without raising

### Requirement: EVENT_SOURCE_PORT_KEY core definition verification [TEST-PORTPROV-009]

- **Traces**: `REQ-PORTPROV-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; EVENT_SOURCE_PORT_KEY core import without server package, identical key object across browser/server/testing
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `EVENT_SOURCE_PORT_KEY` imports from the public ports package without the server package installed and is the identical key object used by browser, server, and testing provisioning.

#### Scenario: Traced requirement 009 holds

- **WHEN** `EVENT_SOURCE_PORT_KEY` is imported with the server package unavailable and compared across the three provisioning paths
- **THEN** the import SHALL succeed and every path SHALL use the identical key object

### Requirement: EventSourcePort provisioning verification [TEST-PORTPROV-010]

- **Traces**: `REQ-PORTPROV-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser event-source port vs server noop=True cleanup vs testing fake subscription/delivery
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a browser context resolves a browser event-source port, a server context resolves a no-op port with `noop` true whose open returns a no-op cleanup callback, and a testing render resolves a fake port that records subscriptions and delivers scripted events.

#### Scenario: Traced requirement 010 holds

- **WHEN** `EVENT_SOURCE_PORT_KEY` is injected in browser, server, and testing contexts, the server port is opened, and a scripted event is delivered to the fake
- **THEN** the resolved types SHALL match the three environments, `noop` SHALL equal `True` on the server port, and the fake SHALL deliver exactly the scripted event

### Requirement: WEBSOCKET_PORT_KEY core definition verification [TEST-PORTPROV-011]

- **Traces**: `REQ-PORTPROV-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; WEBSOCKET_PORT_KEY core import without server package, identical key object across browser/server/testing
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `WEBSOCKET_PORT_KEY` imports from the public ports package without the server package installed and is the identical key object used by browser, server, and testing provisioning.

#### Scenario: Traced requirement 011 holds

- **WHEN** `WEBSOCKET_PORT_KEY` is imported with the server package unavailable and compared across the three provisioning paths
- **THEN** the import SHALL succeed and every path SHALL use the identical key object

### Requirement: WebSocketPort provisioning verification [TEST-PORTPROV-012]

- **Traces**: `REQ-PORTPROV-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser WebSocket port vs server no-op open/send/close vs testing fake connection/message delivery
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a browser context resolves a browser WebSocket port, a server context resolves a no-op port whose open, send, and close methods do not raise, and a testing render resolves a fake port that records connections and delivers scripted messages.

#### Scenario: Traced requirement 012 holds

- **WHEN** `WEBSOCKET_PORT_KEY` is injected in browser, server, and testing contexts, the server port methods are called, and a scripted message is delivered to the fake
- **THEN** the resolved types SHALL match the three environments, no server call SHALL raise, and the fake SHALL deliver exactly the scripted message

### Requirement: lazy optional port instantiation verification [TEST-PORTPROV-013]

- **Traces**: `REQ-PORTPROV-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; unconstructed unused optional ports at browser context creation, single cached lazy instantiation, plugin override skipping factory
- **Pass-Criteria**: SHALL hold: creating a browser context that uses no optional port and has no hydration fetch data imports and instantiates none of those optional implementations; repeated injection constructs once and returns the identical instance.

#### Scenario: Traced requirement 013 holds

- **WHEN** such a browser context is created, a lazy key is injected repeatedly, and a plugin replaces another lazy key
- **THEN** no unused optional implementation SHALL have been constructed at creation, every repeated injection SHALL return the identical instance, and the plugin port SHALL be returned with zero factory invocations
- **AND** A plugin replacement is returned without invoking the replaced factory.

### Requirement: lazy app.workers verification [TEST-PORTPROV-014]

- **Traces**: `REQ-PORTPROV-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; deferred WorkerRegistry creation before first app.workers access, per-app cached identity across repeated accesses and two apps
- **Pass-Criteria**: The traced behavior SHALL hold exactly: constructing an application without accessing `app.workers` constructs no `WorkerRegistry` for that application; repeated access returns the identical registry scoped to that application.

#### Scenario: Traced requirement 014 holds

- **WHEN** an application is constructed in a fresh interpreter, `app.workers` is then accessed repeatedly, and a second application accesses its own `app.workers`
- **THEN** no registry SHALL exist before first access, every access on the first application SHALL return the identical instance, and the second application SHALL return its own instance

### Requirement: worker pool disposal verification [TEST-PORTPROV-015]

- **Traces**: `REQ-PORTPROV-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; context disposal closing materialized worker pool connections, unused-pool disposal skipping pool instantiation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: disposing a context with a materialized worker client pool closes every connection managed by that pool; disposing a context that never resolved the pool instantiates no pool during disposal.

#### Scenario: Traced requirement 015 holds

- **WHEN** one context materializes its pool through worker use and another does not, and both contexts are disposed
- **THEN** the first pool connections SHALL all be closed and the second pool SHALL have zero constructions

### Requirement: worker async scheduling verification [TEST-PORTPROV-016]

- **Traces**: `REQ-PORTPROV-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; worker scheduling via live-client scheduler vs running-loop tracked task vs no-loop None return, zero missing-context warnings
- **Pass-Criteria**: SHALL hold: scheduling in a Web Worker with a live-client scheduler delivers the coroutine to that scheduler; with no scheduler and a running loop the created task is tracked until completion; with no scheduler and no running loop the result is `None`.

#### Scenario: Traced requirement 016 holds

- **WHEN** a coroutine is scheduled in a worker under each of the three availability cases
- **THEN** the scheduler SHALL receive it in the first case, a tracked task SHALL exist in the second case, the result SHALL equal `None` in the third case, and zero missing-context warnings SHALL be recorded
- **AND** No missing-context warning is emitted in any case.

### Requirement: STORAGE_PORT_KEY provisioning verification [TEST-PORTPROV-017]

- **Traces**: `REQ-PORTPROV-017`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; STORAGE_PORT_KEY core definition, browser vs server (zero browser imports) vs testing fake storage port resolution
- **Pass-Criteria**: SHALL hold exactly: `STORAGE_PORT_KEY` is defined in core; injection in browser, server, and testing contexts with no parent testing provider resolves the browser, server, and fake storage ports respectively; the server resolution imports no browser port implementation.

#### Scenario: Traced requirement 017 holds

- **WHEN** `STORAGE_PORT_KEY` is injected in the three contexts with no parent testing provider
- **THEN** the resolved types SHALL equal the browser, server, and fake storage ports respectively and no browser port module SHALL be loaded by the server resolution

### Requirement: blob, file, and download port provisioning verification [TEST-PORTPROV-018]

- **Traces**: `REQ-PORTPROV-018`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; core blob/file/download keys, unconstructed startup, single cached lazy browser instantiation, testing fake fallback
- **Pass-Criteria**: SHALL hold: the three keys are defined in core; creating a browser context without injecting any of them instantiates none; later injection in that context instantiates and caches each port once.

#### Scenario: Traced requirement 018 holds

- **WHEN** a browser context is created without injecting the three keys, each key is then injected repeatedly, and a testing render injects all three keys
- **THEN** creation SHALL construct zero of the three implementations, each browser injection SHALL return one cached instance, and the testing resolutions SHALL equal the three fake types
- **AND** Testing renders with no parent provider provide fake implementations for all three keys.

### Requirement: IndexedDB lazy provisioning verification [TEST-PORTPROV-019]

- **Traces**: `REQ-PORTPROV-019`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; INDEXED_DB_PORT_KEY core definition, lazy browser/worker vs server resolution, unused-skip vs materialized single close() on disposal
- **Pass-Criteria**: SHALL hold: `INDEXED_DB_PORT_KEY` is defined in core; browser contexts and worker servers lazily resolve the browser IndexedDB port and server contexts lazily resolve the server IndexedDB port.

#### Scenario: Traced requirement 019 holds

- **WHEN** a browser context is disposed unused, a second context and a worker server each inject the key and are then disposed or closed
- **THEN** the unused port SHALL have zero constructions and each materialized port SHALL record exactly one `close` invocation
- **AND** Disposal or closing instantiates nothing when unused and invokes `close` exactly once when materialized.

### Requirement: Clipboard port provisioning verification [TEST-PORTPROV-020]

- **Traces**: `REQ-PORTPROV-020`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; lazy factory, `BrowserRenderContext`/`ServerRenderContext`/`TestRenderer` resolution, parent-scope override
- **Pass-Criteria**: SHALL lazily supply `BrowserClipboardPort`, `ServerClipboardPort` (`noop=True`), and `FakeClipboardPort`, with explicit parent-scope override winning.

#### Scenario: Traced requirement 020 holds

- **WHEN** `CLIPBOARD_PORT_KEY` is resolved in browser, server, and test render contexts with and without a parent-scope override
- **THEN** each context SHALL lazily return its expected implementation or the explicit override
