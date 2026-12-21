# PWA Specification

## Purpose

Progressive Web App support — installability and offline capability — provided as declarative build configuration with zero user JavaScript. The framework generates the Web App Manifest and a framework-owned vanilla-JS Service Worker at build time (the Angular ngsw model): precache manifests are enumerated from build output with content-hashed assets, runtime caching follows explicit same-origin pattern rules, worker updates activate immediately and clean previous caches, offline navigations serve a fallback page, and registration is injected at the correct base-URL scope. PWA is disabled by default and stays out of the dev server unless explicitly enabled.

## Requirements

### Requirement: PWA support shall be declarative and disabled by default

The build configuration SHALL provide a `PWAConfig` (under the build/server configuration) with an `enabled` flag defaulting to false. When disabled, no manifest, Service Worker, registration script, or related injection SHALL be produced. Enabling PWA SHALL require no user JavaScript.

#### Scenario: Disabled by default

- **WHEN** an application builds without PWA configuration
- **THEN** the output SHALL contain no Service Worker, no manifest link, and no registration script

### Requirement: The Web App Manifest shall be generated, served, and linked

When PWA is enabled, `ManifestConfig` (name, short_name, icons, display, theme_color, background_color, start_url and scope defaulting from the app base URL) SHALL be serialized to `manifest.webmanifest`, emitted into static output and served by the server at a stable path, and the document builder SHALL inject `<link rel="manifest">` into the head of rendered pages. The manifest SHALL be emitted and served at the path `manifest.webmanifest` relative to the application base URL with the `application/manifest+json` media type.

#### Scenario: Manifest reaches the page

- **WHEN** a PWA-enabled application is served or generated
- **THEN** the page head SHALL contain the manifest link
- **AND** fetching the manifest path SHALL return the serialized ManifestConfig with start_url and scope resolved from the base URL

### Requirement: The Service Worker shall be generated at build time from a framework-owned template

The framework SHALL ship a Service Worker template implementing precaching, strategy dispatch, cache cleanup, and offline fallback. At build time the effective PWA configuration (precache manifest, runtime rules, fallback path, versioned cache names) SHALL be embedded into the template and `sw.js` emitted into the output. When served dynamically, the worker SHALL be delivered at the path `sw.js` relative to the application base URL with the `application/javascript` media type and `Cache-Control: no-cache` response headers. Users SHALL NOT write or supply Service Worker code in v1, and no third-party Service Worker library SHALL be required.

#### Scenario: Generated worker carries the build configuration

- **WHEN** a PWA-enabled application builds with runtime rules configured
- **THEN** the emitted `sw.js` SHALL contain the serialized configuration and implement precache install, fetch dispatch, and activate cleanup without external fetches

### Requirement: Precache shall enumerate build output automatically with runtime precache opt-in
`precache` SHALL accept `"auto"` (default) and `"none"` (excluding build output while keeping any offline fallback sole entry). Python runtime precaching SHALL stay opt-in via `precache_runtime` with a size warning (rejecting `precache="none"` + `precache_runtime`). `_pwa.py:32` (`RUNTIME_ASSET_PREFIX`) SHALL use `PYODIDE_VERSION`; `runtime_entry_urls()` (`_pwa.py:305-321`) SHALL return absolute CDN URLs for the 5 Pyodide files (`get_pyodide_runtime_assets()`); `precache_entries_for_artifacts()` (`_pwa.py:433-474`) SHALL ensure the 3 same-origin `_webcompy-runtime/<name>.<hash>.js` bundles are precached under `precache="auto"` in both SSG and dynamic (`dist_dir=None`) modes.

#### Scenario: Auto precache covers build output
- **WHEN** a PWA-enabled SSG build completes
- **THEN** the precache manifest SHALL include generated pages, clean URLs, emitted assets (including scope-relative `_webcompy-runtime/<name>.<hash>.js` bundles), and SHALL exclude the heavy Python/Pyodide runtime unless `precache_runtime=True`

#### Scenario: Precache disabled
- **WHEN** a PWA-enabled build sets `precache="none"`
- **THEN** the precache manifest SHALL contain no build-output entries, SHALL NOT enumerate `dist_dir`, and SHALL still include any configured offline fallback override

#### Scenario: Offline navigation to a generated page serves its cached index
- **WHEN** an offline user navigates to the URL of a generated page (for example `/documents/foo/`)
- **THEN** the Service Worker SHALL serve the page's precached `index.html` response rather than the offline fallback

#### Scenario: Runtime precache warns about size
- **WHEN** `precache_runtime=True` is enabled (local or CDN)
- **THEN** the build SHALL log a warning stating the summed local runtime size (or noting offline startup is not guaranteed for CDN serving)

#### Scenario: CDN runtime precache and dynamic server mode exclude PyScript
- **WHEN** PWA generation runs with `precache_runtime=True` in CDN mode or with `dist_dir=None` in dynamic server mode
- **THEN** `runtime_entry_urls()` returns the 5 absolute Pyodide CDN URLs (`get_pyodide_runtime_assets(pyodide_version)`), `precache_entries_for_artifacts()` includes the 3 scope-relative `_webcompy-runtime/<name>.<hash>.js` bundles under `precache="auto"`, and zero PyScript URLs appear

### Requirement: Runtime caching shall follow explicit pattern rules with three strategies

Runtime rules SHALL match requests by URL pattern (prefix or glob) and apply one of `cache-first`, `network-first`, or `stale-while-revalidate`, with optional max-entries and max-age eviction. Runtime rules SHALL apply to same-origin requests only; cross-origin requests SHALL pass through without implicit caching. Requests matching no rule SHALL pass through to the network without implicit caching. Entries stored by a runtime rule SHALL be kept in a cache isolated from the precache, and max-entries eviction SHALL affect only the matching rule's cache.

#### Scenario: network-first rule serves fresh data with offline fallback to cache

- **WHEN** a runtime rule matches `/api/` with `network-first` and the network is unavailable
- **THEN** the cached response for the request SHALL be served if present

### Requirement: Worker updates shall activate immediately and clean old caches

The generated worker SHALL call `skipWaiting` on install and `clientsClaim` on activate. Cache storage names SHALL include the build version, and the activate step SHALL delete caches belonging to previous versions. Precache install SHALL be resilient: a failure to fetch an individual entry SHALL be logged and SHALL NOT fail the install event.

#### Scenario: New deployment replaces caches

- **WHEN** a new build deploys and its worker activates
- **THEN** the new version SHALL take control of clients immediately
- **AND** caches from previous versions SHALL be deleted

### Requirement: Offline navigation shall serve a fallback page

Navigation requests that fail while offline and match no precached entry SHALL respond with a configured fallback page; the framework SHALL provide a default minimal offline page embedded in the worker, overridable by path (the override file SHALL be added to the precache manifest when configured). The fallback response SHALL be served with a successful (2xx) status and a header identifying it as the offline fallback.

#### Scenario: Offline navigation shows the fallback

- **WHEN** the user navigates to a non-precached page while offline
- **THEN** the fallback page SHALL be served with a successful status instead of a network error

### Requirement: Registration shall be injected with the correct scope and dev mode shall stay safe

When PWA is enabled, the document builder SHALL inject a registration script registering `sw.js` scoped to the application base URL (including prefixed/embedded deployments). In dev mode the Service Worker SHALL be disabled by default (no generation or registration) to avoid interference with hot reload; explicit enablement SHALL be possible.

#### Scenario: Registration respects base URL

- **WHEN** a PWA-enabled app is served under a base URL prefix
- **THEN** the registration script SHALL register the worker at that prefix scope

#### Scenario: Dev mode does not register a worker

- **WHEN** the dev server runs with default settings
- **THEN** no Service Worker SHALL be generated or registered

### Requirement: PWA automatic precaching shall keep worker bootstraps precached while deferring heavy worker payloads
Under `precache="auto"`, `build_precache_entries()` SHALL retain lightweight `/_webcompy-worker/*.py` bootstrap scripts while excluding worker-only WASM wheels (`_webcompy-assets/packages/*` unused by main) and `worker_*_deps-*.zip` archives unless `precache_runtime=True`. When `precache_runtime=True`, those worker wheels and archives SHALL enter the precache manifest and its size warning.

#### Scenario: Deferring worker-only heavy payloads when precache_runtime is false
- **WHEN** PWA `precache="auto"` and `precache_runtime=False` are built for an app whose worker uses local `"numpy"` WASM wheel and `worker_chart_deps-0+sha.12345678.zip`
- **THEN** the generated precache manifest SHALL include `/_webcompy-worker/chart-*.py` and main `.zip`/`.whl` archives
- **THEN** it SHALL exclude `worker_chart_deps-0+sha.12345678.zip` and the worker-only `"numpy-*.whl"` under `/_webcompy-assets/packages/`
- **THEN** any WASM wheel also required by main `dependencies` SHALL remain handled identically to main WASM wheels

#### Scenario: Including worker payloads and warning cost when precache_runtime is true
- **WHEN** PWA `precache="auto"` and `precache_runtime=True` are enabled with local runtime/worker assets
- **THEN** worker-only WASM wheels and `worker_*_deps-*.zip` archives SHALL be included in the precache manifest and counted in the runtime storage size warning
