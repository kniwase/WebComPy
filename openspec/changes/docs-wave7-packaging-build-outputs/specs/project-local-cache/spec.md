# Spec Delta

## ADDED Requirements

### Requirement: The CLI shall maintain a project-local cache directory [REQ-CACHE-001]

- **Boundary**: `api`

Each app package SHALL have a cache directory at `{app_package_path}/.webcompy_modules/`, created on first CLI use. It SHALL contain `.gitignore` with content `*`, so cache contents SHALL NOT be tracked by version control.

#### Scenario: [API] First dev server start creates .webcompy_modules

- **WHEN** a developer runs `python -m webcompy start --dev --runtime-serving local` for the first time
- **THEN** `{app_package_path}/.webcompy_modules/` SHALL be created if it does not exist
- **AND** `{app_package_path}/.webcompy_modules/.gitignore` SHALL be created with content `*`
- **AND** downloaded runtime assets SHALL be stored in `{app_package_path}/.webcompy_modules/runtime-assets/{PYODIDE_VERSION}/pyodide/`

#### Scenario: [API] First static site generation creates .webcompy_modules

- **WHEN** a developer runs `python -m webcompy generate --runtime-serving local` for the first time
- **THEN** `{app_package_path}/.webcompy_modules/` SHALL be created if it does not exist
- **AND** `{app_package_path}/.webcompy_modules/.gitignore` SHALL be created with content `*`

#### Scenario: [API] .webcompy_modules is not tracked by git

- **WHEN** a developer runs `git status` in a project where `.webcompy_modules/` has been created
- **THEN** `.webcompy_modules/` SHALL NOT appear as an untracked directory
- **AND** files inside `.webcompy_modules/` SHALL NOT appear as untracked files

### Requirement: The CLI shall store downloaded wheels in the project-local cache [REQ-CACHE-002]

- **Boundary**: `contract`

WASM wheels and Pyodide CDN wheels downloaded for local serving SHALL be stored in `{app_package_path}/.webcompy_modules/pyodide-packages/{PYODIDE_VERSION}/`. A cached wheel SHALL be reused only when its SHA-256 matches the lock entry.

#### Scenario: [Contract] Downloading a WASM wheel

- **WHEN** a developer runs `python -m webcompy start --dev --wasm-serving local`
- **AND** the lock file contains a WASM package entry with `file_name` and `sha256`
- **THEN** the wheel SHALL be downloaded to `{app_package_path}/.webcompy_modules/pyodide-packages/{PYODIDE_VERSION}/{file_name}`
- **AND** subsequent starts SHALL reuse the cached wheel if its SHA-256 matches

#### Scenario: [Contract] Downloading a CDN pure-Python wheel

- **WHEN** a developer runs `python -m webcompy start --dev` with `serve_all_deps=True`
- **AND** the lock file contains a pure-Python package available in the Pyodide CDN
- **THEN** the wheel SHALL be downloaded to `{app_package_path}/.webcompy_modules/pyodide-packages/{PYODIDE_VERSION}/{file_name}`
- **AND** subsequent starts SHALL reuse the cached wheel if its SHA-256 matches

### Requirement: The CLI shall store runtime assets in the project-local cache [REQ-CACHE-003]

- **Boundary**: `contract`

Pyodide runtime assets for `PYODIDE_VERSION` SHALL be stored in `{app_package_path}/.webcompy_modules/runtime-assets/{PYODIDE_VERSION}/pyodide/`. Cached assets SHALL be reused on later builds with no download for those files.

#### Scenario: [Contract] Downloading runtime assets

- **WHEN** a developer runs `python -m webcompy generate --runtime-serving local`
- **THEN** `pyodide.mjs`, `pyodide.asm.wasm`, `pyodide.asm.mjs`, `python_stdlib.zip`, and `pyodide-lock.json` SHALL be stored in `{app_package_path}/.webcompy_modules/runtime-assets/{PYODIDE_VERSION}/pyodide/`
- **AND** subsequent runs SHALL reuse cached assets without downloading them again

### Requirement: The dev server shall serve runtime and WASM assets from disk [REQ-CACHE-004]

- **Boundary**: `api`

When `runtime_serving="local"` or `wasm_serving="local"`, the dev server SHALL serve files from the project-local cache at `/_webcompy-assets/{PYODIDE_VERSION}/pyodide/{file_name}` for runtime assets and `/_webcompy-assets/packages/{file_name}` for WASM wheels.

#### Scenario: [API] Serving a local runtime asset

- **WHEN** a browser requests `/_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide.mjs`
- **AND** `runtime_serving="local"`
- **THEN** the server SHALL return the contents of `{app_package_path}/.webcompy_modules/runtime-assets/{PYODIDE_VERSION}/pyodide/pyodide.mjs`
- **WHEN** a page is served with `runtime_serving="local"`
- **THEN** `#wc-manifest` `pyodide.index_url` SHALL equal `{base_url}_webcompy-assets/{PYODIDE_VERSION}/pyodide/`

#### Scenario: [API] Serving a local WASM wheel

- **WHEN** a browser requests `/_webcompy-assets/packages/{file_name}`
- **AND** `wasm_serving="local"`
- **THEN** the server SHALL return the contents of `{app_package_path}/.webcompy_modules/pyodide-packages/{PYODIDE_VERSION}/{file_name}`

### Requirement: Static site generation shall copy from project-local cache to dist [REQ-CACHE-005]

- **Boundary**: `contract`

During `webcompy generate`, runtime assets SHALL be copied from `.webcompy_modules/runtime-assets/{PYODIDE_VERSION}/pyodide/` to `dist/_webcompy-assets/{PYODIDE_VERSION}/pyodide/`, and WASM wheels SHALL be copied to `dist/_webcompy-assets/packages/`, with no temporary staging directory for either copy.

#### Scenario: [Contract] Generating with local runtime serving

- **WHEN** a developer runs `python -m webcompy generate --runtime-serving local`
- **THEN** runtime assets SHALL be copied from `{app_package_path}/.webcompy_modules/runtime-assets/{PYODIDE_VERSION}/pyodide/` to `dist/_webcompy-assets/{PYODIDE_VERSION}/pyodide/`
- **AND** no temporary directory SHALL be created for runtime asset staging

#### Scenario: [Contract] Generating with local WASM serving

- **WHEN** a developer runs `python -m webcompy generate --wasm-serving local`
- **THEN** WASM wheels SHALL be copied from `{app_package_path}/.webcompy_modules/pyodide-packages/{PYODIDE_VERSION}/` to `dist/_webcompy-assets/packages/`
- **AND** no temporary directory SHALL be created for wheel staging

### Requirement: The global home directory cache SHALL no longer be used [REQ-CACHE-006]

- **Boundary**: `api`

The CLI SHALL NOT read from or write to `~/.cache/webcompy/` or `${XDG_CACHE_HOME}/webcompy/`. All download caching SHALL use the app package `.webcompy_modules/` directory.

#### Scenario: [API] Fresh machine with no ~/.cache/webcompy

- **WHEN** a developer runs `python -m webcompy start --dev --runtime-serving local` on a machine without `~/.cache/webcompy/`
- **THEN** the build SHALL succeed
- **AND** `~/.cache/webcompy/` SHALL NOT be created
- **AND** all downloaded files SHALL be stored in `{app_package_path}/.webcompy_modules/`

#### Scenario: [API] Existing ~/.cache/webcompy is ignored

- **WHEN** a developer has an existing `~/.cache/webcompy/` with cached assets from a previous version
- **AND** runs `python -m webcompy start --dev --runtime-serving local`
- **THEN** the existing global cache SHALL NOT be consulted
- **AND** assets SHALL be downloaded fresh into `.webcompy_modules/` if not already present there

## REMOVED Requirements

### Requirement: The CLI shall maintain a project-local cache directory
**Reason**: Refreshed with a REQ-CACHE identifier and `PYODIDE_VERSION` cache paths.
**Migration**: Replaced by REQ-CACHE-001 in the ADDED Requirements of this delta.

### Requirement: The CLI shall store downloaded wheels in the project-local cache
**Reason**: Refreshed with a REQ-CACHE identifier and a `PYODIDE_VERSION` cache path.
**Migration**: Replaced by REQ-CACHE-002 in the ADDED Requirements of this delta.

### Requirement: The CLI shall store runtime assets in the project-local cache
**Reason**: Refreshed with verified Direct Pyodide runtime asset names and paths.
**Migration**: Replaced by REQ-CACHE-003 in the ADDED Requirements of this delta.

### Requirement: The dev server shall serve runtime and WASM assets from disk
**Reason**: Refreshed with `PYODIDE_VERSION` routes and cache file contents.
**Migration**: Replaced by REQ-CACHE-004 in the ADDED Requirements of this delta.

### Requirement: Static site generation shall copy from project-local cache to dist
**Reason**: Refreshed with a REQ-CACHE identifier and `PYODIDE_VERSION` output paths.
**Migration**: Replaced by REQ-CACHE-005 in the ADDED Requirements of this delta.

### Requirement: The global home directory cache SHALL no longer be used
**Reason**: Refreshed with a REQ-CACHE identifier.
**Migration**: Replaced by REQ-CACHE-006 in the ADDED Requirements of this delta.
