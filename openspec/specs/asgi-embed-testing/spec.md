# asgi-embed-testing Specification

## Purpose

Verification specification for `asgi-embed`: each requirement traces exactly one `REQ-ASGI-*` requirement to deterministic, environment-independent pass criteria at tier-1, exercisable in CPython by mounting the WebComPy ASGI app into a host Starlette app and driving it in-process, without a browser or network access.

## Requirements

### Requirement: embedding verification [TEST-ASGI-001]
- **Traces**: `REQ-ASGI-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; embedded SSR page render under mount prefix, build-time and prebuilt single-call mount forms, framework and allow-listed resource endpoint parity, host route passthrough
- **Pass-Criteria**: The traced behavior SHALL hold exactly: GET `/admin/` returns SSR HTML with status `200`; prebuilt single-call `root_app` dispatches self-site fetch to the host with no separate `configure_server_context()` call; framework and allow-listed `_webcompy-resource` requests under `/admin` match standalone status and body; GET `/api/items` returns the host response unchanged.

#### Scenario: Traced requirement 001 holds
- **WHEN** the WebComPy ASGI app is mounted at `/admin` in a host Starlette app in build-time form and in prebuilt single-call form, and page, framework, resource, and host routes are requested in-process
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: base_url alignment verification [TEST-ASGI-002]
- **Traces**: `REQ-ASGI-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; aligned base_url asset URL prefix, history-mode navigation under mount prefix, mismatched base_url startup tolerance
- **Pass-Criteria**: The traced behavior SHALL hold exactly: with `base_url="/admin/"` mounted at `/admin`, every script and asset URL in the SSR HTML begins with `/admin/`; history-mode navigation to `/users` sets the history URL to `/admin/users/`; mounting with a mismatched `base_url` completes startup without raising an error.

#### Scenario: Traced requirement 002 holds
- **WHEN** the app is mounted at `/admin` with aligned and with mismatched `base_url` values, SSR HTML URLs are read, and a history-mode navigation to `/users` runs against a fake history port
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: host fetch dispatch verification [TEST-ASGI-003]
- **Traces**: `REQ-ASGI-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; in-process host API dispatch, hydration transfer cache entry for host response
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an embedded SSR component fetch of `GET /api/items` returns the host handler status and body through in-process dispatch, and the response appears in the hydration transfer data under the `/api/items` key.

#### Scenario: Traced requirement 003 holds
- **WHEN** an embedded component fetches `/api/items` during SSR with `root_app` set to the host app
- **THEN** the returned status and body SHALL equal the host handler values exactly and the transfer data SHALL contain the `/api/items` entry

### Requirement: prefixed blocking verification [TEST-ASGI-004]
- **Traces**: `REQ-ASGI-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; prefixed page-route block with zero host dispatch, host API route dispatch allowed
- **Pass-Criteria**: The traced behavior SHALL hold exactly: an embedded SSR fetch of `/admin/users` for a page route returns the blocked-path error response and the host handler is not invoked for that path; an embedded SSR fetch of `/api/items` is dispatched to the host handler.

#### Scenario: Traced requirement 004 holds
- **WHEN** an embedded component fetches `/admin/users` (a page route) and `/api/items` (a host route) during SSR
- **THEN** the page fetch SHALL return the blocked-path error with zero host handler invocations for that path, and the host fetch SHALL reach the host handler exactly once
