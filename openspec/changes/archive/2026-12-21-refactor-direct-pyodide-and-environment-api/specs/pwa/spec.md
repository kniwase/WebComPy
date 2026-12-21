# Delta Specification: pwa

## MODIFIED Requirements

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
