# Spec Delta

## ADDED Requirements

### Requirement: Application configuration shall use type-safe dataclasses [REQ-CONFIG-001]

- **Boundary**: `api`

`WebComPyAppConfig` (browser settings), `WebComPyBuildConfig` (build settings), and `WebComPyServerConfig` (ASGI server settings) SHALL be dataclasses with the defaults stated in this specification. `WebComPyBuildConfig` SHALL take the app module as its first required argument and SHALL nest server settings in its `server` field.

#### Scenario: [API] Minimal application configuration defaults

- **WHEN** a developer creates `WebComPyAppConfig()` without arguments
- **THEN** `base_url` SHALL be `"/"`, `selector` SHALL be `"#webcompy-app"`, `profile` SHALL be `False`, `hydrate` SHALL be `True`, `scroll_restoration` SHALL be `True`, `scripts` SHALL be `[]`, `plugins` SHALL be `[]`, `theme` SHALL be `None`, `loading` SHALL be `None`, `compression_threshold` SHALL be `1024`, and `on_error` SHALL be `None`

#### Scenario: [API] Build configuration derives app and package path

- **WHEN** a developer creates `WebComPyBuildConfig(app_module)` where the app module file is `my_app/app.py` and the module attribute `app` holds the app instance
- **THEN** `app_package_path` SHALL be the `my_app` directory and `app` SHALL be that module attribute value
- **AND** `server` SHALL default to `WebComPyServerConfig()`

#### Scenario: [API] Passing configuration to WebComPyApp

- **WHEN** a developer creates `WebComPyApp(root_component=Root, config=WebComPyAppConfig(base_url="/app/"))`
- **THEN** `app.config.base_url` SHALL be `"/app/"`
- **AND** the router SHALL use `"/app/"` as its base URL

### Requirement: WebComPyAppConfig base_url shall normalize input [REQ-CONFIG-002]

- **Boundary**: `api`

`WebComPyAppConfig.base_url` SHALL normalize any string to `/path/` form with leading and trailing slashes, or `/` when the slash-stripped value is empty.

#### Scenario: [API] Normalizing base URLs

- **WHEN** a developer provides `base_url="myapp"`, `base_url="/myapp"`, `base_url="myapp/"`, or `base_url="/myapp/"`
- **THEN** `base_url` SHALL be `"/myapp/"` in each case
- **WHEN** a developer provides `base_url=""` or `base_url="/"`
- **THEN** `base_url` SHALL be `"/"` in each case

### Requirement: WebComPyAppConfig shall contain only browser-relevant settings [REQ-CONFIG-003]

- **Boundary**: `api`

`WebComPyAppConfig` SHALL contain only `base_url`, `selector`, `profile`, `hydrate`, `scroll_restoration`, `scripts`, `plugins`, `theme`, `loading`, `compression_threshold`, and `on_error`. It SHALL NOT contain build, dependency, worker, or wheel-packaging fields, and SHALL be importable from `webcompy.app` without importing server-only modules.

#### Scenario: [API] Minimal WebComPyAppConfig defaults

- **WHEN** a developer creates `WebComPyAppConfig()`
- **THEN** the defaults SHALL equal those stated in REQ-CONFIG-001

#### Scenario: [API] Custom selector stored

- **WHEN** a developer creates `WebComPyAppConfig(selector="#my-widget")`
- **THEN** `selector` SHALL be `"#my-widget"`

#### Scenario: [API] Browser-environment import loads no server-only modules

- **WHEN** a developer writes `from webcompy.app import WebComPyAppConfig` in a browser environment
- **THEN** the import SHALL succeed and `sys.modules` SHALL NOT contain `webcompy_cli` or `webcompy_server`

#### Scenario: [API] No build-only fields exposed

- **WHEN** a developer inspects a `WebComPyAppConfig()` instance
- **THEN** it SHALL NOT expose `dependencies`, `workers`, or `allow_secret_like_files` attributes

### Requirement: WebComPyBuildConfig shall contain all build-time settings [REQ-CONFIG-004]

- **Boundary**: `api`

`WebComPyBuildConfig` SHALL be importable from `webcompy_cli.config`, take the app module as first required argument plus `app_var="app"`, and derive the app instance and `app_package_path` from the module. It SHALL hold build, resource, serving, worker, and nested `server` settings.

#### Scenario: [API] Minimal WebComPyBuildConfig defaults

- **WHEN** a developer creates `WebComPyBuildConfig(app_module)` for module file `my_app/app.py`
- **THEN** `app_package_path` SHALL be the `my_app` directory and `app` SHALL be the module `app` attribute
- **AND** `dependencies`, `dependencies_from`, `workers`, `resources`, `resource_exclude`, and `version` SHALL be `None`; `serve_all_deps` SHALL be `True`; `standalone` SHALL be `False`; `single_file` SHALL be `False`; `wheel_mode` SHALL be `"bundled"`; `resource_transfer` SHALL be `"used"`; `dist` SHALL be `"dist"`; `static_files_dir` SHALL be `"static"`; `prebuild_dir` SHALL be `".webcompy-build"`; `prerender` SHALL be `"none"`; `lockfile_sync_config` SHALL be `None`; `allow_secret_like_files` SHALL be `()`; `server` SHALL default to `WebComPyServerConfig()`

#### Scenario: [API] Custom app_var selects the app instance

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, app_var="my_app_instance")`
- **THEN** `app` SHALL be the `my_app_instance` module attribute

#### Scenario: [API] Nested server config retained

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, server=WebComPyServerConfig(port=3000, dev=True))`
- **THEN** `server.port` SHALL be `3000` and `server.dev` SHALL be `True`

#### Scenario: [API] Workers mapping retained on build config only

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, workers={"chart": WorkerBuildConfig(dependencies=["numpy"])})`
- **THEN** `workers` SHALL retain the `"chart"` mapping and neither `WebComPyAppConfig` nor `dependencies` SHALL gain worker entries

### Requirement: WebComPyServerConfig shall contain ASGI server settings [REQ-CONFIG-005]

- **Boundary**: `api`

`WebComPyServerConfig` SHALL be importable from `webcompy_cli.config`, SHALL NOT be importable from `webcompy.app`, and SHALL be nested in `WebComPyBuildConfig.server`. Its fields SHALL be `port=8080`, `dev=False`, `mounts=None`, and `plugins=()`.

#### Scenario: [API] Default WebComPyServerConfig

- **WHEN** a developer creates `WebComPyServerConfig()`
- **THEN** `port` SHALL be `8080`, `dev` SHALL be `False`, `mounts` SHALL be `None`, and `plugins` SHALL be `()`

#### Scenario: [API] Not importable from webcompy.app

- **WHEN** a developer attempts `from webcompy.app import WebComPyServerConfig`
- **THEN** an `ImportError` SHALL be raised

#### Scenario: [API] Importable from webcompy_cli.config

- **WHEN** a developer writes `from webcompy_cli.config import WebComPyServerConfig`
- **THEN** the import SHALL succeed

### Requirement: WebComPyApp.run shall use selector from config [REQ-CONFIG-006]

- **Boundary**: `api`

`WebComPyApp.run()` SHALL mount the app into `config.selector` when no selector argument is given. An explicit `selector` argument SHALL override `config.selector` for that call only.

#### Scenario: [API] Running app with default selector

- **WHEN** a developer calls `app.run()` with `WebComPyAppConfig(selector="#webcompy-app")`
- **THEN** the app SHALL mount at the `#webcompy-app` element

#### Scenario: [API] Running app with custom selector

- **WHEN** a developer calls `app.run()` with `WebComPyAppConfig(selector="#my-widget")`
- **THEN** the app SHALL mount at the `#my-widget` element

#### Scenario: [API] Explicit selector argument overrides config

- **WHEN** a developer calls `app.run(selector="#other")` on an app whose config selector is `#my-widget`
- **THEN** the app SHALL mount at the `#other` element for that call

### Requirement: WebComPyApp.__init__ shall not accept profile or hydrate parameters [REQ-CONFIG-007]

- **Boundary**: `api`

`WebComPyApp.__init__` SHALL NOT accept `profile` or `hydrate` keyword arguments. Both settings SHALL be set only through `WebComPyAppConfig`.

#### Scenario: [API] Creating app with profile via config

- **WHEN** a developer creates `WebComPyApp(root_component=Root, config=WebComPyAppConfig(profile=True))`
- **THEN** the app SHALL have profiling enabled

#### Scenario: [API] Creating app with hydrate via config

- **WHEN** a developer creates `WebComPyApp(root_component=Root, config=WebComPyAppConfig(hydrate=False))`
- **THEN** the app SHALL have hydration disabled, subject to REQ-CONFIG-008

#### Scenario: [API] Passing profile to __init__ raises TypeError

- **WHEN** a developer creates `WebComPyApp(root_component=Root, config=WebComPyAppConfig(), profile=True)`
- **THEN** a `TypeError` SHALL be raised

### Requirement: hydrate config field is effective only in live-client contexts [REQ-CONFIG-008]

- **Boundary**: `contract`

The effective hydration setting SHALL equal `config.hydrate AND live-client`, evaluated at access time rather than captured at construction. Outside a live-client render context it SHALL be `False` regardless of `config.hydrate`.

#### Scenario: [Contract] hydrate=True in a live-client context

- **WHEN** the active render context is a live client and `WebComPyAppConfig(hydrate=True)` is configured
- **THEN** the effective hydration setting SHALL be `True`
- **AND** rendering SHALL adopt prerendered DOM nodes

#### Scenario: [Contract] hydrate=True outside a live-client context

- **WHEN** rendering runs on the server, in static generation, under the test renderer, or in a compute worker, and `WebComPyAppConfig(hydrate=True)` is configured
- **THEN** the effective hydration setting SHALL be `False`
- **AND** rendering SHALL NOT adopt prerendered DOM nodes

#### Scenario: [Contract] hydrate=False in a live-client context

- **WHEN** the active render context is a live client and `WebComPyAppConfig(hydrate=False)` is configured
- **THEN** the effective hydration setting SHALL be `False`
- **AND** rendering SHALL build the DOM without adopting prerendered nodes

#### Scenario: [Contract] Module-level app evaluated per context

- **WHEN** an app instance is created at module import time outside any live-client context and later mounts inside a live-client context with `hydrate=True`
- **THEN** the effective hydration setting SHALL be `False` outside and `True` inside, without mutating shared app state

### Requirement: SSR/SSG generated HTML shall use selector from config [REQ-CONFIG-009]

- **Boundary**: `contract`

SSR and SSG HTML generation SHALL use `app.config.selector` to set the mount element ID, with the leading `#` removed.

#### Scenario: [Contract] Generating HTML with default selector

- **WHEN** SSR/SSG generates HTML with `WebComPyAppConfig(selector="#webcompy-app")`
- **THEN** the generated HTML SHALL contain `<div id="webcompy-app">`

#### Scenario: [Contract] Generating HTML with custom selector

- **WHEN** SSR/SSG generates HTML with `WebComPyAppConfig(selector="#my-widget")`
- **THEN** the generated HTML SHALL contain `<div id="my-widget">`

### Requirement: Library usage shall not require server-only imports [REQ-CONFIG-010]

- **Boundary**: `api`

Library usage in a browser SHALL require only imports from `webcompy.app` plus the developer's own components. No import from `webcompy_cli.config` or `webcompy_server` SHALL be required.

#### Scenario: [API] Library usage with minimal imports

- **WHEN** a developer imports `WebComPyApp` and `WebComPyAppConfig` from `webcompy.app`, constructs the app, and calls `run()`
- **THEN** no server-only module SHALL be imported
- **AND** the app SHALL mount and render

### Requirement: WebComPyBuildConfig shall not accept an assets mapping [REQ-CONFIG-011]

- **Boundary**: `api`

`WebComPyBuildConfig` SHALL NOT accept an `assets` argument. Resource inclusion SHALL be controlled by the `resources` and `resource_exclude` fields instead of an assets mapping.

#### Scenario: [API] Passing assets raises TypeError

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, assets={"logo": "images/logo.png"})`
- **THEN** a `TypeError` SHALL be raised naming the unexpected keyword argument

#### Scenario: [API] Omitting assets exposes no assets attribute

- **WHEN** a developer creates `WebComPyBuildConfig(app_module)` without `assets`
- **THEN** reading `config.assets` SHALL raise `AttributeError`

### Requirement: WebComPyBuildConfig.dependencies shall default to None and support auto-population from pyproject.toml [REQ-CONFIG-012]

- **Boundary**: `contract`

`WebComPyBuildConfig.dependencies` SHALL default to `None`. When `None`, the CLI SHALL resolve dependencies from the project manifest group selected by `dependencies_from`. An explicit list SHALL be used unchanged without reading the manifest.

#### Scenario: [Contract] Auto-populating dependencies from an optional-dependencies group

- **WHEN** `WebComPyBuildConfig(app_module, dependencies=None, dependencies_from="browser")` is created and the manifest `[project.optional-dependencies]` contains `browser = ["numpy", "matplotlib"]`
- **THEN** dependency resolution SHALL produce `["numpy", "matplotlib"]`

#### Scenario: [Contract] Explicit dependencies take precedence

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, dependencies=["numpy"])`
- **THEN** resolution SHALL use `["numpy"]` as-is
- **AND** no manifest dependency reading SHALL occur

### Requirement: WebComPyBuildConfig.dependencies_from shall default to None and read project.dependencies [REQ-CONFIG-013]

- **Boundary**: `api`

`WebComPyBuildConfig.dependencies_from` SHALL default to `None`. `None` SHALL select `[project.dependencies]`; a string SHALL select `[project.optional-dependencies.<value>]` from the project manifest.

#### Scenario: [API] Default dependencies_from reads project.dependencies

- **WHEN** `WebComPyBuildConfig(app_module, dependencies=None)` is created without `dependencies_from`
- **THEN** resolution SHALL read `[project.dependencies]` from the project manifest

#### Scenario: [API] Named group reads optional-dependencies

- **WHEN** `dependencies_from="browser"` is configured
- **THEN** resolution SHALL read `[project.optional-dependencies.browser]` from the project manifest

### Requirement: Pure-Python packages in the Pyodide CDN shall be bundled when serve_all_deps is True [REQ-CONFIG-014]

- **Boundary**: `contract`

When `serve_all_deps=True`, pure-Python packages present in the Pyodide CDN distribution SHALL be downloaded at build time and bundled into the app wheel. When `False`, they SHALL NOT be bundled and SHALL be requested by plain package name at runtime.

#### Scenario: [Contract] Pure-Python CDN package with serve_all_deps=True

- **WHEN** `WebComPyBuildConfig(app_module, dependencies=["httpx"], serve_all_deps=True)` is built and `httpx` is a pure-Python package in the Pyodide CDN distribution
- **THEN** `httpx` SHALL be downloaded at build time
- **AND** `httpx` SHALL be bundled into the app wheel

#### Scenario: [Contract] Pure-Python CDN package with serve_all_deps=False

- **WHEN** `WebComPyBuildConfig(app_module, dependencies=["httpx"], serve_all_deps=False)` is built and `httpx` is a pure-Python package in the Pyodide CDN distribution
- **THEN** `httpx` SHALL NOT be bundled into the app wheel
- **AND** `httpx` SHALL appear in `py-config.packages` as a plain package name

### Requirement: WebComPyBuildConfig shall include a wasm_serving field for controlling WASM package delivery [REQ-CONFIG-015]

- **Boundary**: `api`

`WebComPyBuildConfig.wasm_serving` SHALL accept `"cdn"`, `"local"`, or `None`. After construction it SHALL resolve to `"cdn"` unless standalone resolution or an explicit `"local"` applies. `"local"` SHALL download WASM wheel files at build time for same-origin serving.

#### Scenario: [API] Default CDN mode

- **WHEN** a developer creates `WebComPyBuildConfig(app_module)` without `wasm_serving`
- **THEN** `wasm_serving` SHALL be `"cdn"`

#### Scenario: [API] Local WASM serving mode

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, wasm_serving="local")`
- **THEN** WASM wheel files SHALL be downloaded at build time and served from the same origin

### Requirement: WebComPyBuildConfig shall include a runtime_serving field for controlling runtime delivery [REQ-CONFIG-016]

- **Boundary**: `api`

`WebComPyBuildConfig.runtime_serving` SHALL accept `"cdn"`, `"local"`, or `None`. After construction it SHALL resolve to `"cdn"` unless standalone resolution or an explicit `"local"` applies. `"local"` SHALL download all runtime assets at build time for same-origin serving.

#### Scenario: [API] Default CDN mode

- **WHEN** a developer creates `WebComPyBuildConfig(app_module)` without `runtime_serving`
- **THEN** `runtime_serving` SHALL be `"cdn"`
- **AND** runtime assets SHALL be loaded from CDN URLs

#### Scenario: [API] Local runtime serving mode

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, runtime_serving="local")`
- **THEN** all runtime assets SHALL be downloaded at build time and served from the same origin

### Requirement: WebComPyBuildConfig shall include a standalone flag for complete offline capability [REQ-CONFIG-017]

- **Boundary**: `api`

`WebComPyBuildConfig.standalone` SHALL default to `False`. When `True`, `serve_all_deps` SHALL be `True` and unset `wasm_serving`/`runtime_serving` SHALL resolve to `"local"`. Explicitly set serving values SHALL take precedence over standalone defaults.

#### Scenario: [API] Enabling standalone mode with defaults

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, standalone=True)` without individual serving overrides
- **THEN** `serve_all_deps` SHALL be `True`, `wasm_serving` SHALL be `"local"`, and `runtime_serving` SHALL be `"local"`

#### Scenario: [API] Individual overrides take precedence

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, standalone=True, wasm_serving="cdn")`
- **THEN** `wasm_serving` SHALL be `"cdn"`

### Requirement: WebComPyBuildConfig shall include a wheel_mode field for controlling wheel bundling strategy [REQ-CONFIG-018]

- **Boundary**: `api`

`WebComPyBuildConfig.wheel_mode` SHALL be `"bundled"` (default) or `"split"`. `"bundled"` SHALL produce a single app wheel; `"split"` SHALL produce separate framework and app wheels.

#### Scenario: [API] Default bundled mode

- **WHEN** a developer creates `WebComPyBuildConfig(app_module)` without `wheel_mode`
- **THEN** a single bundled wheel SHALL be produced

#### Scenario: [API] Split mode

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, wheel_mode="split")`
- **THEN** two wheels SHALL be produced: the framework wheel and the app wheel

### Requirement: WebComPyAppConfig shall include a plugins field for declarative plugin discovery [REQ-CONFIG-019]

- **Boundary**: `api`

`WebComPyAppConfig.plugins` SHALL be a `list[str]` defaulting to `[]`. Each entry SHALL be a module path with a colon-separated class name, discovered and initialized during `WebComPyApp.__init__`.

#### Scenario: [API] Configuring plugins

- **WHEN** a developer creates `WebComPyAppConfig(plugins=["myapp.plugins:ErudaPlugin"])` and constructs the app
- **THEN** the named plugin class SHALL be discovered and initialized

### Requirement: WebComPyAppConfig shall include a scripts field for declarative conditional script loading [REQ-CONFIG-020]

- **Boundary**: `api`

`WebComPyAppConfig.scripts` SHALL be a `list[PluginScript]` defaulting to `[]`. `PluginScript` SHALL be exported from `webcompy.app` and SHALL carry script attributes, optional inline body, optional condition expression, head placement, and pre-paint placement.

#### Scenario: [API] Default scripts value

- **WHEN** a developer creates `WebComPyAppConfig()` without `scripts`
- **THEN** `scripts` SHALL default to `[]`

#### Scenario: [API] PluginScript importable from webcompy.app

- **WHEN** a developer writes `from webcompy.app import PluginScript` and constructs `PluginScript(attrs={"src": "x.js"}, in_head=True)`
- **THEN** the import SHALL succeed and the instance SHALL retain those values

### Requirement: WebComPyBuildConfig shall include a lockfile_sync_config field [REQ-CONFIG-021]

- **Boundary**: `api`

`WebComPyBuildConfig.lockfile_sync_config` SHALL default to `None`. When set, it SHALL be a `LockfileSyncConfig` importable from `webcompy_cli.config` with `requirements_path=None` and `sync_group=None` defaults.

#### Scenario: [API] Omitting lockfile_sync_config

- **WHEN** a developer creates `WebComPyBuildConfig(app_module)` without `lockfile_sync_config`
- **THEN** `lockfile_sync_config` SHALL be `None`
- **AND** lock file sync SHALL use auto-discovery

#### Scenario: [API] Explicit lockfile sync values retained

- **WHEN** a developer passes `LockfileSyncConfig(requirements_path="reqs.txt", sync_group="browser")`
- **THEN** both values SHALL be retained on the nested config object

### Requirement: App provides ports during bootstrap [REQ-CONFIG-022]

- **Boundary**: `contract`

During `WebComPyApp.__init__`, the environment port implementations SHALL be provided through dependency injection before the root component is constructed, so the root component can inject every port during its first render.

#### Scenario: [Contract] Browser ports provided

- **WHEN** `WebComPyApp.__init__` runs in a browser environment
- **THEN** `BrowserDOMPort`, `BrowserFFIPort`, `BrowserFetchPort`, and `BrowserHistoryPort` implementations SHALL be available via `inject()` during rendering

#### Scenario: [Contract] Server ports provided

- **WHEN** `WebComPyApp.__init__` runs in a server environment
- **THEN** `ServerDOMPort`, `ServerFFIPort`, `ServerFetchPort`, and `ServerHistoryPort` implementations SHALL be available via `inject()` during rendering

#### Scenario: [Contract] Ports provided before root component construction

- **WHEN** `WebComPyApp.__init__` bootstraps the application
- **THEN** ports SHALL be provided before the root component is constructed
- **AND** the root component SHALL have access to all ports during its first render

### Requirement: WebComPyAppConfig.theme shall configure default theme and persistence behavior [REQ-CONFIG-023]

- **Boundary**: `api`

`WebComPyAppConfig.theme` SHALL accept `None` or a dict with `default` (`"light"`, `"dark"`, or `"system"`; default `"system"`) and `persist` (bool; default `True`). Invalid values SHALL raise `TypeError` or `ValueError` at construction. With `persist=True`, theme changes SHALL be written to a `webcompy-theme` cookie.

#### Scenario: [API] Default theme configuration

- **WHEN** a developer sets `WebComPyAppConfig(theme={"default": "dark"})` and no `webcompy-theme` cookie is present
- **THEN** the theme manager SHALL start at `Theme.DARK`
- **AND** the `<html>` element SHALL be rendered with `data-theme="dark"` during SSR

#### Scenario: [API] Persistence disabled

- **WHEN** a developer sets `WebComPyAppConfig(theme={"default": "light", "persist": False})` and a user toggles the theme to dark
- **THEN** the `<html>` element SHALL update to `data-theme="dark"`
- **AND** no `webcompy-theme` cookie SHALL be written
- **AND** on a subsequent page load the theme SHALL return to `Theme.LIGHT`

#### Scenario: [API] Invalid theme default rejected

- **WHEN** a developer sets `WebComPyAppConfig(theme={"default": "sepia"})`
- **THEN** a `ValueError` SHALL be raised at construction

### Requirement: WebComPyAppConfig shall expose compression_threshold for hydration payload compression [REQ-CONFIG-024]

- **Boundary**: `api`

`WebComPyAppConfig.compression_threshold` SHALL default to `1024`. The SSR/SSG hydration payload SHALL be gzip-compressed only when its serialized byte length exceeds the threshold. `None` or `0` SHALL disable compression.

#### Scenario: [API] Default compression threshold

- **WHEN** a developer creates `WebComPyAppConfig()` without `compression_threshold`
- **THEN** `compression_threshold` SHALL be `1024`
- **AND** a payload whose serialized JSON exceeds 1024 bytes SHALL be compressed

#### Scenario: [API] Compression disabled by None or zero

- **WHEN** a developer creates `WebComPyAppConfig(compression_threshold=None)` or `compression_threshold=0`
- **THEN** the hydration payload SHALL NOT be compressed regardless of size

#### Scenario: [API] Custom threshold via config

- **WHEN** a developer creates `WebComPyAppConfig(compression_threshold=4096)`
- **THEN** the payload SHALL be compressed only when its serialized JSON byte length exceeds 4096 bytes

### Requirement: WebComPyAppConfig shall accept a global on_error handler [REQ-CONFIG-025]

- **Boundary**: `api`

`WebComPyAppConfig.on_error` SHALL default to `None`. When set, it SHALL be called once with each exception that escapes all error boundaries. Exceptions raised by the handler itself SHALL be logged and SHALL NOT propagate. When `None`, unhandled errors SHALL be logged.

#### Scenario: [API] Global handler receives uncontained error

- **WHEN** a component raises with no engaging boundary and `on_error` is configured
- **THEN** `on_error` SHALL be called with the exception exactly once per error

#### Scenario: [API] Default logging preserved

- **WHEN** no `on_error` is configured and an uncontained error occurs
- **THEN** the error SHALL be logged

#### Scenario: [API] Handler exception is contained

- **WHEN** the `on_error` handler itself raises
- **THEN** the secondary exception SHALL be logged and SHALL NOT propagate

### Requirement: WebComPyAppConfig shall accept a scroll_restoration flag [REQ-CONFIG-026]

- **Boundary**: `api`

`WebComPyAppConfig.scroll_restoration` SHALL default to `True`. When `True`, browser navigation SHALL save and restore scroll positions. When `False`, the framework SHALL NOT write `history.scrollRestoration` and SHALL NOT save or restore positions.

#### Scenario: [API] Default enabled

- **WHEN** an app is created without specifying `scroll_restoration`
- **THEN** scroll restoration SHALL be active in the browser

#### Scenario: [API] Explicit opt-out

- **WHEN** an app is created with `scroll_restoration=False`
- **THEN** no scroll position SHALL be saved or restored by the framework

### Requirement: WebComPyAppConfig shall accept a loading configuration dict [REQ-CONFIG-027]

- **Boundary**: `api`

`WebComPyAppConfig.loading` SHALL default to `None`. A provided dict SHALL normalize at construction with defaults mode `"auto"`, interaction `"block"`, stages `True`, dormant `True`, messages `{}`, template `None`, reveal delay 350, fade-out 250, timeout 30. Unknown keys, wrong types, or out-of-range integers SHALL raise `TypeError` or `ValueError`.

#### Scenario: [API] Default loading configuration

- **WHEN** a developer creates `WebComPyAppConfig(loading={})`
- **THEN** `loading` SHALL normalize to mode `"auto"`, interaction `"block"`, stages `True`, dormant `True`, reveal delay 350, fade-out 250, timeout 30

#### Scenario: [API] Configuring content mode with passthrough interaction

- **WHEN** a developer creates `WebComPyAppConfig(loading={"mode": "content", "interaction": "passthrough"})`
- **THEN** the normalized config SHALL retain both values and SHALL fill every unset key with its default

#### Scenario: [API] Invalid mode rejected

- **WHEN** a developer creates `WebComPyAppConfig(loading={"mode": "fancy"})`
- **THEN** a `ValueError` SHALL be raised

#### Scenario: [API] Invalid key rejected

- **WHEN** a developer creates `WebComPyAppConfig(loading={"spinner": True})`
- **THEN** a `ValueError` SHALL be raised identifying the unknown key

#### Scenario: [API] Invalid value types rejected

- **WHEN** a developer creates `WebComPyAppConfig(loading={"fade_out_ms": "250"})` or `loading={"dormant": "yes"}`
- **THEN** a `TypeError` SHALL be raised in each case

### Requirement: Build configuration shall provide a resource transfer mode setting [REQ-CONFIG-028]

- **Boundary**: `contract`

`WebComPyBuildConfig.resource_transfer` SHALL be `"used"` (default) or `"all-text"`. `"used"` SHALL embed only resources loaded by each page render context; `"all-text"` SHALL embed every allow-listed text resource in every SSG page. Invalid values SHALL raise an error naming the value and the valid modes. The dev/prod server SHALL always use `"used"`.

#### Scenario: [Contract] Default mode is per-context transfer

- **WHEN** a project configuration does not specify a resource transfer mode
- **THEN** the mode SHALL default to `"used"`
- **AND** each generated page payload SHALL contain only resources that page loaded

#### Scenario: [Contract] Opting into full text-resource transfer

- **WHEN** a project configuration sets the resource transfer mode to `"all-text"`
- **THEN** SSG SHALL embed every allow-listed text resource in every generated page payload

#### Scenario: [Contract] Invalid mode rejected

- **WHEN** a project configuration sets the resource transfer mode to an unsupported value
- **THEN** configuration validation SHALL raise an error naming the invalid value and the supported modes

### Requirement: CLI flags shall override supported build config values [REQ-CONFIG-029]

- **Boundary**: `api`

CLI flags SHALL override `WebComPyBuildConfig` values for the session: `--dev`, `--port`, `--dist`, `--config`, `--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving`, `--runtime-serving`, `--standalone`, `--no-standalone`, and `--wheel-mode`.

#### Scenario: [API] Overriding with --no-serve-all-deps

- **WHEN** a developer runs `python -m webcompy start --dev --no-serve-all-deps`
- **THEN** `serve_all_deps` SHALL be `False` for the session

#### Scenario: [API] Overriding with --wasm-serving local

- **WHEN** a developer runs `python -m webcompy start --dev --wasm-serving local`
- **THEN** `wasm_serving` SHALL be `"local"` for the session

#### Scenario: [API] Overriding with --runtime-serving local

- **WHEN** a developer runs `python -m webcompy start --dev --runtime-serving local`
- **THEN** `runtime_serving` SHALL be `"local"` for the session

#### Scenario: [API] Overriding with --standalone

- **WHEN** a developer runs `python -m webcompy generate --standalone`
- **THEN** `standalone` SHALL be `True` for the session

### Requirement: Single-file CLI flag overrides WebComPyBuildConfig [REQ-CONFIG-030]

- **Boundary**: `api`

`webcompy generate --single-file` SHALL override `WebComPyBuildConfig.single_file` to `True` for the build session, emitting one self-contained HTML file.

#### Scenario: [API] Overriding with --single-file

- **WHEN** a developer runs `python -m webcompy generate --single-file`
- **THEN** `single_file` SHALL be `True` for the session

### Requirement: WorkerBuildConfig dependencies and dependencies_from are mutually exclusive [REQ-CONFIG-031]

- **Boundary**: `contract`

`WorkerBuildConfig` SHALL be importable from `webcompy_cli.config` with `dependencies=None`, `dependencies_from=None`, and `package_path=None`, and SHALL be absent from `webcompy.app`. Setting both `dependencies` and `dependencies_from` SHALL raise `WebComPyCliException` at resolution. `dependencies_from` SHALL read `[project.optional-dependencies.<group>]` from the applicable project manifest.

#### Scenario: [Contract] Explicit dependencies scoped to one worker

- **WHEN** `WorkerBuildConfig(dependencies=["numpy", "matplotlib"])` is assigned to a registered worker name in `WebComPyBuildConfig.workers`
- **THEN** resolution SHALL produce exactly that list for that worker only

#### Scenario: [Contract] Dependency group read from manifest

- **WHEN** `WorkerBuildConfig(dependencies_from="worker-chart")` is configured for a registered worker
- **THEN** resolution SHALL read `[project.optional-dependencies.worker-chart]` from the applicable manifest

#### Scenario: [Contract] Both dependencies and dependencies_from rejected

- **WHEN** both `dependencies` and `dependencies_from` are set on one `WorkerBuildConfig` for a registered worker
- **THEN** resolution SHALL raise `WebComPyCliException` naming the worker

### Requirement: WorkerBuildConfig package_path shall resolve to a valid pure-Python package [REQ-CONFIG-032]

- **Boundary**: `contract`

`WorkerBuildConfig.package_path` SHALL accept a string or path, resolved relative to `app_package_path` when relative. Valid targets SHALL be a direct package directory, a `src`-layout package directory, or a flat-layout package directory, optionally with its own project manifest. Missing, ambiguous, overlapping, reserved-name, or native-binary targets SHALL raise `WebComPyCliException`.

#### Scenario: [Contract] Valid layouts resolve to package name and directory

- **WHEN** `package_path` points to a direct package directory, a `src`-layout package, or a flat-layout package with an optional project manifest
- **THEN** resolution SHALL yield that package name and directory without copying worker code into the main app package

#### Scenario: [Contract] Invalid targets rejected

- **WHEN** `package_path` does not exist, holds multiple ambiguous packages, overlaps `app_package_path` as parent, child, or same directory, resolves to package name `webcompy` or the app package name, or contains `.so`, `.pyd`, or `.dylib` files
- **THEN** resolution SHALL raise `WebComPyCliException` stating the path or purity violation

### Requirement: WebComPyBuildConfig.allow_secret_like_files shall normalize sequences and reject bare strings [REQ-CONFIG-033]

- **Boundary**: `api`

`WebComPyBuildConfig.allow_secret_like_files` SHALL default to `()`. A sequence of non-empty strings SHALL normalize to a tuple. A bare `str` or `bytes`, a non-sequence, or a non-string or empty entry SHALL raise `WebComPyException` at construction. `WebComPyAppConfig` SHALL NOT expose this field.

#### Scenario: [API] Sequence normalized to tuple

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, allow_secret_like_files=["fixtures/mock_credentials.json"])`
- **THEN** `allow_secret_like_files` SHALL equal `("fixtures/mock_credentials.json",)`

#### Scenario: [API] Bare string rejected

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, allow_secret_like_files=".env.example")`
- **THEN** a `WebComPyException` SHALL be raised at construction

### Requirement: WebComPyServerConfig.plugins shall accept a lazy factory [REQ-CONFIG-034]

- **Boundary**: `api`

`WebComPyServerConfig.plugins` SHALL default to `()` and SHALL accept either a sequence of server plugins or a zero-argument callable returning such a sequence. A callable SHALL be stored as given; server plugins SHALL NOT be added to `WebComPyAppConfig.plugins` or browser wheels.

#### Scenario: [API] Lazy factory stored without leaking into browser config

- **WHEN** a developer configures `WebComPyServerConfig(plugins=lambda: [MyDataServerPlugin()])`
- **THEN** the config SHALL store the callable unchanged
- **AND** `WebComPyAppConfig.plugins` SHALL remain unaffected

#### Scenario: [API] Sequence stored as given

- **WHEN** a developer configures `WebComPyServerConfig(plugins=[plugin])` with one server plugin instance
- **THEN** `plugins` SHALL retain that sequence

### Requirement: Browser and server configuration shall remain separated by import boundary [REQ-CONFIG-035]

- **Boundary**: `contract`

Browser configuration SHALL be importable from `webcompy.app` without importing `webcompy_cli.config` or `webcompy_server`; build and server configuration SHALL be importable from `webcompy_cli.config` only. Browser wheels SHALL contain no `webcompy_cli` or `webcompy_server` files. Permanent package-topology rules are governed by `package-topology-invariants` and `architecture-invariants`.

#### Scenario: [Contract] Browser wheel contains only core configuration

- **WHEN** a browser wheel is built
- **THEN** no `webcompy_cli` or `webcompy_server` files SHALL be present
- **AND** `WebComPyAppConfig` SHALL be available from `webcompy.app`
- **AND** `WebComPyBuildConfig` and `WebComPyServerConfig` SHALL NOT be available in the browser environment

#### Scenario: [Contract] Server runtime import does not pull the CLI package

- **WHEN** a server or FaaS runtime imports the lightweight server runtime package entry points
- **THEN** `webcompy_cli` SHALL NOT appear in `sys.modules`

#### Scenario: [Contract] Legacy module path import fails

- **WHEN** a developer writes `from webcompy.cli.config import WebComPyBuildConfig`
- **THEN** an `ImportError` SHALL be raised

### Requirement: WebComPyBuildConfig.workers shall reject unregistered worker names [REQ-CONFIG-036]

- **Boundary**: `contract`

`WebComPyBuildConfig.workers` SHALL be `None` or a mapping of registered worker names to `WorkerBuildConfig` instances. A key absent from the app worker registry, a non-mapping value, or an entry that is not a `WorkerBuildConfig` SHALL raise `WebComPyCliException` at build or lock resolution.

#### Scenario: [Contract] Registered worker mapping retained

- **WHEN** `WebComPyBuildConfig(app_module, workers={"chart": WorkerBuildConfig(dependencies=["numpy"])})` is constructed for a registered `chart` worker
- **THEN** `workers` SHALL retain the mapping and worker dependencies SHALL NOT appear in `WebComPyAppConfig` or `dependencies`

#### Scenario: [Contract] Unknown worker name rejected at resolution

- **WHEN** `workers` contains a key matching no registered worker name
- **THEN** build or lock resolution SHALL raise `WebComPyCliException` naming the unknown worker

## REMOVED Requirements

### Requirement: Application configuration shall use type-safe dataclasses
**Reason**: Refreshed with a REQ-CONFIG identifier, a single Boundary, and verified current defaults.
**Migration**: Replaced by REQ-CONFIG-001 in the ADDED Requirements of this delta.

### Requirement: WebComPyAppConfig base_url shall normalize input
**Reason**: Refreshed with a REQ-CONFIG identifier, a single Boundary, and an added slash-form case.
**Migration**: Replaced by REQ-CONFIG-002 in the ADDED Requirements of this delta.

### Requirement: WebComPyAppConfig shall contain only browser-relevant settings
**Reason**: Refreshed with the verified field list; the duplicate config-separation requirement of the same name is absorbed here.
**Migration**: Replaced by REQ-CONFIG-003 in the ADDED Requirements of this delta; the config-separation counterpart is absorbed there.

### Requirement: WebComPyBuildConfig shall contain all build-time settings
**Reason**: Refreshed with verified current defaults; config-separation build-setting contracts are absorbed here and in REQ-CONFIG-031 to REQ-CONFIG-036.
**Migration**: Replaced by REQ-CONFIG-004 in the ADDED Requirements of this delta; absorbed config-separation contracts continue in REQ-CONFIG-031, REQ-CONFIG-032, REQ-CONFIG-033, and REQ-CONFIG-036.

### Requirement: WebComPyServerConfig shall contain ASGI server settings
**Reason**: Refreshed with verified `mounts` and `plugins` fields; the config-separation counterpart of the same name is absorbed here.
**Migration**: Replaced by REQ-CONFIG-005 in the ADDED Requirements of this delta, with the lazy plugins factory contract in REQ-CONFIG-034; the config-separation counterpart is absorbed there.

### Requirement: WebComPyApp.run shall use selector from config
**Reason**: Refreshed to verified current behavior (config selector by default, explicit argument override); the config-separation counterpart is absorbed here.
**Migration**: Replaced by REQ-CONFIG-006 in the ADDED Requirements of this delta; the config-separation counterpart is absorbed there.

### Requirement: WebComPyApp.__init__ shall not accept profile or hydrate parameters
**Reason**: Refreshed with a REQ-CONFIG identifier; the config-separation counterpart is absorbed here.
**Migration**: Replaced by REQ-CONFIG-007 in the ADDED Requirements of this delta; the config-separation counterpart is absorbed there.

### Requirement: hydrate config field is effective only in live-client contexts
**Reason**: Refreshed to state the dynamic live-client gating without private symbol names.
**Migration**: Replaced by REQ-CONFIG-008 in the ADDED Requirements of this delta.

### Requirement: SSR/SSG generated HTML shall use selector from config
**Reason**: Refreshed with a REQ-CONFIG identifier; the config-separation counterpart is absorbed here.
**Migration**: Replaced by REQ-CONFIG-009 in the ADDED Requirements of this delta; the config-separation counterpart is absorbed there.

### Requirement: Library usage shall not require server-only imports
**Reason**: Refreshed with a REQ-CONFIG identifier; the config-separation counterpart is absorbed here.
**Migration**: Replaced by REQ-CONFIG-010 in the ADDED Requirements of this delta; the config-separation counterpart is absorbed there.

### Requirement: WebComPyBuildConfig.assets shall map keys to file paths
**Reason**: Superseded: the verified current build configuration has no `assets` field; resource inclusion uses `resources` and `resource_exclude`.
**Migration**: Replaced by REQ-CONFIG-011 in the ADDED Requirements of this delta, which states the verified absence of the `assets` argument.

### Requirement: WebComPyBuildConfig.dependencies shall default to None and support auto-population from pyproject.toml
**Reason**: Refreshed with a REQ-CONFIG identifier and contract Boundary.
**Migration**: Replaced by REQ-CONFIG-012 in the ADDED Requirements of this delta.

### Requirement: WebComPyBuildConfig.dependencies_from shall default to None and read project.dependencies
**Reason**: Refreshed with a REQ-CONFIG identifier and both selection cases.
**Migration**: Replaced by REQ-CONFIG-013 in the ADDED Requirements of this delta.

### Requirement: Pure-Python packages in the Pyodide CDN shall be bundled when serve_all_deps is True
**Reason**: Refreshed with a REQ-CONFIG identifier and contract Boundary.
**Migration**: Replaced by REQ-CONFIG-014 in the ADDED Requirements of this delta.

### Requirement: WebComPyBuildConfig shall include a wasm_serving field for controlling WASM package delivery
**Reason**: Refreshed to the verified post-construction resolution to `"cdn"`.
**Migration**: Replaced by REQ-CONFIG-015 in the ADDED Requirements of this delta.

### Requirement: WebComPyBuildConfig shall include a runtime_serving field for controlling PyScript/Pyodide runtime delivery
**Reason**: Refreshed to the verified post-construction resolution to `"cdn"` and scrubbed of the obsolete runtime name in the title.
**Migration**: Replaced by REQ-CONFIG-016 in the ADDED Requirements of this delta.

### Requirement: WebComPyBuildConfig shall include a standalone flag for complete offline capability
**Reason**: Refreshed with a REQ-CONFIG identifier and explicit precedence rule.
**Migration**: Replaced by REQ-CONFIG-017 in the ADDED Requirements of this delta.

### Requirement: WebComPyBuildConfig shall include a wheel_mode field for controlling wheel bundling strategy
**Reason**: Refreshed with a REQ-CONFIG identifier.
**Migration**: Replaced by REQ-CONFIG-018 in the ADDED Requirements of this delta.

### Requirement: WebComPyAppConfig shall include a plugins field for declarative plugin discovery
**Reason**: Refreshed with a REQ-CONFIG identifier.
**Migration**: Replaced by REQ-CONFIG-019 in the ADDED Requirements of this delta.

### Requirement: WebComPyAppConfig shall include a scripts field for declarative conditional script loading
**Reason**: Refreshed to name only the public export path for `PluginScript`.
**Migration**: Replaced by REQ-CONFIG-020 in the ADDED Requirements of this delta.

### Requirement: WebComPyBuildConfig shall include a lockfile_sync_config field
**Reason**: Refreshed with a REQ-CONFIG identifier and retained-values case.
**Migration**: Replaced by REQ-CONFIG-021 in the ADDED Requirements of this delta.

### Requirement: App provides ports during bootstrap
**Reason**: Refreshed to state observable port availability without private registration mechanics.
**Migration**: Replaced by REQ-CONFIG-022 in the ADDED Requirements of this delta.

### Requirement: WebComPyAppConfig.theme shall configure default theme and persistence behavior
**Reason**: Refreshed with a REQ-CONFIG identifier and an invalid-value case.
**Migration**: Replaced by REQ-CONFIG-023 in the ADDED Requirements of this delta.

### Requirement: WebComPyAppConfig shall expose compression_threshold for hydration payload compression
**Reason**: Refreshed with a REQ-CONFIG identifier.
**Migration**: Replaced by REQ-CONFIG-024 in the ADDED Requirements of this delta.

### Requirement: WebComPyAppConfig shall accept a global on_error handler
**Reason**: Refreshed with a REQ-CONFIG identifier.
**Migration**: Replaced by REQ-CONFIG-025 in the ADDED Requirements of this delta.

### Requirement: WebComPyAppConfig shall accept a scroll_restoration flag
**Reason**: Refreshed with a REQ-CONFIG identifier.
**Migration**: Replaced by REQ-CONFIG-026 in the ADDED Requirements of this delta.

### Requirement: WebComPyAppConfig shall accept a loading configuration dict
**Reason**: Refreshed with normalized defaults stated compactly in the body and cases in scenarios.
**Migration**: Replaced by REQ-CONFIG-027 in the ADDED Requirements of this delta.

### Requirement: Build configuration shall provide a resource transfer mode setting
**Reason**: Refreshed with the verified `resource_transfer` field name and error behavior.
**Migration**: Replaced by REQ-CONFIG-028 in the ADDED Requirements of this delta.

### Requirement: CLI flags shall override supported build config values
**Reason**: Refreshed with a REQ-CONFIG identifier.
**Migration**: Replaced by REQ-CONFIG-029 in the ADDED Requirements of this delta.

### Requirement: Single-file CLI flag overrides WebComPyBuildConfig
**Reason**: Refreshed with a REQ-CONFIG identifier.
**Migration**: Replaced by REQ-CONFIG-030 in the ADDED Requirements of this delta.
