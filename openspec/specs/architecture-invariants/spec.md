# architecture-invariants Specification

## Purpose

Permanent architectural invariants for WebComPy's dual-environment structure: one codebase executes in the browser via Direct Pyodide and on the server via CPython, with environment-specific concerns confined to separated packages, per-app state isolation, lazy top-level imports, and single-underscore naming for framework-internal cross-class methods.

## Requirements

### Requirement: Dual-environment execution from a single codebase [INV-ARCH-001]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/app/_render_context.py`, `packages/webcompy-server/src/webcompy_server/_context.py`

The core source SHALL execute in the browser via Direct Pyodide with a browser render context and on the server via CPython or server-side Pyodide with a fresh server render context per request or route. Server-only packages SHALL remain separate from the browser-facing core.

#### Scenario: [Contract] Browser rendering creates real DOM nodes

- **WHEN** a component with signal state and a template is rendered in the browser
- **THEN** the component SHALL create and manage real DOM nodes through one browser render context
- **AND** signal updates SHALL modify those DOM nodes directly

#### Scenario: [Contract] Server rendering produces HTML without DOM access

- **WHEN** the same component is rendered during server-side rendering or static generation
- **THEN** a fresh server render context SHALL be created for the request or route
- **AND** the component SHALL produce an HTML string without DOM manipulation
- **AND** the render context SHALL be disposed after rendering without leaking state to the next request or route

### Requirement: Browser API access gated by environment detection [INV-ARCH-002]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/ports/_browser/_raw.py`, `packages/webcompy/src/webcompy/utils/_environment.py`

The browser proxy SHALL be unavailable on the server and SHALL proxy the browser API in the browser. Code using browser APIs SHALL check availability before access and SHALL surface a clear error when browser APIs are unavailable. Runtime axes SHALL expose browser-main, browser-worker, server, and Emscripten detection.

#### Scenario: [Contract] Environment-safe component code runs in both environments

- **WHEN** a developer writes a component that uses browser APIs behind an availability check
- **THEN** the code SHALL work in the browser
- **AND** server-side rendering and configuration SHALL NOT fail due to missing browser APIs

### Requirement: Application entry point connects subsystems without render state [INV-ARCH-003]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/app/_app.py` (`WebComPyApp._profile_data`, `WebComPyApp._record_phase`, `_active_app_context`)

The application object SHALL wire the root component, router, head element, and application configuration without holding mutable render state. Per-request render state SHALL be isolated in a newly created render context. Profiling timestamps MAY be retained by the application object while rendering state stays isolated.

#### Scenario: [Contract] Minimal application wires all subsystems

- **WHEN** a developer creates an application with a root component and a base URL configuration
- **THEN** the reactive, component, element, and head systems SHALL be wired together
- **AND** browser run, ASGI serving, prebuilt serving, and static generation entry points SHALL all work

#### Scenario: [Contract] Routing application connects router through DI

- **WHEN** a developer creates an application with a router
- **THEN** router views and links SHALL connect to the router through dependency injection
- **AND** URL changes SHALL update the user interface reactively

### Requirement: Per-app and DI-provided state replaces module-level singletons [INV-ARCH-004]

- **Boundary**: `contract`
- **Scope**: `RouterView._instance`, `_default_component_store`, `_root_di_scope`, `Router._instance`, `Component._head_props`, `_app_di_scope`, `_app_instance`

Framework code SHALL use dependency injection and head elements for app-scoped state instead of module-level singletons. Removed singleton registries SHALL NOT return. The two module-level browser fallbacks SHALL remain only for host callbacks where context variables do not propagate.

#### Scenario: [Contract] Head state is per application

- **WHEN** an application is created
- **THEN** it SHALL create head property storage in application dependency injection
- **AND** it SHALL initialize its head element without class-level shared head properties

#### Scenario: [Contract] Two applications keep independent state

- **WHEN** two applications exist in one process
- **THEN** each SHALL have its own component store, head storage, head element, DI scope, and scoped CSS collection

### Requirement: Multiple applications coexist without interference [INV-ARCH-005]

- **Boundary**: `contract`

Each application instance SHALL own its DI scope and render context. Application-scoped state SHALL NOT use global singletons. Concurrent server requests against one application SHALL use independent render contexts, and disposing one context SHALL NOT affect another.

#### Scenario: [Contract] Two browser applications stay isolated

- **WHEN** two applications with different root components run in the browser
- **THEN** each SHALL create its own render context, router, component store, and DI scope
- **AND** components in one application SHALL NOT see DI values from the other

### Requirement: Configuration discovered from webcompy_config or --config [INV-ARCH-006]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-cli/src/webcompy_cli/_utils.py` (`discover_config`), `packages/webcompy-cli/src/webcompy_cli/_argparser.py` (`--config`)

The CLI SHALL discover application and server configuration from the conventional `webcompy_config` module or an explicit `--config` module path exposing a `config` `WebComPyBuildConfig`. Server and generation settings SHALL reside on that object without separate server-file discovery or an app-import flag.

#### Scenario: [Contract] CLI discovers default configuration module

- **WHEN** a developer runs a CLI command without `--config` and `webcompy_config` is importable with a `config` `WebComPyBuildConfig` attribute
- **THEN** the CLI SHALL import `webcompy_config` and read application, build, and server settings from `config`

#### Scenario: [Contract] Explicit --config overrides default discovery

- **WHEN** a developer runs a CLI command with `--config my_pkg.webcompy_config`
- **THEN** the CLI SHALL import that module and resolve `config.app` and `config.server` without consulting a separate server config file

### Requirement: CLI provides start, generate, and init workflows [INV-ARCH-007]

- **Boundary**: `contract`

The framework CLI SHALL provide a start command for live development with hot reload, a generate command for static site generation, and an init command for project scaffolding.

#### Scenario: [Contract] Hot-reload development refreshes the browser

- **WHEN** a developer runs the start command in development mode and edits a Python source file
- **THEN** the dev server SHALL trigger a browser refresh over its reload channel

#### Scenario: [Contract] Static generation emits a deployable site

- **WHEN** a developer runs the generate command
- **THEN** a distribution directory SHALL contain pre-rendered HTML for each route and browser packages
- **AND** the output SHALL be deployable to static hosting

### Requirement: Browser package delivery via wheels and archives [INV-ARCH-008]

- **Boundary**: `contract`

Only the browser-facing core, application code, and browser dependencies SHALL be packaged for the browser, with no user JavaScript build step. Pure-Python archives SHALL be delivered through the host manifest file list, and wheel packages SHALL be loaded through the Direct Pyodide package loader in bundled and split modes.

#### Scenario: [Contract] Wheel application loads without server packages

- **WHEN** a user opens an application built with wheel packaging
- **THEN** the loader SHALL load archives containing only the core and the application
- **AND** server-only packages SHALL NOT be included

#### Scenario: [Contract] Archive-only build skips the package installer

- **WHEN** a build has an empty external package list
- **THEN** the host manifest SHALL deliver content-hashed archives for unpacking
- **AND** the micropip installer SHALL NOT be loaded

### Requirement: Hydration connects reactive bindings to pre-rendered content [INV-ARCH-009]

- **Boundary**: `contract`

When the browser loads pre-rendered HTML, the framework SHALL reuse existing DOM nodes instead of recreating them and SHALL connect reactive bindings for subsequent updates.

#### Scenario: [Contract] Pre-rendered page hydrates without recreating DOM

- **WHEN** a user navigates to an application page with pre-rendered HTML
- **THEN** the pre-rendered HTML SHALL be visible immediately
- **AND** Direct Pyodide SHALL hydrate existing DOM nodes with reactive bindings

### Requirement: Browser API proxy typing reflects server unavailability [INV-ARCH-010]

- **Boundary**: `contract`

The browser proxy SHALL be typed as unavailable on the server so type checkers and IDEs require an availability check before use and provide browser API completion in browser code.

#### Scenario: [Contract] Checked browser access type-checks

- **WHEN** a developer writes browser access behind an availability check
- **THEN** the IDE SHALL offer browser API completion
- **AND** the type checker SHALL understand that the proxy may be unavailable

### Requirement: Prebuild workflow for production SSR and edge deployments [INV-ARCH-011]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy-server/src/webcompy_server/_asgi.py` (`create_prebuilt_asgi_app`)

The framework SHALL provide a prebuild command, a prebuilt startup flag, and a prebuilt ASGI factory so build artifacts and configured pre-rendered HTML are materialized once at build time and served with constant-time cold starts.

#### Scenario: [Contract] Prebuild materializes artifacts before serving

- **WHEN** a developer runs prebuild at build time and serves with the prebuilt factory or flag
- **THEN** asset resolution, wheel building, and HTML prerendering SHALL run only during prebuild
- **AND** runtime startup SHALL load the prebuilt manifest without rebuilding wheels

### Requirement: Top-level imports resolve lazily via PEP 562 [INV-ARCH-012]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/__init__.py` (`_SUBMODULES`, `_LAZY_ATTRS`, `__getattr__`)

Top-level package exports, including `data`, `ui`, `files`, and `storage`, SHALL resolve lazily through PEP 562 module hooks backed by type-checking-only imports. Importing the top-level package SHALL NOT eagerly import unused subsystems or `sqlite3`. Accessing any exported symbol SHALL cache it without circular-import failures, and `dir()` SHALL list every export.

#### Scenario: [Contract] Importing the package avoids eager subsystem loading

- **WHEN** application startup imports the top-level package without referencing optional subsystems such as `webcompy.data`
- **THEN** those submodules and `sqlite3` SHALL NOT be loaded as a side effect

### Requirement: Files submodule and file helpers load lazily [INV-ARCH-013]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/__init__.py` (`files` submodule, file and blob helpers)

The files submodule and its file and blob helpers SHALL be exposed lazily so importing the top-level package does not import the files submodule until a files attribute is accessed.

#### Scenario: [Contract] Files submodule stays unloaded until accessed

- **WHEN** the top-level package is imported in a fresh process
- **THEN** the files submodule SHALL NOT be present in loaded modules
- **AND** accessing the submodule or a re-exported helper SHALL load it on demand

### Requirement: IndexedDB storage symbols re-export lazily [INV-ARCH-014]

- **Boundary**: `contract`
- **Scope**: `packages/webcompy/src/webcompy/__init__.py` (storage symbols), `packages/webcompy/src/webcompy/storage/` module

The storage submodule symbols for IndexedDB state, quota errors, port lookup, and the storage composable SHALL be re-exported lazily from the top-level package.

#### Scenario: [Contract] Storage symbols resolve on demand

- **WHEN** caller code imports the storage composable and quota error from the top-level package
- **THEN** both names SHALL resolve identically to their storage submodule definitions

### Requirement: Framework-internal cross-class methods use single-underscore naming [INV-ARCH-015]

- **Boundary**: `contract`

Methods invoked from closely coupled framework code in another class SHALL use a single leading underscore, not name-mangled double underscores. Double-underscore names SHALL be reserved for members private to their defining class and never referenced from another class. Single-underscore members SHALL remain outside the public API.

#### Scenario: [Contract] Renamed internal method stays non-public

- **WHEN** a framework-internal method is invoked from coupled code in another class
- **THEN** the single-underscore name SHALL be used for the call
- **AND** no new public method SHALL be introduced
