# Spec Delta

## MODIFIED Requirements

### Requirement: The framework shall operate in two environments from a single codebase
The same Python source code in the `webcompy` core package SHALL execute correctly both in the browser (via PyScript/Emscripten) and on the server (standard CPython as well as server-side Emscripten/Pyodide FaaS runtimes such as Cloudflare Workers Python where `pyscript` is absent). In the browser, the framework manipulates the DOM directly and responds to user interaction. On the server, it generates HTML strings for SSR and static site generation. No application code written against the `webcompy` core should need to change between environments. The `webcompy-server`, `webcompy-cli`, and `webcompy-testing` packages are server-only — they explicitly do NOT need to function in a PyScript browser client, while `webcompy-server` SHALL remain importable and runnable without `webcompy-cli` across CPython and server-side Emscripten runtimes. The rendering context differs between environments: the browser creates a single long-lived `BrowserRenderContext`, while the server creates and disposes a `ServerRenderContext` per request for SSR and per route for SSG. Port provisioning is delegated to subclass `_register_ports()` methods rather than a monolithic if/else block in base `__init__`.

#### Scenario: Rendering a component in the browser
- **WHEN** a component with Signal-based state and a template is rendered in the browser
- **THEN** the component SHALL create and manage real DOM nodes via a single `BrowserRenderContext`
- **AND** signal updates SHALL modify those DOM nodes directly

#### Scenario: Rendering the same component on the server via SSR
- **WHEN** the same component is rendered during server-side rendering (on CPython or server-side Emscripten/Pyodide)
- **THEN** a fresh `ServerRenderContext` SHALL be created for the request
- **AND** the component SHALL produce an HTML string
- **AND** no DOM manipulation SHALL be attempted
- **AND** `RenderContext.dispose()` SHALL be called after rendering

#### Scenario: Rendering the same component during SSG
- **WHEN** the same component is rendered during static site generation or build-time prebuild prerendering
- **THEN** a `ServerRenderContext` SHALL be created for each route
- **AND** `RenderContext.dispose()` SHALL be called after each route is rendered
- **AND** no state from one route SHALL leak into the next route

### Requirement: The application entry point shall connect all subsystems
`WebComPyApp` SHALL serve as the immutable definition holder that wires together the root component, the router, the reactive head management system via `HeadElement`, and the configuration. It SHALL NOT hold mutable rendering state — all mutable rendering state SHALL belong to `RenderContext`. App-owned diagnostic lifecycle telemetry is the sole exception: `_profile_data` SHALL be owned by the `WebComPyApp` instance and written via `_record_phase`, because the generated bootstrap script records the `pyscript_ready` timestamp before any RenderContext exists; it carries no rendering or request-scoped state. `WebComPyApp` SHALL provide a `create_render_context(path="")` method that creates a fresh `RenderContext` with all request-scoped state (DI scope, ComponentStore, HeadElement, Router). `WebComPyApp._render_context_class` SHALL allow injecting `ServerRenderContext` for server-side rendering. In the browser, `app.run()` SHALL create a single `BrowserRenderContext` internally. On the server, each SSR request SHALL create and dispose its own `ServerRenderContext`. `HeadElement` SHALL manage the `<head>` DOM element or HTML output declaratively. Module-level fallback references (`_app_di_scope`, `_app_instance`) MAY still exist for browser environments where `ContextVar` propagation is unreliable. The `_active_app_context` ContextVar SHALL reference the `RenderContext` instance, not the `WebComPyApp`. `start_defer_after_rendering()` and `end_defer_after_rendering()` SHALL delegate to `RenderContext._defer_depth` and `RenderContext._deferred_callbacks` via `_active_app_context` or the fallback. Build-time and local CLI server entry points (`create_asgi_app`, `run_server`, `generate_static_site`, `prebuild_app`) SHALL live in `webcompy-cli`, while the lightweight prebuilt runtime entry point (`create_prebuilt_asgi_app`) SHALL live in `webcompy-server` so production FaaS and edge deployments do not depend on `webcompy-cli`. Developers SHALL only need to provide a root component and optionally a router and config — the framework handles all internal wiring. There is no conversion between `AppConfig` and any other config type.

#### Scenario: Creating a minimal application with config
- **WHEN** a developer writes `app = WebComPyApp(root_component=MyApp, config=AppConfig(base_url="/app/"))`
- **THEN** the reactive system, component system, and element system SHALL be wired together
- **AND** `HeadElement` SHALL be initialized with the app's `HeadPropsStore`
- **AND** `app.run()` SHALL produce the full UI in the browser
- **AND** `create_asgi_app(app)` SHALL return a mountable ASGI application
- **AND** `create_prebuilt_asgi_app(app, prebuilt)` SHALL return a mountable ASGI application without importing `webcompy-cli`
- **AND** `generate_static_site(app)` SHALL produce static HTML with head content from `HeadElement`

#### Scenario: Creating an application with routing
- **WHEN** a developer writes `app = WebComPyApp(root_component=MyApp, router=router, config=AppConfig(base_url="/app/"))`
- **THEN** `RouterView` and `RouterLink` SHALL be connected to the router via DI
- **AND** URL changes SHALL trigger reactive UI updates
- **AND** the Router SHALL be provided into `app.di_scope`

#### Scenario: Multiple apps in the same process
- **WHEN** two `WebComPyApp` instances are created in the same Python process
- **THEN** each app SHALL have its own `DIScope`
- **AND** `inject()` within one app's component tree SHALL NOT resolve values from the other app's scope
- **AND** in the server/SSG environment, full isolation SHALL be guaranteed through `ContextVar` bindings
- **AND** in the browser (PyScript) environment, a module-level fallback reference exists for DI resolution when `ContextVar` bindings are lost across JS→Python callbacks; this fallback holds the most recently created live app's scope, and disposing an overlapping browser context restores the previous live scope so multi-app isolation is preserved in either disposal order

#### Scenario: App-owned profiling telemetry does not violate render-state isolation
- **WHEN** an app runs with `profile=True` in the browser or serves SSR requests on the server
- **THEN** `WebComPyApp._profile_data` MAY hold startup phase timestamps on the app instance
- **AND** all rendering state (DI scope, ComponentStore, HeadElement, Router) SHALL still belong to `RenderContext`
- **AND** concurrent SSR requests SHALL remain fully isolated from each other and from the app-owned profile data

## ADDED Requirements

### Requirement: The CLI shall provide a prebuild workflow for production SSR, hybrid, and edge deployments
The framework SHALL provide a `prebuild` CLI workflow (`python -m webcompy prebuild`) and `--prebuilt` startup flag (`python -m webcompy start --prebuilt`) alongside `webcompy_server.create_prebuilt_asgi_app()` so build artifacts and configurable pre-rendered HTML are materialized once at build time and served with O(1) cold starts across standalone servers, CPython FaaS containers, and Emscripten edge runtimes.

#### Scenario: Prebuild-then-serve workflow for FaaS or production CLI
- **WHEN** a developer runs `python -m webcompy prebuild` at build time and deploys with `create_prebuilt_asgi_app()` or `python -m webcompy start --prebuilt`
- **THEN** asset resolution, wheel building, and configured HTML prerendering SHALL run only during `prebuild`
- **AND** runtime startup SHALL load the prebuilt manifest directly without modifying the filesystem or rebuilding wheels
