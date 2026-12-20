# Delta Specification: architecture

## MODIFIED Requirements

### Requirement: The framework shall operate in two environments from a single codebase
`webcompy` core source SHALL execute identically in the browser (direct Pyodide/Emscripten via `BrowserRenderContext`) and on the server (CPython or non-browser Emscripten/Pyodide FaaS via per-request/per-route `ServerRenderContext`), delegating port provisioning to subclass `_register_ports()`. `webcompy-server`, `webcompy-cli`, and `webcompy-testing` are server-only, while `webcompy-server` SHALL remain importable without `webcompy-cli` across CPython and server-side Emscripten runtimes.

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
`WebComPyApp` SHALL wire root component, router, `HeadElement`, and `AppConfig` without holding mutable render state (except `_profile_data` written via `_record_phase`, recording `"runtime_ready"` before any `RenderContext` exists). `create_render_context()` SHALL isolate per-request state; `_active_app_context` SHALL reference `RenderContext` with browser fallback refs; CLI entry points live in `webcompy-cli` and `create_prebuilt_asgi_app` lives in `webcompy-server`.

#### Scenario: Creating a minimal application with config
- **WHEN** a developer writes `app = WebComPyApp(root_component=MyApp, config=AppConfig(base_url="/app/"))`
- **THEN** the reactive system, component system, element system, and `HeadElement` SHALL be wired together
- **AND** `app.run()`, `create_asgi_app(app)`, `create_prebuilt_asgi_app(app, prebuilt)` (without `webcompy-cli`), and `generate_static_site(app)` SHALL all work

#### Scenario: Creating an application with routing
- **WHEN** a developer writes `app = WebComPyApp(root_component=MyApp, router=router, config=AppConfig(base_url="/app/"))`
- **THEN** `RouterView` and `RouterLink` SHALL be connected to the router via DI, URL changes SHALL update UI reactively, and the Router SHALL be provided into `app.di_scope`

#### Scenario: Multiple apps in the same process
- **WHEN** two `WebComPyApp` instances are created in the same Python process
- **THEN** each app SHALL have its own `DIScope` isolated via `ContextVar` on server/SSG
- **AND** in the direct-Pyodide browser environment, the module-level fallback restores the previous live scope on overlapping disposal so multi-app isolation holds in either disposal order

#### Scenario: App-owned profiling telemetry does not violate render-state isolation
- **WHEN** an app runs with `profile=True` in the browser or serves SSR requests on the server
- **THEN** `WebComPyApp._profile_data` MAY hold startup timestamps (including `"runtime_ready"`) while all rendering state stays isolated inside `RenderContext`

### Requirement: Global singletons shall be replaced by per-app or DI-provided values
Module-level singletons (`RouterView._instance`, `_default_component_store`, `_root_di_scope`, `Router._instance`, `Component._head_props`) SHALL remain removed; framework code SHALL use `inject()` with internal DI keys and `HeadElement` for head/scoped CSS. Module-level browser fallbacks (`_app_di_scope`, `_app_instance`) SHALL remain in `webcompy` core for JS→Python FFI callbacks where Pyodide does not propagate `ContextVar` bindings.

#### Scenario: Head props and HeadElement are per-app
- **WHEN** `WebComPyApp` is created
- **THEN** it SHALL create a `HeadPropsStore` in app DI, initialize `HeadElement`, and avoid any `Component._head_props` ClassVar

#### Scenario: Two apps with independent state
- **WHEN** two `WebComPyApp` instances exist
- **THEN** each app SHALL have its own `ComponentStore`, `HeadPropsStore`, `HeadElement`, DI scope, scoped CSS collection, and head metadata without cross-interference

### Requirement: Python packages shall be delivered to the browser via wheels
The framework SHALL package only `webcompy` core, user app code, and browser dependencies (excluding server-only packages) with no user JavaScript build step. Pure-Python archives (`.zip`) SHALL be delivered via `#wc-manifest` `pyodide.files` (skipping `micropip` when `pyodide_package_names` is empty), while WASM/wheel packages use `#wc-manifest` `pyodide.packages` via `pyodide.loadPackage()` (falling back to `micropip` only for unresolved packages), across `bundled` and `split` modes.

#### Scenario: Loading an application in the browser
- **WHEN** a user opens a WebComPy application built with `.whl` packaging in their browser
- **THEN** the direct-Pyodide loader SHALL load the bundled or split `.whl` archive(s) containing only `webcompy` core and the application without server-only packages or user JS build steps

#### Scenario: Loading an application without external Pyodide packages in the browser
- **WHEN** a user opens a WebComPy application whose build has empty `pyodide_package_names`
- **THEN** `#wc-manifest` `pyodide.files` SHALL deliver content-hashed `.zip` archive(s) unpacked via `pyodide.unpackArchive()` and `micropip` SHALL NOT be loaded

#### Scenario: Loading an application with external Pyodide packages in the browser
- **WHEN** a user opens a WebComPy application whose build specifies non-empty `pyodide_package_names`
- **THEN** the direct-Pyodide loader SHALL load PEP 427 `.whl` / lockfile packages via `pyodide.loadPackage()` (with conditional `micropip` only when needed) without server-only packages

### Requirement: Hydration shall connect reactive bindings to pre-rendered content
When the browser loads a page with pre-rendered HTML, the framework SHALL reuse existing DOM nodes instead of recreating them, connecting reactive bindings for subsequent updates. This eliminates visible flash and layout shift on initial page load.

#### Scenario: Loading a pre-rendered page
- **WHEN** a user navigates to a WebComPy application
- **THEN** pre-rendered HTML SHALL be visible immediately
- **AND** direct Pyodide SHALL hydrate the existing DOM nodes with reactive bindings without visible flash or layout shift
