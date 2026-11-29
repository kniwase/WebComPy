# Spec Delta

## ADDED Requirements

### Requirement: generate_static_site() shall export registered virtual static routes into dist

When `WebComPyBuildConfig.static_routes` defines virtual static routes, `generate_static_site()` SHALL fetch each registered route path via `httpx.AsyncClient(transport=ASGITransport(app=serving.asgi))` and write the raw response bytes to `dist/<path>` before PWA precache enumeration. `WebComPyServerConfig.mounts` SHALL remain non-exported.

#### Scenario: SSG exports virtual static routes to dist

- **WHEN** `generate_static_site()` runs for an application configuring `static_routes` (such as `/llms.txt` and `/documents/basic/components.md`)
- **THEN** each route SHALL be fetched through `httpx.ASGITransport` and written verbatim to `dist/<path>`
- **AND** configured `WebComPyServerConfig.mounts` SHALL continue not to be exported as static files

#### Scenario: PWA precache includes exported virtual static routes

- **WHEN** `build_config.pwa.enabled` is `True` and `static_routes` exports files into `dist/`
- **THEN** virtual static route export SHALL complete before `precache_entries_for_artifacts()` enumerates `dist_dir`
