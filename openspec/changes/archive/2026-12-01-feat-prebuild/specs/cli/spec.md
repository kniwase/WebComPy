# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: The prebuild command shall materialize deployable prebuild artifacts

The CLI SHALL provide a `python -m webcompy prebuild` subcommand accepting `--config`, `--out`, `--prerender {none,static,all}`, `--emit-python`, `--embed-resources`, `--no-embed-resources`, `--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving {cdn,local}`, `--runtime-serving {cdn,local}`, `--standalone`, `--no-standalone`, and `--wheel-mode {bundled,split}`. `--out` SHALL resolve relative to the current working directory (falling back to `app_package_path / build_config.prebuild_dir` when omitted), and CLI flags SHALL override the corresponding `WebComPyBuildConfig` fields for the invocation. `--embed-resources` and `--no-embed-resources` SHALL form a mutually exclusive group and SHALL require `--emit-python` (rejecting usage without `--emit-python` with a CLI usage error).

#### Scenario: Prebuild command writes prebuild artifacts and optional Python module
- **WHEN** a developer runs `python -m webcompy prebuild --config my_app.webcompy_config --out .webcompy-build --prerender static --emit-python src/webcompy_prebuilt.py`
- **THEN** `.webcompy-build/.gitignore`, `.webcompy-build/prebuild.json`, `.webcompy-build/public/`, and `src/webcompy_prebuilt.py` SHALL be produced with exit code 0

#### Scenario: Resource embedding flags require --emit-python
- **WHEN** a developer runs `python -m webcompy prebuild --no-embed-resources` without `--emit-python`
- **THEN** the CLI SHALL exit non-zero with an explicit error explaining that resource embedding flags only apply with `--emit-python`

### Requirement: The start command shall support serving from prebuilt artifacts via --prebuilt

`python -m webcompy start` SHALL accept `--prebuilt [DIR]` (directory optional) and `--no-serve-assets`. When `--prebuilt` is supplied without a directory value, the server SHALL resolve the directory from `WEBCOMPY_PREBUILT_DIR` if non-empty, otherwise from `app_package_path / build_config.prebuild_dir`. `create_asgi_app(..., prebuilt_dir=..., serve_assets=...)` and `webcompy start --prebuilt` SHALL bypass `resolve_build_artifacts()` and load `PrebuildManifest` instead. Combining `--prebuilt` with `--dev` or build-time override flags (`--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving`, `--runtime-serving`, `--standalone`, `--no-standalone`, `--wheel-mode`) SHALL fail fast with a clear CLI error.

#### Scenario: Starting server from prebuilt artifacts without build-time resolution
- **WHEN** a developer runs `python -m webcompy start --prebuilt .webcompy-build`
- **THEN** `create_asgi_app()` SHALL load `PrebuildManifest` and serve from `.webcompy-build/public/` without invoking `resolve_build_artifacts()` or writing to disk

#### Scenario: Mutually exclusive flags with --prebuilt fail fast
- **WHEN** a developer runs `python -m webcompy start --prebuilt --dev` or `python -m webcompy start --prebuilt --wheel-mode split`
- **THEN** the CLI SHALL exit non-zero before starting uvicorn with an error naming the incompatible flag
