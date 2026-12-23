# Delta for server-fetch-asgi-testing

## MODIFIED Requirements

### Requirement: base_url resolution verification [TEST-SFETCH-005]

- **Traces**: `REQ-SFETCH-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `base_url="/myapp/"` and `embedded=False`, `/api/data` and `./api/data` SHALL dispatch to `/myapp/api/data`; with `embedded=True`, `/api/data` SHALL dispatch to `/api/data` while `./api/data` SHALL dispatch to `/myapp/api/data`; mount `/api` paths `/api/users` and `/api?foo=bar` SHALL dispatch without the prefix with query intact; with `base_url="/"` paths SHALL dispatch unchanged.

#### Scenario: Traced requirement 005 holds

- **WHEN** the fetches above are made under `embedded=False` and `embedded=True` configurations and dispatched paths recorded
- **THEN** each recorded path SHALL equal the stated path exactly

### Requirement: Root-app binding verification [TEST-SFETCH-009]

- **Traces**: `REQ-SFETCH-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `create_prebuilt_asgi_app(..., root_app=host)` and post-`create_asgi_app()` `configure_server_context(app, root_app=host)` SHALL dispatch self-site fetches to `host` with no reconfiguration error; without `root_app`, dispatch SHALL target the internal serving app.

#### Scenario: Traced requirement 009 holds

- **WHEN** `create_prebuilt_asgi_app` and `configure_server_context` run with and without `root_app` and a self-site fetch is made
- **THEN** the responding app SHALL be `host` in the embedded cases and the internal serving app in the default case, with no reconfiguration error
