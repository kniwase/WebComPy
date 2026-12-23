# Delta for pwa

## MODIFIED Requirements

### Requirement: Registration shall be injected with the correct scope and dev mode shall stay safe [REQ-PWA-008]

- **Boundary**: `api`

When `PWAConfig(enabled=True)` is configured, rendered pages SHALL carry registration for `sw.js` scoped to `base_url` and a `manifest.webmanifest` link. With default `PWAConfig(enabled=False)` (default dev-server configuration), no worker SHALL be generated or registered (`v0.0.20` applies no separate dev-mode override when `enabled=True` is explicitly configured).

#### Scenario: [API] Registration respects base URL

- **WHEN** a PWA-enabled app is served under a base URL prefix
- **THEN** the registration entry SHALL name `sw.js` under that prefix with scope equal to the base URL

#### Scenario: [API] Dev mode does not register a worker

- **WHEN** the dev server runs with default `PWAConfig` settings (`enabled=False`)
- **THEN** no worker SHALL be generated or registered
