# Spec Delta

## ADDED Requirements

### Requirement: PWA support shall be declarative and disabled by default [REQ-PWA-001]

- **Boundary**: `api`

`PWAConfig` SHALL default `enabled` to `False`. Disabled SHALL produce no manifest, worker, registration, or injection. Enabled SHALL require no user JavaScript and SHALL require a `ManifestConfig`.

#### Scenario: [API] Disabled by default

- **WHEN** an application builds without PWA configuration
- **THEN** the output SHALL contain no worker, no manifest link, and no registration entry

#### Scenario: [API] Enabled without manifest rejected

- **WHEN** `enabled=True` is set without a `ManifestConfig`
- **THEN** validation SHALL raise an error naming the missing manifest

### Requirement: The Web App Manifest shall be generated, served, and linked [REQ-PWA-002]

- **Boundary**: `api`

When enabled, `ManifestConfig` SHALL serialize to `manifest.webmanifest` with `start_url` and `scope` defaulting to the base URL, served at `manifest.webmanifest` relative to the base URL as `application/manifest+json`, and linked from rendered page heads.

#### Scenario: [API] Manifest reaches the page

- **WHEN** a PWA-enabled application is served or generated
- **THEN** the page head SHALL contain a `rel="manifest"` link to `manifest.webmanifest`
- **AND** fetching that path SHALL return the serialized config with `start_url` and `scope` resolved from the base URL

### Requirement: The Service Worker shall be generated at build time from a framework-owned template [REQ-PWA-003]

- **Boundary**: `api`

The framework SHALL embed the effective configuration (precache list, runtime rules, fallback, versioned cache names) in its owned worker template and emit `sw.js`, served dynamically at `sw.js` relative to the base URL as `application/javascript` with `Cache-Control: no-cache`. Users SHALL NOT supply worker code.

#### Scenario: [API] Generated worker carries the build configuration

- **WHEN** a PWA-enabled application builds with runtime rules configured
- **THEN** the emitted `sw.js` SHALL contain the serialized configuration and SHALL implement precache install, fetch dispatch, and activate cleanup without external fetches

### Requirement: Precache shall enumerate build output automatically with runtime precache opt-in [REQ-PWA-004]

- **Boundary**: `api`

`precache` SHALL be `"auto"` (default) or `"none"`; `"none"` SHALL enumerate no build output but keep a configured fallback. `precache_runtime` SHALL be opt-in, SHALL be rejected with `"none"`, and SHALL warn on size. CDN precaching SHALL use the 5 Pyodide core files of the current version; local precaching SHALL use version-prefixed local assets.

#### Scenario: [API] Auto precache covers build output

- **WHEN** a PWA-enabled static build completes
- **THEN** the precache list SHALL include generated pages, clean URLs, emitted assets, and the scope-relative `_webcompy-runtime/<name>.<hash>.js` bundles
- **AND** it SHALL exclude the heavy Python runtime unless `precache_runtime=True`

#### Scenario: [API] Precache disabled

- **WHEN** a PWA-enabled build sets `precache="none"`
- **THEN** the precache list SHALL contain no build-output entries
- **AND** it SHALL still include any configured offline fallback override

#### Scenario: [API] Offline navigation to a generated page

- **WHEN** an offline user navigates to a generated page URL such as `/documents/foo/`
- **THEN** the worker SHALL serve the precached `index.html` response rather than the offline fallback

#### Scenario: [API] Runtime precache warns about size

- **WHEN** `precache_runtime=True` is enabled with local assets
- **THEN** the build SHALL warn with the summed local runtime size in MB
- **WHEN** `precache_runtime=True` is enabled with CDN serving
- **THEN** the build SHALL warn that only entry files are precached and offline startup is not guaranteed

#### Scenario: [API] CDN runtime precache and dynamic server mode

- **WHEN** generation runs with `precache_runtime=True` in CDN mode, or in dynamic server mode with no output directory
- **THEN** the precache list SHALL contain the 5 absolute Pyodide CDN core URLs for the current version, plus any distinct lock file URL
- **AND** under `precache="auto"` it SHALL still contain the 3 scope-relative `_webcompy-runtime/<name>.<hash>.js` bundles
- **AND** no other runtime URLs SHALL appear

### Requirement: Runtime caching shall follow explicit pattern rules with three strategies [REQ-PWA-005]

- **Boundary**: `end-user`

Runtime rules SHALL match same-origin requests by prefix or glob (`*` one segment, `**` any depth) and apply `cache-first`, `network-first`, or `stale-while-revalidate`, with optional max-entries and max-age. Cross-origin and unmatched requests SHALL pass through without caching; rule caches SHALL be isolated from precache.

#### Scenario: [EndUser] network-first rule serves fresh data with offline fallback to cache

- **WHEN** a runtime rule matches `/api/` with `network-first` and the network is unavailable
- **THEN** the cached response for the request SHALL be served if present

### Requirement: Worker updates shall activate immediately and clean old caches [REQ-PWA-006]

- **Boundary**: `end-user`

The generated worker SHALL call `skipWaiting` on install and `clients.claim()` on activate. Cache names SHALL include the build version; activate SHALL delete prior-version caches. A failed precache entry SHALL be logged and SHALL NOT fail installation.

#### Scenario: [EndUser] New deployment replaces caches

- **WHEN** a new build deploys and its worker activates
- **THEN** the new version SHALL take control of clients immediately
- **AND** caches from previous versions SHALL be deleted

### Requirement: Offline navigation shall serve a fallback page [REQ-PWA-007]

- **Boundary**: `end-user`

Offline navigation matching no precached entry SHALL serve the configured fallback page or the embedded default page with status 200 and `X-WebComPy-Offline: fallback`. A configured override SHALL be added to the precache list.

#### Scenario: [EndUser] Offline navigation shows the fallback

- **WHEN** the user navigates to a non-precached page while offline
- **THEN** the fallback page SHALL be served with a successful status instead of a network error

### Requirement: Registration shall be injected with the correct scope and dev mode shall stay safe [REQ-PWA-008]

- **Boundary**: `api`

When enabled, rendered pages SHALL carry registration for `sw.js` scoped to the base URL, including prefixed deployments, and a manifest link to `manifest.webmanifest`. With default dev-server settings, no worker SHALL be generated or registered.

#### Scenario: [API] Registration respects base URL

- **WHEN** a PWA-enabled app is served under a base URL prefix
- **THEN** the registration entry SHALL name `sw.js` under that prefix with scope equal to the base URL

#### Scenario: [API] Dev mode does not register a worker

- **WHEN** the dev server runs with default settings
- **THEN** no worker SHALL be generated or registered

### Requirement: PWA automatic precaching shall keep worker bootstraps precached while deferring heavy worker payloads [REQ-PWA-009]

- **Boundary**: `api`

Under `precache="auto"` and `precache_runtime=False`, `/_webcompy-worker/*.py` bootstraps and main archives SHALL be precached, while worker-only WASM wheels and worker dependency archives SHALL be excluded. With `precache_runtime=True` they SHALL be included and counted in the size warning.

#### Scenario: [API] Deferring worker-only heavy payloads when precache_runtime is false

- **WHEN** `precache="auto"` and `precache_runtime=False` are built for an app whose worker uses a local WASM wheel and a worker dependency archive
- **THEN** the precache list SHALL include the worker bootstrap scripts and main archives
- **AND** it SHALL exclude the worker dependency archive and the worker-only WASM wheel
- **AND** any WASM wheel also required by main dependencies SHALL remain included as a main asset

#### Scenario: [API] Including worker payloads and warning cost when precache_runtime is true

- **WHEN** `precache="auto"` and `precache_runtime=True` are enabled with local runtime and worker assets
- **THEN** worker-only WASM wheels and worker dependency archives SHALL be included in the precache list and counted in the runtime size warning

## REMOVED Requirements

### Requirement: PWA support shall be declarative and disabled by default

Refreshed as [REQ-PWA-001] with Direct Pyodide contracts and a single `api` boundary.

### Requirement: The Web App Manifest shall be generated, served, and linked

Refreshed as [REQ-PWA-002] with a single `api` boundary.

### Requirement: The Service Worker shall be generated at build time from a framework-owned template

Refreshed as [REQ-PWA-003] with a single `api` boundary.

### Requirement: Precache shall enumerate build output automatically with runtime precache opt-in

Refreshed as [REQ-PWA-004]; private symbols, source paths, and legacy runtime terms removed.

### Requirement: Runtime caching shall follow explicit pattern rules with three strategies

Refreshed as [REQ-PWA-005] with a single `end-user` boundary.

### Requirement: Worker updates shall activate immediately and clean old caches

Refreshed as [REQ-PWA-006] with a single `end-user` boundary.

### Requirement: Offline navigation shall serve a fallback page

Refreshed as [REQ-PWA-007] with a single `end-user` boundary.

### Requirement: Registration shall be injected with the correct scope and dev mode shall stay safe

Refreshed as [REQ-PWA-008]; dev-mode wording limited to default settings, matching verified gating.

### Requirement: PWA automatic precaching shall keep worker bootstraps precached while deferring heavy worker payloads

Refreshed as [REQ-PWA-009] with shortened scenarios and no private symbols.
