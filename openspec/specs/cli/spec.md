# CLI

## Purpose

The command-line interface bridges the gap between development and deployment. It provides three essential capabilities: a development server for live iteration, a static site generator for production deployment, and project scaffolding for starting new applications. These tools handle the complexity of packaging Python code for browser execution, serving it during development, and producing deployable output — tasks that are unique to a framework that runs Python in the browser.

In the refactored package structure, CLI functionality lives in the `webcompy_cli` package (formerly `webcompy.cli`). All imports from `webcompy.cli.*` are now `webcompy_cli.*`. Legacy import shims exist for backward compatibility.

## Requirements

### Requirement: The dev server shall serve the application with hot-reload
The development server SHALL be startable via `python -m webcompy start --dev` or `run_server(app)`. Both SHALL start a Starlette+uvicorn server that serves the application with SSE-based hot-reload. Dev mode is determined by `WebComPyServerConfig.dev` or the `--dev` CLI flag (which overrides the config file value). Server configuration SHALL be read from `WebComPyBuildConfig.server`. `WebComPyBuildConfig` and `WebComPyServerConfig` are imported from `webcompy_cli.config` (legacy shim `webcompy.cli.config` also works).

#### Scenario: Starting dev server via CLI
- **WHEN** a developer runs `python -m webcompy start --dev`
- **THEN** the server SHALL start with hot-reload enabled
- **AND** `WebComPyServerConfig.dev` SHALL be overridden to `True`

#### Scenario: Starting dev server with custom port
- **WHEN** a developer runs `python -m webcompy start --port 3000`
- **THEN** the server SHALL start on port 3000
- **AND** the `--port` flag SHALL override `WebComPyServerConfig.port`

### Requirement: The generate command shall produce deployable static files
Static site generation SHALL be available via `python -m webcompy generate`. SSG settings SHALL be read from `WebComPyBuildConfig` (formerly `GenerateConfig`), imported from `webcompy_cli.config` (legacy shim `webcompy.cli.config` also works). The SSG process SHALL enter the app's DI scope for the entire generation pipeline.

#### Scenario: Generating via generate_static_site(app)
- **WHEN** a developer calls `generate_static_site(app)` with a `WebComPyApp` instance
- **THEN** a static site SHALL be generated in the `dist` directory

#### Scenario: Generating with custom dist via --dist flag
- **WHEN** a developer runs `python -m webcompy generate --dist out`
- **THEN** static files SHALL be generated in the `out` directory
- **AND** the `--dist` flag SHALL override `WebComPyBuildConfig.dist`

### Requirement: The init command shall scaffold a new project
Running `python -m webcompy init` SHALL create the necessary project structure including an `app.py` file (not `bootstrap.py`), a static directory, and a single `webcompy_config.py` configuration file containing `WebComPyBuildConfig`. The generated `webcompy_config.py` template SHALL import `WebComPyBuildConfig` from `webcompy_cli.config`.

#### Scenario: Scaffolding a new project
- **WHEN** a developer runs `python -m webcompy init`
- **THEN** template files SHALL be copied to the current directory
- **AND** an `app/static/` directory and root `__init__.py` SHALL be created
- **AND** `webcompy_config.py` SHALL be created with `from webcompy_cli.config import WebComPyBuildConfig` and `config = WebComPyBuildConfig(app, ...)`
- **AND** `app.py` SHALL be created (not `bootstrap.py`)

### Requirement: Application configuration shall be discovered via --config or webcompy_config.py
The CLI SHALL discover the app instance using `--config <import_path>` or by finding `webcompy_config.py` in the current working directory. The `--app` flag is removed. The config module SHALL contain a `config` attribute of type `WebComPyBuildConfig`. The CLI SHALL derive `app` (via `getattr(config.app_module, config.app_var)`), `app_package_path` (via `Path(config.app_module.__file__).parent`), and server settings (via `config.server`) from the `WebComPyBuildConfig` instance. The generated `webcompy_config.py` template SHALL import `WebComPyBuildConfig` from `webcompy_cli.config`.

#### Scenario: Discovery via --config flag
- **WHEN** a developer runs `python -m webcompy start --config path.to.my_config`
- **THEN** the CLI SHALL import `path.to.my_config` and get the `config` attribute
- **AND** `config.app` SHALL be the computed `WebComPyApp` instance
- **AND** `config.app_package_path` SHALL be derived from `config.app_module.__file__`
- **AND** `config.server` SHALL provide server settings

#### Scenario: Discovery via root-level webcompy_config.py
- **WHEN** a developer runs `python -m webcompy start` without `--config`
- **AND** `webcompy_config.py` exists at the project root with `config = WebComPyBuildConfig(app, ...)`
- **THEN** the CLI SHALL import `webcompy_config` and get the `config` attribute

#### Scenario: No config file and no --config flag
- **WHEN** a developer runs `python -m webcompy start` without `--config`
- **AND** no `webcompy_config.py` exists at the project root
- **THEN** a clear error SHALL be raised: "Either --config flag or webcompy_config.py is required"

### Requirement: Generated HTML shall include PyScript bootstrapping
Every generated HTML page SHALL include PyScript bootstrapping appropriate to the active `runtime_mode`. In `runtime_mode="pyodide"` (default), generated HTML SHALL contain `<script type="py" config="...">` importing `from {package}.app import app` (not `from {package}.bootstrap import app`) and calling `app.run()`. In `runtime_mode="micropython-worker"`, generated HTML SHALL NOT emit `<script type="py">`; instead, it SHALL emit `<script type="application/json" id="wc-manifest">` carrying Phase 1 declarative rules, loading parameters, and `"app_worker"` (`script` URL under `{base_url}_webcompy-worker/` and the resolved Pyodide `config`), followed by `<script type="mpy" config="...">` loading `{base_url}_webcompy-app-package/{mpy_wheel_filename}` (and local `{base_url}_webcompy-assets/{PYSCRIPT_VERSION}/micropython/micropython.mjs` when `runtime_serving="local"`) and scheduling `from webcompy._mpy_renderer.boot import boot_hybrid_main; asyncio.create_task(boot_hybrid_main())`. In both modes, the mount div SHALL use the ID from `WebComPyAppConfig.selector` (without the `#` prefix).

#### Scenario: Inspecting generated HTML
- **WHEN** a generated `index.html` is examined for an app package named `myapp` with `runtime_mode="pyodide"`
- **THEN** it SHALL contain `<script type="py">` with `from myapp.app import app`
- **AND** it SHALL NOT contain `<script type="mpy">` or `<script type="application/json" id="wc-manifest">`
- **AND** the mount div SHALL use the selector ID from `WebComPyAppConfig.selector`

#### Scenario: Inspecting generated HTML with custom selector
- **WHEN** `WebComPyAppConfig(selector="#my-widget")` is used
- **THEN** the generated HTML SHALL contain `<div id="my-widget">`

#### Scenario: Inspecting generated HTML with profiling enabled
- **WHEN** `WebComPyAppConfig(profile=True)` and `runtime_mode="pyodide"` are used and a generated `index.html` is examined
- **THEN** the `<script type="py">` tag SHALL start with `import time` and `_pyscript_ready = time.perf_counter()`
- **AND** after the app import, `app._profile_data["pyscript_ready"] = _pyscript_ready` SHALL be present
- **AND** `app.run()` SHALL follow

#### Scenario: Inspecting generated HTML with profiling disabled
- **WHEN** `WebComPyAppConfig(profile=False)` (default) and `runtime_mode="pyodide"` are used and a generated `index.html` is examined
- **THEN** the `<script type="py">` tag SHALL contain only `from <package>.app import app; app.run()`

#### Scenario: Inspecting generated HTML in micropython-worker hybrid mode
- **WHEN** `generate_html()` renders a page with `runtime_mode="micropython-worker"`, `mpy_wheel_filename="webcompy_mpy-0+sha.12345678.zip"`, and `app_worker_script="_wc_app_worker-abcdef01.py"`
- **THEN** the HTML SHALL contain `<script type="application/json" id="wc-manifest">` embedding `"app_worker"` (`script` pointing to `{base_url}_webcompy-worker/_wc_app_worker-abcdef01.py` and the resolved Pyodide `config`) and `"loading"` metadata
- **AND** the HTML SHALL contain `<script type="mpy" config="...">` configuring `files` exclusively for `webcompy_mpy-0+sha.12345678.zip` (plus local `micropython/micropython.mjs` `interpreter` when `runtime_serving="local"`) and scheduling `boot_hybrid_main()`
- **AND** the HTML SHALL NOT contain `<script type="py"`

### Requirement: CLI flags shall override build config values
CLI flags SHALL override values from `WebComPyBuildConfig`. The following flags SHALL be supported: `--dev`, `--port`, `--dist`, `--config`, `--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving`, `--runtime-serving`, `--standalone`, `--no-standalone`, `--wheel-mode`, `--runtime-mode`.

#### Scenario: Overriding with --no-serve-all-deps
- **WHEN** a developer runs `python -m webcompy start --dev --no-serve-all-deps`
- **THEN** `WebComPyBuildConfig.serve_all_deps` SHALL be `False` for the session

#### Scenario: Overriding with --wasm-serving local
- **WHEN** a developer runs `python -m webcompy start --dev --wasm-serving local`
- **THEN** `WebComPyBuildConfig.wasm_serving` SHALL be `"local"` for the session

#### Scenario: Overriding with --runtime-serving local
- **WHEN** a developer runs `python -m webcompy start --dev --runtime-serving local`
- **THEN** `WebComPyBuildConfig.runtime_serving` SHALL be `"local"` for the session

#### Scenario: Overriding with --standalone
- **WHEN** a developer runs `python -m webcompy generate --standalone`
- **THEN** `WebComPyBuildConfig.standalone` SHALL be `True` for the session

#### Scenario: Overriding with --runtime-mode micropython-worker
- **WHEN** a developer runs `python -m webcompy start --runtime-mode micropython-worker` or `python -m webcompy generate --runtime-mode micropython-worker`
- **THEN** `WebComPyBuildConfig.runtime_mode` SHALL be `"micropython-worker"` for the session

### Requirement: The dev server and SSG shall support both bundled and split wheel mode
The dev server SHALL build wheel(s) containing the webcompy framework and application code. In the refactored package structure, the browser wheel contains only the `webcompy` core package (not `webcompy_cli`, `webcompy_server`, or `webcompy_testing`). The `_BROWSER_ONLY_EXCLUDE` mechanism is no longer needed because the packages are physically separate. When `wheel_mode="bundled"` (default), a single Python wheel is produced. When `wheel_mode="split"`, two wheel files are produced: a framework wheel (`webcompy` core only) and an app wheel (app code + all dependencies bundled). All wheels SHALL be served from a `/_webcompy-app-package/` endpoint.

#### Scenario: Starting the dev server with serve_all_deps=True
- **WHEN** a developer runs `python -m webcompy start --dev` with `serve_all_deps=True` (default)
- **THEN** the server SHALL build a single wheel containing webcompy (excl. cli), app code, and ALL pure-Python dependencies
- **AND** `py-config.packages` SHALL contain only the app wheel URL and WASM package names
- **AND** CDN-downloaded pure-Python packages SHALL be included in the wheel

#### Scenario: Starting the dev server with serve_all_deps=False
- **WHEN** a developer runs `python -m webcompy start --dev --no-serve-all-deps`
- **THEN** the server SHALL build a single wheel containing webcompy (excl. cli), app code, and locally-bundled dependencies only
- **AND** `py-config.packages` SHALL contain the app wheel URL, WASM package names, AND CDN pure-Python package names

#### Scenario: Starting the dev server in split mode
- **WHEN** a developer runs `python -m webcompy start --dev` with `WebComPyBuildConfig(app, wheel_mode="split")`
- **THEN** the server SHALL build two wheels: framework and app-with-deps
- **AND** the framework wheel SHALL receive `Cache-Control: max-age=86400, must-revalidate`
- **AND** the app wheel SHALL receive `Cache-Control: no-cache` in dev mode

#### Scenario: Generating a static site in split mode
- **WHEN** a developer runs `python -m webcompy generate` with `WebComPyBuildConfig(app, wheel_mode="split")`
- **THEN** two wheel files SHALL be placed in `dist/_webcompy-app-package/`
- **AND** the generated HTML SHALL reference both wheel URLs and WASM package names

### Requirement: Dependency classification behavior SHALL depend on serve_all_deps
The behavior of pure-Python packages available in the Pyodide CDN SHALL depend on `WebComPyBuildConfig.serve_all_deps`. Dependencies listed in `WebComPyBuildConfig.dependencies` SHALL be classified using Pyodide lock data and local package inspection.

#### Scenario: serve_all_deps=True (default)
- **WHEN** `serve_all_deps=True` and a pure-Python package is in the Pyodide CDN
- **THEN** it SHALL be downloaded and bundled into the app wheel
- **AND** it SHALL NOT appear in `py-config.packages`

#### Scenario: serve_all_deps=False
- **WHEN** `serve_all_deps=False` and a pure-Python package is in the Pyodide CDN
- **THEN** it SHALL be loaded from the CDN by name via `py-config.packages`
- **AND** it SHALL NOT be bundled into the app wheel

### Requirement: The CLI shall download pure-Python packages from Pyodide CDN when serve_all_deps is True
When `serve_all_deps=True`, the CLI SHALL download pure-Python package wheels from the Pyodide CDN, verify their SHA256 hashes against the lock file, cache them locally, extract them, and bundle them into the app wheel.

#### Scenario: Downloading and bundling CDN packages
- **WHEN** a developer runs `python -m webcompy start --dev` with `serve_all_deps=True`
- **AND** the lock file contains pure-Python packages with `in_pyodide_cdn=True`
- **THEN** those packages SHALL be downloaded from the Pyodide CDN
- **AND** their SHA256 hashes SHALL be verified against the lock file
- **AND** the wheels SHALL be extracted and bundled into the app wheel

### Requirement: The CLI shall pass CDN pure-Python package names to HTML when serve_all_deps is False
When `serve_all_deps=False`, pure-Python packages available in the Pyodide CDN SHALL be loaded from the CDN by name. Their package names SHALL appear in `py-config.packages` alongside WASM package names.

#### Scenario: Starting dev server with serve_all_deps=False
- **WHEN** a developer runs `python -m webcompy start --dev --no-serve-all-deps`
- **AND** the lock file contains pure-Python packages with `in_pyodide_cdn=True`
- **THEN** those package names SHALL appear in `py-config.packages`
- **AND** those packages SHALL NOT be bundled into the app wheel

#### Scenario: Generating static site with serve_all_deps=False
- **WHEN** a developer runs `python -m webcompy generate --no-serve-all-deps`
- **THEN** CDN pure-Python package names SHALL appear in the generated HTML `py-config.packages`
- **AND** the app wheel SHALL NOT contain those packages

### Requirement: The webcompy lock command shall generate or update the lock file
Running `webcompy lock` SHALL generate or update `webcompy-lock.json` in the app package directory. The lock file records Pyodide CDN package versions, bundled package versions and sources, and the Pyodide/PyScript versions used for classification.

#### Scenario: Generating a lock file
- **WHEN** a developer runs `webcompy lock` with `WebComPyBuildConfig(app, dependencies=["flask", "numpy"])`
- **THEN** `webcompy-lock.json` SHALL be created in the app package directory

#### Scenario: Lock file already exists and dependencies unchanged
- **WHEN** `webcompy-lock.json` exists and `WebComPyBuildConfig.dependencies` matches
- **THEN** the existing lock file SHALL be validated and reused without network requests

#### Scenario: Lock file is stale
- **WHEN** `webcompy-lock.json` exists but `WebComPyBuildConfig.dependencies` has changed
- **THEN** the lock file SHALL be regenerated

### Requirement: The lock file shall be auto-generated on start and generate
The `webcompy start` and `webcompy generate` commands SHALL auto-generate `webcompy-lock.json` if it does not exist or is stale.

#### Scenario: Starting dev server without lock file
- **WHEN** a developer runs `python -m webcompy start --dev` without a `webcompy-lock.json`
- **THEN** the lock file SHALL be automatically generated before building wheels

#### Scenario: Generating static site with stale lock file
- **WHEN** a developer runs `python -m webcompy generate` and the lock file is stale
- **THEN** the lock file SHALL be regenerated before building wheels

### Requirement: The webcompy lock command shall support dependency export, sync, and install operations
The `webcompy lock` command SHALL support `--export`, `--sync`, and `--install` operations. All three operations use `WebComPyBuildConfig.lockfile_sync_config` for configuration. The command is invoked as `webcompy_cli lock` in the new package structure (legacy shim `webcompy lock` also works via `webcompy.__main__`).

#### Scenario: Running webcompy lock --export
- **WHEN** a developer runs `webcompy lock --export`
- **THEN** a `requirements.txt` file SHALL be generated containing pinned versions for all locally-required packages from the lock file

#### Scenario: Running webcompy lock --sync with sync_group configuration
- **WHEN** a developer has `LockfileSyncConfig(sync_group="browser")` in `webcompy_config.py`
- **AND** runs `webcompy lock --sync`
- **THEN** the command SHALL compare `[project.optional-dependencies.browser]` from `pyproject.toml` against the lock file

#### Scenario: Running webcompy lock --install
- **WHEN** a developer runs `webcompy lock --install`
- **THEN** `uv pip install -r {path}` SHALL be executed if `uv` is available, otherwise `sys.executable -m pip install -r {path}`

### Requirement: The dev server shall serve runtime assets locally
When `runtime_serving="local"`, the dev server SHALL serve all PyScript core bundle files and Pyodide runtime files from memory.

#### Scenario: Dev server with runtime_serving=local serves all PyScript bundle files
- **WHEN** a developer starts the dev server with `runtime_serving="local"`
- **THEN** all PyScript core bundle `.js` and `.css` files SHALL be available at `/_webcompy-assets/{PYSCRIPT_VERSION}/{filename}`

### Requirement: The dev server shall serve runtime and WASM assets from disk
When `runtime_serving="local"` or `wasm_serving="local"`, the dev server SHALL serve assets directly from the project-local cache directory using `FileResponse` or equivalent disk-based streaming.

#### Scenario: Serving a local runtime asset
- **WHEN** a browser requests `/_webcompy-assets/{PYSCRIPT_VERSION}/core.js` and `runtime_serving="local"`
- **THEN** the server SHALL stream the file from the project-local cache directory
- **AND** the file SHALL NOT be fully loaded into memory before the response begins

### Requirement: Downloaded runtime assets SHALL be verified against lock file hashes
When `runtime_serving="local"`, the CLI SHALL compute SHA256 hashes of all downloaded runtime assets and verify them against the lock file.

#### Scenario: First build with runtime_serving=local
- **WHEN** a developer runs `webcompy generate --runtime-serving local` for the first time
- **THEN** runtime assets SHALL be downloaded and their SHA256 hashes computed
- **AND** the lock file SHALL be updated with `runtime_assets` entries containing URLs and computed SHA256 hashes

#### Scenario: Subsequent build with runtime_serving=local
- **WHEN** a developer runs `webcompy generate --runtime-serving local` and the lock file contains `runtime_assets` with SHA256 hashes
- **THEN** downloaded runtime assets SHALL be verified against the lock file hashes

### Requirement: Generated HTML shall serialize the loading configuration onto the loading element

Every generated HTML page SHALL serialize the normalized `WebComPyAppConfig.loading` configuration so that browser-side loading behavior is derivable from the DOM alone: the `#webcompy-loading` element SHALL carry `data-wc-mode`, `data-wc-interaction` (content mode), and `data-wc-fade` attributes plus `--wc-delay`/`--wc-fade` style variables (reveal and fade timing), and the loading controller script SHALL embed the resolved timeout in its configuration. When dormant treatment applies, the generated `<body>` element SHALL carry the boot-state class defined by the `loading-screen` capability.

#### Scenario: Default serialization

- **WHEN** a page is generated with default loading configuration
- **THEN** the `#webcompy-loading` element SHALL carry `data-wc-*` attributes reflecting the defaults
- **AND** in `content` mode the `<body>` element SHALL carry the boot-state class

#### Scenario: Custom values serialized

- **WHEN** a page is generated with `loading={"fade_out_ms": 400, "interaction": "inert"}`
- **THEN** the `#webcompy-loading` element attributes SHALL reflect those values

#### Scenario: Custom template receives resolved mechanic attributes

- **WHEN** a custom template's `#webcompy-loading` element does not set mechanic attributes
- **THEN** generation SHALL inject the resolved `data-wc-mode`, `data-wc-interaction` (content mode), and `data-wc-fade` attributes, plus `--wc-delay`/`--wc-fade` style variables, onto the element
- **AND** attributes set by the template author SHALL be preserved unchanged

### Requirement: Generated HTML shall include the loading controller script

In `runtime_mode="pyodide"` (default), every generated HTML page SHALL include an inline classic `<script>` (the JavaScript loading controller) immediately after the `#webcompy-loading` element that registers `window` listeners for PyScript progress lifecycle events and drives stage labels, sub-status, progress bar, and the stall watchdog. In `runtime_mode="micropython-worker"`, the inline JavaScript loading controller SHALL be omitted because `webcompy._mpy_renderer` boots before `reveal_delay_ms` (`350 ms` default) and drives `#webcompy-loading` from Python; instead, a minimal non-`eval` `window.__wcp_js_gate` helper SHALL be present so the Approach 1A JS-boundary gate operates even on strict-CSP pages disallowing `'unsafe-eval'`.

#### Scenario: Controller present in generated HTML

- **WHEN** a generated `index.html` is examined in default `runtime_mode="pyodide"`
- **THEN** an inline classic script implementing the loading controller SHALL appear immediately after the `#webcompy-loading` element
- **AND** the controller SHALL NOT be a module script

#### Scenario: Controller present for both dev server and SSG output

- **WHEN** HTML is produced by the dev server SSR handler or by `webcompy generate` in `runtime_mode="pyodide"`
- **THEN** both outputs SHALL include the loading controller

#### Scenario: JavaScript loading controller omitted and __wcp_js_gate installed in micropython-worker mode

- **WHEN** HTML is generated with `runtime_mode="micropython-worker"`
- **THEN** the `#webcompy-loading` element and its `--wc-delay`/`--wc-fade` attributes SHALL still be rendered in `<body>`
- **AND** the inline JavaScript `_loading_controller_script` SHALL NOT be emitted
- **AND** `window.__wcp_js_gate` SHALL be defined without `eval` or `new Function`

### Requirement: Custom loading templates shall be validated at generation time

When the loading configuration provides a custom `template` (HTML string or file path), HTML generation SHALL validate that the markup contains exactly one element with `id="webcompy-loading"`. If the contract is violated, generation SHALL fail with a clear error. If the template contains none of the documented progress hooks (`data-wc-status`, `data-wc-substatus`, `data-wc-bar`, `data-wc-timeout`, `data-wc-reload`), generation SHALL succeed with a warning. A template given as a file path SHALL be resolved relative to the app package directory; a missing file SHALL fail generation with a clear error.

#### Scenario: Valid custom template

- **WHEN** a custom template contains `id="webcompy-loading"` and at least one documented hook
- **THEN** generation SHALL succeed and the generated page SHALL contain the custom markup

#### Scenario: Missing contract ID fails generation

- **WHEN** a custom template lacks `id="webcompy-loading"`
- **THEN** generation SHALL fail with an error naming the missing contract

#### Scenario: Missing template file fails generation

- **WHEN** `template` references a file path that does not exist relative to the app package
- **THEN** generation SHALL fail with an error naming the path

### Requirement: Temporary directories used for runtime asset downloads SHALL be cleaned up
When `webcompy generate` or `webcompy start` creates temporary directories for CDN pure-Python wheel extraction for bundling, those directories SHALL be cleaned up after use.

#### Scenario: Temporary directory cleanup after CDN wheel extraction
- **WHEN** `webcompy generate` or `webcompy start` with `serve_all_deps=True` completes
- **AND** CDN pure-Python wheels were extracted for bundling
- **THEN** any temporary directories created for wheel extraction SHALL be removed

### Requirement: Runtime-local HTML shall reference local runtime asset URLs and configure PyScript for local Pyodide
In runtime-local mode, `generate_html()` SHALL replace PyScript and Pyodide CDN URLs with same-origin paths under `/_webcompy-assets/{PYSCRIPT_VERSION}/`. The PyScript `py-config` SHALL include `interpreter` and `lockFileURL` pointing to local Pyodide assets.

#### Scenario: Runtime-local PyScript script tag
- **WHEN** runtime-local mode is enabled
- **THEN** the `<script type="module" src="...">` tag SHALL reference `/_webcompy-assets/{PYSCRIPT_VERSION}/core.js`
- **AND** the CSS link SHALL reference `/_webcompy-assets/{PYSCRIPT_VERSION}/core.css`

#### Scenario: Non-runtime-local HTML is unchanged
- **WHEN** `runtime_serving="cdn"` (default)
- **THEN** `py-config` SHALL NOT include `interpreter` or `lockFileURL`
- **AND** script and CSS tags SHALL reference CDN URLs

### Requirement: CLI --wheel-mode flag shall override WebComPyBuildConfig.wheel_mode
The `start` and `generate` CLI subcommands SHALL accept `--wheel-mode <mode>` where `<mode>` is `"bundled"` or `"split"`. This SHALL override `WebComPyBuildConfig.wheel_mode`.

#### Scenario: Overriding with --wheel-mode split
- **WHEN** a developer runs `python -m webcompy start --dev --wheel-mode split`
- **THEN** split mode SHALL be used regardless of `WebComPyBuildConfig.wheel_mode`

### Requirement: The CLI shall accept --runtime-serving value flag
The `start`, `generate`, and `inspect serve` CLI subcommands SHALL accept `--runtime-serving <mode>` where `<mode>` is `"cdn"` or `"local"`. This overrides `WebComPyBuildConfig.runtime_serving`.

#### Scenario: Overriding with --runtime-serving local
- **WHEN** a developer runs `python -m webcompy start --dev --runtime-serving local`
- **THEN** `runtime_serving` SHALL be `"local"` for the session

#### Scenario: Overriding with --runtime-serving local for inspect serve
- **WHEN** a developer runs `webcompy inspect serve --config my_app.config --runtime-serving local`
- **THEN** `runtime_serving` SHALL be `"local"` for the session

### Requirement: The CLI shall support standalone build mode as an orchestration of all local-serving modes
When `standalone=True` is set, the CLI SHALL enable all local-serving modes and orchestrate the download of all required assets from CDN.

#### Scenario: Generating a standalone static site
- **WHEN** a developer runs `python -m webcompy generate --standalone`
- **THEN** all PyScript and Pyodide runtime assets SHALL be downloaded to `dist/_webcompy-assets/{PYSCRIPT_VERSION}/`
- **AND** all WASM package wheels referenced in the lock file SHALL be downloaded to `dist/_webcompy-assets/packages/`
- **AND** pure-Python packages from the Pyodide CDN SHALL be bundled into the app wheel
- **AND** the generated HTML SHALL reference all local asset URLs

### Requirement: The CLI shall support switching between standalone and non-standalone modes across invocations
Each CLI invocation creates a fresh `WebComPyBuildConfig` instance. The `--standalone` and `--no-standalone` CLI flags SHALL toggle all local-serving modes simultaneously in the new execution context.

#### Scenario: Switching from non-standalone to standalone across invocations
- **WHEN** a developer runs `python -m webcompy generate --standalone`
- **THEN** a fresh `WebComPyBuildConfig` SHALL be created with `standalone=True`
- **AND** the lock file SHALL be regenerated with `standalone: true`, `wasm_serving: "local"`, `runtime_serving: "local"`

### Requirement: The dev server and SSG shall serve application resource files

The dev/prod SSR server SHALL expose a `GET {base_url}_webcompy-resource/{path:path}` endpoint that serves allow-listed application resource files. The endpoint SHALL be registered in both dev and prod modes. `WebComPyBuildConfig` SHALL accept `resources: list[str] | None` and `resource_exclude: list[str] | None` fields for configuring which files are served via the resource endpoint. The `assets: dict[str, str] | None` field is REMOVED (superseded by the resource auto-detection mechanism). Resource paths SHALL be package-relative (POSIX-style, no `..` segments).

#### Scenario: Allow-listed resource is served
- **WHEN** the allow-list contains `"templates/card.html"` and the file exists
- **AND** a GET request arrives for `{base_url}_webcompy-resource/templates/card.html`
- **THEN** the response SHALL be HTTP 200 with the file's UTF-8 text body and `Content-Type: text/html`

#### Scenario: Non-allow-listed resource returns 404
- **WHEN** the allow-list does NOT contain `"secrets/credentials.json"`
- **AND** a GET request arrives for `{base_url}_webcompy-resource/secrets/credentials.json`
- **THEN** the response SHALL be HTTP 404
- **AND** no filesystem access SHALL occur

#### Scenario: Path traversal rejected
- **WHEN** a GET request arrives for `{base_url}_webcompy-resource/../webcompy_config.py`
- **THEN** the response SHALL be HTTP 404 (resolved outside allow-list) or 403 (realpath outside root)
- **AND** the file SHALL NOT be returned

#### Scenario: Cache-Control in dev mode
- **WHEN** the server runs in dev mode
- **THEN** resource responses SHALL include `Cache-Control: no-cache`

#### Scenario: Cache-Control in prod mode
- **WHEN** the server runs in prod mode and serves an unversioned request (without `?v=`)
- **THEN** resource responses SHALL include `Cache-Control: public, max-age=3600`

### Requirement: Static site generation shall copy allow-listed resources to dist

`generate_static_site` SHALL copy every allow-listed resource to `{dist_dir}/_webcompy-resource/{path}` preserving the package-relative path's directory structure. The copy SHALL happen after the dist directory is created and before static-file and app-package copies.

#### Scenario: Allow-listed resources appear in dist
- **WHEN** the allow-list contains `"templates/card.html"`, `"assets/icons/star.svg"`, and `"styles/main.css"`
- **AND** `generate_static_site(app)` runs
- **THEN** `{dist_dir}/_webcompy-resource/templates/card.html` SHALL exist
- **AND** `{dist_dir}/_webcompy-resource/assets/icons/star.svg` SHALL exist
- **AND** `{dist_dir}/_webcompy-resource/styles/main.css` SHALL exist
- **AND** each file's contents SHALL match the source

#### Scenario: Non-allow-listed files are not copied
- **WHEN** the app package contains `secrets/credentials.json` and `webcompy_config.py`
- **AND** these paths are NOT in the allow-list
- **THEN** `{dist_dir}/_webcompy-resource/secrets/credentials.json` SHALL NOT exist
- **AND** `{dist_dir}/_webcompy-resource/webcompy_config.py` SHALL NOT exist

#### Scenario: Static host serves the same URL
- **WHEN** the generated `dist/` directory is deployed to a static host
- **AND** a browser fetches `{base_url}_webcompy-resource/templates/card.html`
- **THEN** the host SHALL serve the copied file with the same content as the live SSR endpoint would have

### Requirement: The server shall mount user-provided ASGI applications
The dev/prod server SHALL support mounting user-provided ASGI applications at configured path prefixes. Mounts SHALL be declared via `WebComPyServerConfig.mounts`, a zero-argument callable returning `dict[str, ASGIApp]` (path prefix → ASGI app) or `None`. `create_asgi_app()` SHALL invoke the callable at most once per serving app construction and SHALL insert one Starlette `Mount` per entry into the route list immediately before the SSR catch-all route (`/{path:path}`), after all framework-internal and static-file routes. Mount path prefixes SHALL NOT be prefixed by `app.base_url`.

#### Scenario: Mounting a FastAPI app at /api
- **WHEN** `WebComPyServerConfig(mounts=lambda: {"/api": fastapi_app})` is configured and the server is running
- **THEN** a request to `/api/users` SHALL be handled by `fastapi_app`
- **AND** a request to a page route SHALL still be handled by SSR

#### Scenario: Mount reachable under non-root base_url
- **WHEN** `base_url="/myapp/"` is configured and `/api` is a configured mount
- **THEN** a request to `/api/users` SHALL reach the mounted app (mount paths are NOT prefixed by `base_url`)

#### Scenario: Mounts take precedence over the catch-all
- **WHEN** a mount is configured at `/api` and no page route matches `/api/anything`
- **THEN** requests to `/api/...` SHALL be routed to the mounted app, not to SSR
- **AND** unmatched paths inside the mount SHALL produce the mounted app's own 404

#### Scenario: No mounts configured preserves current behavior
- **WHEN** `mounts` is `None` (default)
- **THEN** the route table SHALL be exactly as before this change

### Requirement: Mount path collisions shall fail fast at startup
`create_asgi_app()` SHALL validate mount prefixes before constructing the ASGI app. A mount prefix that starts with `/_webcompy` (framework-reserved) SHALL be rejected. A mount prefix that normalizes to `/` (root mounting) SHALL be rejected, as it would shadow the SSR catch-all and all page routes. A mount prefix that collides with a registered page route SHALL be rejected. On any collision, the server SHALL raise an error listing all conflicting paths before serving begins; the same validation SHALL apply during SSG.

#### Scenario: Reserved prefix collision
- **WHEN** a mount is declared at `/_webcompy-api`
- **THEN** startup SHALL fail with an error naming `/_webcompy-api` as reserved

#### Scenario: Page route collision
- **WHEN** a page route `/admin` exists and a mount is declared at `/admin`
- **THEN** startup SHALL fail with an error listing the conflict

#### Scenario: Root mount rejected
- **WHEN** a mount is declared at `/` (or an empty prefix)
- **THEN** startup SHALL fail with an error naming the prefix

### Requirement: The server shall expose a JSON-RPC dispatcher endpoint at a reserved prefix

When one or more RPC contracts are bound, the dev/prod server SHALL expose the JSON-RPC dispatcher endpoint at `/_webcompy-rpc` (a framework-reserved prefix under `/_webcompy`). The dispatcher SHALL be inserted as a framework-internal route via the same route-insertion point as user-provided ASGI mounts, and SHALL NOT be subject to the user-mount collision validation (which rejects `/_webcompy*` prefixes). The dispatcher MAY be registered at a custom path. When no contracts are bound, the endpoint SHALL NOT be added to the route table.

#### Scenario: Endpoint present when procedures are registered
- **WHEN** at least one contract is bound and the server is running
- **THEN** POST requests to `/_webcompy-rpc` SHALL be handled by the dispatcher

#### Scenario: Endpoint absent when no procedures are registered
- **WHEN** no contracts are bound
- **THEN** the route table SHALL NOT contain `/_webcompy-rpc`

#### Scenario: Custom dispatcher path
- **WHEN** the dispatcher is registered at a user-chosen path
- **THEN** POST requests to that path SHALL be handled by the dispatcher

### Requirement: Production ASGI server shall emit immutable cache headers for content-hashed and version-tagged wheels

When `create_asgi_app()` serves application or framework package archives (`.whl` or `.zip`) from `/_webcompy-app-package/{filename:path}` or local WASM wheels from `/_webcompy-assets/packages/{filename:path}`, `mode="prod"` SHALL emit `Cache-Control: public, max-age=31536000, immutable`. In `mode="dev"`, `/_webcompy-app-package/*` SHALL retain `max-age=86400, must-revalidate` (split framework archive) and `no-cache` (app archive), and `/_webcompy-assets/packages/*` SHALL emit `max-age=86400, must-revalidate`.

#### Scenario: Production server marks app and framework wheels immutable

- **WHEN** `create_asgi_app()` is created with `mode="prod"`
- **AND** a client requests a built wheel or `.zip` package archive under `/_webcompy-app-package/`
- **THEN** the response status SHALL be `200`
- **AND** the `Cache-Control` header SHALL be `public, max-age=31536000, immutable`

#### Scenario: Production server marks local WASM wheels immutable

- **WHEN** `create_asgi_app()` is created with `mode="prod"` and `wasm_serving="local"`
- **AND** a client requests a WASM wheel under `/_webcompy-assets/packages/`
- **THEN** the response status SHALL be `200`
- **AND** the `Cache-Control` header SHALL be `public, max-age=31536000, immutable`

#### Scenario: Dev server preserves revalidating cache headers for WASM wheels

- **WHEN** `create_asgi_app()` is created with `mode="dev"` and `wasm_serving="local"`
- **AND** a client requests a WASM wheel under `/_webcompy-assets/packages/`
- **THEN** the response status SHALL be `200`
- **AND** the `Cache-Control` header SHALL be `max-age=86400, must-revalidate`

#### Scenario: Dev server preserves revalidating cache headers for split framework archive

- **WHEN** `create_asgi_app()` is created with `mode="dev"` and `wheel_mode="split"`
- **THEN** the framework `.zip` or `.whl` archive under `/_webcompy-app-package/` SHALL include `Cache-Control: max-age=86400, must-revalidate`
- **AND** the app `.zip` or `.whl` archive under `/_webcompy-app-package/` SHALL include `Cache-Control: no-cache`

### Requirement: Production SSR and SSG builds shall cache-bust framework UI and static assets via content hashes

When building artifacts with `dev_mode=False` (production `create_asgi_app(..., mode="prod")` and `generate_static_site()`), the CLI SHALL compute deterministic 8-character lowercase hexadecimal SHA-256 content hashes for all bundled framework UI stylesheets (`webcompy.ui._styles`) and all files under `static_files_dir`:

- Every stylesheet in `webcompy.ui._styles` except `index.css` SHALL be hashed first, any relative `@import url("./<file>");` rules inside `index.css` SHALL be rewritten to `./<file>?v=<hash>`, and `index.css`'s own hash SHALL be computed from the rewritten `index.css` bytes. Source package resources returned by `webcompy.ui._styles.get_styles_file()` / `get_styles_files()` SHALL remain unmutated.
- `create_asgi_app(..., mode="prod")` SHALL serve the rewritten `index.css` bytes at `/_webcompy-ui/index.css` and SHALL set `Cache-Control: public, max-age=0, must-revalidate` on `/_webcompy-ui/{filename}` (`Cache-Control: no-cache, must-revalidate` in `dev_mode=True`).
- `generate_static_site()` SHALL write the rewritten `index.css` bytes to `dist/_webcompy-ui/index.css`.
- `generate_html()` SHALL accept an optional `asset_hashes` mapping and, when supplied, SHALL append `?v=<hash>` (preserving any existing query parameters via `&v=<hash>` and preserving `#fragment`) to the auto-injected `/_webcompy-ui/index.css` link and to any matching same-origin `<link href>` in `<head>` or external `<script src>`, leaving external/scheme URLs, unknown paths, and URLs already specifying a `v` query parameter unchanged.
- In `dev_mode=True`, `asset_hashes` SHALL be disabled (`None`) so HTML and `/_webcompy-ui/index.css` remain unversioned for live iteration.

#### Scenario: Production SSR HTML and framework index.css carry content hashes

- **WHEN** `create_asgi_app()` is constructed with `mode="prod"` for an app linking `/styles/components.css` and `/_webcompy-ui/prose.css`
- **THEN** rendered HTML SHALL contain `?v=<hash>` query strings matching each file's 8-character SHA-256 digest on `/_webcompy-ui/index.css`, `/_webcompy-ui/prose.css`, and `/styles/components.css`
- **AND** requesting `GET /_webcompy-ui/index.css` SHALL return `Cache-Control: public, max-age=0, must-revalidate` with `?v=<hash>` appended to every `@import url("./...")` rule

#### Scenario: Leaf UI stylesheet edits invalidate index.css hash

- **WHEN** a stylesheet imported by `index.css` changes while `index.css` itself is untouched on disk
- **THEN** both that stylesheet's `?v=` hash inside the rewritten `index.css` and `index.css`'s own computed `?v=` hash SHALL change

#### Scenario: Static site generation emits hashed references and rewritten index.css

- **WHEN** `generate_static_site()` builds an application
- **THEN** `dist/_webcompy-ui/index.css` SHALL contain `?v=<hash>` on each imported stylesheet
- **AND** generated HTML files SHALL reference `/_webcompy-ui/index.css?v=<hash>` and `?v=<hash>` for static assets listed in `<head>`

#### Scenario: Development server skips cache-busting query strings

- **WHEN** `create_asgi_app()` is constructed with `mode="dev"`
- **THEN** rendered HTML SHALL NOT append `?v=` hashes to `/_webcompy-ui/index.css` or static `<link>`/`<script>` references
- **AND** `GET /_webcompy-ui/index.css` SHALL return the unrewritten `@import` rules with `Cache-Control: no-cache, must-revalidate`

### Requirement: WebComPyBuildConfig shall support programmatic virtual static routes

`WebComPyBuildConfig` SHALL accept an optional `static_routes` callable returning a sequence of `StaticRoute` objects (each declaring `path`, content `handler`, and optional `media_type` and `cache_control`). `StaticRoute` SHALL live in `webcompy_server` and be re-exported from `webcompy_cli.config` so both prebuild tooling and standalone prebuilt ASGI hosts can construct virtual static routes without depending on `webcompy-cli`. Startup and build (`create_asgi_app()`, `create_prebuilt_asgi_app()`, `prebuild_app()`, and `generate_static_site()`) SHALL reject empty paths, root `/`, trailing slashes, `..` traversal, path-template braces (`{` / `}`), `/_webcompy*` reserved prefixes, framework-generated root files (`index.html`, `404.html`), duplicate paths, directory-prefix overlaps with `app.routes`, sibling `static_routes`, or `static_files_dir`, and collisions with `PWA` outputs or `WebComPyServerConfig.mounts` prefixes.

#### Scenario: Conflicting or reserved virtual static route paths fail fast

- **WHEN** `static_routes` declares an empty path, a `..` traversal segment, `{param}` template braces, a `/_webcompy*` prefix, `index.html` or `404.html`, duplicate normalized paths, or a path colliding (directly or via directory-prefix overlap) with an existing page route, sibling virtual static route, PWA output, `WebComPyServerConfig.mounts` prefix, or `static_files_dir` file
- **THEN** `create_asgi_app()`, `create_prebuilt_asgi_app()`, `prebuild_app()`, and `generate_static_site()` SHALL fail fast with a `WebComPyException` naming the offending path

#### Scenario: Valid virtual static route configures media type and cache control

- **WHEN** a `StaticRoute` specifies a valid path with optional `media_type` and `cache_control`
- **THEN** unspecified `media_type` SHALL default via MIME type inference (with `charset=utf-8` for `text/*` types) and unspecified `cache_control` SHALL follow the active serving mode defaults

### Requirement: Virtual static routes shall be served via exact ASGI routes without redirects

`create_asgi_app()` and `create_prebuilt_asgi_app()` SHALL register each virtual static route as an exact route before user mounts and page HTML routes (under `/` and `{base_url}` when non-root), returning `200 OK` without trailing-slash redirects. In `dev` mode (`mode="dev"`), the route SHALL evaluate its handler per request and emit `Cache-Control: no-cache, must-revalidate` unless overridden. In `prod` mode (`mode="prod"`), it SHALL cache the rendered bytes per route after first evaluation, offload synchronous handlers off the event loop on CPython (`IS_EMSCRIPTEN == False`) while executing synchronous handlers directly without threads on Emscripten (`IS_EMSCRIPTEN == True`), and default `Cache-Control` to `public, max-age=0, must-revalidate`. Prebuilt static routes materialized during `prebuild_app()` SHALL be served from `public/` with their recorded `media_type` and `cache_control` headers.

#### Scenario: Exact route returns 200 OK without 307 redirect

- **WHEN** a client requests a registered virtual static route such as `/llms.txt` or `/documents/basic/components.md`
- **THEN** the ASGI app SHALL return `200 OK` directly without emitting a `307` trailing-slash redirect
- **AND** the response `Content-Type` SHALL include UTF-8 charset for text/markdown payloads

#### Scenario: Dev mode evaluates per request while prod mode caches rendered bytes

- **WHEN** the ASGI app runs with `mode="dev"` and an underlying source file read by a `StaticRoute` handler changes between requests
- **THEN** a subsequent GET request to that route SHALL return the updated content and `Cache-Control: no-cache, must-revalidate`
- **WHEN** the ASGI app runs with `mode="prod"`
- **THEN** subsequent GET requests SHALL reuse the cached response payload without re-invoking the handler

#### Scenario: Synchronous StaticRoute handler executes without threads under Emscripten

- **WHEN** a dynamic `StaticRoute` with a synchronous handler serves a request while `IS_EMSCRIPTEN` is `True`
- **THEN** the handler SHALL run directly without calling `asyncio.to_thread` and return the expected response

#### Scenario: Non-root base_url exposes both unprefixed and prefixed virtual routes

- **WHEN** `app.config.base_url` is set to `"/app/"`
- **THEN** both `/<path>` and `/app/<path>` SHALL resolve the registered `StaticRoute` with `200 OK`

### Requirement: Top-level CLI help shall surface documentation and LLM index URLs

The top-level `python -m webcompy --help` argument parser SHALL include an epilog referencing the official documentation URL (`https://webcompy.net/documents/`) and LLM documentation index (`https://webcompy.net/llms.txt`).

#### Scenario: Top-level CLI help displays URLs in epilog

- **WHEN** `python -m webcompy --help` is executed
- **THEN** the help output SHALL include both `https://webcompy.net/documents/` and `https://webcompy.net/llms.txt`

### Requirement: Production SSR and SSG builds shall version-tag application resources for immutable caching

When building artifacts with `dev_mode=False` (production `create_asgi_app(..., mode="prod")` and `generate_static_site()`), the CLI SHALL compute a deterministic 8-character lowercase hexadecimal SHA-256 aggregate digest across all allow-listed resources (`resource_version`) whenever `resource_allow_list` is non-empty, and emit `<meta name="webcompy-resource-version" content="{resource_version}">` in generated HTML `<head>` (including when `prerender=False`). In `dev_mode=True`, `resource_version` SHALL be omitted (`None`). When `create_asgi_app(..., mode="prod")` serves `GET {base_url}_webcompy-resource/{path:path}` with a non-empty `v` query parameter, the response SHALL include `Cache-Control: public, max-age=31536000, immutable` (keeping `public, max-age=3600` for unversioned `prod` requests and `no-cache, must-revalidate` in `dev` mode).

#### Scenario: Production SSR and SSG emit deterministic resource version metadata
- **WHEN** `create_asgi_app(..., mode="prod")` or `generate_static_site()` runs for an app with allow-listed resources
- **THEN** generated HTML SHALL contain `<meta name="webcompy-resource-version" content="<8-hex>">` matching the aggregate SHA-256 digest of the resources
- **AND** editing any allow-listed resource file SHALL produce a new `resource_version` digest

#### Scenario: Versioned resource requests receive immutable headers in production ASGI server
- **WHEN** `create_asgi_app(..., mode="prod")` handles `GET /_webcompy-resource/documents/a.md?v=1234abcd`
- **THEN** the response status SHALL be `200` and `Cache-Control` SHALL be `public, max-age=31536000, immutable`
- **WHEN** `create_asgi_app(..., mode="prod")` handles `GET /_webcompy-resource/documents/a.md` without `?v=`
- **THEN** `Cache-Control` SHALL remain `public, max-age=3600`

#### Scenario: Development mode omits resource version metadata and immutable headers
- **WHEN** `create_asgi_app(..., mode="dev")` renders HTML and serves `/_webcompy-resource/*`
- **THEN** HTML SHALL NOT contain `<meta name="webcompy-resource-version" ...>`
- **AND** resource responses SHALL emit `Cache-Control: no-cache, must-revalidate`

### Requirement: The prebuild command shall materialize deployable prebuild artifacts

The CLI SHALL provide a `python -m webcompy prebuild` subcommand accepting `--config`, `--out`, `--prerender {none,static,all}`, `--emit-python`, `--embed-resources`, `--no-embed-resources`, `--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving {cdn,local}`, `--runtime-serving {cdn,local}`, `--standalone`, `--no-standalone`, `--wheel-mode {bundled,split}`, and `--runtime-mode {pyodide,micropython-worker}`. `--out` SHALL resolve relative to the current working directory (falling back to `app_package_path / build_config.prebuild_dir` when omitted), and CLI flags SHALL override the corresponding `WebComPyBuildConfig` fields for the invocation. `--embed-resources` and `--no-embed-resources` SHALL form a mutually exclusive group and SHALL require `--emit-python` (rejecting usage without `--emit-python` with a CLI usage error).

#### Scenario: Prebuild command writes prebuild artifacts and optional Python module
- **WHEN** a developer runs `python -m webcompy prebuild --config my_app.webcompy_config --out .webcompy-build --prerender static --emit-python src/webcompy_prebuilt.py`
- **THEN** `.webcompy-build/.gitignore`, `.webcompy-build/prebuild.json`, `.webcompy-build/public/`, and `src/webcompy_prebuilt.py` SHALL be produced with exit code 0

#### Scenario: Resource embedding flags require --emit-python
- **WHEN** a developer runs `python -m webcompy prebuild --no-embed-resources` without `--emit-python`
- **THEN** the CLI SHALL exit non-zero with an explicit error explaining that resource embedding flags only apply with `--emit-python`

### Requirement: The start command shall support serving from prebuilt artifacts via --prebuilt

`python -m webcompy start` SHALL accept `--prebuilt [DIR]` (directory optional) and `--no-serve-assets`. When `--prebuilt` is supplied without a directory value, the server SHALL resolve the directory from `WEBCOMPY_PREBUILT_DIR` if non-empty, otherwise from `app_package_path / build_config.prebuild_dir`. `create_asgi_app(..., prebuilt_dir=..., serve_assets=...)` and `webcompy start --prebuilt` SHALL bypass `resolve_build_artifacts()` and load `PrebuildManifest` instead. Combining `--prebuilt` with `--dev` or build-time override flags (`--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving`, `--runtime-serving`, `--standalone`, `--no-standalone`, `--wheel-mode`, `--runtime-mode`) SHALL fail fast with a clear CLI error.

#### Scenario: Starting server from prebuilt artifacts without build-time resolution
- **WHEN** a developer runs `python -m webcompy start --prebuilt .webcompy-build`
- **THEN** `create_asgi_app()` SHALL load `PrebuildManifest` and serve from `.webcompy-build/public/` without invoking `resolve_build_artifacts()` or writing to disk

#### Scenario: Mutually exclusive flags with --prebuilt fail fast
- **WHEN** a developer runs `python -m webcompy start --prebuilt --dev`, `python -m webcompy start --prebuilt --wheel-mode split`, or `python -m webcompy start --prebuilt --runtime-mode micropython-worker`
- **THEN** the CLI SHALL exit non-zero before starting uvicorn with an error naming the incompatible flag

### Requirement: Resource detection shall exclude virtual environment directories

Application resource auto-detection SHALL always exclude `.venv` and `venv` directory components alongside `__pycache__`, `.git`, `.webcompy_modules`, `.webcompy-build`, and `.staging-*` directories so files inside local virtual environments nested within `app_package_path` are never included in `resource_allow_list` or materialized into `_webcompy-resource/`.

#### Scenario: Files inside .venv and venv are omitted from detected resources
- **WHEN** `app_package_path` contains `.venv/lib/site.html` or `venv/share/doc.txt` matching default resource patterns
- **THEN** neither file SHALL appear in the resolved `resource_allow_list`
- **AND** neither file SHALL be copied into build outputs under `_webcompy-resource/`

### Requirement: Static files and materialized build outputs shall be enumerated in deterministic sorted order

Static file discovery, build artifact resolution (`app_package_files`), and output materialization (`copy_static_files()` and `materialize_build_assets()`) SHALL enumerate files, wheels, and allow-listed resources in lexicographically sorted POSIX path/filename order so `BuildArtifacts`, `prebuild.json` (`static_files`, `resource_allow_list`), and generated `dist/` / `public/` outputs do not depend on filesystem or hash-set iteration order.

#### Scenario: Static files and build artifacts are ordered deterministically regardless of filesystem iteration order
- **WHEN** `static_files_dir`, allow-listed application resources, and generated wheels are enumerated during build artifact resolution or static output materialization
- **THEN** returned relative static file paths and collected `app_package_files` keys SHALL be in sorted lexicographical order
- **AND** `PrebuildManifest.static_files` SHALL match that deterministic sorted order across builds

### Requirement: Builds without external Pyodide packages shall boot via PyScript files zip extraction without micropip

When `pyodide_package_names` is empty, `resolve_build_artifacts()` SHALL emit `.zip` archive(s) (recording split extras in `extra_wheel_filenames`) and `generate_html()` SHALL omit `"packages"` and emit `"files"` extraction targets (distinct subdirectories plus `sys.path[:0]` bootstrap in `split` mode) so `micropip` is skipped. When external packages exist or a `.whl` filename is used, `.whl` and `"packages"` behavior SHALL be preserved.

#### Scenario: Bundled zero-external-dep build configures files without packages
- **WHEN** `resolve_build_artifacts()` and `generate_html()` run with `wheel_mode="bundled"` and empty `pyodide_package_names`
- **THEN** `_webcompy-app-package/` SHALL contain `{app_name}-0+sha.{hash8}.zip`
- **AND** `py-config` SHALL set `files` to `{"{base_url}_webcompy-app-package/{app_zip}": "./*"}` and SHALL NOT include `"packages"`
- **AND** PyScript SHALL execute the application without fetching or initializing `micropip`

#### Scenario: Split zero-external-dep build uses unique extraction directories and prepends sys.path
- **WHEN** `resolve_build_artifacts()` and `generate_html()` run with `wheel_mode="split"` and empty `pyodide_package_names`
- **THEN** `_webcompy-app-package/` SHALL contain `webcompy-0+sha.{hash8}.zip` and `{app_name}-0+sha.{hash8}.zip`, with the framework filename tracked in `extra_wheel_filenames`
- **AND** `py-config["files"]` SHALL map those archives to distinct `"./_wc_fw/*"` and `"./_wc_app/*"` destinations and omit `"packages"`
- **AND** the inline `<script type="py">` bootstrap SHALL prepend `"./_wc_app"` and `"./_wc_fw"` to `sys.path` before importing `{app_package_name}.app`

#### Scenario: External Pyodide dependencies preserve wheel and packages boot path
- **WHEN** `resolve_build_artifacts()` runs with non-empty `pyodide_package_names` (such as `"numpy"`)
- **THEN** the build SHALL emit PEP 427 `.whl` wheel(s) and `generate_html()` SHALL configure `py-config["packages"]` with the wheel URLs and external package entries

### Requirement: Build pipeline SHALL generate deterministic worker bootstrap scripts from app.workers

`resolve_build_artifacts()` SHALL unconditionally generate `_wc_executor-{hash8}.py` targeting `webcompy.worker._executor_worker:executor_worker` (mirroring split `.zip` `sys.path`) mapped to `"__webcompy_executor__"` across `pyodide` and `micropython-worker` modes without importing `webcompy.worker` on CPython. For `app._worker_registry` workers, it SHALL validate `script`/`entrypoint`, skip codegen for explicit `script`, and validate `<module>:<attr>` sources.

#### Scenario: Generating bootstrap scripts for entrypoint workers

- **WHEN** an app registers `WebWorker("math", entrypoint="myapp.workers.math:worker")` with `script=None` and builds with `resolve_build_artifacts()`
- **THEN** a deterministic `{slug}-{hash8}.py` script SHALL be generated that imports `myapp.workers.math`, resolves `worker`, and calls `run_worker(...)`
- **AND** worker modules containing browser-only top-level imports SHALL NOT be executed on CPython during build

#### Scenario: Split files-zip mode includes archive sys.path entries in worker bootstrap

- **WHEN** a project builds in `wheel_mode="split"` with `.zip` archives and registers an `entrypoint` worker
- **THEN** the generated bootstrap script SHALL prepend `["./_wc_app", "./_wc_fw", ...]` to `sys.path` matching the main-thread bootloader before importing the worker module

#### Scenario: Explicit script skips codegen and missing script/entrypoint fails fast

- **WHEN** a registered worker provides an explicit `script` URL
- **THEN** no bootstrap script SHALL be generated for that worker
- **WHEN** a registered worker omits both `script` and `entrypoint`, or declares an invalid `<module>:<attr>` syntax or non-existent module source path
- **THEN** `resolve_build_artifacts()` SHALL raise `WebComPyException`

#### Scenario: Zero-worker applications pay zero worker overhead

- **WHEN** an application never accesses `app.workers` and `app._worker_registry` is `None` or empty
- **THEN** `resolve_build_artifacts()` SHALL emit only the built-in `"__webcompy_executor__"` bootstrap script `_wc_executor-{hash8}.py` without importing `webcompy.worker` on CPython or instantiating `app._worker_registry`

#### Scenario: Build always auto-emits the built-in executor bootstrap script in both runtime modes

- **WHEN** an application with no user-registered workers builds in either `runtime_mode="pyodide"` or `runtime_mode="micropython-worker"`
- **THEN** `resolve_build_artifacts()` SHALL emit a deterministic `_wc_executor-{hash8}.py` bootstrap script mapped to `"__webcompy_executor__"`
- **AND** `webcompy.worker` SHALL NOT be imported on CPython during `resolve_build_artifacts()`

#### Scenario: Split files-zip mode includes archive sys.path entries in executor bootstrap

- **WHEN** a project builds in `wheel_mode="split"` with `.zip` archives
- **THEN** `_wc_executor-{hash8}.py` SHALL prepend `["./_wc_app", "./_wc_fw", ...]` to `sys.path` matching the main-thread / App Worker bootloader before importing `webcompy.worker._executor_worker`

### Requirement: Server and SSG SHALL serve and materialize generated worker scripts under /_webcompy-worker/

Generated worker scripts SHALL be served at `/_webcompy-worker/{filename}` (and `{base_url_prefix}/_webcompy-worker/{filename}` when non-root) with `text/x-python; charset=utf-8`, `Cache-Control: no-cache` in dev, and `public, max-age=31536000, immutable` in prod. `materialize_build_assets()` SHALL write `{out_dir}/_webcompy-worker/{filename}` only when scripts exist, making them automatically eligible for PWA precaching.

#### Scenario: Serving generated worker scripts in dev and prod modes with non-root base_url

- **WHEN** `create_asgi_app()` serves an app with generated worker scripts and `base_url="/app/"`
- **THEN** `GET /app/_webcompy-worker/{filename}` and `GET /_webcompy-worker/{filename}` SHALL return `200 OK` with `Content-Type: text/x-python; charset=utf-8`
- **AND** `Cache-Control` SHALL be `no-cache` in dev mode and `public, max-age=31536000, immutable` in prod mode

#### Scenario: SSG materializes worker scripts cleanly without creating empty directories

- **WHEN** `generate_static_site()` runs for an app with generated worker scripts
- **THEN** `{dist_dir}/_webcompy-worker/{filename}` SHALL be written and eligible for PWA `sw.js` precaching when PWA is enabled
- **WHEN** `materialize_build_assets()` runs with an empty `worker_script_files` mapping
- **THEN** `{out_dir}/_webcompy-worker` SHALL NOT be created

### Requirement: Generated HTML SHALL emit worker script metadata when generated workers exist

`generate_html()` SHALL emit `<meta name="webcompy-workers" content="...">` containing a JSON object mapping each generated worker name (including `"__webcompy_executor__"`) to `{base_url}_webcompy-worker/{filename}` whenever `worker_script_map` is non-empty, and SHALL omit the meta element when `worker_script_map` is `None` or empty.

#### Scenario: Worker metadata injected with base_url prefixing

- **WHEN** `generate_html()` renders a page for an app with generated worker `"math"` mapped to `"math-1234abcd.py"` and `base_url="/sub/"`
- **THEN** `<head>` SHALL contain `<meta name="webcompy-workers">` whose decoded `content` JSON equals `{"math": "/sub/_webcompy-worker/math-1234abcd.py"}`

#### Scenario: Non-worker apps omit worker metadata element

- **WHEN** `generate_html()` renders a page with an explicitly empty `worker_script_map` (`None` or `{}`)
- **THEN** `<meta name="webcompy-workers">` SHALL NOT appear in the generated HTML

#### Scenario: Generated HTML includes reserved executor metadata with base_url prefixing

- **WHEN** `generate_html()` renders a page built with `base_url="/sub/"`
- **THEN** `<head>` SHALL contain `<meta name="webcompy-workers">` whose decoded `content` JSON includes `"__webcompy_executor__": "/sub/_webcompy-worker/_wc_executor-<hash8>.py"`

### Requirement: Worker dependencies shall remain isolated from main-thread startup archives and micropip
`resolve_build_artifacts()` SHALL compute main `pyodide_package_names` and `use_files_zip` solely from main `dependencies`. Without main external packages, main startup SHALL retain zero-`micropip` `.zip` mode even when workers require WASM or CDN packages. Worker pure-Python dependencies absent from main assets SHALL be bundled per worker into deterministic content-hashed `_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip` archives.

#### Scenario: Zero-micropip main startup preserved when only workers use WASM or CDN packages
- **WHEN** main `dependencies` is empty (or contains only local pure-Python packages) and `workers["chart"]` declares `numpy`
- **THEN** `BuildArtifacts.use_files_zip` SHALL remain `True` and main `pyodide_package_names` SHALL remain empty
- **THEN** generated main HTML `<script type="py" config>` SHALL omit `"packages"` and keep `.zip` `"files"` extraction targets free of worker packages

#### Scenario: Bundling worker pure-Python dependencies into dedicated archive
- **WHEN** a worker has `LOCAL_PURE_PYTHON` dependencies (or `CDN_PURE_PYTHON` dependencies with `serve_all_deps=True`) not already bundled in main archives
- **THEN** the CLI SHALL emit `_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip` via deterministic canonical ZIP hashing, register it in `app_package_files` and `worker_dep_archives[worker_name]`, and exclude it from main `extra_wheel_filenames` and main `<link rel="preload">` tags

#### Scenario: Deduplicating pure-Python packages already shipped to the main thread
- **WHEN** a pure-Python dependency appears in both the main bundle and a worker's resolved pure-Python set
- **THEN** the worker archive builder SHALL omit the duplicated package from `worker_{slug}_deps-*.zip` (and omit emitting an archive if no worker-specific pure-Python files remain)

### Requirement: Worker bootstrap scripts and metadata shall propagate resolved worker dependencies
When a worker owns a dependency `.zip`, its generated `/_webcompy-worker/{filename}` bootstrap script SHALL prepend `./_wc_worker_deps` to `sys.path[:0]` before `run_worker()`. Whenever any worker has resolved `packages`, a dependency archive, or a worker `lockFileURL`, `BuildArtifacts` SHALL carry `worker_packages` and `worker_dep_archives`, and `generate_html()` SHALL emit `<meta name="webcompy-worker-configs">` (including workers with explicit `script=`).

#### Scenario: Prepending _wc_worker_deps inside worker bootstrap script
- **WHEN** `generate_worker_bootstrap_source()` builds a bootstrap script for a worker with a dependency archive
- **THEN** the generated `.py` script SHALL prepend `"./_wc_worker_deps"` to `sys.path` before importing the worker target module and calling `run_worker()`

#### Scenario: Emitting webcompy-worker-configs HTML metadata for resolved workers
- **WHEN** `generate_html()` renders an application having non-empty worker `packages` or `worker_dep_archives`
- **THEN** `<head>` SHALL include `<meta name="webcompy-worker-configs" content="...">` containing JSON keyed by worker name with resolved `"packages"`, `"files"` (`{"{base_url}_webcompy-app-package/{zip_filename}": "./_wc_worker_deps/*"}`), and `"lockFileURL"` as applicable
- **THEN** a worker configured in `WebComPyBuildConfig.workers` with explicit `WebWorker(..., script="...")` SHALL still receive its entry in `<meta name="webcompy-worker-configs">` even when omitted from `<meta name="webcompy-workers">`

#### Scenario: Emitting build warning for explicit WebWorker.config packages in local WASM or standalone builds
- **WHEN** any registered worker defines `"packages"` inside `WebWorker.config` while `wasm_serving="local"` or `standalone=True`
- **THEN** `resolve_build_artifacts()` SHALL log a warning recommending moving those packages to `WebComPyBuildConfig.workers` so local wheel resolution and offline serving apply

### Requirement: Local WASM and runtime serving shall cover main+worker assets across all base URLs
With `wasm_serving="local"`, the CLI SHALL download the main+worker WASM wheel union into `_webcompy-assets/packages/`, rewrite `worker_packages` to local `{base_url}` URLs, and supply worker `lockFileURL` even when `runtime_serving="cdn"` and main uses `.zip`. With `runtime_serving="local"`, worker CDN pure-Python wheels SHALL mirror into local `pyodide/` assets. Live SSR and prebuilt routes SHALL serve `/_webcompy-app-package/` and `/_webcompy-assets/` under non-root `base_url`.

#### Scenario: Local WASM wheel deduplication and lockFileURL propagation
- **WHEN** `wasm_serving="local"`, `runtime_serving="cdn"`, main uses zero `micropip` `.zip`, and two workers depend on `"numpy"`
- **THEN** `_webcompy-assets/packages/` SHALL download `"numpy-*.whl"` once
- **THEN** `<meta name="webcompy-worker-configs">` SHALL map both workers' `packages` to `"{base_url}_webcompy-assets/packages/{file_name}"` and include worker `"lockFileURL"`, while main `<script type="py" config>` omits `"lockFileURL"` and `"packages"`

#### Scenario: Standalone offline builds mirror worker CDN pure-Python transitive wheels
- **WHEN** `standalone=True` (`wasm_serving="local"` and `runtime_serving="local"`) is built for an app with WASM or CDN pure-Python worker dependencies (e.g., `matplotlib` transitive deps `cycler`, `pyparsing`, `python-dateutil`)
- **THEN** `download_runtime_assets()` SHALL mirror `workers[*].pure_python_packages` with `in_pyodide_cdn=True` alongside main `pure_python_packages` into local `pyodide/` assets so worker startup makes zero external network requests

#### Scenario: Non-root base_url serving for live SSR package and WASM assets
- **WHEN** `WebComPyAppConfig(base_url="/sub/")` is served via live SSR `create_asgi_app()`
- **THEN** `/sub/_webcompy-app-package/{filename}` and `/sub/_webcompy-assets/packages/{filename}` SHALL return `200 OK` alongside unprefixed paths

### Requirement: External worker packages shall be bundled into worker archives without polluting main bundles
`resolve_build_artifacts()` SHALL bundle each resolved `(worker_pkg_name, worker_package_dir)` into `_webcompy-app-package/worker_{slug}_deps-0+sha.{hash8}.zip` even when the worker declares zero third-party dependencies. External worker sources SHALL stay excluded from main archives, `extra_wheel_filenames`, and main `<link rel="preload">` tags, preserving main zero-`micropip` startup across SSR, `generate`, `prebuild`, and PWA precache deferral.

#### Scenario: Bundling zero-dependency external worker package into worker archive
- **WHEN** `WebComPyBuildConfig` configures `workers={"calc": WorkerBuildConfig(package_path="../ext_calc")}` with empty third-party dependencies and empty main `dependencies`
- **THEN** `resolve_build_artifacts()` SHALL emit `worker_calc_deps-0+sha.{hash8}.zip` containing `ext_calc/` into `app_package_files` and `worker_dep_archives["calc"]`
- **THEN** main `app-*.zip` SHALL exclude `ext_calc/` and retain zero-`micropip` startup without `"packages"`

#### Scenario: External worker archive flows through prebuild and PWA precache deferral cleanly
- **WHEN** `prebuild_app()` or `generate_static_site()` builds an app using an external worker package alongside `worker_dep_archives`
- **THEN** `PrebuildManifest` (`schema_version = 1`), `--emit-python`, `<meta name="webcompy-worker-configs">`, and PWA `precache="auto"` gating SHALL handle the archive cleanly without schema changes

### Requirement: External worker entrypoints shall be statically validated via AST without importing the module
When `WorkerBuildConfig.package_path` is set, `resolve_worker_scripts()` SHALL validate that `worker.entrypoint` references the external top-level package and an existing source module under `worker_package_dir`, parse the file with `ast.parse()` without importing or executing it on CPython, verify static attribute export presence, and reject unguarded top-level `run_worker()` calls.

#### Scenario: Validating external entrypoint source without executing CPython imports
- **WHEN** an external worker entrypoint exports `worker = WebWorker(...)` and imports browser-only packages at top level
- **THEN** `resolve_worker_scripts()` SHALL verify syntax and attribute export via `ast.parse()` without importing the module during CLI build

#### Scenario: Rejecting missing attribute, syntax error, package mismatch, or unguarded run_worker call
- **WHEN** an external worker module fails to export the entrypoint attribute, contains invalid Python syntax, uses a mismatched package prefix, or calls `run_worker(...)` unguarded at module top level
- **THEN** `resolve_worker_scripts()` SHALL raise `WebComPyException` before emitting worker bootstrap scripts

### Requirement: Dev server file watching shall include external worker package directories
When `run_server()` runs with reload enabled (`dev=True` for importable apps), `uvicorn` `reload_dirs` SHALL include each resolved external worker package directory alongside `build_config.app_package_path` in deduplicated deterministic order so edits in external worker packages trigger live reload.

#### Scenario: Adding external worker package directories to uvicorn reload_dirs
- **WHEN** `run_server()` launches the dev reloader for an app configuring external worker `package_path` directories
- **THEN** `reload_dirs` passed to `uvicorn.run()` SHALL contain both `app_package_path` and each resolved external worker package directory without duplicates

### Requirement: Hybrid runtime mode shall package isolated MicroPython main-thread zip and Pyodide App Worker bootstrap

When `WebComPyBuildConfig.runtime_mode == "micropython-worker"`, `resolve_build_artifacts()` SHALL:
1. Build `webcompy_mpy-0+sha.{hash8}.zip` via `make_mpy_renderer_zip()`, register it in `app_package_files` and `BuildArtifacts.mpy_wheel_filename`, and serve/materialize it under `/_webcompy-app-package/`.
2. Generate a deterministic `_wc_app_worker-{hash8}.py` bootstrap script configuring `sys.path` (matching `bundled`/`split` `.zip` or `.whl` layouts), importing the application instance, and calling `webcompy.ports._remote._boot.run_app_worker(app)`, register it in `worker_script_files` and `BuildArtifacts.app_worker_script` (served/materialized under `/_webcompy-worker/`), and omit it from `worker_script_map` so `<meta name="webcompy-workers">` excludes the internal App Worker (`"__app__"`).
3. Extract explicit declarative SSR Phase 1 attributes (`data-wc-state`, `data-wc-bind-attr`, `data-wc-bind-class`, `data-wc-bind-text`, `data-wc-local`, `data-wc-replay`) into `<script id="wc-manifest" type="application/json">` with deterministic `data-wc-id` identifiers, while treating `"data-wc-id"` as a framework-internal attribute during hydration (`_WEBCOMPY_INTERNAL_ATTRS`) so `0` attribute hydration mismatches occur.
4. Reuse `v0.0.17` per-worker dependency archives (`worker_dep_archives`), `<meta name="webcompy-worker-configs">`, `webcompy-lock.json` v2 `"workers"`, local WASM/CDN mirroring, and PWA `precache="auto"` worker-archive deferral without modification.

When `WebComPyBuildConfig.runtime_mode == "pyodide"` (default), neither `webcompy_mpy-*.zip` nor `_wc_app_worker-*.py` SHALL be generated.

#### Scenario: Hybrid build isolates main-thread archive from user and Pyodide packages while preserving compute worker configs
- **WHEN** `resolve_build_artifacts()` and `generate_html()` run with `runtime_mode="micropython-worker"`, main `dependencies=["numpy"]`, and a registered compute worker `"calc"`
- **THEN** `<script type="mpy" config>` SHALL reference only `webcompy_mpy-0+sha.{hash8}.zip` via `files` with zero `packages` or `micropip`
- **AND** `wc-manifest["app_worker"]` SHALL reference `/_webcompy-worker/_wc_app_worker-{hash8}.py` and the Pyodide `packages` configuration including `{app}-0+sha.{hash8}-py3-none-any.whl` and `"numpy"`
- **AND** `<meta name="webcompy-workers">` SHALL list `"calc"` without exposing an internal `"__app__"` entry

#### Scenario: Declarative data-wc attributes compile into wc-manifest with zero hydration mismatches
- **WHEN** an SSR component renders an element with `data-wc-state`, `data-wc-bind-attr`, `data-wc-local`, or `data-wc-replay` under `runtime_mode="micropython-worker"`
- **THEN** `generate_html()` SHALL assign a deterministic `data-wc-id` on that element and serialize the corresponding `states`, `bindings`, and `listeners` entries into `<script id="wc-manifest" type="application/json">`
- **AND** hydrating that element in `WorkerAppRenderContext` SHALL record `0` hydration mismatches and preserve `data-wc-id`

### Requirement: Build, static, resource, and server pipelines SHALL fail closed on secret and credential files

`webcompy_cli` SHALL scan `app_package_path`, `static_files_dir`, `resource_allow_list`, and external `WorkerBuildConfig.package_path` directories across `start`, `generate`, and `prebuild` in both `runtime_mode`s, aborting with `WebComPyCliException` on `connections.toml`, `.webcompy/**`, `.env`, `.env.*`, `*.p8`, `*.pem`, `*.key`, `*.pfx`, `*.p12`, or `*credentials*.json` unless matched by `allow_secret_like_files` (allowing `*.db` fixtures and pruning `.venv`/`venv`/build dirs).

#### Scenario: Secret or credential file inside app_package_path, static_files_dir, or external worker package aborts build fail-closed

- **WHEN** `connections.toml`, `.webcompy/connections.toml`, `.env.production`, `rsa_key.p8`, `cert.pem`, or `gcp-credentials.json` is placed inside `app_package_path`, `static_files_dir`, or an external `WorkerBuildConfig.package_path` directory and `resolve_build_artifacts`, `generate_static_site`, `prebuild_app` (including `--emit-python`), or `create_asgi_app` is invoked in either `pyodide` or `micropython-worker` mode
- **THEN** `WebComPyCliException` SHALL be raised naming the offending relative path and remediation guidance
- **AND** no finalized `dist/` or `prebuild_dir` output SHALL contain the secret file

#### Scenario: Project-root connections.toml outside app_package_path, virtualenv CA certs, and SQLite .db fixtures succeed

- **WHEN** `connections.toml` lives at the project root outside `app_package_path`, `app_package_path/.venv/lib/certifi/cacert.pem` exists inside a local virtual environment (alongside `__pycache__`, `.git`, `.webcompy_modules`, `.webcompy-build`, and `.staging-*`), and `app_package_path/fixtures/seed.db` is present
- **THEN** the secret guard SHALL pass without false positives

#### Scenario: Pinpoint allow_secret_like_files opt-out permits intentional non-secret fixtures only

- **WHEN** `app_package_path` contains both `fixtures/mock_credentials.json` and `prod_key.pem`, and `WebComPyBuildConfig(..., allow_secret_like_files=("fixtures/mock_credentials.json",))` is configured
- **THEN** `fixtures/mock_credentials.json` SHALL be permitted while `prod_key.pem` SHALL still fail closed with `WebComPyCliException`
