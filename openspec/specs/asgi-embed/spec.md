# ASGI Embed

## Purpose

Enable teams to embed a WebComPy serving app into an existing host ASGI application (e.g., FastAPI) via standard mounting. Embedded deployments get SSR pages, framework asset endpoints, and self-site fetch reaching the host's own routes — the APIs an embedded admin UI exists to consume.

## Requirements

### Requirement: WebComPy serving apps shall be embeddable into host ASGI applications

The framework SHALL officially support embedding a WebComPy serving app into a host ASGI application via standard mounting (e.g. Starlette/FastAPI `Mount`/`mount`). Both build-time `create_asgi_app()` + `configure_server_context(app, root_app=host)` and prebuilt single-call `create_prebuilt_asgi_app(app, prebuilt, root_app=host)` SHALL be supported patterns. In embedded mode the host application owns the server process (`run_server()` is not used). SSR pages, framework asset endpoints, pre-rendered HTML routes, and static files SHALL be served correctly under the mount prefix.

#### Scenario: Embedded SSR page render
- **WHEN** a WebComPy app is mounted at `/admin` in a host FastAPI app and a client requests `/admin/` (or a page path under it)
- **THEN** the SSR HTML SHALL be returned with correct asset URLs under `/admin`

#### Scenario: Single-call prebuilt embedding configures fetch wiring automatically
- **WHEN** a host app mounts `create_prebuilt_asgi_app(admin_app, prebuilt, root_app=host)` under `"/admin"`
- **THEN** `ServerFetchPort` SHALL already be wired to dispatch against `host` without requiring a separate `configure_server_context()` call

#### Scenario: Framework endpoints work under the prefix
- **WHEN** a client requests `/_webcompy-assets/...` or other framework endpoints under the mount prefix
- **THEN** they SHALL be served as in standalone mode

#### Scenario: Resource endpoint works under the prefix
- **WHEN** a client requests `{mount_prefix}/_webcompy-resource/{path}` for an allow-listed resource
- **THEN** the resource SHALL be served as in standalone mode
- **AND** the standalone (non-embedded) resource-route behavior SHALL remain unchanged

#### Scenario: Host routes unaffected
- **WHEN** the host app has its own routes (e.g. `/api/items`)
- **THEN** direct requests to those routes SHALL be handled by the host exactly as if WebComPy were not mounted

### Requirement: base_url shall match the mount prefix in embedded mode

When embedded under a mount prefix, `AppConfig.base_url` SHALL be set to that prefix (e.g. `/admin/`). Generated asset URLs, router links, and self-site fetch URL resolution SHALL then align with the embedded location. The `base_url` value and the mount prefix are a required pairing: mis-matching them is a configuration error whose symptoms (asset URLs, router links, or fetch resolution pointing outside the mount) are not caught at startup.

#### Scenario: Asset URLs carry the prefix
- **WHEN** `base_url="/admin/"` and the app is mounted at `/admin`
- **THEN** URLs emitted into the HTML for scripts/assets SHALL begin with `/admin/`

#### Scenario: Client-side navigation builds prefixed history URLs
- **WHEN** an embedded history-mode app with `base_url="/admin/"` performs a client-side navigation to `/users`
- **THEN** the browser history URL SHALL be built with the prefix via `HistoryPort` URL updates (`/admin/users/`)
- **AND** guard-driven redirects SHALL likewise replace URLs under the prefix

### Requirement: Self-site fetch in embedded mode shall reach the host application

When `configure_server_context(app, root_app=host)` or `create_prebuilt_asgi_app(app, prebuilt, root_app=host)` is used, `ServerFetchPort` SHALL dispatch self-site fetches against the host ASGI application, so fetches from embedded components can reach the host's own routes (including sibling mounts and host API endpoints) in-process during SSR. Fetched responses SHALL be recorded in the hydration transfer cache as usual.

#### Scenario: Component fetches a host API during SSR
- **WHEN** an embedded component fetches `/api/items` during SSR and `/api/items` is a host route outside the WebComPy mount
- **THEN** the request SHALL be dispatched in-process through the host app via ASGI transport
- **AND** the response SHALL be returned to the component and recorded in the transfer cache

### Requirement: Blocked paths in embedded mode shall cover prefixed page routes only

In embedded mode, page-route blocking SHALL apply to WebComPy page paths under the mount prefix (e.g. `/admin/users`), preventing recursive SSR fetches. Host routes outside the mount prefix SHALL NOT be blocked.

#### Scenario: Page recursion still prevented
- **WHEN** an embedded component attempts a self-site fetch to `/admin/users` where `/users` is a WebComPy page route
- **THEN** the fetch SHALL be blocked with the standard blocked-path behavior

#### Scenario: Host API routes are not blocked
- **WHEN** an embedded component fetches `/api/items` (a host route)
- **THEN** the fetch SHALL NOT be blocked
