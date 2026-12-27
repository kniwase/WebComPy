# app-lifecycle-testing Specification

## Purpose

Verification specification for application lifecycle requirements: each requirement traces exactly one `REQ-LIFECYCLE-*` requirement to deterministic, environment-independent pass criteria, without wall-clock thresholds.

## Requirements

### Requirement: Browser entry point verification [TEST-LIFECYCLE-001]

- **Traces**: `REQ-LIFECYCLE-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default vs custom browser mount selector, hydration on vs off, non-browser/missing-mount WebComPyException, enabled vs disabled profile data
- **Pass-Criteria**: The traced behavior SHALL hold exactly: browser mount targets, exception types, and profile-data presence match every stated case.

#### Scenario: Traced requirement 001 holds
- **WHEN** the api behavior for browser entry point is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: SSR/SSG hydration skip verification [TEST-LIFECYCLE-002]

- **Traces**: `REQ-LIFECYCLE-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; SSG and dev-server SSR full routed subtree without hydration, default vs custom mount selector id
- **Pass-Criteria**: The traced behavior SHALL hold exactly: SSR/SSG HTML contains the full routed subtree and the mount id equals the configured selector id.

#### Scenario: Traced requirement 002 holds
- **WHEN** the contract behavior for ssr ssg hydration skip is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Profiling startup clusters verification [TEST-LIFECYCLE-003]

- **Traces**: `REQ-LIFECYCLE-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; enabled custom-elements and lazy-preload cluster recording, first-occurrence retention, disabled empty profile
- **Pass-Criteria**: The traced behavior SHALL hold exactly: bulk and lazy-preload phases record when enabled, first occurrence wins, disabled records nothing.

#### Scenario: Traced requirement 003 holds
- **WHEN** the api behavior for profiling startup clusters is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Per-request render context verification [TEST-LIFECYCLE-004]

- **Traces**: `REQ-LIFECYCLE-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; per-request fresh server RenderContext with disposal, single long-lived browser RenderContext
- **Pass-Criteria**: The traced behavior SHALL hold exactly: server requests use distinct fresh contexts with disposal per render; a browser run uses one context.

#### Scenario: Traced requirement 004 holds
- **WHEN** the contract behavior for per-request render context is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Module-level server entry point verification [TEST-LIFECYCLE-005]

- **Traces**: `REQ-LIFECYCLE-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; prod vs dev ASGI factory with custom port, run_server explicit vs omitted-app config discovery
- **Pass-Criteria**: The traced behavior SHALL hold exactly: ASGI factory requires app and build config; dev mode and custom port apply; omitted app discovers via the single config module.

#### Scenario: Traced requirement 005 holds
- **WHEN** the api behavior for module-level server entry point is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Module-level SSG entry point verification [TEST-LIFECYCLE-006]

- **Traces**: `REQ-LIFECYCLE-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; per-route SSG HTML and wheel emission, custom relative out dir, omitted-app CLI config discovery
- **Pass-Criteria**: The traced behavior SHALL hold exactly: output has per-route HTML and wheel, honors a custom out dir, and omitted app discovers via the single config module.

#### Scenario: Traced requirement 006 holds
- **WHEN** the api behavior for module-level ssg entry point is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: WebComPyApp forwarding verification [TEST-LIFECYCLE-007]

- **Traces**: `REQ-LIFECYCLE-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; active-context vs no-context forwarded properties, removed `app.style` and `app.scoped_styles` `AttributeError`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: forwarded values match the active context, fallbacks match config, and accessing removed `app.style` or `app.scoped_styles` raises `AttributeError`.

#### Scenario: Traced requirement 007 holds

- **WHEN** the api behavior for webcompyapp forwarding is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Pending-task drain before disposal verification [TEST-LIFECYCLE-008]

- **Traces**: `REQ-LIFECYCLE-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; server HTML generation task drain before disposal, ASGI handler task drain before disposal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: scheduled tasks complete before disposal in HTML generation and ASGI handling, with none pending after.

#### Scenario: Traced requirement 008 holds
- **WHEN** the contract behavior for pending-task drain before disposal is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Environment-guarded hydration verification [TEST-LIFECYCLE-009]

- **Traces**: `REQ-LIFECYCLE-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; non-live render skipping adoption, live-client render adopting, dynamic live-state toggle
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a non-live render adopts nothing, a live render adopts, and toggling live state changes the outcome in place.

#### Scenario: Traced requirement 009 holds
- **WHEN** the contract behavior for environment-guarded hydration is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Custom-element registration before hydration verification [TEST-LIFECYCLE-010]

- **Traces**: `REQ-LIFECYCLE-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; named custom-element pre-hydration registration, empty component-store skip, server render zero registry access
- **Pass-Criteria**: The traced behavior SHALL hold exactly: named definitions register before adoption, empty component-store startup skips custom-element registration without failing, and server render uses no browser registry.

#### Scenario: Traced requirement 010 holds

- **WHEN** the contract behavior for custom-element registration before hydration is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Custom elements before first creation verification [TEST-LIFECYCLE-011]

- **Traces**: `REQ-LIFECYCLE-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; lazy named component pre-creation registration, conflicting definition WebComPyComponentException abort
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a lazy named component registers before creation or adoption; an incompatible definition raises the component exception.

#### Scenario: Traced requirement 011 holds
- **WHEN** the contract behavior for custom elements before first creation is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality
