# Delta for prebuild-testing

## MODIFIED Requirements

### Requirement: Prebuilt ASGI serving verification [TEST-PREBUILD-003]

- **Traces**: `REQ-PREBUILD-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `create_prebuilt_asgi_app(..., server_plugins=...)` runs plugins across all modes; pre-rendered bodies equal recorded files with zero rendering invocations, dynamic bodies carry SSR headers, resource cache headers equal the expected constants, mounts and `/_webcompy-rpc` respond while pages and assets return `404`, Emscripten responses are inline bytes, and a missing `WEBCOMPY_PREBUILT_DIR` raises.

#### Scenario: Traced requirement 003 holds

- **WHEN** controlled in-process requests cover each serving mode (with `server_plugins`), plus a missing-environment construction
- **THEN** statuses, bodies, headers, counts, and exceptions SHALL equal the expected values exactly
