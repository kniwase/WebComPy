# Spec Delta

## ADDED Requirements

### Requirement: WebComPy serving apps shall be embeddable into host ASGI applications [REQ-ASGI-001]

- **Boundary**: `api`

A WebComPy serving app SHALL be mountable in a host ASGI application (for example via `Mount`), serving SSR pages, framework assets, pre-rendered HTML, and static files under the mount prefix. Both `create_asgi_app()` plus `configure_server_context(app, root_app=host)` and `create_prebuilt_asgi_app(app, prebuilt, root_app=host)` SHALL be supported; the host SHALL own the server process.

#### Scenario: [API] Embedded SSR page render

- **WHEN** a WebComPy app is mounted at `/admin` in a host FastAPI app and a client requests `/admin/` or a page path under it
- **THEN** SSR HTML SHALL be returned with status `200` and asset URLs beginning with `/admin/`

#### Scenario: [API] Single-call prebuilt embedding configures fetch wiring automatically

- **WHEN** a host app mounts `create_prebuilt_asgi_app(admin_app, prebuilt, root_app=host)` under `/admin`
- **THEN** self-site fetch SHALL dispatch against `host` without a separate `configure_server_context()` call

#### Scenario: [API] Framework endpoints work under the prefix

- **WHEN** a client requests a framework endpoint such as `/admin/_webcompy-ui/index.css` under the mount prefix
- **THEN** the endpoint SHALL be served with the same status and body as in standalone mode

#### Scenario: [API] Resource endpoint works under the prefix

- **WHEN** a client requests `{mount_prefix}/_webcompy-resource/{path}` for an allow-listed resource
- **THEN** the resource SHALL be served as in standalone mode
- **AND** standalone (non-embedded) resource-route behavior SHALL remain unchanged

#### Scenario: [API] Host routes unaffected

- **WHEN** the host app has its own route such as `/api/items`
- **THEN** a direct request to that route SHALL return the host response with no WebComPy handling

### Requirement: base_url shall match the mount prefix in embedded mode [REQ-ASGI-002]

- **Boundary**: `api`

When embedded under a mount prefix, `WebComPyAppConfig.base_url` SHALL equal that prefix (for example `/admin/`). Generated asset URLs, router links, and self-site fetch resolution SHALL then align with the embedded location. A mismatch SHALL NOT be reported at startup.

#### Scenario: [API] Asset URLs carry the prefix

- **WHEN** `base_url="/admin/"` and the app is mounted at `/admin`
- **THEN** URLs emitted into the HTML for scripts and assets SHALL begin with `/admin/`

#### Scenario: [API] Client-side navigation builds prefixed history URLs

- **WHEN** an embedded history-mode app with `base_url="/admin/"` performs a client-side navigation to `/users`
- **THEN** the browser history URL SHALL be built with the prefix as `/admin/users/`
- **AND** guard-driven redirects SHALL likewise replace URLs under the prefix

### Requirement: Self-site fetch in embedded mode shall reach the host application [REQ-ASGI-003]

- **Boundary**: `contract`

When `root_app` is set through `configure_server_context(app, root_app=host)` or `create_prebuilt_asgi_app(app, prebuilt, root_app=host)`, self-site fetches during SSR SHALL dispatch in-process through the host ASGI application. Host routes and sibling mounts SHALL be reachable, and textual responses SHALL be recorded in the hydration transfer cache.

#### Scenario: [Contract] Component fetches a host API during SSR

- **WHEN** an embedded component fetches `/api/items` during SSR and `/api/items` is a host route outside the WebComPy mount
- **THEN** the request SHALL be dispatched in-process through the host app via ASGI transport
- **AND** the host response SHALL be returned to the component and recorded in the transfer cache

### Requirement: Blocked paths in embedded mode shall cover prefixed page routes only [REQ-ASGI-004]

- **Boundary**: `contract`

In embedded mode, page-route blocking SHALL apply only to WebComPy page paths under the mount prefix (for example `/admin/users`). Host routes outside the prefix SHALL NOT be blocked, so SSR fetches to host APIs proceed while fetches to embedded page paths return a blocked error without dispatch.

#### Scenario: [Contract] Page recursion still prevented

- **WHEN** an embedded component attempts a self-site fetch to `/admin/users` where `/users` is a WebComPy page route
- **THEN** the fetch SHALL return a blocked-path error without dispatching to the host application

#### Scenario: [Contract] Host API routes are not blocked

- **WHEN** an embedded component fetches `/api/items`, a host route
- **THEN** the fetch SHALL NOT be blocked and SHALL dispatch to the host application

## REMOVED Requirements

### Requirement: WebComPy serving apps shall be embeddable into host ASGI applications
**Reason**: Refreshed with a REQ-ASGI identifier, a single `api` Boundary, and a body under 400 characters; endpoint and outcome wording made observable.
**Migration**: Replaced by REQ-ASGI-001 in the ADDED Requirements of this delta.

### Requirement: base_url shall match the mount prefix in embedded mode
**Reason**: Refreshed with a REQ-ASGI identifier, a single `api` Boundary, the verified public config class name, and `HistoryPort` call-chain detail removed from the scenario.
**Migration**: Replaced by REQ-ASGI-002 in the ADDED Requirements of this delta.

### Requirement: Self-site fetch in embedded mode shall reach the host application
**Reason**: Refreshed with a REQ-ASGI identifier, a single `contract` Boundary, and the transfer-cache recording rule stated without private port internals.
**Migration**: Replaced by REQ-ASGI-003 in the ADDED Requirements of this delta.

### Requirement: Blocked paths in embedded mode shall cover prefixed page routes only
**Reason**: Refreshed with a REQ-ASGI identifier, a single `contract` Boundary, and the blocked outcome stated as an observable error response without dispatch.
**Migration**: Replaced by REQ-ASGI-004 in the ADDED Requirements of this delta.
