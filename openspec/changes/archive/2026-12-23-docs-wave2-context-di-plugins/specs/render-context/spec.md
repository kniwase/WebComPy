# Spec Delta

## ADDED Requirements

### Requirement: RenderContext shall isolate all mutable rendering state per request [REQ-CTX-001]

- **Boundary**: `contract`

`RenderContext` SHALL own all mutable state for one rendering operation: DI scope, router, document root, head storage, environment ports, signal state, transfer-recording state, and deferred state. Instances SHALL share no mutable state, and component generators registered at any time SHALL be visible to later contexts of the same app.

#### Scenario: [Contract] Creating a RenderContext for an SSR request

- **WHEN** `app.create_render_context(path="/users/42")` is called on the server
- **THEN** a new server render context SHALL be created with a fresh DI scope, fresh router initialized to `/users/42`, fresh document and head state, fresh server ports, fresh signal state, and fresh transfer-recording state
- **AND** no mutable state from any previous render context SHALL be present

#### Scenario: [Contract] Creating a RenderContext for the browser

- **WHEN** `app.run()` is called in a Direct Pyodide browser session
- **THEN** a single browser render context SHALL be created internally
- **AND** it SHALL remain active for the entire browser session
- **AND** `app.run()` behavior SHALL be unchanged from the user's perspective

#### Scenario: [Contract] Concurrent SSR requests are isolated

- **WHEN** two HTTP requests arrive concurrently and contexts for `/page-a` and `/page-b` are created on the same app
- **THEN** each render context SHALL render independently
- **AND** rendering `/page-a` SHALL NOT affect the output of `/page-b`

#### Scenario: [Contract] Sequential requests do not contaminate transfer payloads

- **WHEN** request A loads resources or fetches responses during SSR and request B is rendered afterwards in the same process
- **THEN** request B's transfer payload SHALL contain only entries recorded by request B itself, unless full-transfer mode is explicitly enabled
- **AND** request B's component store SHALL still contain every component generator created while request A was rendering

### Requirement: RenderContext shall support disposal of all request-scoped resources [REQ-CTX-002]

- **Boundary**: `contract`

`RenderContext.dispose()` SHALL dispose the DI scope and its child scopes, including effect scopes and signal consumers owned by those scopes, and release references that would prevent garbage collection. Disposal behavior SHALL be identical for browser and server contexts.

#### Scenario: [Contract] Disposing a RenderContext after SSR rendering

- **WHEN** a server context is created, `render_html()` completes, and `ctx.dispose()` is called
- **THEN** all DI scope children SHALL be disposed
- **AND** all effect scopes in those child scopes SHALL be disposed
- **AND** signal consumers owned by the disposed context's components SHALL be destroyed
- **AND** no circular references preventing garbage collection SHALL remain

#### Scenario: [Contract] Disposing a RenderContext is not required in the browser

- **WHEN** `app.run()` creates a browser render context
- **THEN** `dispose()` SHALL NOT be called automatically
- **AND** the render context SHALL remain active for the browser session lifetime

### Requirement: RenderContext shall render HTML on the server [REQ-CTX-003]

- **Boundary**: `api`

A server render context SHALL provide `render_html()` returning complete HTML for the current route, including head elements, styles, scripts, and the component tree. The browser render context SHALL raise `WebComPyException` from `render_html()`.

#### Scenario: [API] Rendering HTML for a history-mode route

- **WHEN** `app.create_render_context(path="/users/42")` is called and `render_html()` is invoked
- **THEN** the rendered HTML SHALL include the component tree for `/users/42`
- **AND** head elements specific to that route SHALL be included
- **AND** scoped CSS for all registered components SHALL be included

#### Scenario: [API] Rendering HTML for a hash-mode route

- **WHEN** a context is created for a hash-mode app
- **THEN** the rendered HTML SHALL use the root path `/` as the initial route
- **AND** the same HTML SHALL be produced for every request

#### Scenario: [API] Browser render_html raises an error

- **WHEN** `render_html()` is called on a browser render context
- **THEN** `WebComPyException` SHALL be raised

### Requirement: WebComPyApp shall retain only immutable definitions [REQ-CTX-004]

- **Boundary**: `api`

`WebComPyApp` SHALL retain only configuration, root component and router definitions, plugin classes, and render-context class selection. Mutable rendering state SHALL be created only in a render context; constructing an app SHALL NOT create a DI scope, router instance, document root, or ports.

#### Scenario: [API] WebComPyApp immutability across requests

- **WHEN** contexts for `/a` and `/b` are created sequentially on the same app
- **THEN** the app configuration, root component definition, and plugin classes SHALL be identical before and after both calls
- **AND** no mutable state from rendering `/a` SHALL persist when rendering `/b`

#### Scenario: [API] Creating a WebComPyApp does not create rendering state

- **WHEN** `WebComPyApp(root_component=..., router=..., config=...)` is constructed
- **THEN** the app SHALL NOT create a DI scope, router instance, document root, or ports
- **AND** the app SHALL store only immutable definitions and render-context class selection

### Requirement: New elements shall default to RenderContext scope [REQ-CTX-005]

- **Boundary**: `api`

When ownership of new mutable framework state is uncertain between the application and a render context, the state SHALL be placed in the render context, so cross-request sharing is avoided by default.

#### Scenario: [API] Adding a new mutable attribute

- **WHEN** a developer adds a new attribute holding mutable state and ownership between app and render context is unclear
- **THEN** the attribute SHALL be placed on the render context

### Requirement: RenderContext shall integrate with the testing module [REQ-CTX-006]

- **Boundary**: `api`

Testing helpers SHALL use a fresh server render context per request or render and dispose it afterwards. The HTML rendering helper SHALL wrap create, generate, and dispose, disposing in a `finally` block even when generation fails.

#### Scenario: [API] Testing SSR with render-context isolation

- **WHEN** `create_test_app(root_component=MyRoot)` returns an app and a render context is created in a test
- **THEN** port provisioning SHALL be handled automatically according to the render context subclass
- **AND** the test SHALL NOT need to manually create DI scopes or wire ports

#### Scenario: [API] render_app_html convenience function

- **WHEN** `render_app_html(app, path="/about")` is called
- **THEN** a render context SHALL be created, HTML SHALL be generated from it, and `dispose()` SHALL be called in a `finally` block

#### Scenario: [API] Testing module scope helpers are removed

- **WHEN** importing from `webcompy.testing`
- **THEN** `create_browser_scope` and `create_server_scope` SHALL NOT be importable
- **AND** `create_test_app` SHALL remain, filtering overrides to declared configuration fields and configuring the app for server rendering

### Requirement: Signal graph globals shall use ContextVar for async safety [REQ-CTX-007]

- **Boundary**: `contract`

Concurrent render contexts SHALL NOT share signal dependency tracking or notification state. Disposing a context SHALL destroy signal consumers owned by its components, and signal epoch ordering SHALL continue monotonically without reset across disposals.

#### Scenario: [Contract] Concurrent async requests with isolated signal computation

- **WHEN** two SSR requests are processed concurrently and each creates its own render context
- **THEN** active-consumer tracking in one request SHALL NOT affect the other
- **AND** notification-phase state in one request SHALL NOT affect the other

#### Scenario: [Contract] Signal state cleanup on disposal

- **WHEN** `ctx.dispose()` is called after SSR rendering
- **THEN** all signal nodes belonging to disposed components SHALL be destroyed
- **AND** the signal epoch SHALL continue from its current value and SHALL NOT be reset
- **AND** no public graph-reset operation SHALL exist

#### Scenario: [Contract] Host callback without context-local tracking

- **WHEN** a JavaScript event handler invokes Python signal code in Direct Pyodide and no context-local tracking value is set
- **THEN** signal dependency tracking SHALL still record the active consumer

### Requirement: RenderContext is an ABC with BrowserRenderContext and ServerRenderContext subclasses [REQ-CTX-008]

- **Boundary**: `contract`

`RenderContext` SHALL be an abstract base class defining shared construction for browser and server contexts. Only the subclass port-registration step SHALL be abstract; the base HTML-rendering method SHALL raise `WebComPyException`, the browser subclass SHALL inherit it, and the server subclass SHALL override it.

#### Scenario: [Contract] RenderContext ABC defines the shared interface

- **WHEN** a developer inspects the render context class hierarchy
- **THEN** `RenderContext` SHALL declare only the port-registration step abstract
- **AND** the base `render_html()` SHALL raise `WebComPyException` and SHALL be inherited by the browser subclass without override
- **AND** the server subclass SHALL override `render_html()` to return an HTML string

#### Scenario: [Contract] ServerRenderContext provides render_html

- **WHEN** `render_html()` is called on a server render context
- **THEN** complete HTML SHALL be returned as a string

### Requirement: configure_server_context must be called before server-side rendering [REQ-CTX-009]

- **Boundary**: `api`

`configure_server_context(app)` from the server package SHALL switch the app to the server render-context class before server rendering. Subsequent context creation SHALL produce a server context whose HTML rendering succeeds.

#### Scenario: [API] configure_server_context wires server dependencies

- **WHEN** `configure_server_context(app)` is called and `app.create_render_context(path).render_html()` is then called
- **THEN** a server render context SHALL be created
- **AND** HTML rendering SHALL succeed

### Requirement: RenderContext shall bind per-context live-client execution state [REQ-CTX-010]

- **Boundary**: `api`

`RenderContext.is_live_client` SHALL be read-only: `True` for browser and live-client worker contexts, `False` for server contexts. The active context SHALL determine `is_live_client()`; overlapping live contexts SHALL keep it `True` while any remains undisposed, in either disposal order.

#### Scenario: [API] BrowserRenderContext activates live-client state

- **WHEN** a browser render context is instantiated
- **THEN** `ctx.is_live_client` SHALL equal `True`
- **AND** `is_live_client()` SHALL return `True` while that context is active

#### Scenario: [API] ServerRenderContext enforces non-live-client state

- **WHEN** a server render context is instantiated for SSR or SSG
- **THEN** `ctx.is_live_client` SHALL equal `False`
- **AND** `is_live_client()` SHALL return `False` throughout rendering

#### Scenario: [API] Overlapping live-client contexts restore state on out-of-order disposal

- **WHEN** two live-client contexts are created sequentially in one process and disposed in either order
- **THEN** `is_live_client()` SHALL remain `True` while either context is undisposed
- **AND** it SHALL return `False` once both are disposed and no live context encloses the call

### Requirement: Each RenderContext subclass shall register its environment ports [REQ-CTX-011]

- **Boundary**: `contract`

Each subclass SHALL provision its environment ports into its DI scope during construction: browser implementations for a browser context and server implementations for a server context, with the server cookie port receiving the context cookie header. A subclass without port registration SHALL NOT be instantiable.

#### Scenario: [Contract] Browser context provisions browser ports

- **WHEN** a browser render context is instantiated in Direct Pyodide
- **THEN** injecting the DOM, fetch, FFI, history, host, cookie, and media-query ports SHALL return the corresponding browser implementation for each
- **AND** every other registered port SHALL resolve to its browser implementation

#### Scenario: [Contract] Server context provisions server ports

- **WHEN** a server render context is instantiated on the server
- **THEN** injecting the DOM, fetch, FFI, history, host, cookie, and media-query ports SHALL return the corresponding server implementation for each
- **AND** the server cookie port SHALL be initialized with the context cookie header
- **AND** every other registered port SHALL resolve to its server implementation

#### Scenario: [Contract] Subclass without port registration cannot be instantiated

- **WHEN** a subclass does not provide port registration and instantiation is attempted
- **THEN** instantiation SHALL fail with `TypeError`

### Requirement: WebComPyApp shall select the render-context class [REQ-CTX-012]

- **Boundary**: `api`

`WebComPyApp` SHALL accept an optional render-context class at construction. `create_render_context()` SHALL use that class when supplied and SHALL otherwise create a browser context; the server configuration helper SHALL replace the selection with the server class.

#### Scenario: [API] Default selection creates a browser context

- **WHEN** an app is constructed without a render-context class and `create_render_context()` is called
- **THEN** a browser render context SHALL be created

#### Scenario: [API] Supplied class overrides the default

- **WHEN** an app is constructed with the server render-context class supplied and `create_render_context()` is called
- **THEN** a server render context SHALL be created instead of the default

#### Scenario: [API] Server helper replaces the selection

- **WHEN** `configure_server_context(app)` is called and `create_render_context()` is then called
- **THEN** a server render context SHALL be created

### Requirement: RenderContext disposal shall be idempotent and reject post-disposal use [REQ-CTX-013]

- **Boundary**: `contract`

`dispose()` SHALL be idempotent: repeated calls SHALL NOT repeat cleanup or raise. After disposal, reading context state or rendering through the context SHALL raise `RuntimeError`. A context whose construction fails SHALL be disposed and SHALL NOT remain active.

#### Scenario: [Contract] Repeated disposal is a no-op

- **WHEN** `dispose()` is called twice on the same context
- **THEN** the second call SHALL NOT raise and SHALL NOT repeat cleanup

#### Scenario: [Contract] Post-disposal access raises RuntimeError

- **WHEN** context state such as the DI scope or head is read after disposal
- **THEN** `RuntimeError` SHALL be raised

#### Scenario: [Contract] Failed construction disposes the partial context

- **WHEN** render-context construction raises before completion
- **THEN** the partial context SHALL be disposed and SHALL NOT remain the active context

## REMOVED Requirements

### Requirement: RenderContext shall isolate all mutable rendering state per request

**Reason**: Refreshed with a Boundary declaration, a `[REQ-CTX-001]` ID, Direct Pyodide wording, and observable behavior only; private symbol names and fallback mechanics moved to `render-context-invariants`.

**Migration**: See ADDED `REQ-CTX-001` in this delta; permanent isolation mechanics are specified in `render-context-invariants`.

### Requirement: RenderContext shall support disposal of all request-scoped resources

**Reason**: Refreshed with a Boundary declaration and a `[REQ-CTX-002]` ID; fallback restoration mechanics moved to `render-context-invariants` and idempotency specified separately in REQ-CTX-013.

**Migration**: See ADDED `REQ-CTX-002` and `REQ-CTX-013` in this delta.

### Requirement: RenderContext shall render HTML on the server

**Reason**: Refreshed with a Boundary declaration and a `[REQ-CTX-003]` ID.

**Migration**: See ADDED `REQ-CTX-003` in this delta.

### Requirement: WebComPyApp shall retain only immutable definitions

**Reason**: Refreshed with a Boundary declaration and a `[REQ-CTX-004]` ID; private field names replaced with observable immutability, and class selection specified separately in REQ-CTX-012.

**Migration**: See ADDED `REQ-CTX-004` and `REQ-CTX-012` in this delta.

### Requirement: New elements shall default to RenderContext scope

**Reason**: Refreshed with a Boundary declaration and a `[REQ-CTX-005]` ID.

**Migration**: See ADDED `REQ-CTX-005` in this delta.

### Requirement: RenderContext shall integrate with the testing module

**Reason**: Refreshed with a Boundary declaration and a `[REQ-CTX-006]` ID; private provisioning names replaced with automatic subclass provisioning wording.

**Migration**: See ADDED `REQ-CTX-006` in this delta.

### Requirement: Signal graph globals shall use ContextVar for async safety

**Reason**: Refreshed with a Boundary declaration and a `[REQ-CTX-007]` ID; private global and ContextVar names and fallback mechanics moved to `render-context-invariants`, leaving observable isolation only.

**Migration**: See ADDED `REQ-CTX-007` in this delta; permanent signal-state mechanics are specified in `render-context-invariants`.

### Requirement: RenderContext is an ABC with BrowserRenderContext and ServerRenderContext subclasses

**Reason**: Refreshed with a Boundary declaration and a `[REQ-CTX-008]` ID; port provisioning and class-selection details absorbed from the former ABC capability into REQ-CTX-011 and REQ-CTX-012, with private hook names removed.

**Migration**: See ADDED `REQ-CTX-008`, `REQ-CTX-011`, and `REQ-CTX-012` in this delta.

### Requirement: configure_server_context must be called before server-side rendering

**Reason**: Refreshed with a Boundary declaration and a `[REQ-CTX-009]` ID.

**Migration**: See ADDED `REQ-CTX-009` in this delta.

### Requirement: RenderContext shall bind per-context live-client execution state

**Reason**: Refreshed with a Boundary declaration and a `[REQ-CTX-010]` ID; private class-variable, ContextVar, and fallback names moved to `render-context-invariants`, leaving the read-only property and restoration behavior.

**Migration**: See ADDED `REQ-CTX-010` in this delta; permanent binding mechanics are specified in `render-context-invariants`.
