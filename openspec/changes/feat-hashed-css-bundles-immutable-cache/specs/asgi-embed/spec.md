## MODIFIED Requirements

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

- **WHEN** a client requests a hashed framework endpoint such as `/admin/_webcompy-ui/index.<hash>.css` under the mount prefix
- **THEN** the endpoint SHALL be served with the same status and body as in standalone mode

#### Scenario: [API] Resource endpoint works under the prefix

- **WHEN** a client requests `{mount_prefix}/_webcompy-resource/{path}` for an allow-listed resource
- **THEN** the resource SHALL be served as in standalone mode
- **AND** standalone (non-embedded) resource-route behavior SHALL remain unchanged

#### Scenario: [API] Host routes unaffected

- **WHEN** the host app has its own route such as `/api/items`
- **THEN** a direct request to that route SHALL return the host response with no WebComPy handling
