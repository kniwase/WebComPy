# server-fetch-asgi-testing Specification

## Purpose

Verification specification for `server-fetch-asgi`: each requirement traces exactly one `REQ-SFETCH-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable with CPython unit tests using constructed fetch ports and in-process ASGI apps, without network access (external clients stubbed) where the traced requirement permits.

## Requirements

### Requirement: URL classification verification [TEST-SFETCH-001]

- **Traces**: `REQ-SFETCH-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; absolute and relative self-site URLs, protocol-relative and http URLs external, default FetchPort classifies all external
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `/api/users` and `./data` SHALL classify `True`; `//api.example.com/data`, `https://api.example.com/data`, and `http://localhost:3000/api` SHALL classify `False`; default `FetchPort` SHALL classify every tested URL `False`.

#### Scenario: Traced requirement 001 holds

- **WHEN** the five URLs above and the same URLs on a default `FetchPort` are classified
- **THEN** each result SHALL equal the stated boolean with no exceptions

### Requirement: Lazy configuration verification [TEST-SFETCH-002]

- **Traces**: `REQ-SFETCH-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; first configure binds transport, second configure raises preserving state, pre-configuration fetch returns 500
- **Pass-Criteria**: The traced behavior SHALL hold exactly: first `configure` SHALL bind transport routing; second `configure` SHALL raise `WebComPyException` with the first binding unchanged; self-site fetch before `configure` SHALL return status `500`.

#### Scenario: Traced requirement 002 holds

- **WHEN** a port is fetched before `configure`, configured, then configured again, then fetched
- **THEN** the pre-configuration fetch SHALL be `500`, the second `configure` SHALL raise, and the post-configuration fetch SHALL use the first binding

### Requirement: ASGI transport routing verification [TEST-SFETCH-003]

- **Traces**: `REQ-SFETCH-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; self-site fetch and stream avoid external client, external fetch and stream invoke stub once
- **Pass-Criteria**: The traced behavior SHALL hold exactly: self-site fetch and stream SHALL return the ASGI endpoint status and bytes with zero external-client calls; external fetch and stream SHALL each invoke the stubbed external client exactly once with the given URL.

#### Scenario: Traced requirement 003 holds

- **WHEN** self-site and external fetch/stream calls are made against a stubbed external client
- **THEN** self-site results SHALL equal the endpoint responses and the stub call count SHALL equal the external calls made

### Requirement: Page-route blocking verification [TEST-SFETCH-004]

- **Traces**: `REQ-SFETCH-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; blocked route returns 500 not ok, dynamic segment-wise matching, concrete exact path matching
- **Pass-Criteria**: The traced behavior SHALL hold exactly: blocked fetch SHALL return status `500` with `ok=False`; `/users/:id` SHALL block `/users/42` and SHALL NOT block `/users/42/edit` or `/api/users`; concrete `/users/42` SHALL block exactly and `/users/999` SHALL NOT block.

#### Scenario: Traced requirement 004 holds

- **WHEN** fetches are made to `/`, `/users/42`, `/users/42/edit`, `/api/users`, and `/users/999` under pattern and concrete blocked sets
- **THEN** each status SHALL equal the stated `500` or dispatched outcome

### Requirement: base_url resolution verification [TEST-SFETCH-005]

- **Traces**: `REQ-SFETCH-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; non-embedded absolute path base_url prefix, embedded root-relative path unchanged, relative path base_url resolution, mount path prefix stripping with query preservation, root base_url passthrough
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `base_url="/myapp/"` and `embedded=False`, `/api/data` and `./api/data` SHALL dispatch to `/myapp/api/data`; with `embedded=True`, `/api/data` SHALL dispatch to `/api/data` while `./api/data` SHALL dispatch to `/myapp/api/data`; mount `/api` paths `/api/users` and `/api?foo=bar` SHALL dispatch without the prefix with query intact; with `base_url="/"` paths SHALL dispatch unchanged.

#### Scenario: Traced requirement 005 holds

- **WHEN** the fetches above are made under `embedded=False` and `embedded=True` configurations and dispatched paths recorded
- **THEN** each recorded path SHALL equal the stated path exactly

### Requirement: CLI configuration verification [TEST-SFETCH-006]

- **Traces**: `REQ-SFETCH-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; dev server app configuration, static generation app configuration, blocked paths derived from page routes
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after `create_asgi_app` and after `generate_static_site`, the port SHALL be configured with the created ASGI app and page-route blocked paths derived from `app.routes`.

#### Scenario: Traced requirement 006 holds

- **WHEN** each entry point creates its ASGI app for an app with one page route
- **THEN** a self-site API fetch SHALL succeed in-process and a page-route fetch SHALL return `500` in both cases

### Requirement: Unknown-path 404 verification [TEST-SFETCH-007]

- **Traces**: `REQ-SFETCH-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; unmatched ASGI route, 404 status response
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a self-site fetch matching no ASGI route SHALL return `status_code=404` exactly.

#### Scenario: Traced requirement 007 holds

- **WHEN** `fetch("/nonexistent")` is called against an ASGI app with no matching route
- **THEN** the response `status_code` SHALL equal `404`

### Requirement: Mount non-blocking verification [TEST-SFETCH-008]

- **Traces**: `REQ-SFETCH-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; mounted endpoint dispatch returns response, mount response recorded in transfer data, page-only blocked path derivation excludes mounts
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a mount fetch SHALL return the mounted app response and that response SHALL appear in transfer data; computed blocked paths SHALL contain no entry matching `/api/...`.

#### Scenario: Traced requirement 008 holds

- **WHEN** blocked paths are computed with page routes plus a `/api` mount and `/api/users` is fetched
- **THEN** the response SHALL equal the mounted app response and no blocked entry SHALL match `/api/...`

### Requirement: Root-app binding verification [TEST-SFETCH-009]

- **Traces**: `REQ-SFETCH-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; prebuilt root_app host binding, post-creation configure_server_context root_app binding, default internal serving app binding
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `create_prebuilt_asgi_app(..., root_app=host)` and post-`create_asgi_app()` `configure_server_context(app, root_app=host)` SHALL dispatch self-site fetches to `host` with no reconfiguration error; without `root_app`, dispatch SHALL target the internal serving app.

#### Scenario: Traced requirement 009 holds

- **WHEN** `create_prebuilt_asgi_app` and `configure_server_context` run with and without `root_app` and a self-site fetch is made
- **THEN** the responding app SHALL be `host` in the embedded cases and the internal serving app in the default case, with no reconfiguration error

### Requirement: SSR header forwarding verification [TEST-SFETCH-010]

- **Traces**: `REQ-SFETCH-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; self-site SSR credential forwarding, external request credential exclusion, caller header case-insensitive precedence, concurrent context credential isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: the ASGI handler SHALL receive the exact `Cookie` and `Authorization` values on self-site fetch; the stubbed external request SHALL receive neither; a caller-supplied same-name header SHALL win case-insensitively; a concurrent context SHALL receive neither.

#### Scenario: Traced requirement 010 holds

- **WHEN** two SSR contexts with distinct credentials perform self-site fetches plus one external fetch under the first context
- **THEN** each handler SHALL receive only its own credentials, the external stub SHALL receive neither, and explicit caller headers SHALL win
