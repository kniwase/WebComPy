# Delta for app-config

## REMOVED Requirements

### Requirement: App provides ports during bootstrap [REQ-CONFIG-022]
**Reason**: Incorrectly stated that `WebComPyApp.__init__` provides environment ports and constructs the root component; in `v0.0.20`, `WebComPyApp.__init__` stores configuration and plugins while `RenderContext.__init__` provisions ports during `create_render_context()` / `app.run()`.
**Migration**: Replaced by `RenderContext creation provisions environment ports [REQ-CONFIG-022]`.

## MODIFIED Requirements

### Requirement: WebComPyBuildConfig shall contain all build-time settings [REQ-CONFIG-004]

- **Boundary**: `api`

`WebComPyBuildConfig` SHALL be importable from `webcompy_cli.config`, take the app module as first required argument plus `app_var="app"`, and derive `app` and `app_package_path`. It SHALL hold build, resource, serving, worker, `pwa`, `static_routes`, and `server` settings.

#### Scenario: [API] Minimal WebComPyBuildConfig defaults

- **WHEN** a developer creates `WebComPyBuildConfig(app_module)` for module file `my_app/app.py`
- **THEN** `app_package_path` SHALL be the `my_app` directory and `app` SHALL be the module `app` attribute
- **AND** `dependencies`, `dependencies_from`, `workers`, `resources`, `resource_exclude`, `version`, `lockfile_sync_config`, and `static_routes` SHALL be `None`; `serve_all_deps` SHALL be `True`; `standalone` SHALL be `False`; `single_file` SHALL be `False`; `wheel_mode` SHALL be `"bundled"`; `resource_transfer` SHALL be `"used"`; `dist` SHALL be `"dist"`; `static_files_dir` SHALL be `"static"`; `prebuild_dir` SHALL be `".webcompy-build"`; `prerender` SHALL be `"none"`; `allow_secret_like_files` SHALL be `()`; `pwa` SHALL default to `PWAConfig()`; `server` SHALL default to `WebComPyServerConfig()`

#### Scenario: [API] Custom app_var selects the app instance

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, app_var="my_app_instance")`
- **THEN** `app` SHALL be the `my_app_instance` module attribute

#### Scenario: [API] Nested server config retained

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, server=WebComPyServerConfig(port=3000, dev=True))`
- **THEN** `server.port` SHALL be `3000` and `server.dev` SHALL be `True`

#### Scenario: [API] Workers mapping retained on build config only

- **WHEN** a developer creates `WebComPyBuildConfig(app_module, workers={"chart": WorkerBuildConfig(dependencies=["numpy"])})`
- **THEN** `workers` SHALL retain the `"chart"` mapping and neither `WebComPyAppConfig` nor `dependencies` SHALL gain worker entries

### Requirement: Pure-Python packages in the Pyodide CDN shall be bundled when serve_all_deps is True [REQ-CONFIG-014]

- **Boundary**: `contract`

When `serve_all_deps=True`, pure-Python packages present in the Pyodide CDN distribution SHALL be downloaded at build time and bundled into the app wheel. When `False`, they SHALL NOT be bundled and SHALL be requested by plain package name in `#wc-manifest` at runtime.

#### Scenario: [Contract] Pure-Python CDN package with serve_all_deps=True

- **WHEN** `WebComPyBuildConfig(app_module, dependencies=["httpx"], serve_all_deps=True)` is built and `httpx` is a pure-Python package in the Pyodide CDN distribution
- **THEN** `httpx` SHALL be downloaded at build time
- **AND** `httpx` SHALL be bundled into the app wheel

#### Scenario: [Contract] Pure-Python CDN package with serve_all_deps=False

- **WHEN** `WebComPyBuildConfig(app_module, dependencies=["httpx"], serve_all_deps=False)` is built and `httpx` is a pure-Python package in the Pyodide CDN distribution
- **THEN** `httpx` SHALL NOT be bundled into the app wheel
- **AND** `httpx` SHALL appear in `#wc-manifest.pyodide.packages` as a plain package name

### Requirement: WebComPyAppConfig.theme shall configure default theme and persistence behavior [REQ-CONFIG-023]

- **Boundary**: `api`

`WebComPyAppConfig.theme` SHALL accept `None` or a dict with `default` (`"light"`, `"dark"`, or `"system"`; default `"system"`) and `persist` (bool; default `True`). Invalid values SHALL raise `TypeError` or `ValueError` at construction. Theme changes SHALL update the reactive dynamic `:root` `color-scheme` style element (never `data-theme` on `<html>`), and with `persist=True` SHALL write `webcompy-theme`.

#### Scenario: [API] Default theme configuration

- **WHEN** a developer sets `WebComPyAppConfig(theme={"default": "dark"})` and no `webcompy-theme` cookie is present
- **THEN** the theme manager SHALL start at `Theme.DARK`
- **AND** SSR HTML SHALL emit a `:root` rule declaring `color-scheme: dark` (with dark tokens) inside `<style data-webcompy-dynamic>` without setting `data-theme` on `<html>`

#### Scenario: [API] Persistence disabled

- **WHEN** a developer sets `WebComPyAppConfig(theme={"default": "light", "persist": False})` and a user toggles the theme to dark
- **THEN** the dynamic style rule SHALL update to `color-scheme: dark` without setting `data-theme` on `<html>`
- **AND** no `webcompy-theme` cookie SHALL be written
- **AND** on a subsequent page load the theme SHALL return to `Theme.LIGHT`

#### Scenario: [API] Invalid theme default rejected

- **WHEN** a developer sets `WebComPyAppConfig(theme={"default": "sepia"})`
- **THEN** a `ValueError` SHALL be raised at construction

### Requirement: WebComPyAppConfig shall expose compression_threshold for hydration payload compression [REQ-CONFIG-024]

- **Boundary**: `api`

`WebComPyAppConfig.compression_threshold` SHALL default to `1024`. The SSR/SSG hydration payload SHALL be zlib-compressed only when its serialized byte length exceeds the threshold. `None` or `0` SHALL disable compression.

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

## ADDED Requirements

### Requirement: RenderContext creation provisions environment ports [REQ-CONFIG-022]

- **Boundary**: `contract`

`WebComPyApp.__init__` SHALL NOT create a DI scope, provision ports, or construct the root component. Instead, `create_render_context()` and `app.run()` SHALL instantiate the environment's `RenderContext` subclass, which provisions environment ports before root component rendering begins.

#### Scenario: [Contract] Browser ports provided on context creation

- **WHEN** a browser render context is created for `app`
- **THEN** `BrowserDOMPort`, `BrowserFFIPort`, `BrowserFetchPort`, and `BrowserHistoryPort` implementations SHALL be available via `inject()` during root rendering

#### Scenario: [Contract] Server ports provided on context creation

- **WHEN** a server render context is created for `app`
- **THEN** `ServerDOMPort`, `ServerFFIPort`, `ServerFetchPort`, and `ServerHistoryPort` implementations SHALL be available via `inject()` during root rendering

#### Scenario: [Contract] App constructor leaves port scope unprovisioned

- **WHEN** `WebComPyApp(root_component=Root)` returns
- **THEN** no DI scope or environment ports SHALL have been provisioned by `__init__`, while ports SHALL be injectable once `create_render_context()` runs
