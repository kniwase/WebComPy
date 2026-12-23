# Delta for server-fetch-asgi

## MODIFIED Requirements

### Requirement: ServerFetchPort shall support lazy ASGI app configuration [REQ-SFETCH-002]

- **Boundary**: `contract`

`ServerFetchPort.configure(asgi_app, blocked_paths=..., base_url=..., mount_prefixes=..., *, embedded=False)` SHALL bind the port after the ASGI app exists, accepting `embedded` as keyword-only. A second call SHALL raise `WebComPyException` without changing state. Self-site fetch before configuration SHALL return status `500`.

#### Scenario: [Contract] Configuring with an ASGI app binds both routes

- **WHEN** `configure(asgi_app, blocked_paths=["/"])` is called
- **THEN** self-site requests SHALL route through ASGI transport wrapping `asgi_app`
- **AND** external requests SHALL use the external HTTP client

#### Scenario: [Contract] Second configure call is rejected

- **WHEN** `configure()` is called a second time on the same port
- **THEN** the second call SHALL raise `WebComPyException`
- **AND** the original ASGI app and blocked paths SHALL remain in effect

#### Scenario: [Contract] Self-site fetch before configuration returns 500

- **WHEN** `fetch("/api/data")` is called before `configure()`
- **THEN** the response SHALL have `status_code=500` indicating the port is not configured

### Requirement: ServerFetchPort shall resolve self-site URLs against base_url [REQ-SFETCH-005]

- **Boundary**: `contract`

Self-site paths SHALL resolve against `base_url`: when `embedded=False`, non-mount absolute paths take the `base_url` prefix, mount-prefix paths dispatch without it, and `./` paths resolve from `base_url` root. When `embedded=True`, absolute `/` paths dispatch unchanged while `./` paths resolve from `base_url` root.

#### Scenario: [Contract] Absolute path takes the base_url prefix

- **WHEN** `base_url="/myapp/"` and `embedded=False` are configured with no matching mount and `fetch("/api/data")` is called
- **THEN** the request SHALL route to `/myapp/api/data` within the ASGI app

#### Scenario: [Contract] Embedded mode preserves root-relative absolute paths

- **WHEN** `base_url="/myapp/"` and `embedded=True` are configured and `fetch("/api/data")` is called
- **THEN** the request SHALL route to `/api/data` without adding the `base_url` prefix

#### Scenario: [Contract] Default base_url leaves paths unchanged

- **WHEN** `base_url="/"` is configured and `fetch("/api/data")` is called
- **THEN** the request SHALL route to `/api/data` within the ASGI app

#### Scenario: [Contract] Mount path dispatches without the prefix

- **WHEN** `base_url="/myapp/"` is configured, `/api` is a mount, and `fetch("/api/users")` is called
- **THEN** the request SHALL dispatch as `/api/users` to the mounted app in-process
- **AND** no `base_url` prefix SHALL be applied

#### Scenario: [Contract] Mount dispatch preserves the query string

- **WHEN** `base_url="/myapp/"` is configured, `/api` is a mount, and `fetch("/api?foo=bar")` is called
- **THEN** the request SHALL dispatch as `/api?foo=bar` with the query string preserved

#### Scenario: [Contract] Relative path resolves from the base_url root

- **WHEN** `base_url="/myapp/"` is configured and `fetch("./api/data")` is called
- **THEN** the request SHALL resolve to `/myapp/api/data` from the `base_url` root, not the current route

### Requirement: ServerFetchPort shall support binding to a root ASGI app [REQ-SFETCH-009]

- **Boundary**: `contract`

`create_prebuilt_asgi_app(..., root_app=host)` SHALL bind self-site dispatch to `host` without overwriting it, and calling `configure_server_context(app, root_app=host)` after `create_asgi_app()` SHALL bind self-site dispatch to `host` in embedded mode. Calling `configure_server_context(app)` without `root_app` SHALL use the internal serving app per REQ-SFETCH-006.

#### Scenario: [Contract] root_app binding dispatches through the host

- **WHEN** `create_prebuilt_asgi_app(..., root_app=host)` runs or `configure_server_context(app, root_app=host)` runs after `create_asgi_app()` with the app mounted into `host`
- **THEN** self-site fetches during SSR SHALL dispatch through `host` via ASGI transport without double-configuration errors

#### Scenario: [Contract] Default binding uses the internal serving app

- **WHEN** `configure_server_context(app)` is called without `root_app`
- **THEN** self-site fetches SHALL dispatch to the internal serving ASGI app
