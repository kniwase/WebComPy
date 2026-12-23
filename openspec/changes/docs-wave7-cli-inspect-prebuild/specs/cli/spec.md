# Spec Delta

## ADDED Requirements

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

`python -m webcompy init` SHALL copy the project template into the current directory, creating `app.py`, an `app/static/` directory, a root `__init__.py`, and one `webcompy_config.py` holding `config = WebComPyBuildConfig(app, ...)` with `WebComPyBuildConfig` imported from `webcompy_cli.config`.

#### Scenario: [API] Scaffolding a new project

- **WHEN** a developer runs `python -m webcompy init`
- **THEN** template files SHALL be copied to the current directory
- **AND** an `app/static/` directory and a root `__init__.py` SHALL be created
- **AND** `webcompy_config.py` SHALL contain `from webcompy_cli.config import WebComPyBuildConfig`
- **AND** `app.py` SHALL be created and `bootstrap.py` SHALL NOT be created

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

### Requirement: Runtime-local HTML shall reference local runtime asset URLs and configure Direct Pyodide for local runtime serving [REQ-CLI-018]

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

The `start` and `generate` subcommands SHALL accept `--wheel-mode <mode>` where `<mode>` is `"bundled"` or `"split"`. The flag SHALL override `wheel_mode` for the invocation.

#### Scenario: [API] Overriding with --wheel-mode split

- **WHEN** a developer runs `python -m webcompy start --dev --wheel-mode split`
- **THEN** split mode SHALL be used regardless of the configured `wheel_mode`

### Requirement: The CLI shall accept --runtime-serving value flag [REQ-CLI-020]

- **Boundary**: `api`

The `start`, `generate`, and `inspect serve` subcommands SHALL accept `--runtime-serving <mode>` where `<mode>` is `"cdn"` or `"local"`. The flag SHALL override `runtime_serving` for the invocation.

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

Static generation SHALL copy every allow-listed resource to `{dist}/_webcompy-resource/{path}`, preserving the package-relative directory structure, after creating the dist directory and before static-file and app-package copies. Non-allow-listed files SHALL NOT be copied.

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

- **WHEN** the generated `dist/` directory is deployed to a static host and a browser fetches `{base_url}_webcompy-resource/templates/card.html`
- **THEN** the host SHALL serve the copied file with the same content as the live server resource endpoint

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

In prod builds (prod ASGI mode and static generation), bundled framework UI stylesheets and static files SHALL receive deterministic 8-character lowercase hex SHA-256 `?v=<hash>` values. The framework `index.css` SHALL be rewritten so each imported stylesheet URL carries its hash, and its own hash SHALL be computed from the rewritten bytes. Dev builds SHALL NOT append hashes.

#### Scenario: [Contract] Production SSR HTML and framework index.css carry content hashes

- **WHEN** the ASGI app is constructed with `mode="prod"` for an app linking `/styles/components.css` and `/_webcompy-ui/prose.css`
- **THEN** rendered HTML SHALL contain `?v=<hash>` query strings matching each file's 8-character SHA-256 digest on `/_webcompy-ui/index.css`, `/_webcompy-ui/prose.css`, and `/styles/components.css`
- **AND** a GET request for `/_webcompy-ui/index.css` SHALL return `Cache-Control: public, max-age=0, must-revalidate` with `?v=<hash>` appended to every `@import url("./...")` rule

#### Scenario: [Contract] Leaf UI stylesheet edits invalidate index.css hash

- **WHEN** a stylesheet imported by `index.css` changes while `index.css` itself is untouched on disk
- **THEN** both that stylesheet's `?v=` hash inside the rewritten `index.css` and `index.css`'s own computed `?v=` hash SHALL change

#### Scenario: [Contract] Static site generation emits hashed references and rewritten index.css

- **WHEN** static generation builds an application in prod mode
- **THEN** `dist/_webcompy-ui/index.css` SHALL contain `?v=<hash>` on each imported stylesheet
- **AND** generated HTML files SHALL reference `/_webcompy-ui/index.css?v=<hash>` and `?v=<hash>` for static assets listed in `<head>`

#### Scenario: [Contract] Development server skips cache-busting query strings

- **WHEN** the ASGI app is constructed with `mode="dev"`
- **THEN** rendered HTML SHALL NOT append `?v=` hashes to `/_webcompy-ui/index.css` or static `<link>`/`<script>` references
- **AND** a GET request for `/_webcompy-ui/index.css` SHALL return the unrewritten `@import` rules with `Cache-Control: no-cache, must-revalidate`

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

### Requirement: Builds without external Pyodide packages shall boot via Direct Pyodide files zip extraction without micropip [REQ-CLI-038]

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
- **THEN** the prebuild manifest `schema_version` SHALL remain `1` and the archive SHALL be carried in the manifest, the `--emit-python` output, and the manifest worker `config`, with PWA `precache="auto"` gating deferring precache until the archive is available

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

### Requirement: Generated HTML shall include Direct Pyodide bootstrapping [REQ-CLI-048]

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

CLI flags SHALL override the same-named `WebComPyBuildConfig` field per invocation; pairs set `True`/`False`. `--dev`/`--port`: start only. `--dist`/`--single-file`: generate only. `--config`: start/generate/prebuild/lock/inspect serve. Serve-all-deps pair, `--wasm-serving`, `--runtime-serving`, standalone pair, `--wheel-mode`: start/generate/prebuild; `--runtime-serving` also inspect serve.

#### Scenario: [API] Flags override configured build values for the session

- **WHEN** a developer runs `python -m webcompy start --dev --no-serve-all-deps --wasm-serving local --runtime-serving local`
- **THEN** `serve_all_deps` SHALL be `False`, `wasm_serving` SHALL be `"local"`, and `runtime_serving` SHALL be `"local"` for the session
- **WHEN** a developer runs `python -m webcompy generate --standalone --single-file`
- **THEN** `standalone` SHALL be `True` and `single_file` SHALL be `True` for the session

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

## REMOVED Requirements

### Requirement: The dev server shall serve the application with hot-reload

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-001` in this delta.

### Requirement: The generate command shall produce deployable static files

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-002` in this delta.

### Requirement: The init command shall scaffold a new project

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-003` in this delta.

### Requirement: Application configuration shall be discovered via --config or webcompy_config.py

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the missing-config error text now matches the verified CLI message.
**Migration**: See ADDED `REQ-CLI-004` in this delta.

### Requirement: The dev server and SSG shall support both bundled and split wheel mode

**Reason**: Refreshed in place with a Boundary declaration, a REQ-CLI ID, and a wheel-mode decision table; package assertions now name `#wc-manifest.pyodide.packages`.
**Migration**: See ADDED `REQ-CLI-005` in this delta.

### Requirement: Dependency classification behavior SHALL depend on serve_all_deps

**Reason**: Refreshed in place with a Boundary declaration, a REQ-CLI ID, and a serve_all_deps decision table.
**Migration**: See ADDED `REQ-CLI-006` in this delta.

### Requirement: The CLI shall download pure-Python packages from Pyodide CDN when serve_all_deps is True

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-007` in this delta.

### Requirement: The CLI shall pass CDN pure-Python package names to HTML when serve_all_deps is False

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; package assertions now name `#wc-manifest.pyodide.packages`.
**Migration**: See ADDED `REQ-CLI-008` in this delta.

### Requirement: The webcompy lock command shall generate or update the lock file

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the obsolete runtime version record was removed.
**Migration**: See ADDED `REQ-CLI-009` in this delta.

### Requirement: The lock file shall be auto-generated on start and generate

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-010` in this delta.

### Requirement: The webcompy lock command shall support dependency export, sync, and install operations

**Reason**: Refreshed in place with a Boundary declaration, a REQ-CLI ID, and an operation decision table.
**Migration**: See ADDED `REQ-CLI-011` in this delta.

### Requirement: The dev server shall serve runtime assets locally

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; legacy bundle wording was removed.
**Migration**: See ADDED `REQ-CLI-012` in this delta.

### Requirement: The dev server shall serve runtime and WASM assets from disk

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-013` in this delta.

### Requirement: Downloaded runtime assets SHALL be verified against lock file hashes

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-014` in this delta.

### Requirement: Generated HTML shall serialize the loading configuration onto the loading element

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-015` in this delta.

### Requirement: Custom loading templates shall be validated at generation time

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-016` in this delta.

### Requirement: Temporary directories used for runtime asset downloads SHALL be cleaned up

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-017` in this delta.

### Requirement: Runtime-local HTML shall reference local runtime asset URLs and configure PyScript for local Pyodide

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the title and body now use Direct Pyodide terminology.
**Migration**: See ADDED `REQ-CLI-018` in this delta.

### Requirement: CLI --wheel-mode flag shall override WebComPyBuildConfig.wheel_mode

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-019` in this delta.

### Requirement: The CLI shall accept --runtime-serving value flag

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the start and inspect serve cases are merged into one scenario.
**Migration**: See ADDED `REQ-CLI-020` in this delta.

### Requirement: The CLI shall support standalone build mode as an orchestration of all local-serving modes

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the asset version placeholder now names the Pyodide version.
**Migration**: See ADDED `REQ-CLI-021` in this delta.

### Requirement: The CLI shall support switching between standalone and non-standalone modes across invocations

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-022` in this delta.

### Requirement: The dev server and SSG shall serve application resource files

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the dev cache header now matches the verified `no-cache, must-revalidate` value and the two cache scenarios are merged.
**Migration**: See ADDED `REQ-CLI-023` in this delta.

### Requirement: Static site generation shall copy allow-listed resources to dist

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-024` in this delta.

### Requirement: The server shall mount user-provided ASGI applications

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the precedence case is merged into the mounting scenario.
**Migration**: See ADDED `REQ-CLI-025` in this delta.

### Requirement: Mount path collisions shall fail fast at startup

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-026` in this delta.

### Requirement: The server shall expose a JSON-RPC dispatcher endpoint at a reserved prefix

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-027` in this delta.

### Requirement: Production ASGI server shall emit immutable cache headers for content-hashed and version-tagged wheels

**Reason**: Refreshed in place with a Boundary declaration, a REQ-CLI ID, and a mode decision table; the two production scenarios are merged.
**Migration**: See ADDED `REQ-CLI-028` in this delta.

### Requirement: Production SSR and SSG builds shall cache-bust framework UI and static assets via content hashes

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; private stylesheet module names were removed from the body.
**Migration**: See ADDED `REQ-CLI-029` in this delta.

### Requirement: WebComPyBuildConfig shall support programmatic virtual static routes

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-030` in this delta.

### Requirement: Virtual static routes shall be served via exact ASGI routes without redirects

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID, with dev/prod evaluation stated in a decision table.
**Migration**: See ADDED `REQ-CLI-031` in this delta.

### Requirement: Top-level CLI help shall surface documentation and LLM index URLs

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-032` in this delta.

### Requirement: Production SSR and SSG builds shall version-tag application resources for immutable caching

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-033` in this delta.

### Requirement: The prebuild command shall materialize deployable prebuild artifacts

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the emitted module path no longer carries a source-tree prefix.
**Migration**: See ADDED `REQ-CLI-034` in this delta.

### Requirement: The start command shall support serving from prebuilt artifacts via --prebuilt

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; internal resolution function names were removed from assertions.
**Migration**: See ADDED `REQ-CLI-035` in this delta.

### Requirement: Resource detection shall exclude virtual environment directories

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-036` in this delta.

### Requirement: Static files and materialized build outputs shall be enumerated in deterministic sorted order

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; internal helper names were removed from the body.
**Migration**: See ADDED `REQ-CLI-037` in this delta.

### Requirement: Builds without external Pyodide packages shall boot via PyScript files zip extraction without micropip

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the title and body now use Direct Pyodide terminology.
**Migration**: See ADDED `REQ-CLI-038` in this delta.

### Requirement: Server and SSG SHALL serve and materialize generated worker scripts under /_webcompy-worker/

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; internal materialization helper names were removed.
**Migration**: See ADDED `REQ-CLI-039` in this delta.

### Requirement: Generated HTML SHALL emit worker script metadata when generated workers exist

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the reserved-executor case is merged into the non-worker scenario.
**Migration**: See ADDED `REQ-CLI-040` in this delta.

### Requirement: Worker dependencies shall remain isolated from main-thread startup archives and micropip

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; stale script-tag assertions now name `#wc-manifest.pyodide`.
**Migration**: See ADDED `REQ-CLI-041` in this delta.

### Requirement: Worker bootstrap scripts and metadata shall propagate resolved worker dependencies

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; worker dependency assertions now name the verified manifest `config` keys instead of the removed meta element.
**Migration**: See ADDED `REQ-CLI-042` in this delta.

### Requirement: Local WASM and runtime serving shall cover main+worker assets across all base URLs

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; worker assertions now name the verified manifest `config` keys.
**Migration**: See ADDED `REQ-CLI-043` in this delta.

### Requirement: External worker packages shall be bundled into worker archives without polluting main bundles

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the prebuild/PWA case now asserts the manifest `schema_version` and archive carriage.
**Migration**: See ADDED `REQ-CLI-044` in this delta.

### Requirement: External worker entrypoints shall be statically validated via AST without importing the module

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-045` in this delta.

### Requirement: Dev server file watching shall include external worker package directories

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the assertion now describes the reloader watch set without internal call names.
**Migration**: See ADDED `REQ-CLI-046` in this delta.

### Requirement: Build, static, resource, and server pipelines SHALL fail closed on secret and credential files

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID.
**Migration**: See ADDED `REQ-CLI-047` in this delta.

### Requirement: Generated HTML shall include PyScript Pyodide bootstrapping

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the title and body now use Direct Pyodide terminology, and the profiling cases are merged.
**Migration**: See ADDED `REQ-CLI-048` in this delta.

### Requirement: CLI flags shall override supported build config values

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID, with flag scopes enumerated including `--single-file`; the four override scenarios are merged into one.
**Migration**: See ADDED `REQ-CLI-049` in this delta.

### Requirement: Generated HTML shall include the main-thread loading controller script

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; the dev-server and SSG cases are merged into one scenario.
**Migration**: See ADDED `REQ-CLI-050` in this delta.

### Requirement: Build pipeline SHALL generate deterministic worker bootstrap scripts

**Reason**: Refreshed in place with a Boundary declaration and a REQ-CLI ID; internal helper and registry names were removed, and overlapping executor/split scenarios are merged.
**Migration**: See ADDED `REQ-CLI-051` in this delta.
