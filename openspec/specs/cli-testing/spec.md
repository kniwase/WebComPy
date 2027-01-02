# cli-testing Specification

## Purpose

Verification specification for `cli`: each requirement traces exactly one `REQ-CLI-*` requirement to deterministic, environment-independent pass criteria asserted on CLI exit codes and stdout, generated files and HTML strings, or in-process ASGI responses. All checks are tier-1 because every traced behavior is observable without a real browser, a network socket, or a wall-clock threshold; serving cases use the in-process ASGI transport, and hot-reload cases assert route and watch-set configuration rather than elapsed time.

## Requirements

### Requirement: The dev server shall serve the application with hot-reload verification [TEST-CLI-001]

- **Traces**: `REQ-CLI-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; parsed dev and port session overrides, dev-only SSE hot-reload route registration
- **Pass-Criteria**: The traced behavior SHALL hold exactly: parsed `--dev` sets session `dev` to `True` and `--port 3000` sets session `port` to `3000`; ASGI construction registers the SSE hot-reload route in dev mode only.

#### Scenario: Traced requirement 001 holds

- **WHEN** start arguments `--dev` and `--port 3000` are parsed and the ASGI app is constructed in-process
- **THEN** session `dev` SHALL equal `True`, session `port` SHALL equal `3000`, and the hot-reload route SHALL be present

### Requirement: The generate command shall produce deployable static files verification [TEST-CLI-002]

- **Traces**: `REQ-CLI-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default dist output, custom dist flag output, DI scope active across run
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generate exits `0`, writes the site under `dist` by default and under the `--dist` directory when given, and the generation pipeline records an active DI scope for the whole run.

#### Scenario: Traced requirement 002 holds

- **WHEN** `webcompy generate` runs with and without `--dist out` against a fixture app
- **THEN** exit code SHALL be `0`, output files SHALL exist under the respective directories, and the recorded DI scope SHALL be active during generation

### Requirement: The init command shall scaffold a new project verification [TEST-CLI-003]

- **Traces**: `REQ-CLI-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; directory flag scaffold, config import, bootstrap absence, zero-arg `init_project()`
- **Pass-Criteria**: SHALL hold: `webcompy init my-app --yes` exits `0` creating `__init__.py`, `app/__init__.py`, `app/app.py`, `app/static/`, and `webcompy_config.py` with no `bootstrap.py`; zero-arg `init_project()` creates the `reactive-view` `showcase` layout non-interactively.

#### Scenario: Traced requirement 003 holds

- **WHEN** `webcompy init my-app --yes` and zero-argument `init_project()` run in separate empty temporary directories
- **THEN** exit code, file sets, config imports, and `bootstrap.py` absence SHALL match the stated values exactly

### Requirement: Application configuration shall be discovered via --config or webcompy_config.py verification [TEST-CLI-004]

- **Traces**: `REQ-CLI-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; explicit --config module import, root webcompy_config discovery, missing-source error text and exit
- **Pass-Criteria**: SHALL hold: `--config path.to.my_config` imports that module and reads `config`; without `--config`, `webcompy_config` is imported from the working directory.

#### Scenario: Traced requirement 004 holds

- **WHEN** config discovery runs via `--config`, via root `webcompy_config.py`, and with neither source
- **THEN** the returned config identity SHALL match the selected module in the first two cases and the exact error text SHALL appear with a non-zero exit in the third
- **AND** With neither source, the CLI exits non-zero with stdout/stderr containing `No python module named 'webcompy_config'. Provide --config flag or create webcompy_config.py.`.

### Requirement: The dev server and SSG shall support both bundled and split wheel mode verification [TEST-CLI-005]

- **Traces**: `REQ-CLI-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; bundled single wheel vs split framework and app wheels, serve_all_deps True and False manifest rows, dev split cache header distinction, SSG wheel placement
- **Pass-Criteria**: SHALL hold: bundled builds emit one wheel and split builds emit framework plus app wheels under `/_webcompy-app-package/` (or `dist/_webcompy-app-package/` for SSG).

#### Scenario: Traced requirement 005 holds

- **WHEN** dev serving and SSG run in bundled and split modes with `serve_all_deps` both `True` and `False`
- **THEN** wheel file sets, manifest package lists, and dev cache headers SHALL equal the stated values exactly
- **AND** Dev split headers are `max-age=86400, must-revalidate` for the framework wheel and `no-cache` for the app wheel; `#wc-manifest.pyodide.packages` matches the `serve_all_deps` row exactly.

### Requirement: Dependency classification behavior SHALL depend on serve_all_deps verification [TEST-CLI-006]

- **Traces**: `REQ-CLI-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; serve_all_deps True CDN bundling and manifest exclusion, serve_all_deps False manifest listing and wheel exclusion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `serve_all_deps=True` a CDN pure-Python fixture package is bundled into the app wheel and absent from `#wc-manifest.pyodide.packages`; with `False` its name appears in the manifest and the wheel contains none of its files.

#### Scenario: Traced requirement 006 holds

- **WHEN** builds run with `serve_all_deps` `True` and `False` against a CDN pure-Python fixture dependency
- **THEN** wheel contents and manifest package lists SHALL match the two rows exactly

### Requirement: The CLI shall download pure-Python packages from Pyodide CDN when serve_all_deps is True verification [TEST-CLI-007]

- **Traces**: `REQ-CLI-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; CDN package fetch once per lock entry, SHA256 lock hash verification, extracted files in app wheel
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `serve_all_deps=True`, each lock entry with `in_pyodide_cdn=True` is fetched once, its SHA256 equals the lock file hash, and its extracted files are present in the app wheel.

#### Scenario: Traced requirement 007 holds

- **WHEN** a dev build runs with `serve_all_deps=True` against a stubbed CDN lock file
- **THEN** fetched package names, verified hashes, and wheel file listings SHALL match the lock file exactly

### Requirement: The CLI shall pass CDN pure-Python package names to HTML when serve_all_deps is False verification [TEST-CLI-008]

- **Traces**: `REQ-CLI-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; dev-served CDN name manifest listing, static-generated CDN name manifest listing, app wheel file exclusion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `serve_all_deps=False`, CDN pure-Python names appear in `#wc-manifest.pyodide.packages` in both dev-served and generated HTML, and the app wheel contains none of their files.

#### Scenario: Traced requirement 008 holds

- **WHEN** dev serving and static generation run with `--no-serve-all-deps`
- **THEN** manifest package lists in both outputs SHALL contain the CDN names and wheel listings SHALL NOT contain their files

### Requirement: The webcompy lock command shall generate or update the lock file verification [TEST-CLI-009]

- **Traces**: `REQ-CLI-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; fresh lock file creation, unchanged dependency reuse zero fetch, changed dependency regeneration
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `webcompy lock` exits `0` and creates `webcompy-lock.json` in the app package directory; a rerun with unchanged dependencies reuses the file with zero network fetches; changed dependencies regenerate it with updated entries.

#### Scenario: Traced requirement 009 holds

- **WHEN** `webcompy lock` runs on a fresh app, reruns unchanged, and reruns after a dependency change
- **THEN** file existence, recorded versions, and fetch counts SHALL match the three cases exactly

### Requirement: The lock file shall be auto-generated on start and generate verification [TEST-CLI-010]

- **Traces**: `REQ-CLI-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; start absent lock generation before wheel build, generate stale lock regeneration before wheel build
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `start` and `generate` each create or regenerate `webcompy-lock.json` before wheel building when it is absent or stale, recording the current dependency set.

#### Scenario: Traced requirement 010 holds

- **WHEN** `start` runs without a lock file and `generate` runs with a stale lock file against fixture apps
- **THEN** a current `webcompy-lock.json` SHALL exist before wheel outputs are produced in both cases

### Requirement: The webcompy lock command shall support dependency export, sync, and install operations verification [TEST-CLI-011]

- **Traces**: `REQ-CLI-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; --export pinned requirements output, --sync sync_group comparison report, --install uv argv selection, --install pip fallback argv, success exit code
- **Pass-Criteria**: SHALL hold: `--export` writes pinned `requirements.txt` content derived from the lock file; `--sync` reports the `sync_group` comparison against `pyproject.toml`.

#### Scenario: Traced requirement 011 holds

- **WHEN** `webcompy lock --export`, `--sync`, and `--install` run against fixture lock and manifest files with a stubbed installer
- **THEN** file contents, comparison output, executed install argv, and exit codes SHALL match the stated values exactly
- **AND** `--install` executes `uv pip install -r <path>` when `uv` resolves and the current Python `-m pip install -r <path>` otherwise, with exit code `0` on success.

### Requirement: The dev server shall serve runtime assets locally verification [TEST-CLI-012]

- **Traces**: `REQ-CLI-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; five runtime filename 200 responses, legacy core.js and core.css non-200 responses
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `runtime_serving="local"`, in-process ASGI GET requests for each of the five runtime filenames under `/_webcompy-assets/{PYODIDE_VERSION}/pyodide/` return status `200`, and no `core.js` or `core.css` route responds.

#### Scenario: Traced requirement 012 holds

- **WHEN** the in-process ASGI transport requests the five runtime filenames and the two legacy bundle names
- **THEN** statuses SHALL be exactly `200` for the five filenames and non-`200` for `core.js` and `core.css`

### Requirement: The dev server shall serve runtime and WASM assets from disk verification [TEST-CLI-013]

- **Traces**: `REQ-CLI-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; local runtime and WASM byte-identical response, disk streaming read pattern
- **Pass-Criteria**: The traced behavior SHALL hold exactly: local runtime and WASM responses stream from the project-local cache directory with status `200` and byte-identical bodies, and the response path reads the file from disk without a full in-memory load before streaming starts.

#### Scenario: Traced requirement 013 holds

- **WHEN** the in-process ASGI transport requests a local runtime file and a local WASM wheel
- **THEN** statuses SHALL be `200`, bodies SHALL equal the on-disk bytes, and the recorded read pattern SHALL be streaming

### Requirement: Downloaded runtime assets SHALL be verified against lock file hashes verification [TEST-CLI-014]

- **Traces**: `REQ-CLI-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; first build lock hash recording, subsequent build hash verification pass
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a first local-runtime build writes `runtime_assets` entries with URLs and SHA256 hashes equal to the downloaded bytes; a subsequent build verifies downloaded hashes against those entries and exits `0`.

#### Scenario: Traced requirement 014 holds

- **WHEN** local-runtime generation runs twice against a stubbed download source
- **THEN** the lock file after run one SHALL contain the exact hashes and run two SHALL pass verification with exit code `0`

### Requirement: Generated HTML shall serialize the loading configuration onto the loading element verification [TEST-CLI-015]

- **Traces**: `REQ-CLI-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default resolved attribute and variable serialization, custom fade and interaction verbatim values, template-authored attribute preservation with injected mechanics
- **Pass-Criteria**: SHALL hold: generated HTML carries `data-wc-mode`, `data-wc-interaction`, `data-wc-fade`, and `--wc-delay`/`--wc-fade` values equal to the resolved configuration.

#### Scenario: Traced requirement 015 holds

- **WHEN** pages are generated with default loading, custom loading values, and a custom template lacking mechanic attributes
- **THEN** parsed element attributes and style variables SHALL equal the stated values in each case
- **AND** Custom values `fade_out_ms=400` and `interaction="inert"` appear verbatim; template-authored attributes are preserved while missing mechanic attributes are injected.

### Requirement: Custom loading templates shall be validated at generation time verification [TEST-CLI-016]

- **Traces**: `REQ-CLI-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid template with hook output, hookless template warning success, missing contract id error, missing file path error
- **Pass-Criteria**: SHALL hold: a template with one `id="webcompy-loading"` element and at least one documented hook generates successfully and appears in output; a template with no hooks succeeds with a warning.

#### Scenario: Traced requirement 016 holds

- **WHEN** generation runs with the valid, hookless, ID-less, and missing-file templates in turn
- **THEN** exit codes, warning presence, output markup, and error text SHALL match the four cases exactly
- **AND** A template without the ID or with a missing file path fails non-zero naming the contract or path.

### Requirement: Temporary directories used for runtime asset downloads SHALL be cleaned up verification [TEST-CLI-017]

- **Traces**: `REQ-CLI-017`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; generate temporary extraction cleanup, start temporary extraction cleanup
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after a `serve_all_deps=True` build that extracted CDN wheels into temporary directories, none of the recorded temporary directory paths exists on disk.

#### Scenario: Traced requirement 017 holds

- **WHEN** `generate` and `start` builds with `serve_all_deps=True` complete against a stubbed CDN fixture
- **THEN** every recorded temporary extraction path SHALL be absent after completion

### Requirement: Runtime-local HTML shall reference local runtime asset URLs and configure Pyodide for local runtime serving verification [TEST-CLI-018]

- **Traces**: `REQ-CLI-018`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; runtime-local manifest index and lockfile URLs, runtime-local absence of legacy core assets, CDN runtime index URL reference
- **Pass-Criteria**: SHALL hold: in runtime-local mode `#wc-manifest.pyodide.index_url` equals `{base_url}_webcompy-assets/{PYODIDE_VERSION}/pyodide/` and `lockfile_url` equals `{base_url}_webcompy-assets/{PYODIDE_VERSION}/pyodide/pyodide-lock.json` with no `core.js`/`core.css` tags.

#### Scenario: Traced requirement 018 holds

- **WHEN** HTML is generated in runtime-local and CDN runtime modes
- **THEN** parsed manifest URLs SHALL equal the stated values exactly in each mode
- **AND** In CDN mode `index_url` references the Pyodide CDN URL for `PYODIDE_VERSION`.

### Requirement: CLI --wheel-mode flag shall override WebComPyBuildConfig.wheel_mode verification [TEST-CLI-019]

- **Traces**: `REQ-CLI-019`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; split flag override across start generate prebuild, bundled flag override across commands
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `--wheel-mode split` sets session `wheel_mode` to `"split"` across `start`, `generate`, and `prebuild`, and `--wheel-mode bundled` sets it to `"bundled"`.

#### Scenario: Traced requirement 019 holds

- **WHEN** `start`, `generate`, and `prebuild` arguments are parsed with `--wheel-mode split` and `--wheel-mode bundled` against opposite configured values
- **THEN** session `wheel_mode` SHALL equal the flag value in all cases

### Requirement: The CLI shall accept --runtime-serving value flag verification [TEST-CLI-020]

- **Traces**: `REQ-CLI-020`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; start generate prebuild local session value, inspect serve local session value
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `--runtime-serving local` sets session `runtime_serving` to `"local"` for `start`, `generate`, `prebuild`, and `inspect serve` argument parsing.

#### Scenario: Traced requirement 020 holds

- **WHEN** `start`, `generate`, `prebuild`, and `inspect serve` are parsed with `--runtime-serving local`
- **THEN** session `runtime_serving` SHALL equal `"local"` in all cases

### Requirement: The CLI shall support standalone build mode as an orchestration of all local-serving modes verification [TEST-CLI-021]

- **Traces**: `REQ-CLI-021`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; standalone exit and local runtime asset placement, standalone WASM wheel placement, CDN pure-Python bundling, local-only HTML asset references
- **Pass-Criteria**: SHALL hold: `generate --standalone` exits `0`, places runtime assets under `dist/_webcompy-assets/{PYODIDE_VERSION}/pyodide/` and WASM wheels under `dist/_webcompy-assets/packages/`, bundles CDN pure-Python packages into the app wheel.

#### Scenario: Traced requirement 021 holds

- **WHEN** `webcompy generate --standalone` runs against a fixture app with a stubbed CDN
- **THEN** exit code SHALL be `0` and every listed output path and HTML reference SHALL match exactly
- **AND** Generated HTML references only local asset URLs for those assets.

### Requirement: The CLI shall support switching between standalone and non-standalone modes across invocations verification [TEST-CLI-022]

- **Traces**: `REQ-CLI-022`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; non-standalone to standalone fresh config lock fields, prior invocation state non-mutation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a `--standalone` invocation loads a fresh configuration with `standalone=True` and regenerates the lock file recording `standalone: true`, `wasm_serving: "local"`, and `runtime_serving: "local"`, without mutating the previous invocation state.

#### Scenario: Traced requirement 022 holds

- **WHEN** consecutive generate invocations run without and with `--standalone`
- **THEN** lock file fields SHALL equal the stated values after the standalone run and the prior run state SHALL be unchanged

### Requirement: The dev server and SSG shall serve application resource files verification [TEST-CLI-023]

- **Traces**: `REQ-CLI-023`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; allow-listed 200 UTF-8 body, non-allow-listed 404 boundary, traversal 404 or 403 rejection, dev no-cache versus prod max-age headers
- **Pass-Criteria**: SHALL hold: allow-listed GET returns `200` with UTF-8 body and `Content-Type: text/html`; non-allow-listed GET returns `404`; traversal GET returns `404` or `403` with no file body.

#### Scenario: Traced requirement 023 holds

- **WHEN** the in-process ASGI transport requests allow-listed, non-allow-listed, and traversal resource paths in dev and prod modes
- **THEN** statuses, content types, bodies, and cache headers SHALL match the stated values exactly
- **AND** Dev responses carry `Cache-Control: no-cache, must-revalidate` and unversioned prod responses carry `public, max-age=3600`.

### Requirement: Static site generation shall copy allow-listed resources to dist verification [TEST-CLI-024]

- **Traces**: `REQ-CLI-024`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; allow-listed byte-identical dist copies, non-allow-listed dist tree absence, live endpoint path and dist path parity
- **Pass-Criteria**: The traced behavior SHALL hold exactly: generation exits `0` and copies each allow-listed resource byte-identical to `{dist}/_webcompy-resource/{path}`; non-allow-listed files are absent from that tree; the copied paths equal the live endpoint paths.

#### Scenario: Traced requirement 024 holds

- **WHEN** static generation runs for a fixture app with listed and unlisted resource files
- **THEN** dist resource files SHALL exist with source-identical bytes for listed paths and SHALL NOT exist for unlisted paths

### Requirement: The server shall mount user-provided ASGI applications verification [TEST-CLI-025]

- **Traces**: `REQ-CLI-025`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; mount callable single invocation, mounted route versus page SSR dispatch, unmatched mount 404, non-root base_url unprefixed mount, mount None route table invariance
- **Pass-Criteria**: SHALL hold: the mounts callable is invoked exactly once per app construction; `/api/users` reaches the mounted app and page routes still reach SSR; unmatched mounted paths return the mounted app's `404`.

#### Scenario: Traced requirement 025 holds

- **WHEN** in-process ASGI requests hit the mount, a page route, and an unmatched mounted path, with root and non-root `base_url` and with `mounts=None`
- **THEN** handlers, statuses, call counts, and route tables SHALL match the stated values exactly
- **AND** With non-root `base_url`, `/api/users` still reaches the mount unprefixed; `mounts=None` leaves the route table unchanged.

### Requirement: Mount path collisions shall fail fast at startup verification [TEST-CLI-026]

- **Traces**: `REQ-CLI-026`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; reserved webcompy prefix rejection, root or empty prefix rejection, page-route collision rejection, ASGI and SSG parity rejection
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each of `/_webcompy-api`, `/` (or empty), and a page-route-colliding prefix raises before serving with an error naming the conflicting path, and the same rejection occurs during static generation.

#### Scenario: Traced requirement 026 holds

- **WHEN** ASGI creation and static generation run with each conflicting mount prefix in turn
- **THEN** both SHALL raise with the offending path named and no server SHALL start

### Requirement: The server shall expose a JSON-RPC dispatcher endpoint at a reserved prefix verification [TEST-CLI-027]

- **Traces**: `REQ-CLI-027`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; bound contract dispatcher route POST handling, no-contract route table absence, custom dispatcher path handling
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with a bound contract, POST to `/_webcompy-rpc` (or the custom path) is handled by the dispatcher with status `200`; with no bound contracts, the route table contains no dispatcher route.

#### Scenario: Traced requirement 027 holds

- **WHEN** in-process ASGI apps are constructed with and without bound contracts, including a custom dispatcher path
- **THEN** route presence and POST handling SHALL match the three cases exactly

### Requirement: Production ASGI server shall emit immutable cache headers for content-hashed and version-tagged wheels verification [TEST-CLI-028]

- **Traces**: `REQ-CLI-028`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; prod wheel and local WASM immutable header, dev split framework and local WASM revalidate header, dev app no-cache header
- **Pass-Criteria**: SHALL hold exactly: prod wheel and local WASM responses return `200` with `Cache-Control: public, max-age=31536000, immutable`; dev responses return `max-age=86400, must-revalidate` for the split framework archive and local WASM wheels and `no-cache` for the app archive.

#### Scenario: Traced requirement 028 holds

- **WHEN** the in-process ASGI transport requests app, framework, and WASM archives in prod and dev modes
- **THEN** statuses and `Cache-Control` values SHALL equal the decision table exactly

### Requirement: Production SSR and SSG builds shall cache-bust framework UI and static assets via content hashes verification [TEST-CLI-029]

- **Traces**: `REQ-CLI-029`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; bundled hashed UI CSS, hashed static CSS, `url()`/`@import` rewrite, cycle error, prod `immutable` vs dev `no-cache`, unhashed `404`, HTML placeholders, `resolve_static_asset_url`
- **Pass-Criteria**: SHALL hold: hashes equal SHA-256[:8] with no `?v=`; no `@import url(` in `index`; cycles raise; unhashed CSS returns `404`; headers and URLs match exactly.

#### Scenario: Traced requirement 029 holds

- **WHEN** prod SSR, prod SSG, dev serving, static CSS `url()`/`@import`/cycle fixtures, HTML placeholders, and `resolve_static_asset_url` are exercised
- **THEN** emitted paths, rewritten bytes, hashes, `404` responses, and `Cache-Control` headers SHALL match the stated values exactly

### Requirement: WebComPyBuildConfig shall support programmatic virtual static routes verification [TEST-CLI-030]

- **Traces**: `REQ-CLI-030`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; invalid path class rejection in ASGI prebuilt prebuild and SSG, valid route MIME inference, text media type charset default
- **Pass-Criteria**: SHALL hold: every invalid path class (empty, root, trailing slash, `..`, braces, `/_webcompy*`, `index.html`/`404.html`, duplicate, overlapping) raises `WebComPyException` naming the path at ASGI creation, prebuilt serving, prebuild, and static generation.

#### Scenario: Traced requirement 030 holds

- **WHEN** each invalid path class and one valid route are configured in turn
- **THEN** invalid cases SHALL raise naming the path and the valid case SHALL resolve the stated default media type
- **AND** A valid route defaults `media_type` by MIME inference with `charset=utf-8` for `text/*`.

### Requirement: Virtual static routes shall be served via exact ASGI routes without redirects verification [TEST-CLI-031]

- **Traces**: `REQ-CLI-031`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; prefixed and unprefixed exact 200 without redirect, dev per-request re-evaluation and no-cache, prod cached single handler invocation, Emscripten sync handler direct execution, prebuilt recorded header serving
- **Pass-Criteria**: SHALL hold: routes return `200` (no `307`) prefixed and unprefixed; dev re-evaluates per request (`no-cache, must-revalidate`); prod caches after one handler call.

#### Scenario: Traced requirement 031 holds

- **WHEN** in-process ASGI requests hit virtual routes in dev, prod, Emscripten-sync, non-root, and prebuilt configurations
- **THEN** statuses, headers, bodies, and handler call counts SHALL match the stated values exactly
- **AND** Emscripten sync handlers run without `asyncio.to_thread`; prebuilt serves recorded headers from `public/`.

### Requirement: Top-level CLI help shall surface documentation and LLM index URLs verification [TEST-CLI-032]

- **Traces**: `REQ-CLI-032`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; top-level help exit zero, documentation URL presence, LLM index URL presence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `python -m webcompy --help` exits `0` and stdout contains both `https://webcompy.net/documents/` and `https://webcompy.net/llms.txt`.

#### Scenario: Traced requirement 032 holds

- **WHEN** the top-level help command runs
- **THEN** exit code SHALL be `0` and both URLs SHALL appear in stdout verbatim

### Requirement: Production SSR and SSG builds shall version-tag application resources for immutable caching verification [TEST-CLI-033]

- **Traces**: `REQ-CLI-033`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; prod aggregate digest meta emission, edit digest change, versioned immutable versus unversioned max-age responses, dev meta omission and revalidate header
- **Pass-Criteria**: SHALL hold: prod `<meta name="webcompy-resource-version">` content equals the aggregate SHA-256[:8] digest and changes on edit; `?v=` GET returns `200` immutable, unversioned `public, max-age=3600`.

#### Scenario: Traced requirement 033 holds

- **WHEN** prod SSR/SSG generation, a resource edit, versioned and unversioned prod GETs, and dev serving are exercised
- **THEN** digests, meta content, statuses, and cache headers SHALL match the stated values exactly
- **AND** Dev omits the meta and dev resources return `no-cache, must-revalidate`.

### Requirement: The prebuild command shall materialize deployable prebuild artifacts verification [TEST-CLI-034]

- **Traces**: `REQ-CLI-034`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; prebuild emit-python artifact set and exit, resource embedding flag requiring emit-python error
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the documented prebuild invocation exits `0` and produces `.gitignore`, `prebuild.json`, `public/`, and the emitted Python module; `--no-embed-resources` without `--emit-python` exits non-zero with an error stating the flags require `--emit-python`.

#### Scenario: Traced requirement 034 holds

- **WHEN** prebuild runs with `--emit-python` and, separately, with `--no-embed-resources` alone
- **THEN** exit codes, produced paths, and error text SHALL match the stated values exactly

### Requirement: The start command shall support serving from prebuilt artifacts via --prebuilt verification [TEST-CLI-035]

- **Traces**: `REQ-CLI-035`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; prebuilt manifest serving without resolution or writes, prebuilt dev flag incompatibility, prebuilt split flag incompatibility
- **Pass-Criteria**: SHALL hold: `start --prebuilt .webcompy-build` loads the manifest and serves from `public/` with a build-resolution call count of `0` and no disk writes.

#### Scenario: Traced requirement 035 holds

- **WHEN** start runs with `--prebuilt` alone and with `--dev` and `--wheel-mode split` added
- **THEN** serving source, resolution call count, exit codes, and error text SHALL match the stated values exactly
- **AND** `--prebuilt` combined with `--dev` or `--wheel-mode split` exits non-zero naming the incompatible flag before the server starts.

### Requirement: Resource detection shall exclude virtual environment directories verification [TEST-CLI-036]

- **Traces**: `REQ-CLI-036`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; dot-prefixed venv directory exclusion, plain venv directory exclusion, build output absence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: resolved allow-lists contain neither `.venv/lib/site.html` nor `venv/share/doc.txt`, and build outputs contain no `_webcompy-resource/` copies of either path.

#### Scenario: Traced requirement 036 holds

- **WHEN** resource detection and a build run against a fixture package containing virtualenv directory files
- **THEN** allow-list entries and output trees SHALL exclude both paths exactly

### Requirement: Static files and materialized build outputs shall be enumerated in deterministic sorted order verification [TEST-CLI-037]

- **Traces**: `REQ-CLI-037`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; static path sorted order, app package key sorted order, prebuild manifest array sorted order across reversed filesystem iteration
- **Pass-Criteria**: The traced behavior SHALL hold exactly: static file paths, app package file keys, and `prebuild.json` `static_files`/`resource_allow_list` arrays equal their lexicographically sorted POSIX order across repeated builds.

#### Scenario: Traced requirement 037 holds

- **WHEN** builds run twice against a fixture package whose filesystem iteration order is reversed between runs
- **THEN** all enumerated orders SHALL be byte-identical and sorted in both runs

### Requirement: Builds without external Pyodide packages shall boot via Pyodide files zip extraction without micropip verification [TEST-CLI-038]

- **Traces**: `REQ-CLI-038`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; bundled zip filename and files mapping, split framework and app zip mapping, split sys_path_prepend ordering, external dependency wheel and packages manifest
- **Pass-Criteria**: SHALL hold: bundled zero-dependency builds emit `{app_name}-0+sha.{hash8}.zip` mapped to `"./"` with no `"packages"` key.

#### Scenario: Traced requirement 038 holds

- **WHEN** builds run in bundled, split, and external-dependency configurations with empty and non-empty `pyodide_package_names`
- **THEN** archive filenames, manifest `files`/`packages`/`sys_path_prepend` values SHALL match the stated values exactly
- **AND** Split builds emit both hashed zips mapped to `"./_wc_fw"` and `"./_wc_app"` with `sys_path_prepend` `["./_wc_app", "./_wc_fw"]`; non-empty external packages emit `.whl` files with manifest `packages` entries.

### Requirement: Server and SSG SHALL serve and materialize generated worker scripts under /_webcompy-worker/ verification [TEST-CLI-039]

- **Traces**: `REQ-CLI-039`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; prefixed and unprefixed worker GET 200 and content type, dev no-cache versus prod immutable headers, SSG worker materialization, empty worker map directory omission
- **Pass-Criteria**: SHALL hold: prefixed and unprefixed worker GETs return `200` with `Content-Type: text/x-python; charset=utf-8`, `no-cache` in dev and `public, max-age=31536000, immutable` in prod.

#### Scenario: Traced requirement 039 holds

- **WHEN** in-process ASGI worker GETs run in dev/prod with non-root `base_url` and SSG runs with present and empty worker mappings
- **THEN** statuses, content types, cache headers, and directory existence SHALL match the stated values exactly
- **AND** SSG writes `{dist}/_webcompy-worker/{filename}` when scripts exist and creates no such directory when the mapping is empty.

### Requirement: Generated HTML SHALL emit worker script metadata when generated workers exist verification [TEST-CLI-040]

- **Traces**: `REQ-CLI-040`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; generated worker entry role and prefixed script_url, empty worker map executor-only entry, legacy worker meta absence
- **Pass-Criteria**: SHALL hold: `#wc-manifest.workers.entries["math"]` equals `{"role": "compute", "script_url": "/sub/_webcompy-worker/math-1234abcd.py"}` for a generated worker under `base_url="/sub/"`.

#### Scenario: Traced requirement 040 holds

- **WHEN** HTML generation runs with a generated worker and with an empty worker script map
- **THEN** parsed manifest entries SHALL equal the stated dicts exactly and legacy meta presence SHALL be `False`
- **AND** With an empty worker map, `entries` contains only `{"__webcompy_executor__": {"role": "executor"}}` and no legacy worker meta element appears.

### Requirement: Worker dependencies shall remain isolated from main-thread startup archives and micropip verification [TEST-CLI-041]

- **Traces**: `REQ-CLI-041`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; worker-only WASM main manifest omission, worker-only pure-Python dedicated archive registration, main archive and preload exclusion, main-duplicate package omission
- **Pass-Criteria**: SHALL hold: worker-only external dependencies leave main `pyodide_package_names` empty and `#wc-manifest.pyodide` without `"packages"`.

#### Scenario: Traced requirement 041 holds

- **WHEN** builds run with worker-only WASM, worker-only pure-Python, and main-duplicated pure-Python dependencies
- **THEN** main manifest values, worker archive filenames, registration maps, and preload links SHALL match the stated values exactly
- **AND** Worker-only pure-Python dependencies produce a registered `worker_{slug}_deps-0+sha.{hash8}.zip` excluded from main extra wheels and preload links; packages already in main archives are omitted from the worker archive.

### Requirement: Worker bootstrap scripts and metadata shall propagate resolved worker dependencies verification [TEST-CLI-042]

- **Traces**: `REQ-CLI-042`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; bootstrap sys.path dependency prepend, worker manifest config packages files lockfile mapping, explicit-script config inclusion, local or standalone explicit packages warning
- **Pass-Criteria**: SHALL hold: bootstrap inserts `"./_wc_worker_deps"` at `sys.path[0]` before `run_worker()`; manifest worker `config` equals resolved `packages`/`files`/`lockfile_url`, including explicit-`script` workers.

#### Scenario: Traced requirement 042 holds

- **WHEN** bootstrap generation and HTML generation run for archive-bearing, explicit-script, and locally-served worker configurations
- **THEN** bootstrap source, manifest config dicts, and warning text SHALL match the stated values exactly
- **AND** Explicit config packages under local/standalone emit the stated warning.

### Requirement: Local WASM and runtime serving shall cover main+worker assets across all base URLs verification [TEST-CLI-043]

- **Traces**: `REQ-CLI-043`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; two-worker WASM single download deduplication, worker local package mapping and main omission, standalone worker CDN mirror, non-root prefixed and unprefixed GET
- **Pass-Criteria**: SHALL hold: two `numpy` workers download one wheel to `_webcompy-assets/packages/`; worker `config.packages`/`lockfile_url` are local-mapped while main `#wc-manifest.pyodide` omits both; standalone mirrors worker CDN wheels.

#### Scenario: Traced requirement 043 holds

- **WHEN** local-WASM, standalone, and non-root builds run against fixture worker dependencies with a stubbed CDN
- **THEN** download counts, manifest dicts, mirrored file sets, and GET statuses SHALL match the stated values exactly
- **AND** Non-root GETs return `200` prefixed/unprefixed.

### Requirement: External worker packages shall be bundled into worker archives without polluting main bundles verification [TEST-CLI-044]

- **Traces**: `REQ-CLI-044`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; zero-dependency external worker archive contents and registration, main archive and manifest exclusion, prebuild schema and manifest archive carry, emitted module and worker config archive carry
- **Pass-Criteria**: SHALL hold: a zero-dependency external worker emits `worker_calc_deps-0+sha.{hash8}.zip` containing `ext_calc/`, registered for that worker, while the main archive excludes `ext_calc/`.

#### Scenario: Traced requirement 044 holds

- **WHEN** builds run with an external zero-dependency worker in SSR, prebuild, and static generation modes
- **THEN** archive contents, registration, main archive listings, and manifest schema values SHALL match the stated values exactly
- **AND** `#wc-manifest.pyodide` omits `"packages"`; prebuild keeps `schema_version` `2` and carries the archive in the manifest, emitted module, and manifest worker config.

### Requirement: External worker entrypoints shall be statically validated via AST without importing the module verification [TEST-CLI-045]

- **Traces**: `REQ-CLI-045`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid entrypoint zero-import pass, missing attribute syntax package mismatch unguarded call failures, pre-bootstrap failure boundary
- **Pass-Criteria**: SHALL hold: a valid entrypoint with browser-only top-level imports passes validation with a recorded import count of `0` for the target module.

#### Scenario: Traced requirement 045 holds

- **WHEN** validation runs against the valid fixture and each invalid fixture in turn
- **THEN** import counts, exception types, and emitted bootstrap file sets SHALL match the stated values exactly
- **AND** Missing attribute, syntax error, package mismatch, and unguarded `run_worker()` each raise `WebComPyException` before any bootstrap emission.

### Requirement: Dev server file watching shall include external worker package directories verification [TEST-CLI-046]

- **Traces**: `REQ-CLI-046`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; app package path inclusion, external worker directory inclusion, duplicate directory deduplication
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the reloader watch set passed at dev startup equals the deduplicated set containing the app package path and each resolved external worker package directory.

#### Scenario: Traced requirement 046 holds

- **WHEN** dev-mode startup configuration is recorded for an app with external worker packages, including a duplicated directory
- **THEN** the recorded watch set SHALL contain each directory exactly once and no others

### Requirement: Build, static, resource, and server pipelines SHALL fail closed on secret and credential files verification [TEST-CLI-047]

- **Traces**: `REQ-CLI-047`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; secret fixture rejection across four pipelines, named path and output byte absence, allowed root connections venv certificates and sqlite fixtures, pinpoint allowance permits listed fixture only
- **Pass-Criteria**: SHALL hold: each secret fixture raises `WebComPyCliException` naming its path in all four pipelines, with no secret bytes in outputs; root `connections.toml`, pruned venv certs, and `seed.db` pass.

#### Scenario: Traced requirement 047 holds

- **WHEN** pipelines run against the secret, allowed-fixture, and pinpointed-allowance fixture sets in turn
- **THEN** exception types, named paths, output tree contents, and pass/fail outcomes SHALL match the stated values exactly
- **AND** Pinpointed fixture passes, `prod_key.pem` still raises.

### Requirement: Generated HTML shall include Pyodide bootstrapping verification [TEST-CLI-048]

- **Traces**: `REQ-CLI-048`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; default manifest version module and runtime bundle, forbidden legacy script and core asset absence, custom selector div and manifest, profile true and false manifest values
- **Pass-Criteria**: SHALL hold: manifest `"v": 2`, `app.module` `myapp.app`, module src `_webcompy-runtime/main.<hash>.js`, no `type="py"`/`type="mpy"`/`core.js`/`core.css`; custom selector yields matching div and manifest selector.

#### Scenario: Traced requirement 048 holds

- **WHEN** HTML is generated for the default, custom-selector, profile-enabled, and profile-disabled configurations
- **THEN** parsed manifest fields, element ids, script tags, and forbidden-string absence SHALL match the stated values exactly
- **AND** `profile` is `true`/`false`-or-omitted per config with no inline block.

### Requirement: CLI flags shall override supported build config values verification [TEST-CLI-049]

- **Traces**: `REQ-CLI-049`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; flag overrides, bool pairs, `--standalone` exclusions, `run`/script `generate` overrides
- **Pass-Criteria**: SHALL hold: each flag overrides only its field; `run` and script `generate` honor listed overrides.

#### Scenario: Traced requirement 049 holds

- **WHEN** each subcommand is parsed with its table flags against opposite configured values
- **THEN** session fields SHALL equal the flag values exactly and no other session field SHALL change
- **AND** `--no-serve-all-deps` sets `serve_all_deps` `False`, `--standalone` sets `True` on non-single-file runs, `--single-file` sets `single_file` `True`, and `--standalone --single-file` raises `WebComPyException`.

### Requirement: Generated HTML shall include the main-thread loading controller script verification [TEST-CLI-050]

- **Traces**: `REQ-CLI-050`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; dev SSR and SSG loading manifest key equality, external main bundle reference, inline controller block absence
- **Pass-Criteria**: The traced behavior SHALL hold exactly: both dev-SSR and generated HTML contain `#wc-manifest.loading` with all ten listed keys equal to the resolved configuration, reference the external `main.<hash>.js` bundle, and contain no inline executable loading controller script block.

#### Scenario: Traced requirement 050 holds

- **WHEN** HTML is produced by dev SSR and by static generation for the same fixture app
- **THEN** manifest loading dicts SHALL be equal, bundle references SHALL be present, and inline controller blocks SHALL be absent in both

### Requirement: Build pipeline SHALL generate deterministic worker bootstrap scripts verification [TEST-CLI-051]

- **Traces**: `REQ-CLI-051`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; entrypoint hash filename and run_worker call, split zip sys.path prepend order, explicit script no codegen, invalid entrypoint exception, zero-worker executor-only manifest
- **Pass-Criteria**: SHALL hold: entrypoint yields deterministic `{slug}-{hash8}.py` calling `run_worker(...)` with zero worker-module imports; split prepends `["./_wc_app", "./_wc_fw", ...]` in bootstrap and manifest.

#### Scenario: Traced requirement 051 holds

- **WHEN** builds run for entrypoint, split-zip, explicit-script, invalid-entrypoint, and zero-worker fixture apps
- **THEN** generated filenames and contents, import counts, exception types, and manifest entries SHALL match the stated values exactly
- **AND** Explicit script emits none, invalid raises `WebComPyException`; zero workers emit no executor file, executor-only entries.

### Requirement: Scaffolded init project standard DSL verification [TEST-CLI-052]

- **Traces**: `REQ-CLI-052`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; AST style boundaries across `elements`/`reactive-view`/`flow`, SSR and reactive updates
- **Pass-Criteria**: SHALL hold: all three `showcase` scaffolds have zero `webcompy.elements.raw` uppercase calls; `elements` has zero `reactive_view`; `flow` uses `@define_flow_component()`/`FlowUI`; all routes render and `reactive-view` updates interactively.

#### Scenario: Traced requirement 052 holds

- **WHEN** `webcompy init --style <style> --boilerplate showcase --yes` runs for `elements`, `reactive-view`, and `flow` and each generated app is inspected by AST and rendered via SSR
- **THEN** every AST boundary and SSR/interaction assertion SHALL hold exactly

### Requirement: Console script webcompy shall be registered with python -m alias preserved verification [TEST-CLI-053]

- **Traces**: `REQ-CLI-053`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; console script help exit and `prog`, module alias help parity, `inspect --help` `prog`
- **Pass-Criteria**: SHALL hold: `webcompy --help`, `python -m webcompy --help`, and `webcompy inspect --help` exit `0`; top-level usage starts with `webcompy`, and `inspect` usage starts with `webcompy inspect`.

#### Scenario: Traced requirement 053 holds

- **WHEN** `webcompy --help`, `python -m webcompy --help`, and `webcompy inspect --help` are executed as subprocesses
- **THEN** exit codes and program names SHALL match the stated values exactly

### Requirement: The init command shall support orthogonal flags, single-file exclusions, and separated --yes/--force verification [TEST-CLI-054]

- **Traces**: `REQ-CLI-054`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; flag matrix, `single-file` exclusions, `--yes`/`--force` separation, `pyproject.toml` guard
- **Pass-Criteria**: SHALL hold: incompatible `single-file` flags exit `1` writing zero files; `--yes` on existing files without `--force` exits `1`; `--yes --force` without `--pyproject` preserves existing `pyproject.toml` bytes.

#### Scenario: Traced requirement 054 holds

- **WHEN** incompatible `single-file` invocations, existing-file `--yes` invocations, and existing-`pyproject.toml` `--yes --force` invocations run in temporary directories
- **THEN** exit codes, stderr messages, and file contents SHALL match the stated values exactly

### Requirement: The init command shall provide a hybrid interactive wizard with 2-layer option descriptions verification [TEST-CLI-055]

- **Traces**: `REQ-CLI-055`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; style order and neutral labels, skip/filter, 2-layer ANSI, numbered fallback, non-TTY, exit `130`
- **Pass-Criteria**: SHALL hold: styles order `Elements`/`Reactive View`/`Flow UI` with no recommended label (`Local` recommended); skips/filters match flags; ANSI shows hint+detail; non-ANSI parses numbers; non-TTY exits `1`; `Ctrl+C` restores TTY and exits `130`.

#### Scenario: Traced requirement 055 holds

- **WHEN** the hybrid wizard and prompt helpers run with injected backends, non-ANSI settings, non-TTY stdin, and simulated `KeyboardInterrupt`
- **THEN** option ordering, labels, skips, filters, fallback parsing, exit codes, terminal restoration calls, and completion output SHALL match the stated values exactly

### Requirement: Three-layer scaffold composition shall generate valid 3x3 projects with local Pyodide defaults verification [TEST-CLI-056]

- **Traces**: `REQ-CLI-056`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; 3x3 config/SSR, `standalone=True` vs class `False`, `--worker`/`--pwa`/`--pyproject`
- **Pass-Criteria**: SHALL hold: all nine scaffolds load and SSR render; `ssg`/`ssr` local sets `standalone=True` while class default stays `False`; `--worker`/`--pwa`/`--pyproject` pass worker AST, `PWAConfig.validate()`, and `pyproject.toml` checks.

#### Scenario: Traced requirement 056 holds

- **WHEN** all nine `style x boilerplate` combinations, `cdn`/`single-file` mode variants, and `--worker --pwa --pyproject` are generated and verified in isolated temporary directories
- **THEN** every config value, AST check, validation call, `pyproject.toml` key, and SSR HTML output SHALL match the stated values exactly

### Requirement: Single-script run command verification [TEST-CLI-057]

- **Traces**: `REQ-CLI-057`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; valid `run` flags (`--no-reload`, `--port`, `--dep`, build overrides), `--config` rejection, port boundary (`0`, `65536`), eager entrypoint validation
- **Pass-Criteria**: SHALL hold: `webcompy run` accepts documented flags without requiring `webcompy_config.py` or `pyproject.toml`; `--config` and out-of-range `--port` exit non-zero; invalid entrypoints fail before starting a server.

#### Scenario: Traced requirement 057 holds

- **WHEN** `webcompy run` is invoked with valid flags, `--config`, invalid `--port` values, and invalid script targets
- **THEN** exit codes, stderr diagnostics, and startup validation outcomes SHALL match the stated values exactly

### Requirement: Single-script generate output resolution verification [TEST-CLI-058]

- **Traces**: `REQ-CLI-058`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; project mode, `--out`/`--dep` rejection, `--config` rejection, `--out`+`--dist` conflict, `./<stem>.html`, `--out`, `--dist`, sibling safety, `--dist .` refusal
- **Pass-Criteria**: SHALL hold: every mode outputs the stated path, sibling files stay intact, and invalid targets exit non-zero without deleting files.

#### Scenario: Traced requirement 058 holds

- **WHEN** `webcompy generate` runs across project mode, single-script direct file, `--out`, `--dist`, SSG default, sibling-file directories, and rejected flag combinations
- **THEN** emitted paths, intact sibling file contents, and exit codes SHALL match the stated values exactly

### Requirement: Single-script target splitting and entrypoint resolution verification [TEST-CLI-059]

- **Traces**: `REQ-CLI-059`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; POSIX/Windows paths, invalid paths, `:Attr`, `app` priority, `@define_component()`/`@define_flow_component()`, imported exclusion, 0/2+ errors
- **Pass-Criteria**: SHALL hold: drive letters stay intact, `app` wins, single local components wrap while imports are skipped, and 0/2+/invalid cases raise `WebComPyCliException`.

#### Scenario: Traced requirement 059 holds

- **WHEN** targets and scripts covering explicit attributes, `app` priority, local and imported components, and invalid cases are resolved
- **THEN** parsed paths, selected entrypoints, rendered outputs, and error diagnostics SHALL match the stated values exactly

### Requirement: PEP 723 dependency parsing and host exclusion verification [TEST-CLI-060]

- **Traces**: `REQ-CLI-060`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; PEP 723 + `--dep` merge, dedup, 4 host packages excluded, empty `[]`, multi-block/bad TOML/non-list errors, non-script ignored
- **Pass-Criteria**: SHALL hold: merged deps keep order without duplicates or host packages; filtered-empty equals `[]`; invalid or duplicate `script` blocks raise `WebComPyCliException`.

#### Scenario: Traced requirement 060 holds

- **WHEN** scripts with valid, empty, multi-block, malformed, non-list, and non-script metadata blocks are parsed with `--dep` values
- **THEN** resolved dependency lists and raised exceptions SHALL match the stated values exactly

### Requirement: PEP 723 tool.webcompy config validation and precedence verification [TEST-CLI-061]

- **Traces**: `REQ-CLI-061`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; 9 valid keys, unknown/wrong-type/`bool` `port`/bounds/empty/conflict errors, CLI precedence, cross-source `out`/`dist`, `out`+`single_file=False`
- **Pass-Criteria**: SHALL hold: precedence is `CLI > [tool.webcompy] > defaults`, cross-source overrides succeed, and invalid configs raise `WebComPyCliException`.

#### Scenario: Traced requirement 061 holds

- **WHEN** scripts declaring valid, conflicting, unknown, and ill-typed `[tool.webcompy]` tables are resolved with and without CLI overrides
- **THEN** resolved configuration values and error diagnostics SHALL match the stated values exactly

### Requirement: Single-script staging isolation and cache separation verification [TEST-CLI-062]

- **Traces**: `REQ-CLI-062`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; OS cache dir across Linux/macOS/Windows, lockfile isolation, sibling `.env` ignored, no `pyproject.toml`, cleanup on exit/error
- **Pass-Criteria**: SHALL hold: cache uses platform user cache, lockfile stays in staging, sibling `.env` passes, CWD stays clean, and staging is removed after exit.

#### Scenario: Traced requirement 062 holds

- **WHEN** single-script builds run with a sibling `.env`, no `pyproject.toml`, and controlled platform cache environment variables across success and failure paths
- **THEN** cache paths, lockfile isolation, exit outcomes, and post-exit staging removal SHALL match the stated values exactly

### Requirement: Single-script hot reload scoping and re-parsing verification [TEST-CLI-063]

- **Traces**: `REQ-CLI-063`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; sibling edit ignored, target edit triggers reload, updated markup and metadata, locked `port`
- **Pass-Criteria**: SHALL hold: sibling edits trigger no reload; target edits trigger reload serving updated markup and non-port metadata with `port` locked.

#### Scenario: Traced requirement 063 holds

- **WHEN** `webcompy run` launches with reload enabled, a sibling Python file is modified, and then the target script is modified with new content and `[tool.webcompy]` values
- **THEN** reloader trigger outcomes, rebuilt ASGI responses, non-port option updates, and locked port SHALL match the stated values exactly
