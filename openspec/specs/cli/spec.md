# CLI

## Purpose

The command-line interface bridges development and deployment with three core workflows: a live-reload development server (`start`), a static site generator (`generate`), and project scaffolding (`init`), alongside prebuilding (`prebuild`), lockfile synchronization (`lock`), and browser inspection (`inspect`). CLI functionality lives in the `webcompy_cli` package as the canonical import path.

## Requirements

### Requirement: The dev server shall serve the application with hot-reload [REQ-CLI-001]

- **Boundary**: `api`

`python -m webcompy start --dev` and `run_server(app)` SHALL start a Starlette and uvicorn server serving the application with SSE-based hot-reload. `--dev` SHALL override `WebComPyServerConfig.dev` to `True` and `--port` SHALL override `WebComPyServerConfig.port`; server settings SHALL come from the build configuration server object.

#### Scenario: [API] Starting dev server via CLI

- **WHEN** a developer runs `python -m webcompy start --dev`
- **THEN** the server SHALL start with hot-reload enabled
- **AND** `WebComPyServerConfig.dev` SHALL be overridden to `True`

#### Scenario: [API] Starting dev server with custom port

- **WHEN** a developer runs `python -m webcompy start --port 3000`
- **THEN** the server SHALL start on port 3000
- **AND** `--port` SHALL override `WebComPyServerConfig.port`

### Requirement: The generate command shall produce deployable static files [REQ-CLI-002]

- **Boundary**: `api`

`python -m webcompy generate` SHALL generate a deployable static site into the configured dist directory, running the whole generation pipeline inside the application DI scope. `--dist` SHALL override the configured dist directory for the invocation.

#### Scenario: [API] Generating via the generate command

- **WHEN** a developer runs `python -m webcompy generate` with an application configuration
- **THEN** a static site SHALL be generated in the `dist` directory
- **AND** generation SHALL run inside the application DI scope

#### Scenario: [API] Generating with custom dist via --dist flag

- **WHEN** a developer runs `python -m webcompy generate --dist out`
- **THEN** static files SHALL be generated in the `out` directory
- **AND** `--dist` SHALL override the configured dist directory

### Requirement: The init command shall scaffold a new project [REQ-CLI-003]

- **Boundary**: `api`

`webcompy init [directory]` (and `python -m webcompy init [directory]`) SHALL scaffold `__init__.py`, `app/__init__.py`, `app/app.py`, `app/static/`, and `webcompy_config.py` importing `WebComPyBuildConfig` from `webcompy_cli.config`. Direct zero-argument `init_project()` calls SHALL remain non-interactive.

#### Scenario: [API] Scaffolding a new project

- **WHEN** a developer runs `webcompy init my-app --yes` in an empty temporary directory
- **THEN** exit code SHALL be `0` and `my-app/__init__.py`, `my-app/app/__init__.py`, `my-app/app/app.py`, `my-app/app/static/`, and `my-app/webcompy_config.py` SHALL be created (and `bootstrap.py` SHALL NOT be created)
- **AND** `webcompy_config.py` SHALL contain `from webcompy_cli.config import WebComPyBuildConfig`

#### Scenario: [API] Zero-argument init_project remains backward compatible

- **WHEN** Python code calls `init_project()` with no arguments inside an empty directory
- **THEN** it SHALL scaffold the starter `reactive-view` `showcase` project non-interactively with `app/app.py`, `app/router.py`, `app/static/`, and `webcompy_config.py`

### Requirement: Application configuration shall be discovered via --config or webcompy_config.py [REQ-CLI-004]

- **Boundary**: `api`

The CLI SHALL import the module named by `--config`, otherwise `webcompy_config` from the current working directory, and SHALL read its `config` attribute as a `WebComPyBuildConfig`. The app instance, app package path, and server settings SHALL be derived from that instance. With neither source, the CLI SHALL fail naming both options.

#### Scenario: [API] Discovery via --config flag

- **WHEN** a developer runs `python -m webcompy start --config path.to.my_config`
- **THEN** the CLI SHALL import `path.to.my_config` and read its `config` attribute
- **AND** the app instance, app package path, and server settings SHALL be derived from `config`

#### Scenario: [API] Discovery via root-level webcompy_config.py

- **WHEN** a developer runs `python -m webcompy start` without `--config` and `webcompy_config.py` exists at the project root with `config = WebComPyBuildConfig(app, ...)`
- **THEN** the CLI SHALL import `webcompy_config` and read its `config` attribute

#### Scenario: [API] No config file and no --config flag

- **WHEN** a developer runs `python -m webcompy start` without `--config` and no `webcompy_config.py` exists at the project root
- **THEN** the CLI SHALL fail with `No python module named 'webcompy_config'. Provide --config flag or create webcompy_config.py.`

### Requirement: The dev server and SSG shall support both bundled and split wheel mode [REQ-CLI-005]

- **Boundary**: `contract`

Builds SHALL produce wheels served from `/_webcompy-app-package/`: one bundled wheel, or a framework wheel (core `webcompy` only, no CLI/server/testing packages) plus an app wheel with bundled dependencies.

| `wheel_mode` | Wheels |
| :--- | :--- |
| `"bundled"` (default) | one wheel: core, app, bundled deps |
| `"split"` | framework wheel + app wheel with deps |

#### Scenario: [Contract] Bundled mode with serve_all_deps=True

- **WHEN** a developer runs `python -m webcompy start --dev` with `serve_all_deps=True` (default)
- **THEN** the server SHALL build a single wheel containing the core package, app code, and all pure-Python dependencies
- **AND** `#wc-manifest.pyodide.packages` SHALL contain only the app wheel URL and WASM package names

#### Scenario: [Contract] Bundled mode with serve_all_deps=False

- **WHEN** a developer runs `python -m webcompy start --dev --no-serve-all-deps`
- **THEN** the server SHALL build a single wheel containing the core package, app code, and locally bundled dependencies only
- **AND** `#wc-manifest.pyodide.packages` SHALL contain the app wheel URL, WASM package names, and CDN pure-Python package names

#### Scenario: [Contract] Split mode in the dev server

- **WHEN** a developer runs `python -m webcompy start --dev` with `wheel_mode="split"`
- **THEN** the server SHALL build two wheels: a framework wheel and an app wheel with dependencies
- **AND** the framework wheel SHALL receive `Cache-Control: max-age=86400, must-revalidate`
- **AND** the app wheel SHALL receive `Cache-Control: no-cache` in dev mode

#### Scenario: [Contract] Split mode in static generation

- **WHEN** a developer runs `python -m webcompy generate` with `wheel_mode="split"`
- **THEN** two wheel files SHALL be placed in `dist/_webcompy-app-package/`
- **AND** the generated HTML SHALL reference both wheel URLs and WASM package names

### Requirement: Dependency classification behavior SHALL depend on serve_all_deps [REQ-CLI-006]

- **Boundary**: `contract`

`serve_all_deps` SHALL determine handling of pure-Python packages available in the Pyodide CDN. Dependencies SHALL be classified using Pyodide lock data and local package inspection.

| `serve_all_deps` | CDN pure-Python package | In app wheel | In `#wc-manifest.pyodide.packages` |
| :--- | :--- | :--- | :--- |
| `True` (default) | downloaded and bundled | yes | no |
| `False` | loaded from the CDN by name | no | yes, with WASM names |

#### Scenario: [Contract] serve_all_deps=True (default)

- **WHEN** `serve_all_deps=True` and a pure-Python package is in the Pyodide CDN
- **THEN** it SHALL be downloaded and bundled into the app wheel
- **AND** it SHALL NOT appear in `#wc-manifest.pyodide.packages`

#### Scenario: [Contract] serve_all_deps=False

- **WHEN** `serve_all_deps=False` and a pure-Python package is in the Pyodide CDN
- **THEN** it SHALL be loaded from the CDN by name via `#wc-manifest.pyodide.packages`
- **AND** it SHALL NOT be bundled into the app wheel

### Requirement: The CLI shall download pure-Python packages from Pyodide CDN when serve_all_deps is True [REQ-CLI-007]

- **Boundary**: `contract`

When `serve_all_deps=True`, the CLI SHALL download pure-Python package wheels from the Pyodide CDN, verify their SHA256 hashes against the lock file, cache them locally, extract them, and bundle them into the app wheel.

#### Scenario: [Contract] Downloading and bundling CDN packages

- **WHEN** a developer runs `python -m webcompy start --dev` with `serve_all_deps=True` and the lock file contains pure-Python packages with `in_pyodide_cdn=True`
- **THEN** those packages SHALL be downloaded from the Pyodide CDN
- **AND** their SHA256 hashes SHALL be verified against the lock file
- **AND** the wheels SHALL be extracted and bundled into the app wheel

### Requirement: The CLI shall pass CDN pure-Python package names to HTML when serve_all_deps is False [REQ-CLI-008]

- **Boundary**: `contract`

When `serve_all_deps=False`, pure-Python packages available in the Pyodide CDN SHALL be loaded from the CDN by name. Their package names SHALL appear in `#wc-manifest.pyodide.packages` alongside WASM package names and SHALL NOT be bundled into the app wheel.

#### Scenario: [Contract] Starting dev server with serve_all_deps=False

- **WHEN** a developer runs `python -m webcompy start --dev --no-serve-all-deps` and the lock file contains pure-Python packages with `in_pyodide_cdn=True`
- **THEN** those package names SHALL appear in `#wc-manifest.pyodide.packages`
- **AND** those packages SHALL NOT be bundled into the app wheel

#### Scenario: [Contract] Generating static site with serve_all_deps=False

- **WHEN** a developer runs `python -m webcompy generate --no-serve-all-deps`
- **THEN** CDN pure-Python package names SHALL appear in the generated HTML `#wc-manifest.pyodide.packages`
- **AND** the app wheel SHALL NOT contain those packages

### Requirement: The webcompy lock command shall generate or update the lock file [REQ-CLI-009]

- **Boundary**: `api`

Running `webcompy lock` SHALL generate or update `webcompy-lock.json` in the app package directory, recording Pyodide CDN package versions, bundled package versions and sources, and the Pyodide version used for classification. An unchanged dependency set SHALL reuse the validated lock file without network requests.

#### Scenario: [API] Generating a lock file

- **WHEN** a developer runs `webcompy lock` with `dependencies=["flask", "numpy"]`
- **THEN** `webcompy-lock.json` SHALL be created in the app package directory

#### Scenario: [API] Lock file already exists and dependencies unchanged

- **WHEN** `webcompy-lock.json` exists and the configured dependencies match the lock file
- **THEN** the existing lock file SHALL be validated and reused without network requests

#### Scenario: [API] Lock file is stale

- **WHEN** `webcompy-lock.json` exists but the configured dependencies have changed
- **THEN** the lock file SHALL be regenerated

### Requirement: The lock file shall be auto-generated on start and generate [REQ-CLI-010]

- **Boundary**: `api`

The `webcompy start` and `webcompy generate` commands SHALL generate `webcompy-lock.json` before building wheels whenever it does not exist or is stale against the configured dependencies.

#### Scenario: [API] Starting dev server without lock file

- **WHEN** a developer runs `python -m webcompy start --dev` without a `webcompy-lock.json`
- **THEN** the lock file SHALL be automatically generated before building wheels

#### Scenario: [API] Generating static site with stale lock file

- **WHEN** a developer runs `python -m webcompy generate` and the lock file is stale
- **THEN** the lock file SHALL be regenerated before building wheels

### Requirement: The webcompy lock command shall support dependency export, sync, and install operations [REQ-CLI-011]

- **Boundary**: `api`

`webcompy lock` SHALL support mutually exclusive `--export`, `--sync`, and `--install` (lockfile-sync configured); with no flag it SHALL generate or update the lock file.

| Flag | Behavior |
| :--- | :--- |
| `--export` | pinned `requirements.txt` from the lock file |
| `--sync` | compare with `requirements.txt` / `pyproject.toml` sync group |
| `--install` | export, then `uv pip install -r <path>` if `uv` exists, else `<python> -m pip install -r <path>` |

#### Scenario: [API] Running webcompy lock --export

- **WHEN** a developer runs `webcompy lock --export`
- **THEN** a `requirements.txt` file SHALL be generated containing pinned versions for all locally required packages from the lock file

#### Scenario: [API] Running webcompy lock --sync with sync_group configuration

- **WHEN** the configuration sets `LockfileSyncConfig(sync_group="browser")` and a developer runs `webcompy lock --sync`
- **THEN** the command SHALL compare `[project.optional-dependencies.browser]` from `pyproject.toml` against the lock file

#### Scenario: [API] Running webcompy lock --install

- **WHEN** a developer runs `webcompy lock --install`
- **THEN** `uv pip install -r <path>` SHALL be executed if `uv` is available, otherwise the current Python `-m pip install -r <path>` SHALL be executed

### Requirement: The dev server shall serve runtime assets locally [REQ-CLI-012]

- **Boundary**: `contract`

With `runtime_serving="local"`, the dev server SHALL serve the five Pyodide runtime files (`pyodide.mjs`, `pyodide.asm.mjs`, `pyodide.asm.wasm`, `python_stdlib.zip`, `pyodide-lock.json`) under `/_webcompy-assets/{PYODIDE_VERSION}/pyodide/`, alongside the hashed host runtime bundles under `/_webcompy-runtime/`.

#### Scenario: [Contract] Dev server with runtime_serving=local serves all runtime files

- **WHEN** a developer starts the dev server with `runtime_serving="local"`
- **THEN** the five Pyodide runtime files SHALL be available at `/_webcompy-assets/{PYODIDE_VERSION}/pyodide/{filename}`
- **AND** no `core.js` or `core.css` bundle files SHALL be served

### Requirement: The dev server shall serve runtime and WASM assets from disk [REQ-CLI-013]

- **Boundary**: `contract`

With `runtime_serving="local"` or `wasm_serving="local"`, the dev server SHALL serve assets directly from the project-local cache directory by streaming from disk, without fully loading a file into memory before the response begins.

#### Scenario: [Contract] Serving a local runtime asset

- **WHEN** a browser requests `/_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide.mjs` and `runtime_serving="local"`
- **THEN** the server SHALL stream the file from the project-local cache directory
- **AND** the file SHALL NOT be fully loaded into memory before the response begins

### Requirement: Downloaded runtime assets SHALL be verified against lock file hashes [REQ-CLI-014]

- **Boundary**: `contract`

With `runtime_serving="local"`, the CLI SHALL compute SHA256 hashes of downloaded runtime assets and verify them against lock file `runtime_assets` entries. A first build SHALL record asset URLs and computed hashes in the lock file.

#### Scenario: [Contract] First build with runtime_serving=local

- **WHEN** a developer runs `webcompy generate --runtime-serving local` for the first time
- **THEN** runtime assets SHALL be downloaded and their SHA256 hashes computed
- **AND** the lock file SHALL be updated with `runtime_assets` entries containing URLs and computed SHA256 hashes

#### Scenario: [Contract] Subsequent build with runtime_serving=local

- **WHEN** a developer runs `webcompy generate --runtime-serving local` and the lock file contains `runtime_assets` with SHA256 hashes
- **THEN** downloaded runtime assets SHALL be verified against the lock file hashes

### Requirement: Generated HTML shall serialize the loading configuration onto the loading element [REQ-CLI-015]

- **Boundary**: `contract`

Every generated page SHALL serialize the resolved loading configuration so behavior is derivable from the DOM: `#webcompy-loading` SHALL carry `data-wc-mode`, `data-wc-interaction` (content mode), and `data-wc-fade` attributes plus `--wc-delay`/`--wc-fade` variables, the controller configuration SHALL embed the resolved timeout, and dormant pages SHALL carry the boot-state class on `<body>`.

#### Scenario: [Contract] Default serialization

- **WHEN** a page is generated with the default loading configuration
- **THEN** the `#webcompy-loading` element SHALL carry `data-wc-*` attributes reflecting the defaults
- **AND** in `content` mode the `<body>` element SHALL carry the boot-state class

#### Scenario: [Contract] Custom values serialized

- **WHEN** a page is generated with `loading={"fade_out_ms": 400, "interaction": "inert"}`
- **THEN** the `#webcompy-loading` element attributes SHALL reflect those values

#### Scenario: [Contract] Custom template receives resolved mechanic attributes

- **WHEN** a custom template's `#webcompy-loading` element does not set mechanic attributes
- **THEN** generation SHALL inject the resolved `data-wc-mode`, `data-wc-interaction` (content mode), and `data-wc-fade` attributes, plus `--wc-delay`/`--wc-fade` style variables, onto the element
- **AND** attributes set by the template author SHALL be preserved unchanged

### Requirement: Custom loading templates shall be validated at generation time [REQ-CLI-016]

- **Boundary**: `api`

A custom loading `template` (markup string, or file path resolved relative to the app package directory) SHALL contain exactly one element with `id="webcompy-loading"`; otherwise generation SHALL fail naming the missing contract. A missing template file SHALL fail generation naming the path. A template with none of the documented progress hooks SHALL succeed with a warning.

#### Scenario: [API] Valid custom template

- **WHEN** a custom template contains `id="webcompy-loading"` and at least one documented hook
- **THEN** generation SHALL succeed and the generated page SHALL contain the custom markup
- **WHEN** a custom template contains `id="webcompy-loading"` and none of the documented hooks
- **THEN** generation SHALL succeed with a warning

#### Scenario: [API] Missing contract ID fails generation

- **WHEN** a custom template lacks `id="webcompy-loading"`
- **THEN** generation SHALL fail with an error naming the missing contract

#### Scenario: [API] Missing template file fails generation

- **WHEN** `template` references a file path that does not exist relative to the app package
- **THEN** generation SHALL fail with an error naming the path

### Requirement: Temporary directories used for runtime asset downloads SHALL be cleaned up [REQ-CLI-017]

- **Boundary**: `contract`

Temporary directories created to extract CDN pure-Python wheels for bundling during `webcompy start` or `webcompy generate` SHALL be removed after bundling completes.

#### Scenario: [Contract] Temporary directory cleanup after CDN wheel extraction

- **WHEN** `webcompy generate` or `webcompy start` with `serve_all_deps=True` completes and CDN pure-Python wheels were extracted for bundling
- **THEN** any temporary directories created for wheel extraction SHALL be removed

### Requirement: Runtime-local HTML shall reference local runtime asset URLs and configure Pyodide for local runtime serving [REQ-CLI-018]

- **Boundary**: `contract`

In runtime-local mode (non-single-file), generated HTML SHALL set `#wc-manifest.pyodide.index_url` to `{base_url}_webcompy-assets/{PYODIDE_VERSION}/pyodide/` and `#wc-manifest.pyodide.lockfile_url` to `{base_url}_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide-lock.json`, and SHALL NOT reference CDN runtime URLs.

#### Scenario: [Contract] Runtime-local manifest URLs

- **WHEN** runtime-local mode is enabled
- **THEN** `#wc-manifest.pyodide.index_url` SHALL equal `/{base_url_prefix}_webcompy-assets/{PYODIDE_VERSION}/pyodide/`
- **AND** `#wc-manifest.pyodide.lockfile_url` SHALL equal `/{base_url_prefix}_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide-lock.json`
- **AND** no `core.js` or `core.css` tags SHALL be emitted

#### Scenario: [Contract] Non-runtime-local HTML is unchanged

- **WHEN** `runtime_serving="cdn"` (default)
- **THEN** `#wc-manifest.pyodide.index_url` SHALL reference the Pyodide CDN URL for `PYODIDE_VERSION`

### Requirement: CLI --wheel-mode flag shall override WebComPyBuildConfig.wheel_mode [REQ-CLI-019]

- **Boundary**: `api`

The `start`, `generate`, and `prebuild` subcommands SHALL accept `--wheel-mode <mode>` where `<mode>` is `"bundled"` or `"split"`. The flag SHALL override `wheel_mode` for the invocation.

#### Scenario: [API] Overriding with --wheel-mode split

- **WHEN** a developer runs `python -m webcompy start --dev --wheel-mode split`
- **THEN** split mode SHALL be used regardless of the configured `wheel_mode`

### Requirement: The CLI shall accept --runtime-serving value flag [REQ-CLI-020]

- **Boundary**: `api`

The `start`, `generate`, `prebuild`, and `inspect serve` subcommands SHALL accept `--runtime-serving <mode>` where `<mode>` is `"cdn"` or `"local"`. The flag SHALL override `runtime_serving` for the invocation.

#### Scenario: [API] Overriding with --runtime-serving local

- **WHEN** a developer runs `python -m webcompy start --dev --runtime-serving local`
- **THEN** `runtime_serving` SHALL be `"local"` for the session
- **WHEN** a developer runs `webcompy inspect serve --config my_app.config --runtime-serving local`
- **THEN** `runtime_serving` SHALL be `"local"` for the session

### Requirement: The CLI shall support standalone build mode as an orchestration of all local-serving modes [REQ-CLI-021]

- **Boundary**: `api`

With `standalone=True` (set by configuration or `--standalone`), the CLI SHALL enable local runtime and WASM serving, download required assets from the CDN into the output, bundle CDN pure-Python packages into the app wheel, and reference local asset URLs in generated HTML.

#### Scenario: [API] Generating a standalone static site

- **WHEN** a developer runs `python -m webcompy generate --standalone`
- **THEN** Pyodide runtime assets SHALL be downloaded to `dist/_webcompy-assets/{PYODIDE_VERSION}/pyodide/`
- **AND** all WASM package wheels referenced in the lock file SHALL be downloaded to `dist/_webcompy-assets/packages/`
- **AND** pure-Python packages from the Pyodide CDN SHALL be bundled into the app wheel
- **AND** the generated HTML SHALL reference all local asset URLs

### Requirement: The CLI shall support switching between standalone and non-standalone modes across invocations [REQ-CLI-022]

- **Boundary**: `api`

Each CLI invocation SHALL load a fresh build configuration. `--standalone` and `--no-standalone` SHALL toggle all local-serving modes together for that invocation only.

#### Scenario: [API] Switching from non-standalone to standalone across invocations

- **WHEN** a developer runs `python -m webcompy generate --standalone`
- **THEN** a fresh build configuration SHALL be created with `standalone=True`
- **AND** the lock file SHALL be regenerated with `standalone: true`, `wasm_serving: "local"`, and `runtime_serving: "local"`

### Requirement: The dev server and SSG shall serve application resource files [REQ-CLI-023]

- **Boundary**: `contract`

The dev and prod server SHALL expose `GET {base_url}_webcompy-resource/{path}` for allow-listed resources selected by package-relative POSIX paths via `resources` and `resource_exclude`. Paths outside the allow-list SHALL return 404 without filesystem access to the target; paths resolving outside the package root SHALL return 403.

#### Scenario: [Contract] Allow-listed resource is served

- **WHEN** the allow-list contains `"templates/card.html"`, the file exists, and a GET request arrives for `{base_url}_webcompy-resource/templates/card.html`
- **THEN** the response SHALL be HTTP 200 with the file's UTF-8 text body and `Content-Type: text/html`

#### Scenario: [Contract] Non-allow-listed resource returns 404

- **WHEN** the allow-list does not contain `"secrets/credentials.json"` and a GET request arrives for that path under the resource endpoint
- **THEN** the response SHALL be HTTP 404
- **AND** no filesystem access SHALL occur

#### Scenario: [Contract] Path traversal rejected

- **WHEN** a GET request arrives for a resource path containing `..` segments escaping the package root
- **THEN** the response SHALL be HTTP 404 (outside the allow-list) or 403 (resolved outside the root)
- **AND** the file SHALL NOT be returned

#### Scenario: [Contract] Cache-Control by serving mode

- **WHEN** the server runs in dev mode and serves an allow-listed resource
- **THEN** the response SHALL include `Cache-Control: no-cache, must-revalidate`
- **WHEN** the server runs in prod mode and serves an unversioned resource request (without `?v=`)
- **THEN** the response SHALL include `Cache-Control: public, max-age=3600`

### Requirement: Static site generation shall copy allow-listed resources to dist [REQ-CLI-024]

- **Boundary**: `contract`

Static generation SHALL copy every allow-listed resource to `{dist}/_webcompy-resource/{path}`, preserving package-relative paths, after `copy_static_files()` and after writing app packages, workers, WASM, and runtime assets in `materialize_build_assets()`. Non-allow-listed files SHALL NOT be copied.

#### Scenario: [Contract] Allow-listed resources appear in dist

- **WHEN** the allow-list contains `"templates/card.html"`, `"assets/icons/star.svg"`, and `"styles/main.css"` and static generation runs
- **THEN** `{dist}/_webcompy-resource/templates/card.html` SHALL exist
- **AND** `{dist}/_webcompy-resource/assets/icons/star.svg` SHALL exist
- **AND** `{dist}/_webcompy-resource/styles/main.css` SHALL exist
- **AND** each file's contents SHALL match the source

#### Scenario: [Contract] Non-allow-listed files are not copied

- **WHEN** the app package contains `secrets/credentials.json` and `webcompy_config.py` and neither path is in the allow-list
- **THEN** `{dist}/_webcompy-resource/secrets/credentials.json` SHALL NOT exist
- **AND** `{dist}/_webcompy-resource/webcompy_config.py` SHALL NOT exist

#### Scenario: [Contract] Static host serves the same URL

- **WHEN** the generated `dist/` directory is served over static HTTP
- **THEN** GET `{base_url}_webcompy-resource/templates/card.html` SHALL return `200` with the source file content

### Requirement: The server shall mount user-provided ASGI applications [REQ-CLI-025]

- **Boundary**: `api`

`WebComPyServerConfig.mounts` SHALL be a zero-argument callable returning `dict[str, ASGIApp]` or `None`, invoked at most once per serving app construction. Each mount SHALL be inserted immediately before the SSR catch-all route, after framework-internal and static-file routes, and mount prefixes SHALL NOT be prefixed by `base_url`.

#### Scenario: [API] Mounting a FastAPI app at /api

- **WHEN** `WebComPyServerConfig(mounts=lambda: {"/api": fastapi_app})` is configured and the server is running
- **THEN** a request to `/api/users` SHALL be handled by `fastapi_app`
- **AND** a request to a page route SHALL still be handled by SSR
- **WHEN** no page route matches a path inside the `/api` mount
- **THEN** unmatched paths inside the mount SHALL produce the mounted app's own 404

#### Scenario: [API] Mount reachable under non-root base_url

- **WHEN** `base_url="/myapp/"` is configured and `/api` is a configured mount
- **THEN** a request to `/api/users` SHALL reach the mounted app (mount paths are NOT prefixed by `base_url`)

#### Scenario: [API] No mounts configured preserves current behavior

- **WHEN** `mounts` is `None` (default)
- **THEN** the route table SHALL be exactly as before mount support

### Requirement: Mount path collisions shall fail fast at startup [REQ-CLI-026]

- **Boundary**: `api`

Mount prefixes SHALL be validated before serving begins, with the same validation during static generation. A prefix starting with `/_webcompy`, a prefix normalizing to `/`, or a prefix colliding with a registered page route SHALL be rejected with an error listing every conflicting path before serving begins.

#### Scenario: [API] Reserved prefix collision

- **WHEN** a mount is declared at `/_webcompy-api`
- **THEN** startup SHALL fail with an error naming `/_webcompy-api` as reserved

#### Scenario: [API] Page route collision

- **WHEN** a page route `/admin` exists and a mount is declared at `/admin`
- **THEN** startup SHALL fail with an error listing the conflict

#### Scenario: [API] Root mount rejected

- **WHEN** a mount is declared at `/` (or an empty prefix)
- **THEN** startup SHALL fail with an error naming the prefix

### Requirement: The server shall expose a JSON-RPC dispatcher endpoint at a reserved prefix [REQ-CLI-027]

- **Boundary**: `contract`

When one or more RPC contracts are bound, the server SHALL expose the JSON-RPC dispatcher at `/_webcompy-rpc`, inserted at the same framework-internal route point as user mounts and exempt from user-mount collision validation. The dispatcher MAY be registered at a custom path. When no contracts are bound, no dispatcher route SHALL be registered.

#### Scenario: [Contract] Endpoint present when procedures are registered

- **WHEN** at least one contract is bound and the server is running
- **THEN** POST requests to `/_webcompy-rpc` SHALL be handled by the dispatcher

#### Scenario: [Contract] Endpoint absent when no procedures are registered

- **WHEN** no contracts are bound
- **THEN** the route table SHALL NOT contain `/_webcompy-rpc`

#### Scenario: [Contract] Custom dispatcher path

- **WHEN** the dispatcher is registered at a user-chosen path
- **THEN** POST requests to that path SHALL be handled by the dispatcher

### Requirement: Production ASGI server shall emit immutable cache headers for content-hashed and version-tagged wheels [REQ-CLI-028]

- **Boundary**: `contract`

Prod archives under `/_webcompy-app-package/` and local WASM wheels SHALL carry immutable headers; dev SHALL preserve these revalidating headers:

| Mode | Archives | `Cache-Control` |
| :--- | :--- | :--- |
| prod | wheel/zip, local WASM | `public, max-age=31536000, immutable` |
| dev | split framework, local WASM | `max-age=86400, must-revalidate` |
| dev | app | `no-cache` |

#### Scenario: [Contract] Production server marks wheels immutable

- **WHEN** the ASGI app is created with `mode="prod"` and a client requests a built wheel or `.zip` archive under `/_webcompy-app-package/`
- **THEN** the response status SHALL be `200`
- **AND** `Cache-Control` SHALL be `public, max-age=31536000, immutable`
- **WHEN** the ASGI app is created with `mode="prod"` and `wasm_serving="local"` and a client requests a WASM wheel under `/_webcompy-assets/packages/`
- **THEN** the response status SHALL be `200`
- **AND** `Cache-Control` SHALL be `public, max-age=31536000, immutable`

#### Scenario: [Contract] Dev server preserves revalidating cache headers for WASM wheels

- **WHEN** the ASGI app is created with `mode="dev"` and `wasm_serving="local"` and a client requests a WASM wheel under `/_webcompy-assets/packages/`
- **THEN** the response status SHALL be `200`
- **AND** `Cache-Control` SHALL be `max-age=86400, must-revalidate`

#### Scenario: [Contract] Dev server preserves revalidating cache headers for split archives

- **WHEN** the ASGI app is created with `mode="dev"` and `wheel_mode="split"`
- **THEN** the framework `.zip` or `.whl` archive under `/_webcompy-app-package/` SHALL include `Cache-Control: max-age=86400, must-revalidate`
- **AND** the app `.zip` or `.whl` archive under `/_webcompy-app-package/` SHALL include `Cache-Control: no-cache`

### Requirement: Production SSR and SSG builds shall cache-bust framework UI and static assets via content hashes [REQ-CLI-029]

- **Boundary**: `contract`

Framework UI stylesheets SHALL ship as bundled, SHA-256[:8] filename-hashed files under `/_webcompy-ui/<name>.<hash>.css`, and user `static/**/*.css` SHALL ship normalized and hashed under `/_webcompy-static/<dir>/<stem>.<hash>.css` with relative `url()` rewritten to `{base_url}...` and relative `@import` resolved to hashed targets. Unhashed CSS paths SHALL return `404`. Prod serves `immutable`; dev serves `no-cache, must-revalidate`.

#### Scenario: [Contract] Production SSR HTML and framework index.css carry content hashes

- **WHEN** the ASGI app runs with `mode="prod"` for an app linking `/styles/components.css`
- **THEN** HTML SHALL link `{base_url}_webcompy-ui/index.<hash>.css`, `{base_url}_webcompy-ui/prose.<hash>.css` (when `use_prose_style=True`), and `{base_url}_webcompy-static/styles/components.<hash>.css` with no `?v=` query
- **AND** GET on each hashed URL SHALL return `200` with `Cache-Control: public, max-age=31536000, immutable` and no `@import url(` remaining in `index.<hash>.css`
- **AND** GET on `/_webcompy-ui/index.css`, `/_webcompy-ui/tokens.css`, `/_webcompy-ui/prose.css`, and `/styles/components.css` SHALL return `404`

#### Scenario: [Contract] Leaf UI stylesheet edits invalidate index.css hash

- **WHEN** a static CSS file references `url("../fonts/font.woff2")`, `data:image/png;base64,AA`, `https://cdn.example/a.woff2`, and `@import "./base.css"`, or a leaf UI stylesheet changes
- **THEN** `url(...)` SHALL rewrite to `{base_url}fonts/font.woff2`, external and `data:` URIs SHALL stay unchanged, and `@import` SHALL point to `{base_url}_webcompy-static/.../base.<hash>.css`
- **AND** editing a leaf UI stylesheet or `base.css` SHALL invalidate the parent bundle hash, while circular `@import` SHALL raise `WebComPyCliException`

#### Scenario: [Contract] Static site generation emits hashed references and rewritten index.css

- **WHEN** a static `.html` file contains `__WEBCOMPY_UI_INDEX_CSS__` or `__WEBCOMPY_UI_PROSE_CSS__`, or a component calls `resolve_static_asset_url("/styles/components.css")` during SSG or SSR
- **THEN** placeholders SHALL resolve to `{base_url}_webcompy-ui/<name>.<hash>.css`, `dist/` SHALL contain only hashed CSS files, and `resolve_static_asset_url` SHALL return `{base_url}_webcompy-static/styles/components.<hash>.css`

#### Scenario: [Contract] Development server skips cache-busting query strings

- **WHEN** the ASGI app runs with `mode="dev"`
- **THEN** hashed UI and static CSS routes SHALL return `Cache-Control: no-cache, must-revalidate` with no `?v=` query strings
- **AND** unhashed `/_webcompy-ui/index.css` and `/styles/components.css` SHALL still return `404`

### Requirement: WebComPyBuildConfig shall support programmatic virtual static routes [REQ-CLI-030]

- **Boundary**: `api`

`WebComPyBuildConfig.static_routes` SHALL accept a callable returning `StaticRoute` values (`path`, `handler`, optional `media_type`/`cache_control`); `StaticRoute` lives in `webcompy_server`, re-exported from `webcompy_cli.config`. Startup/builds SHALL reject empty, root, trailing-slash, `..`, braced, reserved `/_webcompy*`, duplicate, or overlapping paths, naming the path.

#### Scenario: [API] Conflicting or reserved virtual static route paths fail before serving

- **WHEN** `static_routes` declares an empty path, a `..` segment, `{param}` braces, a `/_webcompy*` prefix, `index.html` or `404.html`, duplicate normalized paths, or a path overlapping a page route, sibling route, PWA output, mount prefix, or static file
- **THEN** ASGI creation, prebuilt serving, prebuild, and static generation SHALL fail with a `WebComPyException` naming the offending path

#### Scenario: [API] Valid virtual static route configures media type and cache control

- **WHEN** a `StaticRoute` specifies a valid path with optional `media_type` and `cache_control`
- **THEN** unspecified `media_type` SHALL default via MIME inference (with `charset=utf-8` for `text/*` types)
- **AND** unspecified `cache_control` SHALL follow the active serving mode defaults

### Requirement: Virtual static routes shall be served via exact ASGI routes without redirects [REQ-CLI-031]

- **Boundary**: `contract`

Virtual static routes SHALL be exact routes before user mounts and page routes, at `/` and `{base_url}` when non-root, returning `200 OK` without redirects. Prebuilt routes SHALL serve from `public/` with recorded headers.

| Mode | Evaluation | Default `Cache-Control` |
| :--- | :--- | :--- |
| dev | per request | `no-cache, must-revalidate` unless overridden |
| prod | once, cached | `public, max-age=0, must-revalidate` |

#### Scenario: [Contract] Exact route returns 200 OK without 307 redirect

- **WHEN** a client requests a registered virtual static route such as `/llms.txt` or `/documents/basic/components.md`
- **THEN** the ASGI app SHALL return `200 OK` directly without emitting a `307` trailing-slash redirect
- **AND** `Content-Type` SHALL include UTF-8 charset for text/markdown payloads

#### Scenario: [Contract] Dev mode evaluates per request while prod mode caches rendered bytes

- **WHEN** the ASGI app runs with `mode="dev"` and a source file read by a `StaticRoute` handler changes between requests
- **THEN** a subsequent GET request to that route SHALL return the updated content and `Cache-Control: no-cache, must-revalidate`
- **WHEN** the ASGI app runs with `mode="prod"`
- **THEN** subsequent GET requests SHALL reuse the cached response payload without re-invoking the handler

#### Scenario: [Contract] Synchronous StaticRoute handler executes without threads under Emscripten

- **WHEN** a dynamic `StaticRoute` with a synchronous handler serves a request in the Emscripten environment
- **THEN** the handler SHALL run directly without `asyncio.to_thread` and SHALL return the expected response

#### Scenario: [Contract] Non-root base_url exposes both unprefixed and prefixed virtual routes

- **WHEN** `base_url` is set to `"/app/"`
- **THEN** both `/<path>` and `/app/<path>` SHALL resolve the registered `StaticRoute` with `200 OK`

### Requirement: Top-level CLI help shall surface documentation and LLM index URLs [REQ-CLI-032]

- **Boundary**: `api`

The top-level `python -m webcompy --help` parser SHALL include an epilog referencing `https://webcompy.net/documents/` and `https://webcompy.net/llms.txt`.

#### Scenario: [API] Top-level CLI help displays URLs in epilog

- **WHEN** `python -m webcompy --help` is executed
- **THEN** the help output SHALL include both `https://webcompy.net/documents/` and `https://webcompy.net/llms.txt`

### Requirement: Production SSR and SSG builds shall version-tag application resources for immutable caching [REQ-CLI-033]

- **Boundary**: `contract`

Prod builds SHALL compute a deterministic 8-character lowercase hex SHA-256 aggregate `resource_version` over all allow-listed resources whenever the allow-list is non-empty, and SHALL emit `<meta name="webcompy-resource-version" content="{resource_version}">` in `<head>`, including pages with `prerender=False`. Dev builds SHALL omit `resource_version`.

#### Scenario: [Contract] Production SSR and SSG emit deterministic resource version metadata

- **WHEN** prod ASGI serving or static generation runs for an app with allow-listed resources
- **THEN** generated HTML SHALL contain `<meta name="webcompy-resource-version" content="<8-hex>">` matching the aggregate SHA-256 digest of the resources
- **AND** editing any allow-listed resource file SHALL produce a new `resource_version` digest

#### Scenario: [Contract] Versioned resource requests receive immutable headers in production

- **WHEN** prod serving handles `GET /_webcompy-resource/documents/a.md?v=1234abcd`
- **THEN** the response status SHALL be `200` and `Cache-Control` SHALL be `public, max-age=31536000, immutable`
- **WHEN** prod serving handles `GET /_webcompy-resource/documents/a.md` without `?v=`
- **THEN** `Cache-Control` SHALL remain `public, max-age=3600`

#### Scenario: [Contract] Development mode omits resource version metadata and immutable headers

- **WHEN** dev serving renders HTML and serves `/_webcompy-resource/*`
- **THEN** HTML SHALL NOT contain `<meta name="webcompy-resource-version" ...>`
- **AND** resource responses SHALL emit `Cache-Control: no-cache, must-revalidate`

### Requirement: The prebuild command shall materialize deployable prebuild artifacts [REQ-CLI-034]

- **Boundary**: `api`

`python -m webcompy prebuild` SHALL materialize prebuild artifacts into `--out` (resolved relative to the current working directory, defaulting to the configured `prebuild_dir` under the app package), with CLI flags overriding build configuration fields for the invocation. `--embed-resources` and `--no-embed-resources` SHALL be mutually exclusive and SHALL require `--emit-python`.

#### Scenario: [API] Prebuild command writes prebuild artifacts and optional Python module

- **WHEN** a developer runs `python -m webcompy prebuild --config my_app.webcompy_config --out .webcompy-build --prerender static --emit-python webcompy_prebuilt.py`
- **THEN** `.webcompy-build/.gitignore`, `.webcompy-build/prebuild.json`, `.webcompy-build/public/`, and `webcompy_prebuilt.py` SHALL be produced with exit code 0

#### Scenario: [API] Resource embedding flags require --emit-python

- **WHEN** a developer runs `python -m webcompy prebuild --no-embed-resources` without `--emit-python`
- **THEN** the CLI SHALL exit non-zero with an error explaining that resource embedding flags only apply with `--emit-python`

### Requirement: The start command shall support serving from prebuilt artifacts via --prebuilt [REQ-CLI-035]

- **Boundary**: `api`

`python -m webcompy start` SHALL accept `--prebuilt [DIR]` (directory optional) and `--no-serve-assets`. Without a directory value, `--prebuilt` SHALL resolve `WEBCOMPY_PREBUILT_DIR` when non-empty, otherwise the configured `prebuild_dir` under the app package. Prebuilt serving SHALL load the prebuild manifest without build-time resolution or disk writes.

#### Scenario: [API] Starting server from prebuilt artifacts without build-time resolution

- **WHEN** a developer runs `python -m webcompy start --prebuilt .webcompy-build`
- **THEN** the server SHALL load the prebuild manifest and serve from `.webcompy-build/public/` without build-time resolution or writing to disk

#### Scenario: [API] Mutually exclusive flags with --prebuilt fail before serving

- **WHEN** a developer runs `python -m webcompy start --prebuilt --dev` or `python -m webcompy start --prebuilt --wheel-mode split`
- **THEN** the CLI SHALL exit non-zero before starting the server with an error naming the incompatible flag

### Requirement: Resource detection shall exclude virtual environment directories [REQ-CLI-036]

- **Boundary**: `contract`

Resource auto-detection SHALL always exclude `.venv` and `venv` directory components, alongside `__pycache__`, `.git`, `.webcompy_modules`, `.webcompy-build`, and `.staging-*` directories. Files inside excluded directories SHALL NOT enter the resolved resource allow-list or `_webcompy-resource/` outputs.

#### Scenario: [Contract] Files inside .venv and venv are omitted from detected resources

- **WHEN** the app package contains `.venv/lib/site.html` or `venv/share/doc.txt` matching default resource patterns
- **THEN** neither file SHALL appear in the resolved resource allow-list
- **AND** neither file SHALL be copied into build outputs under `_webcompy-resource/`

### Requirement: Static files and materialized build outputs shall be enumerated in deterministic sorted order [REQ-CLI-037]

- **Boundary**: `contract`

Static file discovery, build artifact resolution, and output materialization SHALL enumerate files, wheels, and allow-listed resources in lexicographically sorted POSIX path order, so `prebuild.json` (`static_files`, `resource_allow_list`) and `dist/`/`public/` outputs SHALL NOT depend on filesystem or hash-set iteration order.

#### Scenario: [Contract] Static files and build artifacts are ordered deterministically

- **WHEN** the static files directory, allow-listed resources, and generated wheels are enumerated during build resolution or materialization
- **THEN** returned relative static file paths and collected app package file keys SHALL be in sorted lexicographical order
- **AND** the prebuild manifest `static_files` SHALL match that deterministic sorted order across builds

### Requirement: Builds without external Pyodide packages shall boot via Pyodide files zip extraction without micropip [REQ-CLI-038]

- **Boundary**: `contract`

When all browser dependencies are bundled pure Python (`pyodide_package_names` empty), generation SHALL emit content-hashed `.zip` archives, set `#wc-manifest.pyodide.files` extraction directories (`"./"`, `"./_wc_app"`, `"./_wc_fw"`, without trailing `/*`), omit `packages`, and skip micropip initialization. Split mode SHALL declare ordered `sys_path_prepend` import directories.

#### Scenario: [Contract] Bundled zero-external-dep build configures files without packages

- **WHEN** build resolution and HTML generation run with `wheel_mode="bundled"` and empty `pyodide_package_names`
- **THEN** `_webcompy-app-package/` SHALL contain `{app_name}-0+sha.{hash8}.zip`
- **AND** `#wc-manifest.pyodide.files` SHALL map the archive URL to `"./"` and omit `"packages"`

#### Scenario: [Contract] Split zero-external-dep build uses unique extraction directories and prepends sys.path

- **WHEN** build resolution and HTML generation run with `wheel_mode="split"` and empty `pyodide_package_names`
- **THEN** `_webcompy-app-package/` SHALL contain `webcompy-0+sha.{hash8}.zip` and `{app_name}-0+sha.{hash8}.zip`, with the framework filename recorded as an extra wheel filename
- **AND** `#wc-manifest.pyodide.files` SHALL map those archives to `"./_wc_fw"` and `"./_wc_app"` and omit `"packages"`
- **AND** `#wc-manifest.app.sys_path_prepend` SHALL list `["./_wc_app", "./_wc_fw"]`

#### Scenario: [Contract] External Pyodide dependencies preserve wheel and packages boot path

- **WHEN** build resolution runs with non-empty `pyodide_package_names` (such as `"numpy"`)
- **THEN** the build SHALL emit PEP 427 `.whl` wheel(s) and `#wc-manifest.pyodide.packages` SHALL list the wheel URLs and external package entries

### Requirement: Server and SSG SHALL serve and materialize generated worker scripts under /_webcompy-worker/ [REQ-CLI-039]

- **Boundary**: `contract`

Generated worker scripts SHALL be served at `/_webcompy-worker/{filename}` (and `{base_url_prefix}/_webcompy-worker/{filename}` when non-root) with `Content-Type: text/x-python; charset=utf-8`, `Cache-Control: no-cache` in dev, and `public, max-age=31536000, immutable` in prod. Static generation SHALL write `{dist}/_webcompy-worker/{filename}` only when scripts exist.

#### Scenario: [Contract] Serving generated worker scripts in dev and prod modes with non-root base_url

- **WHEN** the ASGI app serves an app with generated worker scripts and `base_url="/app/"`
- **THEN** `GET /app/_webcompy-worker/{filename}` and `GET /_webcompy-worker/{filename}` SHALL return `200 OK` with `Content-Type: text/x-python; charset=utf-8`
- **AND** `Cache-Control` SHALL be `no-cache` in dev mode and `public, max-age=31536000, immutable` in prod mode

#### Scenario: [Contract] SSG materializes worker scripts without creating empty directories

- **WHEN** static generation runs for an app with generated worker scripts
- **THEN** `{dist}/_webcompy-worker/{filename}` SHALL be written and SHALL be eligible for PWA `sw.js` precaching when PWA is enabled
- **WHEN** materialization runs with an empty worker script mapping
- **THEN** `{dist}/_webcompy-worker` SHALL NOT be created

### Requirement: Generated HTML SHALL emit worker script metadata when generated workers exist [REQ-CLI-040]

- **Boundary**: `contract`

Generated HTML SHALL emit `#wc-manifest.workers.entries` containing the built-in `"__webcompy_executor__": {"role": "executor"}` entry plus each registered user worker (`{"role": "compute"}` with optional `script_url` and optional `config`). No legacy worker `<meta>` elements SHALL be emitted.

#### Scenario: [Contract] Worker metadata injected with base_url prefixing

- **WHEN** HTML generation renders a page for an app with generated worker `"math"` mapped to `"math-1234abcd.py"` and `base_url="/sub/"`
- **THEN** `#wc-manifest.workers.entries["math"]` SHALL equal `{"role": "compute", "script_url": "/sub/_webcompy-worker/math-1234abcd.py"}`

#### Scenario: [Contract] Non-worker apps contain only the reserved executor metadata

- **WHEN** HTML generation renders a page with an explicitly empty worker script map (`None` or `{}`)
- **THEN** no legacy worker `<meta>` element SHALL appear in the generated HTML
- **AND** `#wc-manifest.workers.entries` SHALL contain only the built-in `"__webcompy_executor__": {"role": "executor"}` entry, with no executor script file reference

### Requirement: Worker dependencies shall remain isolated from main-thread startup archives and micropip [REQ-CLI-041]

- **Boundary**: `contract`

Main startup package names and files-zip mode SHALL be computed solely from main dependencies: worker-only WASM or CDN packages SHALL NOT add main packages or disable zero-micropip startup. Worker-only pure-Python dependencies absent from main archives SHALL be bundled per worker into content-hashed `_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip` archives.

#### Scenario: [Contract] Zero-micropip main startup preserved when only workers use external packages

- **WHEN** main dependencies are empty (or only local pure-Python packages) and a worker declares `numpy`
- **THEN** the build SHALL retain files-zip mode with empty main `pyodide_package_names`
- **AND** generated `#wc-manifest.pyodide` SHALL omit `"packages"` and keep `.zip` `"files"` extraction targets free of worker packages

#### Scenario: [Contract] Bundling worker pure-Python dependencies into a dedicated archive

- **WHEN** a worker has local pure-Python dependencies (or CDN pure-Python dependencies with `serve_all_deps=True`) not already bundled in main archives
- **THEN** the build SHALL emit `_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip`, register it per worker, and exclude it from main extra wheel filenames and main `<link rel="preload">` tags

#### Scenario: [Contract] Deduplicating pure-Python packages already shipped to the main thread

- **WHEN** a pure-Python dependency appears in both the main bundle and a worker's resolved pure-Python set
- **THEN** the worker archive SHALL omit the duplicated package, and SHALL NOT be emitted at all if no worker-specific pure-Python files remain

### Requirement: Worker bootstrap scripts and metadata shall propagate resolved worker dependencies [REQ-CLI-042]

- **Boundary**: `contract`

A worker with a dependency archive SHALL have its bootstrap script insert `"./_wc_worker_deps"` at `sys.path` position 0 before `run_worker()`. Resolved worker `packages`, dependency archive `files`, and worker `lockfile_url` SHALL be emitted in that worker's `#wc-manifest.workers.entries[name].config`, including workers with an explicit `script`.

#### Scenario: [Contract] Prepending _wc_worker_deps inside worker bootstrap script

- **WHEN** bootstrap generation builds a script for a worker with a dependency archive
- **THEN** the generated `.py` script SHALL insert `"./_wc_worker_deps"` at `sys.path` position 0 before importing the worker target module and calling `run_worker()`

#### Scenario: [Contract] Emitting worker dependency config in the manifest

- **WHEN** HTML generation renders an app having non-empty worker packages or worker dependency archives
- **THEN** `#wc-manifest.workers.entries[name].config` SHALL contain resolved `"packages"`, `"files"` mapping `"{base_url}_webcompy-app-package/{zip_filename}"` to `"./_wc_worker_deps"`, and `"lockfile_url"` as applicable
- **AND** a worker configured with an explicit `script` SHALL still receive its `config` entry

#### Scenario: [Contract] Emitting build warning for explicit worker config packages in local builds

- **WHEN** any registered worker defines `"packages"` inside its explicit worker config while `wasm_serving="local"` or `standalone=True`
- **THEN** build resolution SHALL log a warning recommending moving those packages to the workers build configuration so local wheel resolution and offline serving apply

### Requirement: Local WASM and runtime serving shall cover main+worker assets across all base URLs [REQ-CLI-043]

- **Boundary**: `contract`

With `wasm_serving="local"`, the main and worker WASM wheel union SHALL be downloaded once into `_webcompy-assets/packages/`, and worker `config.packages` SHALL be rewritten to local `{base_url}` URLs with a worker `lockfile_url`, even when runtime serving is CDN and main uses `.zip` archives. With `runtime_serving="local"`, worker CDN pure-Python wheels SHALL mirror into local `pyodide/` assets.

#### Scenario: [Contract] Local WASM wheel deduplication and lockfile_url propagation

- **WHEN** `wasm_serving="local"`, `runtime_serving="cdn"`, main uses zero-micropip `.zip` mode, and two workers depend on `"numpy"`
- **THEN** `_webcompy-assets/packages/` SHALL download the `"numpy-*.whl"` wheel once
- **AND** both workers' manifest `config.packages` SHALL map to `"{base_url}_webcompy-assets/packages/{file_name}"` and include `"lockfile_url"`, while main `#wc-manifest.pyodide` omits `"lockfile_url"` and `"packages"`

#### Scenario: [Contract] Standalone offline builds mirror worker CDN pure-Python transitive wheels

- **WHEN** `standalone=True` is built for an app with WASM or CDN pure-Python worker dependencies (e.g. `matplotlib` transitive dependencies `cycler`, `pyparsing`, `python-dateutil`)
- **THEN** worker CDN pure-Python packages SHALL be mirrored into local `pyodide/` assets alongside main packages, so worker startup requires no external network requests

#### Scenario: [Contract] Non-root base_url serving for live SSR package and WASM assets

- **WHEN** `base_url="/sub/"` is served via live SSR
- **THEN** `/sub/_webcompy-app-package/{filename}` and `/sub/_webcompy-assets/packages/{filename}` SHALL return `200 OK` alongside unprefixed paths

### Requirement: External worker packages shall be bundled into worker archives without polluting main bundles [REQ-CLI-044]

- **Boundary**: `contract`

Each resolved external worker package SHALL be bundled into `_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip` even with zero third-party dependencies. External worker sources SHALL stay excluded from main archives, extra wheel filenames, and main `<link rel="preload">` tags, preserving zero-micropip main startup across SSR, generate, prebuild, and PWA precache deferral.

#### Scenario: [Contract] Bundling zero-dependency external worker package into worker archive

- **WHEN** the build configuration sets `workers={"calc": WorkerBuildConfig(package_path="../ext_calc")}` with empty third-party dependencies and empty main dependencies
- **THEN** the build SHALL emit `worker_calc_deps-0+sha.{hash8}.zip` containing `ext_calc/` and register it for worker `"calc"`
- **AND** the main app archive SHALL exclude `ext_calc/` and retain zero-micropip startup without `"packages"`

#### Scenario: [Contract] External worker archive flows through prebuild and PWA precache deferral

- **WHEN** prebuild or static generation builds an app using an external worker package alongside worker dependency archives
- **THEN** the prebuild manifest `schema_version` SHALL remain `2` and the archive SHALL be carried in the manifest, the `--emit-python` output, and the manifest worker `config`, with PWA `precache="auto"` gating deferring precache until the archive is available

### Requirement: External worker entrypoints shall be statically validated via AST without importing the module [REQ-CLI-045]

- **Boundary**: `api`

When a worker configuration sets `package_path`, validation SHALL parse the entrypoint source with `ast.parse()` without importing or executing it on CPython, verifying it references the external top-level package, the module exists, the attribute is exported, and no unguarded top-level `run_worker()` call exists. Violations SHALL raise `WebComPyException` before bootstrap emission.

#### Scenario: [API] Validating external entrypoint source without executing imports

- **WHEN** an external worker entrypoint exports `worker = WebWorker(...)` and imports browser-only packages at top level
- **THEN** validation SHALL verify syntax and attribute export via `ast.parse()` without importing the module during the CLI build

#### Scenario: [API] Rejecting missing attribute, syntax error, package mismatch, or unguarded run_worker call

- **WHEN** an external worker module misses the entrypoint attribute, contains invalid Python syntax, uses a mismatched package prefix, or calls `run_worker(...)` unguarded at module top level
- **THEN** validation SHALL raise `WebComPyException` before emitting worker bootstrap scripts

### Requirement: Dev server file watching shall include external worker package directories [REQ-CLI-046]

- **Boundary**: `api`

With reload enabled in dev mode for importable applications, the dev server reloader SHALL watch each resolved external worker package directory alongside the app package directory, deduplicated, so edits in external worker packages trigger live reload.

#### Scenario: [API] Adding external worker package directories to the reloader watch set

- **WHEN** the dev server launches the reloader for an app configuring external worker `package_path` directories
- **THEN** the watch set SHALL contain both the app package path and each resolved external worker package directory, without duplicates

### Requirement: Build, static, resource, and server pipelines SHALL fail closed on secret and credential files [REQ-CLI-047]

- **Boundary**: `api`

Build and serving pipelines SHALL scan the app package, static directory, resource allow-list, and external worker packages, aborting with `WebComPyCliException` naming the relative path on any secret-pattern file not pinpointed in `allow_secret_like_files`. Pruned virtualenv/build directories and `*.db` fixtures SHALL pass.

#### Scenario: [API] Secret file inside a scanned directory aborts the build

- **WHEN** a file matching `connections.toml`, `.webcompy/**`, `.env*`, `*.p8`, `*.pem`, `*.key`, `*.pfx`, `*.p12`, or `*credentials*.json` (such as `.env.production`, `rsa_key.p8`, `cert.pem`, or `gcp-credentials.json`) is placed inside the app package, static files directory, or an external worker package directory and build resolution, static generation, prebuild (including `--emit-python`), or ASGI creation runs
- **THEN** `WebComPyCliException` SHALL be raised naming the offending relative path and remediation guidance
- **AND** no finalized `dist/` or prebuild output SHALL contain the secret file

#### Scenario: [API] Project-root connections.toml, virtualenv certificates, and SQLite fixtures succeed

- **WHEN** `connections.toml` lives at the project root outside the app package, a virtualenv CA certificate exists inside a pruned directory, and `fixtures/seed.db` is present in the app package
- **THEN** the secret guard SHALL pass without false positives

#### Scenario: [API] Pinpoint allow_secret_like_files opt-out permits listed fixtures only

- **WHEN** the app package contains both `fixtures/mock_credentials.json` and `prod_key.pem` and `allow_secret_like_files=("fixtures/mock_credentials.json",)` is configured
- **THEN** `fixtures/mock_credentials.json` SHALL be permitted while `prod_key.pem` SHALL still fail with `WebComPyCliException`

### Requirement: Generated HTML shall include Pyodide bootstrapping [REQ-CLI-048]

- **Boundary**: `contract`

Generated HTML SHALL contain `<script type="application/json" id="wc-manifest">` with `"v": 2` and `<script type="module" src="{base_url}_webcompy-runtime/main.<hash>.js">`, with modulepreload for the runtime bundle (and local Pyodide assets when `runtime_serving="local"`). No `type="py"` script, `core.js`, `core.css`, or inline executable script blocks SHALL be emitted.

#### Scenario: [Contract] Inspecting generated HTML

- **WHEN** a generated `index.html` is examined for an app package named `myapp`
- **THEN** it SHALL contain `#wc-manifest` with `"v": 2`, `app.module = "myapp.app"`, and `<script type="module" src=".../_webcompy-runtime/main.<hash>.js">`
- **AND** it SHALL NOT contain `<script type="py">`, `<script type="mpy">`, `core.js`, or `core.css`

#### Scenario: [Contract] Inspecting generated HTML with custom selector

- **WHEN** `selector="#my-widget"` is configured
- **THEN** the generated HTML SHALL contain `<div id="my-widget">` and `#wc-manifest.app.selector = "#my-widget"`

#### Scenario: [Contract] Inspecting generated HTML with profiling enabled and disabled

- **WHEN** `profile=True` is configured and a generated `index.html` is examined
- **THEN** `#wc-manifest.app.profile` SHALL be `true` (or the configured profiling value)
- **AND** no inline `type="py"` profiling block SHALL be emitted
- **WHEN** `profile=False` (default) is configured and a generated `index.html` is examined
- **THEN** `#wc-manifest.app.profile` SHALL be omitted or `false`

### Requirement: CLI flags shall override supported build config values [REQ-CLI-049]

- **Boundary**: `api`

CLI flags SHALL override same-named build config fields per invocation. `--dev`: start. `--port`: start/run. `--dist`/`--single-file`: generate. `--config`: start/generate (project)/prebuild/lock/inspect serve. `--dep`: run/generate (script). `--out`: generate (script). Build overrides: start/run/generate/prebuild (`--runtime-serving` also inspect serve).

#### Scenario: [API] Flags override configured build values for the session

- **WHEN** a developer runs `python -m webcompy start --dev --no-serve-all-deps --wasm-serving local --runtime-serving local`
- **THEN** `serve_all_deps` SHALL be `False`, `wasm_serving` SHALL be `"local"`, and `runtime_serving` SHALL be `"local"` for the session
- **WHEN** a developer runs `python -m webcompy generate --dist ./out --single-file` (without `--standalone`, which is mutually exclusive with `--single-file`)
- **THEN** `dist` SHALL be `"./out"` and `single_file` SHALL be `True` for the session

#### Scenario: [API] Run and single-script generate flags apply override precedence

- **WHEN** a developer runs `webcompy run app.py --port 9001 --no-serve-all-deps --wheel-mode split`
- **THEN** the session SHALL use port `9001`, `serve_all_deps=False`, and `wheel_mode="split"`
- **WHEN** a developer runs `webcompy generate app.py --single-file --out report.html --dep httpx`
- **THEN** the session SHALL apply `single_file=True`, direct output file `report.html`, and extra dependency `httpx`

### Requirement: Generated HTML shall include the main-thread loading controller script [REQ-CLI-050]

- **Boundary**: `contract`

Loading controller logic SHALL execute inside the external hashed host runtime bundle (`/_webcompy-runtime/main.<hash>.js`), driven by `#wc-manifest.loading` (`selector`, `mode`, `interaction`, `stages`, `dormant`, `reveal_delay_ms`, `timeout_seconds`, `fade_out_ms`, `messages`, `stage_ceilings`). No inline executable loading controller script block SHALL be emitted.

#### Scenario: [Contract] Controller present for both dev server and SSG output

- **WHEN** a generated `index.html` is produced by the dev server SSR handler
- **THEN** `#wc-manifest.loading` SHALL contain the resolved loading controller configuration, the external `main.<hash>.js` bundle SHALL be referenced, and no inline executable loading controller script block SHALL appear
- **WHEN** HTML is produced by `webcompy generate`
- **THEN** both `#wc-manifest.loading` and the external `main.<hash>.js` runtime bundle SHALL be included

### Requirement: Build pipeline SHALL generate deterministic worker bootstrap scripts [REQ-CLI-051]

- **Boundary**: `contract`

Builds SHALL generate deterministic content-hashed bootstrap scripts under `/_webcompy-worker/` for user-registered compute workers with dotted `entrypoint` strings and no explicit `script`, without executing worker modules on CPython. The built-in `__webcompy_executor__` worker SHALL be handled by the runtime worker entry via manifest `role: "executor"`, with no executor bootstrap file emitted.

#### Scenario: [Contract] Generating bootstrap scripts for entrypoint workers

- **WHEN** an app registers `WebWorker("math", entrypoint="myapp.workers.math:worker")` with `script=None` and builds
- **THEN** a deterministic `{slug}-{hash8}.py` script SHALL be generated that imports `myapp.workers.math`, resolves `worker`, and calls `run_worker(...)`
- **AND** worker modules containing browser-only top-level imports SHALL NOT be executed on CPython during build

#### Scenario: [Contract] Split files-zip mode includes archive sys.path entries

- **WHEN** a project builds in `wheel_mode="split"` with `.zip` archives and registers an `entrypoint` worker
- **THEN** the generated bootstrap script SHALL prepend `["./_wc_app", "./_wc_fw", ...]` to `sys.path` before importing the worker module
- **WHEN** a project builds in `wheel_mode="split"` with `.zip` archives and no user workers
- **THEN** `#wc-manifest.app.sys_path_prepend` SHALL provide `["./_wc_app", "./_wc_fw", ...]` for the executor worker

#### Scenario: [Contract] Explicit script skips codegen and missing script/entrypoint fails before serving

- **WHEN** a registered worker provides an explicit `script` URL
- **THEN** no bootstrap script SHALL be generated for that worker
- **WHEN** a registered worker omits both `script` and `entrypoint`, or declares invalid `<module>:<attr>` syntax or a non-existent module source path
- **THEN** build resolution SHALL raise `WebComPyException`

#### Scenario: [Contract] Zero-worker applications emit only the executor manifest entry

- **WHEN** an application registers no user workers and builds
- **THEN** no executor bootstrap file SHALL be emitted and no worker code SHALL be imported on CPython during build
- **AND** generated HTML SHALL expose `"__webcompy_executor__": {"role": "executor"}` in `#wc-manifest.workers.entries`

### Requirement: Scaffolded init project components shall use the standard HTML expression DSL and reactive_view [REQ-CLI-052]

- **Boundary**: `api`

Scaffolded components across `elements`, `reactive-view`, and `flow` SHALL contain zero `webcompy.elements.raw` uppercase calls. `elements` SHALL use `webcompy.elements` with `repeat()`/`switch()` and zero `reactive_view` usage; `reactive-view` SHALL use `with reactive_view:`; `flow` SHALL use `@define_flow_component()` and `FlowUI`.

#### Scenario: [API] Scaffolding a project produces standard DSL components that build and render

- **WHEN** a developer runs `webcompy init --style reactive-view --boilerplate showcase --yes` and renders the home, input, FizzBuzz, and 404 routes
- **THEN** every component SHALL construct views via `webcompy.elements` (with `with reactive_view:` on dynamic views) and zero `webcompy.elements.raw` uppercase calls
- **AND** rendering and interactive state updates across all four routes SHALL succeed without errors

#### Scenario: [API] Elements and flow starters obey style boundaries

- **WHEN** a developer runs `webcompy init --style elements --boilerplate showcase --yes` or `webcompy init --style flow --boilerplate showcase --yes`
- **THEN** neither scaffold SHALL contain `webcompy.elements.raw` uppercase calls
- **AND** the `elements` scaffold SHALL contain zero `reactive_view` imports or blocks and SHALL render via CPython SSR
- **AND** the `flow` scaffold SHALL define components with `@define_flow_component()` and `FlowUI` and SHALL render via CPython SSR

### Requirement: Console script webcompy shall be registered with python -m alias preserved [REQ-CLI-053]

- **Boundary**: `api`

`webcompy-cli` SHALL register the `webcompy` console script pointing to `webcompy.__main__:main`. Top-level CLI help SHALL display `webcompy` as its program name and `inspect` help SHALL display `webcompy inspect`. Invoking `python -m webcompy` SHALL remain fully supported with identical behavior.

#### Scenario: [API] Console script and module alias share identical CLI behavior

- **WHEN** a developer executes `webcompy --help`, `python -m webcompy --help`, and `webcompy inspect --help`
- **THEN** all three commands SHALL exit `0`
- **AND** top-level help SHALL use program name `webcompy` and `inspect` help SHALL use program name `webcompy inspect`

### Requirement: The init command shall support orthogonal flags, single-file exclusions, and separated --yes/--force [REQ-CLI-054]

- **Boundary**: `api`

`webcompy init [directory]` SHALL accept orthogonal flags with shared `single-file` exclusions: `--style`, `--boilerplate`, `--mode`, `--pyodide-serving`, `--router`, `--pwa`/`--no-pwa`, `--worker`/`--no-worker`, `--pyproject`/`--no-pyproject`, `--port`, `-y`/`--yes`, and `--force`. `--yes` accepts defaults; `--force` allows overwriting.

#### Scenario: [API] Incompatible single-file flag combinations are rejected

- **WHEN** a developer runs `webcompy init --mode single-file --yes` combined with `--pyodide-serving local`, `--router history`, or `--pwa`
- **THEN** the CLI SHALL exit `1` with an error naming the incompatible option and SHALL write no files

#### Scenario: [API] --yes and --force have separate responsibilities and protect pyproject.toml

- **WHEN** target files already exist and a developer runs `webcompy init --yes` without `--force` in a non-TTY environment
- **THEN** the CLI SHALL exit `1` without overwriting any file
- **WHEN** an existing `pyproject.toml` is present and a developer runs `webcompy init --yes --force` without explicit `--pyproject`
- **THEN** existing project files MAY be overwritten while `pyproject.toml` SHALL remain untouched

### Requirement: The init command shall provide a hybrid interactive wizard with 2-layer option descriptions [REQ-CLI-055]

- **Boundary**: `api`

Interactive `webcompy init` SHALL prompt only for omitted, allowed options, ordering styles `Elements`, `Reactive View`, `Flow UI` with none marked recommended (only `Local` Pyodide serving marked recommended). Prompts SHALL show inline hints plus a focused detail pane on ANSI TTYs, with numbered fallback otherwise. Non-TTY omissions exit `1`; `Ctrl+C` restores TTY and exits `130`.

#### Scenario: [API] Hybrid wizard skips supplied flags and filters single-file incompatibilities

- **WHEN** a developer runs `webcompy init my-app --mode single-file` interactively without `--yes`
- **THEN** the wizard SHALL skip directory and mode prompts, skip Pyodide serving (fixing `cdn`), omit `history` from routing options, and hide `PWA` from optional features
- **AND** after scaffolding it SHALL print a summary, mode-specific next steps, and a single-line non-interactive reproduction command

#### Scenario: [API] Non-ANSI fallback, non-TTY rejection, and interrupt restoration

- **WHEN** the prompt runs on a non-ANSI terminal
- **THEN** choices SHALL be displayed as numbered lines with inline hints and parsed by number
- **WHEN** stdin is not a TTY and required options remain omitted without `--yes`
- **THEN** the CLI SHALL exit `1` with an error instructing the user to pass `--yes` or explicit flags
- **WHEN** the user interrupts the prompt with `Ctrl+C`
- **THEN** terminal attributes SHALL be restored and the CLI SHALL exit `130`

### Requirement: Three-layer scaffold composition shall generate valid 3x3 projects with local Pyodide defaults [REQ-CLI-056]

- **Boundary**: `contract`

Generated `webcompy_config.py` for `ssg`/`ssr` with `local` serving SHALL set `standalone=True` while `WebComPyBuildConfig.standalone` class default SHALL stay `False`. All nine `style x boilerplate` combinations SHALL load and SSR render. `--worker`, `--pwa`, and `--pyproject` SHALL wire valid configs and files.

#### Scenario: [Contract] Local Pyodide default applies only to generated config

- **WHEN** a developer scaffolds with `--mode ssg --pyodide-serving local --yes` or `--mode ssr --pyodide-serving local --yes`
- **THEN** generated `webcompy_config.py` SHALL resolve `standalone=True` while `WebComPyBuildConfig` instantiated without `standalone` SHALL still default to `False`
- **AND** `--pyodide-serving cdn` or `--mode single-file` SHALL generate `standalone=False`

#### Scenario: [Contract] Optional worker, PWA, and pyproject wiring pass validation

- **WHEN** a developer scaffolds with `--worker --pwa --pyproject --yes` in a directory without `pyproject.toml`
- **THEN** `app/workers/compute.py` SHALL define a `Procedure` and `WebWorker("compute", entrypoint="app.workers.compute:worker")` bound via `@worker.bind` with zero top-level `run_worker()` calls, and `app/app.py` SHALL register it via `app.workers.register(worker)`
- **AND** generated `PWAConfig` SHALL pass validation and `pyproject.toml` SHALL declare `webcompy-cli` plus an empty `browser` optional dependency group

### Requirement: The run command shall launch a zero-config dev server for a single Python script [REQ-CLI-057]

- **Boundary**: `api`

`webcompy run <target>` SHALL serve a single Python script (`<script.py>` or `<script.py>:<attr>`) in dev mode with hot reload enabled by default, without requiring a project config file or `pyproject.toml`. It SHALL accept `--no-reload`, `--port <1..65535>`, repeatable `--dep <pkg>`, and build-override flags, and SHALL reject `--config`.

#### Scenario: [API] Valid single-script run validates entrypoint and honors flags

- **WHEN** a developer runs `webcompy run app.py --port 9123 --no-reload --dep numpy`
- **THEN** the CLI SHALL validate the entrypoint before starting the server, disable hot reload, bind port `9123`, and include `numpy` in resolved dependencies

#### Scenario: [API] Run rejects --config and out-of-range --port

- **WHEN** a developer runs `webcompy run app.py --config my.config` or `webcompy run app.py --port 0` or `webcompy run app.py --port 70000`
- **THEN** the CLI SHALL exit non-zero via argument error without starting a server

### Requirement: The generate command shall support single-script builds with safe output resolution [REQ-CLI-058]

- **Boundary**: `api`

`webcompy generate [target]` SHALL preserve project mode when `target` is omitted and reject `--out`/`--dep` there. With `target`, it SHALL reject `--config` and same-source `--out`+`--dist`, resolve relative paths from CWD, default `single_file` to `./<stem>.html`, and never wipe direct-file parents or CWD/ancestors/root.

#### Scenario: [API] Single-script direct file output preserves sibling files

- **WHEN** `webcompy generate app.py --single-file` runs in a directory containing an unrelated sibling file
- **THEN** `./app.html` SHALL be created, `./dist` SHALL NOT be created, and the sibling file SHALL remain intact

#### Scenario: [API] Custom --out creates parent directories without removing sibling files

- **WHEN** `webcompy generate app.py --single-file --out reports/out.html` runs and `reports/keep.txt` already exists
- **THEN** `./reports/out.html` SHALL be written and `./reports/keep.txt` SHALL remain intact

#### Scenario: [API] Single-script directory output guards dangerous targets and validates exclusions

- **WHEN** `webcompy generate app.py --dist .`, `webcompy generate app.py --config cfg`, `webcompy generate --out a.html`, `webcompy generate --dep httpx`, or `webcompy generate app.py --single-file --out a.html --dist b` runs
- **THEN** the CLI SHALL exit non-zero before removing any directory or writing any output file

### Requirement: Single-script targets shall preserve drive letters and auto-resolve entrypoints [REQ-CLI-059]

- **Boundary**: `api`

Target parsing SHALL split `<script.py>:<attr>` without splitting Windows drive letters (such as `C:\path\app.py`), verifying an existing `.py` file. With `:Attr`, only `WebComPyApp` or `ComponentGenerator` SHALL be accepted. Without `:Attr`, `app` (`WebComPyApp`) SHALL take priority; otherwise exactly one script-defined `ComponentGenerator` (from `@define_component()` or `@define_flow_component()`) SHALL be wrapped into `WebComPyApp`, ignoring imported components.

#### Scenario: [API] Explicit attribute and Windows path parsing

- **WHEN** targets `C:\work\app.py`, `C:\work\app.py:MyApp`, and `app.py:Dashboard` are parsed
- **THEN** drive letters SHALL stay attached to the script path and explicit attributes SHALL be extracted as `MyApp` and `Dashboard`
- **WHEN** the target path does not exist, is a directory, is not a `.py` file, or ends with an empty attribute after `:`
- **THEN** the CLI SHALL raise `WebComPyCliException`

#### Scenario: [API] Implicit entrypoint priority and imported component exclusion

- **WHEN** a script defines `app = WebComPyApp(...)` alongside component generators
- **THEN** `app` SHALL be selected
- **WHEN** a script imports a `ComponentGenerator` from another module and defines exactly one local `@define_component()` or `@define_flow_component()` component
- **THEN** only the local component SHALL be selected and wrapped into `WebComPyApp`

#### Scenario: [API] Missing, invalid, or ambiguous entrypoints fail clearly

- **WHEN** a script defines zero eligible entrypoints, two or more local components without `app`, or an explicit attribute with a non-app/non-component value
- **THEN** the CLI SHALL raise `WebComPyCliException` describing the failure and listing candidate names when ambiguous

### Requirement: Single-script mode shall parse PEP 723 dependencies and exclude host packages [REQ-CLI-060]

- **Boundary**: `api`

Single-script mode SHALL parse `# /// script` TOML blocks, failing on multiple `script` blocks, malformed TOML, or non-string-list `dependencies`. It SHALL merge `dependencies` with `--dep`, deduplicate in order by normalized name, exclude `webcompy`, `webcompy-cli`, `webcompy-server`, and `webcompy-testing`, and pass specifier-stripped lowercase names (even `[]`) to build config.

#### Scenario: [API] Merging, deduplicating, and stripping host packages

- **WHEN** a script declares `["webcompy", "NumPy>=1.26", "webcompy_cli", "httpx"]` and `--dep numpy --dep webcompy-server --dep webcompy-testing --dep pandas` is passed
- **THEN** resolved dependencies SHALL preserve first-seen order without duplicates or host packages, yielding `["NumPy>=1.26", "httpx", "pandas"]`
- **WHEN** no dependencies remain after filtering
- **THEN** the build configuration SHALL receive an explicit empty list `[]`

#### Scenario: [API] Invalid PEP 723 script blocks fail closed

- **WHEN** a script contains two `# /// script` blocks, malformed TOML, or `dependencies = "numpy"`
- **THEN** parsing SHALL raise `WebComPyCliException`
- **WHEN** a script contains a non-script metadata block such as `# /// other`
- **THEN** that block SHALL be ignored

### Requirement: Single-script mode shall validate PEP 723 tool.webcompy configuration with CLI precedence [REQ-CLI-061]

- **Boundary**: `api`

`[tool.webcompy]` inside `# /// script` SHALL accept only `dist`, `out`, `single_file`, `port`, `serve_all_deps`, `wasm_serving`, `runtime_serving`, `standalone`, and `wheel_mode`, failing closed on unknown keys, wrong types (incl. `bool` `port`), out-of-range `port`, empty strings, or same-table `out`+`dist`. Precedence is `CLI > [tool.webcompy] > defaults`; cross-source `out`/`dist` override is allowed, and `out` with `single_file=False` fails.

#### Scenario: [API] Precedence and cross-source out/dist override

- **WHEN** `[tool.webcompy]` sets `dist = "public"` and CLI passes `--single-file --out report.html`
- **THEN** output SHALL resolve to direct file `./report.html`
- **WHEN** `[tool.webcompy]` sets `out = "report.html"` and CLI passes `--single-file --dist build`
- **THEN** output SHALL resolve to directory `./build/index.html`

#### Scenario: [API] Unknown keys, invalid types, and incompatible combinations fail closed

- **WHEN** `[tool.webcompy]` contains an unknown key, `port = true`, `port = 0`, `dist = ""`, `wasm_serving = "invalid"`, or both `out` and `dist`, or resolves `out` with `single_file = false`
- **THEN** parsing or config resolution SHALL raise `WebComPyCliException`

### Requirement: Single-script execution shall isolate staging and cache directories from CWD [REQ-CLI-062]

- **Boundary**: `contract`

Single-script execution and generation SHALL stage a verbatim copy of the script plus a pure-`webcompy` wrapper module inside a temporary directory, store cached wheels/runtime assets in the OS user cache directory, isolate the lockfile inside the temporary staging root, avoid loading sibling `.env` files or writing artifacts into the script directory or CWD, and delete the temporary staging directory on exit (including errors).

#### Scenario: [Contract] Staging isolation, OS cache placement, and cleanup

- **WHEN** a single script runs or builds from a directory containing a sibling `.env` file and no `pyproject.toml`
- **THEN** cached assets SHALL resolve inside the OS user cache directory, the lockfile SHALL resolve inside the temporary staging directory, no sibling `.env` SHALL be copied or trigger secret failure, no sibling artifacts SHALL be left in CWD, and the temporary staging directory SHALL be removed upon completion or error

### Requirement: Single-script hot reload shall watch only the target script and re-parse metadata [REQ-CLI-063]

- **Boundary**: `api`

With reload enabled (default), `webcompy run <target>` SHALL watch only the target script file without requiring optional file-watcher packages, ignoring edits to sibling or nested files. On each reload, it SHALL re-copy the script into staging, re-parse PEP 723 `dependencies` and `[tool.webcompy]` options from that staged snapshot, rebuild the staged app, and keep the listening `port` fixed to the startup value.

#### Scenario: [API] Reloader targets only the script file and applies updated metadata on reload

- **WHEN** `webcompy run app.py --port 9005` launches with reload enabled and a sibling Python file is edited
- **THEN** no reload SHALL be triggered
- **WHEN** `app.py` is subsequently updated with new markup and updated PEP 723 `[tool.webcompy]` values (including a different `port`) and the dev app factory executes again
- **THEN** the reload SHALL trigger, the rebuilt app SHALL serve the updated markup and non-port options, and the listening port SHALL remain locked at `9005`
