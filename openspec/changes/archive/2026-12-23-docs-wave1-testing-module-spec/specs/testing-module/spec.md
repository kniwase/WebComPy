# Spec Delta

## ADDED Requirements

### Requirement: Testing package shall provide FakeDOMNode [REQ-TESTMOD-001]

- **Boundary**: `api`

The testing package SHALL provide a fake DOM node extending the server virtual DOM node. It SHALL inherit tree, attribute, event, and property operations, and SHALL add mutation counters for text writes and attribute sets plus a non-prerendered marker.

#### Scenario: [API] Fake node defaults

- **WHEN** a fake DOM node is created for an element tag
- **THEN** its node name SHALL be the uppercase tag, its node type SHALL be element type, and its prerendered marker SHALL be false

#### Scenario: [API] Inherited tree and event operations work

- **WHEN** a child is appended and an event is dispatched on fake nodes
- **THEN** parent and child links SHALL reflect the append and registered handlers SHALL receive the event

### Requirement: FakeDOMNode splitText SHALL follow the DOM Text.splitText contract with UTF-16 offsets [REQ-TESTMOD-002]

- **Boundary**: `api`

The fake text node SHALL split text at a UTF-16 code-unit offset, truncate the receiver to the head span, insert the tail node immediately after the receiver, and return the new node. Splitting inside a surrogate pair SHALL produce lone-surrogate halves matching browser behavior. Non-text receivers SHALL raise a type error and out-of-range offsets SHALL raise an index error.

#### Scenario: [API] Split at a code-unit boundary

- **WHEN** text holding an astral character plus a following character is split at offset two
- **THEN** the receiver SHALL hold the astral character and the returned node SHALL hold the following character

#### Scenario: [API] Split inside a surrogate pair mirrors the browser

- **WHEN** the same text is split at offset one
- **THEN** the receiver and returned node SHALL hold the lone surrogate halves in order

#### Scenario: [API] Invalid splits raise typed errors

- **WHEN** split is called on an element node or with an out-of-range offset
- **THEN** a type error or index error SHALL be raised respectively

### Requirement: FakeBrowserDOMPort shall search its internal document tree and dispatch document listeners [REQ-TESTMOD-003]

- **Boundary**: `contract`

The fake browser DOM port SHALL create fake element and text nodes and SHALL maintain an internal document tree with html, head, and body nodes persisting mutations per instance. Selector and id queries SHALL search that tree and return nothing when unmatched. Document listener registration SHALL record handlers per type in instance-local state, return idempotent cleanup removing exactly that handler, and dispatch over a snapshot.

#### Scenario: [Contract] Created nodes and internal tree queries work

- **WHEN** an element is created and the head is queried and mutated
- **THEN** subsequent selector and id queries SHALL find the appended element

#### Scenario: [Contract] Unmatched selector returns nothing

- **WHEN** a selector matches no node in the internal tree
- **THEN** the query SHALL return no node

#### Scenario: [Contract] Document listeners dispatch and clean up idempotently

- **WHEN** a document handler is registered, dispatched, and its cleanup is called twice
- **THEN** the handler SHALL run once per dispatch before cleanup and never after, without error

### Requirement: FakeBrowserHostPort shall schedule synchronously and dispatch window listeners [REQ-TESTMOD-004]

- **Boundary**: `contract`

The fake host port SHALL execute macro-task callbacks synchronously and SHALL return a global getter callable that yields nothing. Window listener registration SHALL record handlers per type in instance-local state, return idempotent cleanup removing exactly that handler, and dispatch over a snapshot. Server host no-op listener behavior SHALL remain unchanged.

#### Scenario: [Contract] Global getter yields nothing

- **WHEN** a global getter is created for any name
- **THEN** calling it SHALL return nothing

#### Scenario: [Contract] Window listeners dispatch independently

- **WHEN** two handlers register for one event type and one is removed before dispatch
- **THEN** only the remaining handler SHALL run

### Requirement: FakeBrowserFFIPort and FakeFetchPort shall satisfy their port contracts [REQ-TESTMOD-005]

- **Boundary**: `contract`

The fake FFI port SHALL implement proxy creation, destruction, none checks, value conversion returning the original value, and assignment updating the target. The fake fetch port SHALL return canned responses matched by method and URL key and SHALL raise a key error listing available keys when unmatched.

#### Scenario: [Contract] FFI conversion and assignment delegate

- **WHEN** a value is converted and one mapping is assigned into another through the fake FFI port
- **THEN** the original value SHALL be returned and the target SHALL reflect the update

#### Scenario: [Contract] Canned fetch response by key

- **WHEN** a fetch is called with a registered method and URL
- **THEN** the registered response SHALL be returned, and an unregistered key SHALL raise a key error

### Requirement: Testing package shall provide format_html for canonical HTML comparison [REQ-TESTMOD-006]

- **Boundary**: `api`

The testing package SHALL provide a formatter normalizing HTML through parsing and re-serialization so equivalent markup compares identically regardless of whitespace or attribute order. Pretty HTML output from the test renderer SHALL use it.

#### Scenario: [API] Equivalent HTML canonicalizes identically

- **WHEN** two equivalent HTML strings differing in whitespace or attribute order are formatted
- **THEN** the outputs SHALL be identical

### Requirement: Testing package shall provide mock_app_run for importing modules that call app.run() at module level [REQ-TESTMOD-007]

- **Boundary**: `api`

The testing package SHALL provide a context manager temporarily replacing the application run method with a no-op so modules calling it at import time load without error. The original method SHALL be restored on exit even when the block raises.

#### Scenario: [API] Import under the mock succeeds and restores

- **WHEN** a module calling run at import time is imported inside the mock context
- **THEN** the import SHALL succeed and the original run method SHALL be restored after exit

#### Scenario: [API] Restoration survives exceptions

- **WHEN** an exception raised inside the mock block propagates
- **THEN** the original run method SHALL still be restored

### Requirement: Testing package shall provide scope helpers [REQ-TESTMOD-008]

- **Boundary**: `api`

The testing package SHALL provide a test application factory accepting a root component and filtering configuration overrides to valid configuration fields. The returned application SHALL be reusable across render contexts, each with isolated dependency, component, and router state with ports provisioned for its context class.

#### Scenario: [API] Factory filters overrides and returns a reusable app

- **WHEN** the factory is called with a valid override such as a base URL
- **THEN** a configured application SHALL be returned and SHALL serve multiple render contexts

#### Scenario: [API] Render contexts isolate state

- **WHEN** two render contexts are created from one test application
- **THEN** each SHALL have isolated dependency, component-store, and router state

### Requirement: render_app_html shall provide a one-call SSR helper [REQ-TESTMOD-009]

- **Boundary**: `api`

The public synchronous helper SHALL create a render context for a path, drain pending asynchronous work, generate server HTML with forwarded generation parameters, dispose the context, and return the HTML string.

#### Scenario: [API] One-call generation returns route HTML disposed

- **WHEN** the helper is called for a route with generation parameters
- **THEN** the returned string SHALL be the full server HTML for that route and the context SHALL be disposed

### Requirement: Testing package shall provide a run_sync helper for calling async code from sync contexts [REQ-TESTMOD-010]

- **Boundary**: `api`

The helper SHALL run a coroutine from synchronous code: without a running loop it SHALL start one; with a running loop it SHALL patch that loop once for re-entrant completion and run the coroutine to completion, returning its result.

#### Scenario: [API] No running loop starts a new loop

- **WHEN** the helper runs a coroutine outside any event loop
- **THEN** the coroutine result SHALL be returned

#### Scenario: [API] Running loop is patched once and reused

- **WHEN** the helper runs inside an event-loop test
- **THEN** the loop SHALL be patched for re-entry and the coroutine SHALL complete with its result

### Requirement: create_test_asgi_app shall provide a lightweight ASGI app for SSR testing [REQ-TESTMOD-011]

- **Boundary**: `contract`

The factory SHALL return an ASGI app with a catch-all route in history mode or a root route otherwise. Each request SHALL create an isolated render context, drain pending work, render HTML, dispose the context, and respond with HTML. Build-heavy steps such as dependency resolution, wheel building, and asset downloads SHALL be skipped so the full routing and DI pipeline runs without a browser.

#### Scenario: [Contract] Full pipeline renders through the ASGI app

- **WHEN** a request for a page path is sent through the ASGI transport
- **THEN** the response SHALL succeed and contain the rendered component text

#### Scenario: [Contract] Dependency injection is active per request

- **WHEN** a component injects a value provided on the application during rendering
- **THEN** the rendered HTML SHALL contain the provided value and each request SHALL use a fresh context

### Requirement: TestRenderer shall render components to virtual DOM trees [REQ-TESTMOD-012]

- **Boundary**: `api`

The renderer SHALL render a component in a browser-style scope with the fake DOM port, append the root to the fake body, and return a result supporting selector, text, and attribute queries, HTML output, and count and class assertions. Dispatched events SHALL mutate the tree directly through signal callbacks without a rerender step, and closing SHALL dispose the scope.

#### Scenario: [API] Rendering and querying a simple component

- **WHEN** a component is rendered and queried by tag, text, and attribute
- **THEN** the matching nodes and counts SHALL reflect the rendered tree

#### Scenario: [API] Event dispatch mutates the tree immediately

- **WHEN** a click event is dispatched on a rendered button bound to signal state
- **THEN** dependent text SHALL reflect the updated value immediately

#### Scenario: [API] HTML and assertion helpers agree with the tree

- **WHEN** HTML is generated and count and class assertions run against a matching tree
- **THEN** the HTML SHALL match server rendering of the root and no assertion shall raise

### Requirement: Canonical testing package imports [REQ-TESTMOD-013]

- **Boundary**: `api`

The standalone testing package SHALL be the canonical import source for all testing utilities. The legacy testing subpackage inside the core currently exposes no public names, so test code SHALL NOT import testing utilities from it.

#### Scenario: [API] Canonical imports succeed

- **WHEN** a developer imports the renderer, fake node, app factory, HTML helper, ASGI factory, and sync runner from the canonical package
- **THEN** every import SHALL succeed

#### Scenario: [API] Legacy subpackage exposes no testing names

- **WHEN** a developer imports the test renderer from the legacy core subpackage
- **THEN** the import SHALL fail because that subpackage currently defines no public names

### Requirement: Testing package shall provide a FakeEventSourcePort [REQ-TESTMOD-014]

- **Boundary**: `contract`

The fake event source port SHALL keep instance-local connection registrations, return idempotent cleanup removing exactly its own registration, and deliver scripted open, event, error, and close callbacks over a snapshot without constructing network objects. Composables rendered through the testing renderer SHALL receive scripted delivery through this port.

#### Scenario: [Contract] Scripted delivery reaches only matching registrations

- **WHEN** a connection is opened and a scripted event is emitted for its URL
- **THEN** only that registration callbacks SHALL run and no network access SHALL occur

#### Scenario: [Contract] Cleanup is idempotent and instance-local

- **WHEN** one of two same-URL cleanups is called twice and delivery follows
- **THEN** no error SHALL occur and only the remaining registration SHALL receive events

### Requirement: Testing package shall provide a FakeWebSocketPort [REQ-TESTMOD-015]

- **Boundary**: `contract`

The fake WebSocket port SHALL register connections by URL and protocols in instance-local state. Sent text and binary frames SHALL be recorded in order, close SHALL unregister idempotently, and scripted message, binary, open, error, and close delivery SHALL invoke snapshotted callbacks without network access.

#### Scenario: [Contract] Scripted deliveries reach subscribers

- **WHEN** text and binary messages are emitted for an open connection URL
- **THEN** the recorded callbacks SHALL receive each payload in order

#### Scenario: [Contract] Sent frames are recorded in order

- **WHEN** text and binary frames are sent through a handle
- **THEN** the connection sent-frame log SHALL equal the sent sequence

#### Scenario: [Contract] Close delivery carries code and reason

- **WHEN** a scripted close with code and reason is emitted
- **THEN** the close callback SHALL receive the code, reason, and cleanliness flag

### Requirement: FakeFetchPort shall implement streaming with scripted chunks [REQ-TESTMOD-016]

- **Boundary**: `contract`

The fake fetch port SHALL implement text and binary streaming matched by method and URL key, exposing the canned response status and headers. Scripted chunk lists SHALL yield exactly in order. Without a scripted list, a canned response body SHALL degrade to a single chunk. With neither registered, streaming SHALL raise a key error. Closing SHALL record the abort per stream and finish iteration.

#### Scenario: [Contract] Scripted text and binary chunks yield in order

- **WHEN** scripted text and binary streams are iterated
- **THEN** each SHALL yield its registered chunks in order and then finish

#### Scenario: [Contract] Canned response degrades to one chunk

- **WHEN** no scripted stream is registered but a canned response exists for the key
- **THEN** streaming SHALL yield the body as exactly one chunk

#### Scenario: [Contract] Unregistered stream raises and close records abort

- **WHEN** an unregistered stream is requested and a registered stream is closed mid-iteration
- **THEN** a key error SHALL be raised for the former and the abort SHALL be recorded with iteration finished for the latter

### Requirement: InProcessWorkerPort shall execute worker handlers in-process with sharing [REQ-TESTMOD-017]

- **Boundary**: `contract`

The testing package SHALL provide an in-process worker port injected by the renderer and exposed on the result. It SHALL execute real handlers with binary round-tripping and RPC error surfacing, inherit the parent scope for handler injection, and share one server per worker across shared channels while isolating dedicated sessions.

#### Scenario: [Contract] Renderer-provided port executes worker calls

- **WHEN** a component using a worker is rendered through the test renderer
- **THEN** calls SHALL execute in-process and the port SHALL be exposed on the result

#### Scenario: [Contract] Binary values and handler errors round-trip

- **WHEN** binary values and raising handlers are invoked through the port
- **THEN** values SHALL round-trip and handler failures SHALL surface as RPC errors

#### Scenario: [Contract] Shared worker state multiplexes across channels

- **WHEN** a shared client and a peer channel both call one worker
- **THEN** both SHALL reach the single shared server with independent streams and coordinated failure

### Requirement: InProcessWorkerPort SHALL support explicit and opt-in entrypoint resolution [REQ-TESTMOD-018]

- **Boundary**: `contract`

Resolution SHALL default to off so contract-only workers never import implementations implicitly. Explicit registration SHALL accept a dotted string or descriptor, import and validate the worker, register it by name, and return it. With resolution on, spawning an unbound descriptor SHALL lazily resolve and cache it; explicit registration SHALL win, invalid targets SHALL raise, and empty-entrypoint workers SHALL fall back to themselves.

#### Scenario: [Contract] Default mode never imports the implementation module

- **WHEN** a contract-only worker is spawned in default mode after registering a mock under its name
- **THEN** calls SHALL route to the mock without importing the implementation module

#### Scenario: [Contract] Explicit and lazy resolution load real handlers

- **WHEN** an entrypoint is registered explicitly or resolved lazily on spawn
- **THEN** the implementation SHALL be imported once, cached, and its handlers SHALL execute

#### Scenario: [Contract] No-op mode and overrides skip resolution

- **WHEN** no-op mode is enabled or an explicit registration exists
- **THEN** spawning SHALL NOT import the entrypoint and SHALL use the override or no-op connection

#### Scenario: [Contract] Invalid entrypoints raise the framework exception

- **WHEN** registration or lazy resolution meets a malformed, missing, or non-worker target
- **THEN** the framework exception type SHALL be raised

### Requirement: InProcessWorkerPort SHALL auto-resolve the reserved built-in executor worker [REQ-TESTMOD-019]

- **Boundary**: `contract`

Spawning the reserved executor worker name without an explicit registration SHALL automatically resolve the built-in executor worker regardless of the resolution flag, allocating an isolated server per dedicated slot. An explicit registration under that name SHALL take precedence.

#### Scenario: [Contract] Executor calls work without manual registration

- **WHEN** a component submits a top-level function through the executor helper under the renderer
- **THEN** isolated slots SHALL execute in-process and return decoded results

#### Scenario: [Contract] Explicit executor override wins

- **WHEN** a mock worker is registered under the reserved executor name
- **THEN** executor frames SHALL dispatch to the override

### Requirement: Testing package SHALL provide test_rpc_context for browserless server RPC testing [REQ-TESTMOD-020]

- **Boundary**: `api`

The testing package SHALL export a synchronous and async context manager entering an isolated child scope with a normalized request context, response metadata, an exit stack, and optional providers, yielding a handle exposing request, response, scope, and exit stack. Async exit SHALL close the exit stack before disposing the scope. Synchronous exit after registering async callbacks SHALL raise instructing async usage.

#### Scenario: [API] Async context exercises handlers and cleans up in order

- **WHEN** a bound handler is awaited inside the async context with headers, cookies, and providers
- **THEN** injected request, response, and provider values SHALL be visible and exit-stack callbacks SHALL run on exit

#### Scenario: [API] Synchronous exit with async callbacks raises

- **WHEN** the synchronous context exits after an async callback is registered on its exit stack
- **THEN** an error directing the caller to async usage SHALL be raised

### Requirement: Testing package shall provide blob, file, download fakes and fake node click [REQ-TESTMOD-021]

- **Boundary**: `contract`

The testing package SHALL export a blob URL fake issuing deterministic sequential URLs and tracking active, revoked, and stored blobs; a file fake extracting files from events and nodes; and a download fake recording filename, bytes, and MIME type. Fake node click SHALL increment its counter and dispatch a bubbling cancelable click. The renderer SHALL provision all three by default.

#### Scenario: [Contract] Renderer provisions file fakes and click dispatches

- **WHEN** a component is rendered and a fake node click is invoked
- **THEN** the result SHALL expose the three fakes and the click counter SHALL increment with listeners fired

### Requirement: Testing package shall provide FakeIndexedDBPort with quota simulation and worker sharing [REQ-TESTMOD-022]

- **Boundary**: `contract`

The fake IndexedDB port SHALL store bytes in an instance-local map seeded from optional initial values. A write exceeding the optional byte quota SHALL raise the storage quota error without mutating stored state. The renderer SHALL provision it by default, expose it on the result, and share it with in-process worker handlers through parent-scope inheritance.

#### Scenario: [Contract] Worker and UI share the fake store

- **WHEN** a worker procedure writes bytes and the test reads them from the result port
- **THEN** the exact bytes SHALL be returned immediately

#### Scenario: [Contract] Quota overflow raises without mutation

- **WHEN** a write would exceed the configured quota
- **THEN** a quota error SHALL be raised and prior stored bytes SHALL remain unchanged

### Requirement: Fetch-based SSE pump guidance with the fake scheduler [REQ-TESTMOD-023]

- **Boundary**: `api`
- **Scope**: `FakeAsyncSchedulerPort` drain behavior with fetch-based event-source transports

A fetch-based event-source pump that runs until connection close SHALL keep fake-scheduler draining blocked until the connection closes. Tests using that transport with the fake scheduler SHALL close the connection before draining or run the pump on a real event loop.

#### Scenario: [API] Draining waits for pump termination

- **WHEN** a draining call runs while a fetch-based pump is still open under the fake scheduler
- **THEN** draining SHALL NOT complete until the connection is closed

## REMOVED Requirements

### Requirement: webcompy.testing package shall provide FakeDOMNode
**Reason**: Refreshed as a canonical `api` requirement with ID; legacy subpackage naming and private-path leaks removed.
**Migration**: See the ADDED requirement `Testing package shall provide FakeDOMNode` (`REQ-TESTMOD-001`).

### Requirement: FakeDOMNode.splitText SHALL follow the DOM Text.splitText contract with UTF-16 offsets
**Reason**: Refreshed in place with ID and boundary; body compressed to one atomic contract.
**Migration**: See the ADDED requirement with the same title (`REQ-TESTMOD-002`).

### Requirement: webcompy.testing package shall provide fake port implementations
**Reason**: Split into atomic DOM, host, FFI, and fetch requirements with IDs and contract boundaries.
**Migration**: See ADDED requirements `REQ-TESTMOD-003` through `REQ-TESTMOD-005`.

### Requirement: webcompy.testing package shall provide format_html for canonical HTML comparison
**Reason**: Refreshed in place with ID and boundary.
**Migration**: See the ADDED requirement `Testing package shall provide format_html for canonical HTML comparison` (`REQ-TESTMOD-006`).

### Requirement: webcompy.testing package shall provide mock_app_run for importing modules that call app.run() at module level
**Reason**: Refreshed in place with ID and boundary.
**Migration**: See the ADDED requirement `Testing package shall provide mock_app_run for importing modules that call app.run() at module level` (`REQ-TESTMOD-007`).

### Requirement: webcompy.testing package shall provide scope helpers
**Reason**: Refreshed in place with ID and boundary; removed-helper history dropped from the normative body.
**Migration**: See the ADDED requirement `Testing package shall provide scope helpers` (`REQ-TESTMOD-008`).

### Requirement: render_app_html shall provide a one-call SSR helper
**Reason**: Refreshed in place with ID and boundary describing the verified synchronous public helper.
**Migration**: See the ADDED requirement with the same title (`REQ-TESTMOD-009`).

### Requirement: webcompy.testing shall provide a run_sync helper for calling async code from sync contexts
**Reason**: Refreshed in place with ID and boundary; loop-patch guard verified against current source.
**Migration**: See the ADDED requirement `Testing package shall provide a run_sync helper for calling async code from sync contexts` (`REQ-TESTMOD-010`).

### Requirement: create_test_asgi_app shall provide a lightweight Starlette ASGI app for httpx-based SSR testing
**Reason**: Refreshed in place with ID and boundary; private symbols and file paths removed from the body.
**Migration**: See the ADDED requirement `create_test_asgi_app shall provide a lightweight ASGI app for SSR testing` (`REQ-TESTMOD-011`).

### Requirement: TestRenderer shall render components to VirtualDOMNode trees
**Reason**: Refreshed in place with ID and boundary; body compressed while preserving query, dispatch, and HTML scenarios.
**Migration**: See the ADDED requirement `TestRenderer shall render components to virtual DOM trees` (`REQ-TESTMOD-012`).

### Requirement: webcompy_testing shall be the canonical testing package
**Reason**: Corrected to verified behavior: the legacy core subpackage currently exposes no public names.
**Migration**: See the ADDED requirement `Canonical testing package imports` (`REQ-TESTMOD-013`); the shim gap is tracked as a follow-up candidate outside this specification refresh.

### Requirement: webcompy.testing package shall provide a FakeEventSourcePort
**Reason**: Refreshed in place with ID and contract boundary.
**Migration**: See the ADDED requirement `Testing package shall provide a FakeEventSourcePort` (`REQ-TESTMOD-014`).

### Requirement: webcompy.testing package shall provide a FakeWebSocketPort
**Reason**: Refreshed in place with ID and contract boundary.
**Migration**: See the ADDED requirement `Testing package shall provide a FakeWebSocketPort` (`REQ-TESTMOD-015`).

### Requirement: FakeFetchPort shall implement stream with scripted chunks
**Reason**: Refreshed in place with ID and contract boundary.
**Migration**: See the ADDED requirement `FakeFetchPort shall implement streaming with scripted chunks` (`REQ-TESTMOD-016`).

### Requirement: InProcessWorkerPort shall execute WebWorker handlers in-process
**Reason**: Refreshed in place with ID and contract boundary; private plumbing removed from the body.
**Migration**: See the ADDED requirement `InProcessWorkerPort shall execute worker handlers in-process with sharing` (`REQ-TESTMOD-017`).

### Requirement: InProcessWorkerPort SHALL support explicit and opt-in entrypoint resolution for split worker modules
**Reason**: Refreshed in place with ID and contract boundary; exception paths and precedence preserved.
**Migration**: See the ADDED requirement `InProcessWorkerPort SHALL support explicit and opt-in entrypoint resolution` (`REQ-TESTMOD-018`).

### Requirement: InProcessWorkerPort SHALL auto-resolve the reserved built-in executor worker for browserless pool testing
**Reason**: Refreshed in place with ID and contract boundary; internal module path removed from the body.
**Migration**: See the ADDED requirement `InProcessWorkerPort SHALL auto-resolve the reserved built-in executor worker` (`REQ-TESTMOD-019`).

### Requirement: webcompy_testing SHALL provide test_rpc_context for browserless server RPC handler and middleware testing
**Reason**: Refreshed in place with ID and boundary.
**Migration**: See the ADDED requirement `Testing package SHALL provide test_rpc_context for browserless server RPC testing` (`REQ-TESTMOD-020`).

### Requirement: webcompy_testing shall provide FakeBlobUrlPort, FakeFilePort, FakeDownloadPort, and FakeDOMNode.click
**Reason**: Refreshed in place with ID and contract boundary.
**Migration**: See the ADDED requirement `Testing package shall provide blob, file, download fakes and fake node click` (`REQ-TESTMOD-021`).

### Requirement: webcompy_testing shall provide FakeIndexedDBPort with quota simulation and worker DI inheritance
**Reason**: Refreshed in place with ID and contract boundary including the quota-overflow edge case.
**Migration**: See the ADDED requirement `Testing package shall provide FakeIndexedDBPort with quota simulation and worker sharing` (`REQ-TESTMOD-022`).
