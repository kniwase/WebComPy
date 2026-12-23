# ssg-via-ssr-testing Specification

## Purpose

Verification specification for `ssg-via-ssr`: each requirement traces exactly one `REQ-SSG-*` requirement to deterministic tier-1 pass criteria exercisable in-process through ASGI transport, artifact resolution, and temporary distribution directories, without real socket serving, a browser, wall-clock thresholds, or network access.

## Requirements

### Requirement: ASGI-transport static generation verification [TEST-SSG-001]

- **Traces**: `REQ-SSG-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; history-mode route and 404 output paths, hash-mode root index output, generated HTML equals server-rendered HTML
- **Pass-Criteria**: The traced behavior SHALL hold exactly: history-mode generation writes each route to `dist/{path}/index.html` plus `dist/404.html`, hash-mode generation writes `dist/index.html`, and generated HTML equals server-rendered HTML for the same routes.

#### Scenario: Traced requirement 001 holds

- **WHEN** history-mode and hash-mode fixture apps are statically generated in-process and also rendered through the ASGI app
- **THEN** the written files and their HTML contents SHALL equal the expected paths and server HTML exactly

### Requirement: async HTML generation verification [TEST-SSG-002]

- **Traces**: `REQ-SSG-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; awaitable HTML generator, hash pre-render cache population
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the HTML generator is a coroutine function, awaiting it returns the rendered HTML string, and hash-mode pre-rendering awaits it to populate the cache.

#### Scenario: Traced requirement 002 holds

- **WHEN** the HTML handler, the hash-mode pre-render step, and direct test calls await the HTML generator
- **THEN** each awaited result SHALL equal the expected HTML string and the hash cache SHALL contain that string

### Requirement: async HTML handler verification [TEST-SSG-003]

- **Traces**: `REQ-SSG-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; history-mode scoped await rendering, hash-mode cached response without credentials, hash-mode dynamic render on forwarded Cookie or Authorization
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a history-mode request renders through the awaiting handler inside a DI scope with the path set; a hash-mode request with cached HTML and no `Cookie`/`Authorization` headers returns the cached HTML without per-request rendering, while forwarded `Cookie`/`Authorization` headers trigger dynamic async rendering.

#### Scenario: Traced requirement 003 holds

- **WHEN** history-mode and hash-mode requests (with and without `Cookie`/`Authorization` headers) are dispatched through the ASGI app
- **THEN** the history response HTML, cached hash HTML, and dynamic forwarded-header response SHALL equal the expected strings exactly

### Requirement: per-route render-context disposal verification [TEST-SSG-004]

- **Traces**: `REQ-SSG-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; per-route render context uniqueness, disposal once after success, disposal and exception propagation on failure
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each fetched route creates a distinct render context disposed exactly once after success, and a raising route still disposes its context while the exception propagates from generation.

#### Scenario: Traced requirement 004 holds

- **WHEN** a successful route and a raising route are fetched through ASGI transport during generation
- **THEN** disposal counts SHALL equal one per context in both cases and the raising case SHALL propagate the original exception type

### Requirement: shared build-artifact resolution verification [TEST-SSG-005]

- **Traces**: `REQ-SSG-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; live creation single artifact resolution, prebuilt zero resolution with manifest metadata, SSG reads serving artifacts without direct resolution, resolved artifact field completeness
- **Pass-Criteria**: The traced behavior SHALL hold exactly: live app creation resolves artifacts exactly once, prebuilt creation resolves zero times and loads manifest metadata, SSG reads artifacts from the serving object without resolving directly, and resolved artifacts carry every field named in `REQ-SSG-005`.

#### Scenario: Traced requirement 005 holds

- **WHEN** live, prebuilt, and SSG creation paths run against fixture configs with resolution-call recording
- **THEN** resolution call counts SHALL be exactly one, zero, and zero respectively, and artifact field values SHALL equal the fixture-resolved values

### Requirement: ASGI app mode parameter verification [TEST-SSG-006]

- **Traces**: `REQ-SSG-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; dev mode flag and reload endpoint, dev mode wheel cache headers, prod and omitted mode defaults
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `mode="dev"` sets the dev flag true, includes the dev reload endpoint, and sets dev cache headers; `mode="prod"` and the omitted-mode default set each of those false.

#### Scenario: Traced requirement 006 holds

- **WHEN** apps are created with dev mode, prod mode, and no mode against fixture configs
- **THEN** dev flags, reload-endpoint presence in the route table, and wheel cache headers SHALL equal the stated values exactly

### Requirement: synchronous app creation and hash pre-render verification [TEST-SSG-007]

- **Traces**: `REQ-SSG-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; synchronous creation exposed fields, hash pre-render cache population and error propagation, run_server prod and dev factory invocation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: creation returns synchronously without awaiting rendering, exposing ASGI app, HTML generator, hash cache, and artifacts; hash pre-rendering populates the cache and propagates raising errors before server start; `run_server()` calls `create_asgi_app()` in prod mode and passes `factory=True, reload=True` to `uvicorn.run()` in importable dev mode.

#### Scenario: Traced requirement 007 holds

- **WHEN** hash/history apps are created synchronously, hash pre-rendering runs (including a raising case), and `run_server` runs in prod and dev modes with a recording server runner
- **THEN** exposed fields, cache contents, factory-mode dev invocation, and aborted server start SHALL match expectations exactly

### Requirement: async static generation entry-point verification [TEST-SSG-008]

- **Traces**: `REQ-SSG-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; CLI asyncio.run invocation, async await invocation, sync asyncio.run invocation, byte-identical distribution output across entry points
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the generation function is a coroutine function, the CLI path runs it through `asyncio.run()`, awaiting it in async code completes generation, and `asyncio.run()` from sync code completes generation with the same output files.

#### Scenario: Traced requirement 008 holds

- **WHEN** generation is invoked via the CLI entry point, via await, and via `asyncio.run()` from sync code
- **THEN** the produced distribution files SHALL be byte-identical across the three invocations

### Requirement: SSR blocked-path recursion verification [TEST-SSG-009]

- **Traces**: `REQ-SSG-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; configured page route blocked with 500, app-package wheel route returns wheel bytes
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a server fetch to a configured page route returns status 500 without recursing, and a server fetch to the app-package wheel route returns status 200 with the wheel bytes.

#### Scenario: Traced requirement 009 holds

- **WHEN** a component fetches a page route and then a wheel route during SSR in-process
- **THEN** the page-route response status SHALL equal 500 and the wheel response status and bytes SHALL equal the fixture wheel exactly

### Requirement: serving-object artifacts exposure verification [TEST-SSG-010]

- **Traces**: `REQ-SSG-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; live serving artifacts equality and accessibility, prebuilt serving artifacts None
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the live-build serving object's `artifacts` field is the resolved `BuildArtifacts` instance with matching wheel filename and package-file bytes, remains accessible after creation, and prebuilt serving exposes `None`.

#### Scenario: Traced requirement 010 holds

- **WHEN** live-build and prebuilt serving objects are created from fixture configs
- **THEN** live `artifacts` fields SHALL equal the resolved fixture values and prebuilt `artifacts` SHALL equal `None`

### Requirement: deterministic default app version verification [TEST-SSG-011]

- **Traces**: `REQ-SSG-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; repeated default version 0.0.0, explicit version passthrough
- **Pass-Criteria**: The traced behavior SHALL hold exactly: repeated calls with no explicit version return `"0.0.0"` every time, and a call with an explicit version returns that exact string unchanged.

#### Scenario: Traced requirement 011 holds

- **WHEN** the version function is called twice with no version and once with `"1.2.3"`
- **THEN** the returned values SHALL equal `"0.0.0"`, `"0.0.0"`, and `"1.2.3"` exactly

### Requirement: SSG with ASGI mounts verification [TEST-SSG-012]

- **Traces**: `REQ-SSG-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; mounted API response during generation, mounted response baked into hydration payload, no mount-path distribution file
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a page fetching a mounted API during generation receives the mount response in-process, that response appears in the page hydration transfer payload, and no mount-path file is written under `dist/`.

#### Scenario: Traced requirement 012 holds

- **WHEN** an app with a mounted `/api` fixture endpoint is statically generated in-process
- **THEN** the generated payload SHALL contain the mount response value, and the sorted `dist/` file list SHALL equal page, static, and framework-asset files only

### Requirement: route-order-independent generation verification [TEST-SSG-013]

- **Traces**: `REQ-SSG-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; forward reversed and subset route order byte identity, lazy-layout scoped styles across orders, per-route resource isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: per-route HTML is byte-identical across forward, reversed, and subset generation orders, scoped styles from a lazy layout appear on its pages in every order, and no route payload contains another route's resource.

#### Scenario: Traced requirement 013 holds

- **WHEN** the same multi-route fixture site is generated in opposite orders and the lazy-layout site is generated with its page in each position
- **THEN** every per-route HTML value SHALL equal its counterpart byte-for-byte and payload resource keys SHALL equal exactly the owning route's resources

### Requirement: virtual static route export verification [TEST-SSG-014]

- **Traces**: `REQ-SSG-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; virtual static route fetch and byte-identical write, configured mounts produce no files, export precedes PWA precache enumeration
- **Pass-Criteria**: The traced behavior SHALL hold exactly: each registered virtual static route is fetched in-process and written byte-identical under `dist/`, configured mounts produce no files, and export completes before PWA precache enumeration reads `dist/`.

#### Scenario: Traced requirement 014 holds

- **WHEN** generation runs with registered virtual static routes, a configured mount, and PWA enabled
- **THEN** exported file bytes SHALL equal the route responses exactly, no mount file SHALL exist, and precache entries SHALL include every exported virtual route path

### Requirement: worker-script artifact carriage verification [TEST-SSG-015]

- **Traces**: `REQ-SSG-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; worker script artifact carriage, dev SSG prebuild identical bootstrap filename and payload
- **Pass-Criteria**: The traced behavior SHALL hold exactly: artifacts carry the worker script bytes and name-to-filename map resolved once, and dev app creation, SSG, and prebuild each expose the identical bootstrap filename and payload for a registered `entrypoint` worker.

#### Scenario: Traced requirement 015 holds

- **WHEN** an app registering an `entrypoint` worker is created in dev mode, generated, and prebuilt
- **THEN** the bootstrap filename and script payload SHALL be identical across all three modes and equal the artifact values

### Requirement: single-file scoped-CSS insertion verification [TEST-SSG-016]

- **Traces**: `REQ-SSG-016`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; single-file scoped CSS generation succeeds, scoped markup placement after inline index stylesheet, no external stylesheet link for scoped CSS
- **Pass-Criteria**: The traced behavior SHALL hold exactly: single-file generation of an app with scoped CSS completes without assertion error, and the scoped style markup occurs immediately after the inline index stylesheet element with no external stylesheet link for it.

#### Scenario: Traced requirement 016 holds

- **WHEN** an app with scoped-CSS components is generated in single-file mode
- **THEN** the output SHALL contain the scoped markup at the exact position after `<style data-webcompy-index-css>...</style>` and SHALL NOT raise `AssertionError`
