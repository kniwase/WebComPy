# Spec Delta

## ADDED Requirements

### Requirement: The application shall provide a browser entry point via app.run() [REQ-LIFECYCLE-001]

- **Boundary**: `api`

In a Direct Pyodide browser main thread, `app.run(selector=None)` SHALL mount the app at the given selector or the configured selector, creating one long-lived render context for the session. Outside that environment it SHALL raise `WebComPyException`.

#### Scenario: [API] Running an app with profiling enabled

- **WHEN** an app with profiling enabled runs in the browser
- **THEN** the startup phases SHALL be recorded: runtime ready, init start, imports done, init done, run start, custom elements defined, run done, loading removed, lazy preload start, lazy preloaded
- **AND** the profile summary SHALL be emitted after the loading indicator is removed via a scheduled macro task

#### Scenario: [API] Accessing profile data

- **WHEN** profile data is accessed with profiling enabled
- **THEN** the recorded phase timestamp mapping SHALL be returned
- **WHEN** profile data is accessed with profiling disabled
- **THEN** `None` SHALL be returned

#### Scenario: [API] Running an app with hydration disabled

- **WHEN** an app with hydration disabled runs in the browser
- **THEN** all DOM nodes SHALL be created fresh
- **AND** no prerendered DOM node SHALL be reused during initial render

#### Scenario: [API] Running an app with hydration enabled (default)

- **WHEN** an app with hydration enabled or default runs in the browser
- **THEN** matching prerendered DOM nodes SHALL be adopted
- **AND** only unmatched nodes SHALL be created fresh

#### Scenario: [API] Rendering children with hydration and matching prerendered nodes

- **WHEN** hydration is enabled and prerendered nodes exist for children
- **THEN** each child SHALL adopt its matching prerendered node

#### Scenario: [API] Rendering children with hydration but no prerendered nodes

- **WHEN** hydration is enabled but a child has no prerendered node
- **THEN** that child SHALL fall back to normal creation and mounting

#### Scenario: [API] Running an app with default selector

- **WHEN** `app.run()` is called without a selector in the browser
- **THEN** the app SHALL mount into the element with `id="webcompy-app"`
- **AND** prerendered DOM nodes SHALL be hydrated
- **AND** the loading indicator SHALL be removed after the first render

#### Scenario: [API] Prerendered app root is visible on page load

- **WHEN** HTML is generated with prerendering enabled
- **THEN** the app root element SHALL NOT have a `hidden` attribute
- **AND** prerendered content SHALL be visible beneath the loading overlay

#### Scenario: [API] Non-prerendered app root is hidden on page load

- **WHEN** HTML is generated with prerendering disabled
- **THEN** the app root element SHALL have a `hidden` attribute
- **AND** the content SHALL remain hidden until browser startup

#### Scenario: [API] Running an app with custom selector

- **WHEN** `app.run("#my-container")` is called in the browser
- **THEN** the app SHALL mount into the element matching `#my-container`
- **AND** reactivity, routing, and head management SHALL work as at the default selector

#### Scenario: [API] Calling run() in a non-browser environment

- **WHEN** `app.run()` is called outside a browser main thread
- **THEN** a `WebComPyException` SHALL be raised stating `run()` is browser-only

#### Scenario: [API] Mounting into a non-existent element

- **WHEN** `app.run("#nonexistent")` matches no element
- **THEN** a `WebComPyException` SHALL be raised stating the mount point was not found

### Requirement: SSR/SSG render path skips hydration [REQ-LIFECYCLE-002]

- **Boundary**: `contract`

Server rendering and static generation SHALL render the full component tree without hydration adoption, because hydration is enabled only inside a live client (`is_live_client()`); rendering SHALL complete before the HTML caller proceeds.

#### Scenario: [Contract] SSG output contains routed page content

- **WHEN** static generation produces HTML for a route with a component child
- **THEN** the HTML SHALL contain the full component subtree
- **AND** the routed component element SHALL have non-empty children
- **AND** routed component construction SHALL execute inside the active DI scope

#### Scenario: [Contract] Dev server SSR response contains routed page content

- **WHEN** a client requests a route with a component child from the dev server
- **THEN** the response HTML SHALL contain the full component subtree
- **AND** the routed component element SHALL have non-empty children

#### Scenario: [Contract] SSR/SSG mount element uses the configured selector

- **WHEN** SSR or SSG generates HTML with selector `#my-widget`
- **THEN** the generated mount element SHALL have `id="my-widget"`
- **WHEN** the default selector is configured
- **THEN** the generated mount element SHALL have `id="webcompy-app"`

### Requirement: The profiling summary shall include startup cost clusters beyond the core phases [REQ-LIFECYCLE-003]

- **Boundary**: `api`

With profiling enabled, startup SHALL record custom-elements-defined after bulk custom-element registration, lazy-preload-start when lazy-route preload is scheduled, and lazy-preloaded when it finishes; each phase SHALL record at most once.

#### Scenario: [API] Profiling summary includes the custom-element bulk-registration phase

- **WHEN** a profiled browser app registers named components before hydration
- **THEN** a phase SHALL be recorded after bulk registration completes
- **AND** the summary SHALL show the elapsed span for that phase

#### Scenario: [API] Profiling summary includes the lazy-preload span

- **WHEN** a profiled app with lazy routes runs with preload enabled
- **THEN** preload start and completion phases SHALL both be recorded
- **AND** the summary SHALL show the elapsed span between them

#### Scenario: [API] Phases are recorded at most once

- **WHEN** a phase recording site is reached more than once
- **THEN** only the first occurrence SHALL be retained in the profile data

#### Scenario: [API] Profiling remains disabled by default

- **WHEN** profiling is disabled and an app runs
- **THEN** no phase timestamps SHALL be recorded

### Requirement: The application shall create a RenderContext per request on the server [REQ-LIFECYCLE-004]

- **Boundary**: `contract`

On the server, each request SHALL create a fresh render context owning all mutable rendering state, and disposal after rendering SHALL release it. In the browser, exactly one render context SHALL serve the whole session.

#### Scenario: [Contract] Per-request RenderContext on the server

- **WHEN** the ASGI app serves multiple HTTP requests
- **THEN** each request SHALL use a fresh render context
- **AND** no mutable rendering state SHALL leak between requests
- **AND** the render context SHALL be disposed after HTML generation

#### Scenario: [Contract] Single RenderContext in the browser

- **WHEN** `app.run()` is called in the browser
- **THEN** a single render context SHALL be created internally
- **AND** it SHALL remain active for the entire browser session

### Requirement: The server entry point shall be a module-level function [REQ-LIFECYCLE-005]

- **Boundary**: `api`

Server entry points SHALL be module-level functions `create_asgi_app(app, server_config=None)` and `run_server(app)` accepting a `WebComPyApp`; dev mode SHALL be controlled by `ServerConfig.dev`, with no conversion between config types.

#### Scenario: [API] Creating an ASGI app from a WebComPyApp

- **WHEN** `create_asgi_app(app)` is called on the server
- **THEN** an ASGI application SHALL be returned
- **AND** it SHALL serve all routes, static files, and app packages with default server config

#### Scenario: [API] Creating an ASGI app with custom server config

- **WHEN** `ServerConfig(port=3000, dev=True)` is passed
- **THEN** the app SHALL serve on port 3000 with hot reload enabled

#### Scenario: [API] Starting a dev server with run_server

- **WHEN** `run_server(app)` or the CLI start command runs
- **THEN** a server SHALL start on the configured port (default 8080)
- **AND** hot reload SHALL be enabled by dev config or the `--dev` flag
- **AND** CLI flags SHALL override config file values

#### Scenario: [API] Starting a dev server via CLI with app_import_path

- **WHEN** the CLI starts and project config defines `app_import_path`
- **THEN** the CLI SHALL discover the app instance via `app_import_path`
- **AND** app config SHALL come from the project config file
- **AND** server config SHALL come from the server config file when present

#### Scenario: [API] Starting a dev server via CLI with --app flag

- **WHEN** the CLI starts with `--app my_app.bootstrap:app`
- **THEN** the CLI SHALL import that module and use its `app` attribute
- **AND** the project config file SHALL NOT be required
- **AND** server config SHALL be searched in the app package first, then the project root

### Requirement: The SSG entry point shall be a module-level function [REQ-LIFECYCLE-006]

- **Boundary**: `api`

Static generation SHALL use the module-level `generate_static_site(app=None)`, discovering the app from project configuration when omitted, and SHALL run the whole pipeline inside the app DI scope so injection during rendering succeeds.

#### Scenario: [API] Generating a static site from a WebComPyApp

- **WHEN** `generate_static_site(app)` is called on the server
- **THEN** an output directory SHALL contain prerendered HTML for each route
- **AND** a bundled app wheel SHALL be included and static files SHALL be copied
- **AND** no `CNAME` file and no `.nojekyll` file SHALL be created

#### Scenario: [API] Generating with custom config

- **WHEN** the build output directory is configured as `out`
- **THEN** output SHALL be written to `out`, resolved relative to the app package path

#### Scenario: [API] Generating via CLI with config files

- **WHEN** the CLI generate command runs
- **THEN** the app SHALL be discovered via the project config file or `--app`
- **AND** generate config SHALL come from the server config file (app package first with `--app`)

### Requirement: WebComPyApp shall forward AppDocumentRoot properties [REQ-LIFECYCLE-007]

- **Boundary**: `api`

`WebComPyApp` SHALL forward routes, router mode, path setting, head accessors, scoped styles, scripts, head setters, HTML attributes, and `di_scope` to the active render context, with the fallback, deferral, and error behavior stated in the scenarios.

#### Scenario: [API] Accessing app routes

- **WHEN** `app.routes` is accessed with an active render context
- **THEN** the active context routes SHALL be returned
- **WHEN** no render context is active
- **THEN** the configured router routes SHALL be returned, or `None` without a router

#### Scenario: [API] Setting the path programmatically

- **WHEN** `app.set_path("/users/42")` is called with an active render context
- **THEN** the router SHALL navigate to `/users/42`
- **WHEN** no render context is active on the server
- **THEN** an `AttributeError` SHALL be raised

#### Scenario: [API] Accessing head management

- **WHEN** `app.set_title("My Page")` is called or `app.head` is accessed
- **THEN** the corresponding head value SHALL be stored in the active render context

#### Scenario: [API] Accessing router_mode

- **WHEN** `app.router_mode` is accessed with an active render context
- **THEN** the active router mode SHALL be returned
- **WHEN** no render context is active
- **THEN** the configured router mode, or `history` without a router, SHALL be returned

#### Scenario: [API] Accessing scoped_styles

- **WHEN** `app.scoped_styles` is accessed with an active render context
- **THEN** a mapping of component ids to CSS strings SHALL be returned
- **AND** the mapping SHALL be sorted by component id

#### Scenario: [API] Accessing style (removed)

- **WHEN** `app.style` is accessed
- **THEN** an `AttributeError` SHALL be raised

### Requirement: SSR/SSG entry points shall await pending tasks before context disposal [REQ-LIFECYCLE-008]

- **Boundary**: `contract`

Server rendering entry points SHALL drain all pending async tasks after the render tree completes and before render-context disposal, so work scheduled during rendering finishes inside the still-active DI scope.

#### Scenario: [Contract] Server HTML generation drains tasks before disposal

- **WHEN** server HTML generation renders a page
- **THEN** pending tasks SHALL be drained after rendering completes
- **AND** draining SHALL finish before the render context is disposed

#### Scenario: [Contract] ASGI handler drains tasks before disposal

- **WHEN** the ASGI HTML handler processes a request
- **THEN** pending tasks SHALL be drained after rendering completes
- **AND** draining SHALL finish before the render context is disposed

### Requirement: Hydration shall remain environment-guarded as defense-in-depth [REQ-LIFECYCLE-009]

- **Boundary**: `contract`

Hydration eligibility SHALL evaluate dynamically at render time as configured `hydrate` AND `is_live_client()`, with an explicit test override; outside a live client it SHALL be false even when hydration is configured.

#### Scenario: [Contract] Hydration disabled on server

- **WHEN** hydration is configured but `is_live_client()` is false
- **THEN** hydration SHALL be disabled
- **AND** all children SHALL render via the normal creation path with no adoption pass

#### Scenario: [Contract] Hydration enabled inside a live-client RenderContext

- **WHEN** hydration is configured and `is_live_client()` is true
- **THEN** hydration SHALL be enabled
- **AND** the adoption pass SHALL run before normal child rendering

### Requirement: Browser startup shall register named custom elements before hydration [REQ-LIFECYCLE-010]

- **Boundary**: `contract`

Browser startup SHALL register all currently known named custom elements before adopting prerendered child nodes; server rendering SHALL NOT access the browser custom-element registry.

#### Scenario: [Contract] Starting hydration with named components

- **WHEN** browser startup runs with prerendered named component markup
- **THEN** named custom-element definitions SHALL be registered before hydration
- **AND** hydration SHALL adopt upgraded existing nodes instead of replacing them

#### Scenario: [Contract] Starting without named components

- **WHEN** an application contains only unnamed components
- **THEN** startup SHALL NOT perform custom-element registration
- **AND** the hydration sequence SHALL remain unchanged

#### Scenario: [Contract] Running SSR or SSG

- **WHEN** the application renders through a server entry point
- **THEN** no browser custom-element registry SHALL be accessed
- **AND** generated HTML SHALL contain named custom-element tags

### Requirement: Browser startup shall make named custom elements available before first creation [REQ-LIFECYCLE-011]

- **Boundary**: `contract`

A named component SHALL be registered before its first DOM node creation or hydration adoption, including lazy-route resolutions after startup; registration failure SHALL raise `WebComPyComponentException` and SHALL NOT leave startup silently proceeding.

#### Scenario: [Contract] Resolving a named lazy route

- **WHEN** a lazy route resolves a named component during navigation
- **THEN** the custom element SHALL be registered before wrapper creation or adoption
- **AND** the route SHALL render using the registered custom element

#### Scenario: [Contract] Registration failure during startup

- **WHEN** a named element conflicts with an incompatible existing definition
- **THEN** `app.run()` SHALL raise `WebComPyComponentException`
- **AND** hydration SHALL NOT proceed as if the component were registered

## REMOVED Requirements

### Requirement: The application shall provide a browser entry point via app.run()
**Reason**: Replaced by the refreshed `REQ-LIFECYCLE-001` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-LIFECYCLE-001` in ADDED Requirements above.

### Requirement: SSR/SSG render path skips hydration
**Reason**: Replaced by the refreshed `REQ-LIFECYCLE-002` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-LIFECYCLE-002` in ADDED Requirements above.

### Requirement: The profiling summary shall include startup cost clusters beyond the core phases
**Reason**: Replaced by the refreshed `REQ-LIFECYCLE-003` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-LIFECYCLE-003` in ADDED Requirements above.

### Requirement: The application shall create a RenderContext per request on the server
**Reason**: Replaced by the refreshed `REQ-LIFECYCLE-004` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-LIFECYCLE-004` in ADDED Requirements above.

### Requirement: The server entry point shall be a module-level function
**Reason**: Replaced by the refreshed `REQ-LIFECYCLE-005` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-LIFECYCLE-005` in ADDED Requirements above.

### Requirement: The SSG entry point shall be a module-level function
**Reason**: Replaced by the refreshed `REQ-LIFECYCLE-006` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-LIFECYCLE-006` in ADDED Requirements above.

### Requirement: WebComPyApp shall forward AppDocumentRoot properties
**Reason**: Replaced by the refreshed `REQ-LIFECYCLE-007` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-LIFECYCLE-007` in ADDED Requirements above.

### Requirement: SSR/SSG entry points shall await pending tasks before context disposal
**Reason**: Replaced by the refreshed `REQ-LIFECYCLE-008` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-LIFECYCLE-008` in ADDED Requirements above.

### Requirement: app._hydrate shall remain environment-guarded as defense-in-depth
**Reason**: Replaced by the refreshed `REQ-LIFECYCLE-009` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-LIFECYCLE-009` in ADDED Requirements above.

### Requirement: Browser startup shall register named custom elements before hydration
**Reason**: Replaced by the refreshed `REQ-LIFECYCLE-010` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-LIFECYCLE-010` in ADDED Requirements above.

### Requirement: Browser startup shall make named custom elements available before first creation
**Reason**: Replaced by the refreshed `REQ-LIFECYCLE-011` with a Boundary declaration, public-concept wording, and verified current behavior.
**Migration**: See `REQ-LIFECYCLE-011` in ADDED Requirements above.
