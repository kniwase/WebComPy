## MODIFIED Requirements

### Requirement: embedding verification [TEST-ASGI-001]

- **Traces**: `REQ-ASGI-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; embedded SSR page render under mount prefix, build-time and prebuilt single-call mount forms, hashed framework and allow-listed resource endpoint parity, host route passthrough
- **Pass-Criteria**: SHALL hold: GET `/admin/` returns SSR HTML with status `200`; prebuilt single-call `root_app` dispatches self-site fetch to the host with no separate `configure_server_context()` call.

#### Scenario: Traced requirement 001 holds

- **WHEN** the WebComPy ASGI app is mounted at `/admin` in a host Starlette app in build-time form and in prebuilt single-call form, and page, hashed framework UI CSS, resource, and host routes are requested in-process
- **THEN** every stated pass criterion SHALL hold with exact value equality
- **AND** Hashed framework and allow-listed `_webcompy-resource` requests under `/admin` match standalone status and body; GET `/api/items` returns the host response unchanged.
