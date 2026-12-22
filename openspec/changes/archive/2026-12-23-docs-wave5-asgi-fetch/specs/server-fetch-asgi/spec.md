# Spec Delta

## ADDED Requirements

### Requirement: FetchPort shall classify URLs as self-site or external [REQ-SFETCH-001]

- **Boundary**: `contract`

`FetchPort.is_self_site_url(url)` SHALL return `False` by default for every URL. `ServerFetchPort` SHALL return `True` only for URLs starting with `/` (but not `//`) or `.`; all other URLs SHALL be external.

#### Scenario: [Contract] Absolute path is self-site

- **WHEN** `ServerFetchPort().is_self_site_url("/api/users")` is called
- **THEN** the result SHALL be `True`

#### Scenario: [Contract] Relative path is self-site

- **WHEN** `ServerFetchPort().is_self_site_url("./data")` is called
- **THEN** the result SHALL be `True`

#### Scenario: [Contract] Protocol-relative URL is external

- **WHEN** `ServerFetchPort().is_self_site_url("//api.example.com/data")` is called
- **THEN** the result SHALL be `False`

#### Scenario: [Contract] External HTTPS URL is external

- **WHEN** `ServerFetchPort().is_self_site_url("https://api.example.com/data")` is called
- **THEN** the result SHALL be `False`

#### Scenario: [Contract] External HTTP URL is external

- **WHEN** `ServerFetchPort().is_self_site_url("http://localhost:3000/api")` is called
- **THEN** the result SHALL be `False`

### Requirement: ServerFetchPort shall support lazy ASGI app configuration [REQ-SFETCH-002]

- **Boundary**: `contract`

`ServerFetchPort.configure(asgi_app, blocked_paths, base_url, mount_prefixes, embedded)` SHALL bind the port after the ASGI app exists. A second call SHALL raise `WebComPyException` without changing state. Self-site fetch before configuration SHALL return status `500`.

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

### Requirement: ServerFetchPort shall route self-site requests through ASGI transport [REQ-SFETCH-003]

- **Boundary**: `contract`

Self-site requests SHALL be dispatched in-process through `httpx.ASGITransport` wrapping the configured ASGI app, with no network connection. External requests SHALL use the external HTTP client. Streaming fetches SHALL follow the same routing.

#### Scenario: [Contract] Self-site API fetch stays in-process

- **WHEN** a component calls `fetch("/api/users")` during SSR on a configured port
- **THEN** the ASGI app SHALL handle the request with no network connection
- **AND** the `Response` SHALL contain the endpoint data

#### Scenario: [Contract] External fetch uses the network client

- **WHEN** a component calls `fetch("https://api.example.com/data")` during SSR
- **THEN** the external HTTP client SHALL issue the request over the network

#### Scenario: [Contract] Streaming fetch follows the same routing

- **WHEN** `stream_bytes("/api/stream")` is called on a configured port
- **THEN** the yielded chunks SHALL come from the ASGI app with no network connection
- **AND** streaming an external URL SHALL use the external HTTP client

### Requirement: ServerFetchPort shall block page routes during SSR [REQ-SFETCH-004]

- **Boundary**: `contract`

Page routes registered with a page component SHALL be blocked during SSR/SSG self-site fetch. A blocked fetch SHALL return status `500` with `ok=False`. Dynamic patterns SHALL match segment-wise: equal segment count, equal literal segments, `:param` segments matching any one segment.

#### Scenario: [Contract] Blocked page route returns 500

- **WHEN** `fetch("/")` is called during SSR with `"/"` in the blocked paths
- **THEN** the response SHALL have `status_code=500` and `ok=False`
- **AND** the response text SHALL indicate the path is blocked during server-side rendering
- **AND** a streaming fetch to the same path SHALL yield a `500` stream

#### Scenario: [Contract] Non-blocked API route proceeds

- **WHEN** `fetch("/api/users")` is called during SSR with `"/api/users"` not blocked
- **THEN** the ASGI app SHALL process the request
- **AND** the response SHALL contain the endpoint data

#### Scenario: [Contract] Dynamic pattern matches segment-wise

- **WHEN** the blocked set contains `"/users/:id"` and `fetch("/users/42")` is called
- **THEN** the response SHALL have `status_code=500` by segment-wise matching
- **AND** `"/users/42/edit"` and `"/api/users"` SHALL NOT match `"/users/:id"`
- **AND** `"/users/:id/posts/:postId"` SHALL block `"/users/42/posts/99"` but not `"/users/42"`

#### Scenario: [Contract] Concrete enumerated paths match exactly

- **WHEN** the blocked set is `{"/users/42", "/users/99"}` and `fetch("/users/42")` is called
- **THEN** the response SHALL have `status_code=500` by exact match
- **AND** `fetch("/users/999")` SHALL NOT be blocked and SHALL dispatch to the ASGI app

### Requirement: ServerFetchPort shall resolve self-site URLs against base_url [REQ-SFETCH-005]

- **Boundary**: `contract`

Self-site paths SHALL resolve against `base_url`: absolute paths take the `base_url` prefix, `./` paths resolve from the `base_url` root, and mount-prefix paths dispatch without the prefix. Default `base_url="/"` SHALL leave paths unchanged.

#### Scenario: [Contract] Absolute path takes the base_url prefix

- **WHEN** `base_url="/myapp/"` is configured with no matching mount and `fetch("/api/data")` is called
- **THEN** the request SHALL route to `/myapp/api/data` within the ASGI app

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

### Requirement: ServerFetchPort shall be configured from CLI entry points [REQ-SFETCH-006]

- **Boundary**: `contract`

`create_asgi_app` and `generate_static_site` SHALL call `configure` after creating the ASGI app, passing the ASGI app, page-route blocked paths, `base_url`, and mount prefixes.

#### Scenario: [Contract] Dev server configures the port

- **WHEN** `create_asgi_app(app, build_config)` creates the ASGI app
- **THEN** the `ServerFetchPort` SHALL be configured with that ASGI app
- **AND** blocked paths SHALL be derived from `app.routes` page routes

#### Scenario: [Contract] SSG configures the port

- **WHEN** `generate_static_site(app)` creates a temporary ASGI app
- **THEN** the `ServerFetchPort` SHALL be configured with the temporary ASGI app and blocked paths

### Requirement: ServerFetchPort shall return 404 for unknown self-site paths [REQ-SFETCH-007]

- **Boundary**: `contract`

A self-site request whose path matches no ASGI route SHALL return a `Response` with `status_code=404`.

#### Scenario: [Contract] Unknown self-site path returns 404

- **WHEN** a component calls `fetch("/nonexistent")` during SSR and no ASGI route matches
- **THEN** the response SHALL have `status_code=404`

### Requirement: Mount path prefixes shall not be blocked for self-site fetch [REQ-SFETCH-008]

- **Boundary**: `contract`

Blocked-path derivation SHALL include page routes only. Mount-prefix paths SHALL NOT be blocked, and self-site fetches to them SHALL dispatch in-process without the `base_url` prefix per REQ-SFETCH-005.

#### Scenario: [Contract] Mounted endpoint is fetched in-process

- **WHEN** a component fetches `/api/users` during SSR and `/api` is a mount
- **THEN** the mounted app SHALL receive the request in-process via ASGI transport
- **AND** the response SHALL be returned and recorded in the transfer cache

#### Scenario: [Contract] Mount paths never appear in blocked paths

- **WHEN** blocked paths are computed for page routes plus a `/api` mount
- **THEN** no blocked entry SHALL match `/api/...`

### Requirement: ServerFetchPort shall support binding to a root ASGI app [REQ-SFETCH-009]

- **Boundary**: `contract`

`configure_server_context(app, root_app=host)` SHALL bind self-site dispatch to `host` in embedded mode, and serving-app creation SHALL NOT reconfigure the port. Without `root_app`, dispatch SHALL use the internal serving app per REQ-SFETCH-006.

#### Scenario: [Contract] root_app binding dispatches through the host

- **WHEN** `configure_server_context(app, root_app=host)` is called with the serving app mounted into `host`
- **THEN** self-site fetches during SSR SHALL dispatch through `host` via ASGI transport
- **AND** serving-app creation SHALL NOT reconfigure the port

#### Scenario: [Contract] Default binding uses the internal serving app

- **WHEN** `configure_server_context(app)` is called without `root_app`
- **THEN** self-site fetches SHALL dispatch through the internal serving app

### Requirement: ServerFetchPort SHALL forward SSR request Cookie and Authorization headers strictly to self-site URLs [REQ-SFETCH-010]

- **Boundary**: `contract`

An SSR request's `Cookie` and `Authorization` headers SHALL be bound to that render context's fetch port clone. They SHALL attach only to self-site requests, caller headers SHALL take case-insensitive precedence, and external requests SHALL never carry them.

#### Scenario: [Contract] Self-site fetch receives SSR credentials without leaking

- **WHEN** an SSR request carries `Cookie: sid=user-1` and `Authorization: Bearer tok-1` and a component performs a self-site fetch
- **THEN** the ASGI handler SHALL receive `sid=user-1` and `Bearer tok-1`
- **AND** a concurrent SSR request SHALL NOT receive either header

#### Scenario: [Contract] External fetch never carries SSR credentials

- **WHEN** a component in the same SSR request calls `fetch("https://api.example.com/public")` without explicit auth headers
- **THEN** the outgoing request SHALL NOT carry the SSR `Cookie` or `Authorization` headers

## REMOVED Requirements

### Requirement: FetchPort shall classify URLs as self-site or external
**Reason**: Refreshed with a REQ-SFETCH identifier and contract Boundary; protocol-relative URLs are now stated as external.
**Migration**: Replaced by REQ-SFETCH-001 in the ADDED Requirements of this delta.

### Requirement: ServerFetchPort shall support lazy ASGI app configuration
**Reason**: Refreshed with the verified `configure` parameters and contract Boundary.
**Migration**: Replaced by REQ-SFETCH-002 in the ADDED Requirements of this delta.

### Requirement: ServerFetchPort shall route self-site requests through ASGI transport
**Reason**: Refreshed with a REQ-SFETCH identifier; streaming routing is now stated.
**Migration**: Replaced by REQ-SFETCH-003 in the ADDED Requirements of this delta.

### Requirement: ServerFetchPort shall block page routes during SSR
**Reason**: Compressed to the universal blocking rule; dynamic patterns are now stated as segment-wise matching.
**Migration**: Replaced by REQ-SFETCH-004 in the ADDED Requirements of this delta.

### Requirement: ServerFetchPort shall resolve self-site URLs against base_url
**Reason**: Refreshed with a REQ-SFETCH identifier; relative `./` resolution is now stated as a scenario.
**Migration**: Replaced by REQ-SFETCH-005 in the ADDED Requirements of this delta.

### Requirement: ServerFetchPort shall be configured from CLI entry points
**Reason**: Refreshed with a REQ-SFETCH identifier and contract Boundary.
**Migration**: Replaced by REQ-SFETCH-006 in the ADDED Requirements of this delta.

### Requirement: ServerFetchPort shall return 404 for unknown self-site paths
**Reason**: Refreshed with a REQ-SFETCH identifier and contract Boundary.
**Migration**: Replaced by REQ-SFETCH-007 in the ADDED Requirements of this delta.

### Requirement: Mount path prefixes shall not be blocked for self-site fetch
**Reason**: Refreshed with a REQ-SFETCH identifier and contract Boundary.
**Migration**: Replaced by REQ-SFETCH-008 in the ADDED Requirements of this delta.

### Requirement: ServerFetchPort shall support binding to a root ASGI app
**Reason**: Refreshed to the verified root-binding deferral: serving-app creation does not reconfigure a root-bound port.
**Migration**: Replaced by REQ-SFETCH-009 in the ADDED Requirements of this delta.

### Requirement: ServerFetchPort SHALL forward SSR request Cookie and Authorization headers strictly to self-site URLs
**Reason**: Refreshed with a REQ-SFETCH identifier; the private clone method name is removed.
**Migration**: Replaced by REQ-SFETCH-010 in the ADDED Requirements of this delta.
