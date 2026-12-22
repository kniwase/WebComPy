# Spec Delta

## ADDED Requirements

### Requirement: generate_static_site() shall use ASGITransport to produce static HTML [REQ-SSG-001]

- **Boundary**: `api`

`generate_static_site()` SHALL create the production ASGI app via `create_asgi_app(mode="prod")`, preload lazy pages for history-mode apps before fetching, fetch each route through in-process ASGI transport, and write each response HTML to the distribution directory, including a 404 page.

#### Scenario: [API] Generating a static site for a history-mode app

- **WHEN** `generate_static_site(app)` is called for an app with `router_mode="history"` and multiple routes
- **THEN** the production ASGI app SHALL be created via `create_asgi_app(mode="prod")`
- **AND** lazy pages SHALL be preloaded before in-process route fetching
- **AND** each route SHALL be fetched through ASGI transport
- **AND** the response HTML for each route SHALL be written to `dist/{path}/index.html`
- **AND** a 404 page SHALL be written to `dist/404.html`

#### Scenario: [API] Generating a static site for a hash-mode app

- **WHEN** `generate_static_site(app)` is called for an app with `router_mode="hash"`
- **THEN** the root route `/` SHALL be fetched through ASGI transport
- **AND** the response HTML SHALL be written to `dist/index.html`

#### Scenario: [API] SSG output matches server output

- **WHEN** the same app is served by the dev/prod server and generated via SSG
- **THEN** the HTML for each route SHALL be identical between server and SSG
- **AND** the same DI scope, path resolution, and rendering pipeline SHALL be exercised in both cases

### Requirement: generate_html() shall be async [REQ-SSG-002]

- **Boundary**: `contract`

`generate_html()` SHALL be an async function returning HTML text; SSR and SSG callers SHALL await it instead of calling it synchronously.

#### Scenario: [Contract] Calling generate_html() from the HTML handler

- **WHEN** the HTML request handler renders a page
- **THEN** it SHALL await the HTML generator to obtain the HTML string

#### Scenario: [Contract] Calling generate_html() during hash-mode pre-rendering

- **WHEN** hash-mode HTML is pre-rendered at startup
- **THEN** the HTML generator SHALL be awaited to produce the cached HTML

#### Scenario: [Contract] Calling generate_html() from test code

- **WHEN** test code calls `generate_html()` directly
- **THEN** it SHALL await the result in an async context, or run it with `asyncio.run()`

### Requirement: send_html() shall be async and await html_generator() [REQ-SSG-003]

- **Boundary**: `contract`

The HTML request handler SHALL be async for history-mode routes, SHALL await the HTML generator, and SHALL return cached pre-rendered HTML for hash-mode requests without per-request rendering.

#### Scenario: [Contract] Handling a history-mode request

- **WHEN** a request arrives for a history-mode route
- **THEN** the handler SHALL enter the DI scope, set the path, await the HTML generator, and return an HTML response

#### Scenario: [Contract] Handling a hash-mode request

- **WHEN** a request arrives for a hash-mode app with cached HTML
- **THEN** the pre-rendered HTML SHALL be returned without awaiting per-request rendering

### Requirement: Per-route RenderContext lifecycle shall be guaranteed during SSG [REQ-SSG-004]

- **Boundary**: `contract`

Each SSG route fetch SHALL use a fresh render context created by the HTML handler for that request, and that context SHALL be disposed in a finally step after success or failure, preventing DI-scope and component-store leaks.

#### Scenario: [Contract] RenderContext is disposed after successful route rendering

- **WHEN** route `/about` is fetched through ASGI transport during SSG
- **AND** the HTML is generated successfully
- **THEN** the render context SHALL be disposed before the response is returned
- **AND** the route DI scope and component store SHALL be cleaned up

#### Scenario: [Contract] RenderContext is disposed after route fetch error

- **WHEN** route `/bad-page` is fetched during SSG
- **AND** component rendering raises an exception
- **THEN** the render context SHALL still be disposed in a finally step
- **AND** no resource leak SHALL occur
- **AND** the exception SHALL propagate to `generate_static_site()`

### Requirement: Shared setup logic shall be extracted into resolve_build_artifacts() [REQ-SSG-005]

- **Boundary**: `contract`

Build setup (dependency resolution, lockfile, runtime assets, wheel building) SHALL be consolidated in `resolve_build_artifacts()`. Live app creation SHALL call it once; prebuilt creation SHALL NOT call it and SHALL load the prebuild manifest instead. SSG SHALL read artifacts from the created serving object and SHALL NOT resolve artifacts directly.

#### Scenario: [Contract] Dev/prod server uses shared setup

- **WHEN** `create_asgi_app(app, build_config)` is called with `prebuilt_dir=None`
- **THEN** it SHALL resolve build artifacts once
- **AND** use those artifacts to assemble the ASGI app routes

#### Scenario: [Contract] Prebuilt server startup skips artifact resolution

- **WHEN** `create_asgi_app(app, build_config, prebuilt_dir=...)` or the prebuilt ASGI app factory is called
- **THEN** `resolve_build_artifacts()` SHALL NOT be called
- **AND** prebuilt manifest metadata and materialized `public/` assets SHALL be used instead

#### Scenario: [Contract] SSG uses shared setup

- **WHEN** `generate_static_site()` is called
- **THEN** it SHALL call `create_asgi_app(mode="prod")` to obtain the serving object
- **AND** read the serving object's `artifacts` field
- **AND** SHALL NOT call `resolve_build_artifacts()` directly
- **AND** SHALL NOT manage the temporary runtime directory lifecycle

#### Scenario: [Contract] Build artifacts dataclass contains all resolved data

- **WHEN** build artifacts are resolved for any serving mode
- **THEN** `BuildArtifacts` SHALL include `app_version`, `wheel_filename`, `extra_wheel_filenames`, `pyodide_package_names`, `wasm_local_urls`, `lockfile_url`, `runtime_serving`, `resource_version`, and mode-specific fields (in-memory file maps for dev/prod, dist directory for SSG)

### Requirement: create_asgi_app() shall accept a prod/dev mode parameter [REQ-SSG-006]

- **Boundary**: `api`

`create_asgi_app()` SHALL accept `mode="prod"` (default) or `mode="dev"`; mode SHALL set the server dev flag, include the dev reload endpoint only in dev mode, and set dev cache headers only in dev mode.

#### Scenario: [API] Creating an ASGI app for dev mode

- **WHEN** `create_asgi_app(app, build_config, mode="dev")` is called
- **THEN** the server dev flag SHALL be `True`
- **AND** the dev reload endpoint SHALL be included
- **AND** dev-mode cache headers SHALL be set on wheel files

#### Scenario: [API] Creating an ASGI app for prod mode

- **WHEN** `create_asgi_app(app, build_config, mode="prod")` is called
- **THEN** the server dev flag SHALL be `False`
- **AND** the dev reload endpoint SHALL NOT be included
- **AND** dev-mode cache headers SHALL NOT be set on wheel files

#### Scenario: [API] Creating an ASGI app with default mode

- **WHEN** `create_asgi_app(app, build_config)` is called without specifying a mode
- **THEN** it SHALL behave identically to `mode="prod"`
- **AND** the server dev flag SHALL be `False`

### Requirement: create_asgi_app() shall remain synchronous; hash-mode pre-rendering shall be a separate step [REQ-SSG-007]

- **Boundary**: `api`

`create_asgi_app()` SHALL remain synchronous and SHALL NOT run async operations during construction. The returned serving object SHALL expose the ASGI app, HTML generator, hash cache, and build artifacts. Hash-mode pre-rendering SHALL be a separate async step after creation; failure there SHALL propagate and the ASGI app SHALL NOT start.

#### Scenario: [API] Creating an ASGI app for a hash-mode app

- **WHEN** `create_asgi_app()` is called for a hash-mode app
- **THEN** it SHALL return a serving object whose ASGI app returns pre-cached HTML synchronously
- **AND** the separate hash-mode pre-render step SHALL be called afterward to populate the cache

#### Scenario: [API] Creating an ASGI app for a history-mode app

- **WHEN** `create_asgi_app()` is called for a history-mode app
- **THEN** it SHALL return a serving object
- **AND** no async pre-rendering SHALL be performed (each request renders dynamically)

#### Scenario: [API] Calling create_asgi_app() from run_server()

- **WHEN** `run_server()` needs to create the ASGI app
- **THEN** it SHALL call `create_asgi_app()` synchronously to obtain the serving object
- **AND** the mode SHALL be `"dev"` if the `--dev` flag is present, otherwise `"prod"`
- **AND** for hash-mode, it SHALL run the hash pre-render step with `asyncio.run()` after creation
- **AND** the serving ASGI app SHALL be passed to `uvicorn.run()`
- **AND** `run_server()` SHALL remain synchronous
- **AND** the server dev flag SHALL be read after creation to configure file-watch reload

#### Scenario: [API] Hash-mode pre-rendering raises during component rendering

- **WHEN** the hash-mode pre-render step is called for a hash-mode app
- **AND** a component raises during SSR rendering
- **THEN** the error SHALL propagate to the caller
- **AND** the ASGI app SHALL NOT be started
- **AND** the render context SHALL be disposed in a finally step before the exception propagates

### Requirement: generate_static_site() shall be async with asyncio.run() CLI wrapper [REQ-SSG-008]

- **Boundary**: `api`

`generate_static_site()` SHALL be async; the CLI entry point SHALL run it with `asyncio.run()`, async programmatic callers SHALL await it, and synchronous programmatic callers MAY use `asyncio.run()`.

#### Scenario: [API] Running SSG from CLI

- **WHEN** a developer runs `python -m webcompy generate`
- **THEN** the CLI SHALL call `asyncio.run(generate_static_site())`

#### Scenario: [API] Running SSG programmatically

- **WHEN** a developer calls `await generate_static_site(app)` from async code
- **THEN** SSG SHALL execute within the existing event loop

#### Scenario: [API] Running SSG programmatically from sync code

- **WHEN** a developer calls `asyncio.run(generate_static_site(app))` from synchronous code
- **THEN** SSG SHALL create a new event loop and execute

### Requirement: Blocked paths shall prevent infinite recursion during SSR [REQ-SSG-009]

- **Boundary**: `contract`

During SSR, `ServerFetchPort` fetches to a page route of the same app SHALL return a 500 error rather than recursing; fetches to non-page routes SHALL proceed normally.

#### Scenario: [Contract] Component fetches a page route during SSR

- **WHEN** a component fetches `/api/data` during SSR
- **AND** `/api/data` is a page route, not an API endpoint
- **THEN** the server fetch SHALL return a 500 error
- **AND** no infinite recursion SHALL occur

#### Scenario: [Contract] Component fetches a non-page route during SSR

- **WHEN** a component fetches `/_webcompy-app-package/app.whl` during SSR
- **THEN** the request SHALL succeed normally
- **AND** the wheel file content SHALL be returned

### Requirement: Returned serving object shall expose build artifacts via artifacts field [REQ-SSG-010]

- **Boundary**: `contract`

The serving object returned by `create_asgi_app()` SHALL expose an `artifacts` field holding the resolved `BuildArtifacts` (or `None` for prebuilt serving), so callers SHALL access wheel data without resolving artifacts again.

#### Scenario: [Contract] Accessing build artifacts from the serving object

- **WHEN** `create_asgi_app()` returns the serving object in live-build mode
- **THEN** its `artifacts` field SHALL contain the `BuildArtifacts` produced by artifact resolution
- **AND** `artifacts.app_package_files` SHALL contain the wheel byte content
- **AND** `artifacts.wheel_filename` SHALL contain the app wheel filename
- **AND** `artifacts` SHALL remain accessible until the serving object is discarded

### Requirement: generate_app_version() shall produce deterministic output when no explicit version is configured [REQ-SSG-011]

- **Boundary**: `api`

`generate_app_version()` with no explicit version SHALL return `"0.0.0"` deterministically, without wall-clock time or random values; with an explicit version it SHALL return that version unchanged.

#### Scenario: [API] Calling generate_app_version() twice with no explicit version

- **WHEN** `generate_app_version()` is called twice with `app_version=None`
- **THEN** both calls SHALL return `"0.0.0"`

#### Scenario: [API] Calling generate_app_version() with an explicit version

- **WHEN** `generate_app_version(app_version="1.2.3")` is called
- **THEN** it SHALL return `"1.2.3"` unchanged

### Requirement: SSG shall remain functional when ASGI mounts are configured [REQ-SSG-012]

- **Boundary**: `contract`

`generate_static_site()` SHALL use the same production ASGI pipeline when server mounts are configured; mounted endpoints SHALL be reachable in-process during generation, their responses SHALL be baked into hydration transfer payloads, and only page, static, framework-asset, and 404 outputs SHALL be written to `dist/`.

#### Scenario: [Contract] Component fetches a mounted API during generation

- **WHEN** a page component fetches `/api/users` during SSG and `/api` is a configured mount
- **THEN** the fetch SHALL be served in-process through ASGI transport
- **AND** the response SHALL be included in the page hydration transfer payload
- **AND** no `/api/...` file SHALL appear in `dist/`

#### Scenario: [Contract] Static output contains only pages

- **WHEN** SSG completes for an app with mounts configured
- **THEN** `dist/` SHALL contain page HTML, static files, and framework assets only
- **AND** runtime-only mount fetches SHALL NOT be available on static hosting unless baked at build time

### Requirement: Generated pages SHALL be independent of route generation order [REQ-SSG-013]

- **Boundary**: `contract`

Each generated route's HTML, including scoped styles in `<head>` and the hydration transfer payload, SHALL NOT depend on previously generated routes; a different generation order or a subset SHALL produce identical per-route HTML except shared build metadata such as version hashes.

#### Scenario: [Contract] Page generated first vs. last

- **WHEN** a site with routes `/a` and `/b` is generated in the order `/a`, `/b`
- **AND** the same site is generated in the order `/b`, `/a`
- **THEN** the HTML for `/a` SHALL be byte-identical in both runs
- **AND** the HTML for `/b` SHALL be byte-identical in both runs

#### Scenario: [Contract] Layout-only component styles on later pages

- **WHEN** a nested route uses a lazily loaded layout that imports additional styled components
- **THEN** pages under that route SHALL contain those components' scoped styles whether generated first, in the middle, or last

#### Scenario: [Contract] Payload does not accumulate across routes

- **WHEN** route `/a` loads resource `a.md` and route `/b` loads resource `b.md` during SSG with the default transfer mode
- **THEN** the `/b` payload SHALL NOT contain `a.md`, regardless of generation order

### Requirement: generate_static_site() shall export registered virtual static routes into dist [REQ-SSG-014]

- **Boundary**: `api`

When `static_routes` are registered, `generate_static_site()` SHALL fetch each registered path in-process through ASGI transport and write raw response bytes to `dist/<path>` before PWA precache enumeration; server mounts SHALL remain non-exported.

#### Scenario: [API] SSG exports virtual static routes to dist

- **WHEN** `generate_static_site()` runs for an app configuring `static_routes` such as `/llms.txt` and `/documents/basic/components.md`
- **THEN** each route SHALL be fetched through ASGI transport and written verbatim to `dist/<path>`
- **AND** configured server mounts SHALL continue not to be exported as static files

#### Scenario: [API] PWA precache includes exported virtual static routes

- **WHEN** PWA is enabled and `static_routes` exports files into `dist/`
- **THEN** virtual static route export SHALL complete before PWA precache enumeration of `dist/`

### Requirement: BuildArtifacts SHALL carry generated compute-worker scripts across dev, prod, SSG, and prebuild [REQ-SSG-015]

- **Boundary**: `contract`

`BuildArtifacts` SHALL carry worker script files (filename to script bytes) and a worker script map (worker name to filename), resolved once during artifact resolution; app creation, SSG, and prebuild SHALL consume them without recomputing codegen.

#### Scenario: [Contract] Shared artifact consumption produces identical worker outputs across serving modes

- **WHEN** an app registering an `entrypoint` worker runs under `create_asgi_app()`, `generate_static_site()`, and prebuild
- **THEN** all modes SHALL obtain the identical generated bootstrap filename and script payload from `BuildArtifacts` without recomputing codegen downstream

### Requirement: Scoped CSS insertion preserves @layer cascade order in single-file mode [REQ-SSG-016]

- **Boundary**: `contract`

In single-file mode, scoped style markup SHALL be inserted immediately after the inline index stylesheet element (`<style data-webcompy-index-css>`), not after an external stylesheet link, preserving `@layer` cascade order.

#### Scenario: [Contract] Application with scoped CSS builds in single-file mode

- **WHEN** `webcompy generate --single-file` renders an app containing components with scoped CSS
- **THEN** no assertion error SHALL occur
- **AND** scoped style markup SHALL be placed directly after `<style data-webcompy-index-css>...</style>`

## REMOVED Requirements

### Requirement: generate_static_site() shall use ASGITransport to produce static HTML
**Reason**: Replaced by refreshed `REQ-SSG-001` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-001` in ADDED Requirements above.

### Requirement: generate_html() shall be async (provided by async-rendering-pipeline)
**Reason**: Replaced by refreshed `REQ-SSG-002` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-002` in ADDED Requirements above.

### Requirement: send_html() shall be async and await html_generator()
**Reason**: Replaced by refreshed `REQ-SSG-003` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-003` in ADDED Requirements above.

### Requirement: Per-route RenderContext lifecycle shall be guaranteed during SSG
**Reason**: Replaced by refreshed `REQ-SSG-004` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-004` in ADDED Requirements above.

### Requirement: Shared setup logic shall be extracted into _resolve_build_artifacts()
**Reason**: Replaced by refreshed `REQ-SSG-005` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-005` in ADDED Requirements above.

### Requirement: create_asgi_app() shall accept a prod/dev mode parameter
**Reason**: Replaced by refreshed `REQ-SSG-006` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-006` in ADDED Requirements above.

### Requirement: create_asgi_app() shall remain synchronous; hash-mode pre-rendering shall be a separate step
**Reason**: Replaced by refreshed `REQ-SSG-007` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-007` in ADDED Requirements above.

### Requirement: generate_static_site() shall be async with asyncio.run() CLI wrapper
**Reason**: Replaced by refreshed `REQ-SSG-008` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-008` in ADDED Requirements above.

### Requirement: Blocked paths shall prevent infinite recursion during SSR
**Reason**: Replaced by refreshed `REQ-SSG-009` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-009` in ADDED Requirements above.

### Requirement: _ServingApp shall expose BuildArtifacts via artifacts field
**Reason**: Replaced by refreshed `REQ-SSG-010` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-010` in ADDED Requirements above.

### Requirement: generate_app_version() shall produce deterministic output when no explicit version is configured
**Reason**: Replaced by refreshed `REQ-SSG-011` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-011` in ADDED Requirements above.

### Requirement: SSG shall remain functional when ASGI mounts are configured
**Reason**: Replaced by refreshed `REQ-SSG-012` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-012` in ADDED Requirements above.

### Requirement: Generated pages SHALL be independent of route generation order
**Reason**: Replaced by refreshed `REQ-SSG-013` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-013` in ADDED Requirements above.

### Requirement: generate_static_site() shall export registered virtual static routes into dist
**Reason**: Replaced by refreshed `REQ-SSG-014` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-014` in ADDED Requirements above.

### Requirement: BuildArtifacts SHALL carry generated compute-worker scripts across dev, prod, SSG, and prebuild
**Reason**: Replaced by refreshed `REQ-SSG-015` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-015` in ADDED Requirements above.

### Requirement: Scoped CSS insertion preserves @layer cascade order in single-file mode
**Reason**: Replaced by refreshed `REQ-SSG-016` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-SSG-016` in ADDED Requirements above.
