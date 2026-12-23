# Delta for prebuild

## MODIFIED Requirements

### Requirement: create_prebuilt_asgi_app SHALL serve prebuilt applications across CPython and Emscripten runtimes [REQ-PREBUILD-003]

- **Boundary**: `contract`

`create_prebuilt_asgi_app(app, prebuilt=None, *, mounts=None, static_routes=None, server_plugins=(), root_app=None, serve_assets=True, resource_port=None, resources_dir=None)` SHALL serve `public/`, resolve `prebuilt=None` from `WEBCOMPY_PREBUILT_DIR`, and keep mounts, `server_plugins`, runtime static routes, and `/_webcompy-rpc` active regardless of `serve_assets` and `ssr_enabled`.

#### Scenario: [Contract] Serving prebuilt app serves pre-rendered routes without SSR and renders dynamic routes

- **WHEN** a manifest with `prerender_mode="static"` and `ssr_enabled=true` is served with `serve_assets=True`
- **THEN** a pre-rendered path such as `/about` SHALL return `200` from `public/about/index.html` without server rendering, and a non-prerendered path such as `/users/42` SHALL run dynamic SSR including SSR-set headers and cookies
- **AND** a versioned resource request SHALL return `Cache-Control: public, max-age=31536000, immutable` only with a non-empty `v` query value, and `public, max-age=3600` otherwise

#### Scenario: [Contract] Pure API mode with serve_assets=False and ssr_enabled=False omits HTML catch-all

- **WHEN** `create_prebuilt_asgi_app(app, manifest, serve_assets=False)` serves a `prerender="all"` manifest (`ssr_enabled=false`)
- **THEN** mounts and `/_webcompy-rpc` SHALL respond normally, while `/` and framework asset paths SHALL return `404` with no asset or HTML catch-all registered

#### Scenario: [Contract] Emscripten runtime serves prebuilt assets and routes without spawning threads

- **WHEN** asset or page requests are handled while the Emscripten flag is true
- **THEN** responses SHALL be byte responses computed inline, with no file-streaming response and no thread offloading

#### Scenario: [Contract] Missing WEBCOMPY_PREBUILT_DIR fails fast when prebuilt=None

- **WHEN** `create_prebuilt_asgi_app(app)` is called with `prebuilt=None` and `WEBCOMPY_PREBUILT_DIR` is unset or empty
- **THEN** initialization SHALL raise `WebComPyException` before returning an ASGI app
