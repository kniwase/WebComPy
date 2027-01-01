## MODIFIED Requirements

### Requirement: Precache shall enumerate build output automatically with runtime precache opt-in [REQ-PWA-004]

- **Boundary**: `api`

`precache` SHALL be `"auto"` (default) or `"none"`; `"none"` SHALL enumerate no build output but keep a configured fallback. `precache_runtime` SHALL be opt-in, SHALL be rejected with `"none"`, and SHALL warn on size. Under `precache="auto"`, hashed `_webcompy-runtime/*.js`, `_webcompy-ui/*.css`, and `_webcompy-static/**/*.css` entries SHALL be precached in both SSG and dynamic server modes.

#### Scenario: [API] Auto precache covers build output

- **WHEN** a PWA-enabled static build completes
- **THEN** the precache list SHALL include generated pages, clean URLs, emitted assets, and scope-relative `_webcompy-runtime/<name>.<hash>.js`, `_webcompy-ui/<name>.<hash>.css`, and `_webcompy-static/<path>.<hash>.css` bundles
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
- **AND** under `precache="auto"` it SHALL still contain the 3 scope-relative `_webcompy-runtime/<name>.<hash>.js` bundles plus hashed `_webcompy-ui/*.css` and `_webcompy-static/**/*.css` entries
- **AND** no other runtime URLs SHALL appear
