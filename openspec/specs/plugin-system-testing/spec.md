# plugin-system-testing Specification

## Purpose

Verification specification for plugin-system requirements: each requirement traces exactly one `REQ-PLUGIN-*` requirement to deterministic, environment-independent pass criteria, without wall-clock thresholds.

## Requirements

### Requirement: WebComPyPlugin base class verification [TEST-PLUGIN-001]

- **Traces**: `REQ-PLUGIN-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default name/version/empty hooks, declaration-order script collection, per-context provider registration vs init_all exclusion
- **Pass-Criteria**: The traced behavior SHALL hold exactly: defaults are `name=""` and `version="0.1.0"`, default contributions are empty, scripts aggregate in declaration order, and providers register per render context rather than during `init_all()`.

#### Scenario: Traced requirement 001 holds
- **WHEN** the api behavior for the WebComPyPlugin base class is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: PluginManager discovery verification [TEST-PLUGIN-002]

- **Traces**: `REQ-PLUGIN-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; ordered valid module:Class discovery, malformed/non-subclass WebComPyPluginException, ordered init_all without providers, empty plugins no-op
- **Pass-Criteria**: The traced behavior SHALL hold exactly: valid paths import and validate in order, malformed and non-subclass paths raise `WebComPyPluginException`, `init_all()` instantiates in order without registering providers, and an empty list yields no plugins and `scripts == []`.

#### Scenario: Traced requirement 002 holds
- **WHEN** the api behavior for PluginManager discovery is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Plugin bootstrap integration verification [TEST-PLUGIN-003]

- **Traces**: `REQ-PLUGIN-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; pre-context app construction discovery/init_all, pre_paint/in_head/body script routing, pre-paint head slot ordering before stylesheets
- **Pass-Criteria**: The traced behavior SHALL hold exactly: construction with non-empty plugins runs discovery and `init_all()` before any render context, script routing matches the `pre_paint`/`in_head` flags, and pre-paint scripts appear after dynamic styles and before stylesheet links.

#### Scenario: Traced requirement 003 holds
- **WHEN** the contract behavior for plugin bootstrap integration is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: on_app_ready hook verification [TEST-PLUGIN-004]

- **Traces**: `REQ-PLUGIN-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; browser run() ordered on_app_ready(ctx) before first render, browser ctx.di_scope resolution
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `app.run()` under Direct Pyodide calls `on_app_ready(ctx)` once per instance in declaration order with the active render context before the first render, and `ctx.di_scope` resolves browser values.

#### Scenario: Traced requirement 004 holds
- **WHEN** the api behavior for the on_app_ready hook is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Per-request initialization verification [TEST-PLUGIN-005]

- **Traces**: `REQ-PLUGIN-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; per-request on_render_context_init(ctx) execution, cross-request DI provider isolation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `on_render_context_init(ctx)` runs during every context creation, and values provided in one server request context are absent from every other request context.

#### Scenario: Traced requirement 005 holds
- **WHEN** the contract behavior for per-request initialization is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Public exports verification [TEST-PLUGIN-006]

- **Traces**: `REQ-PLUGIN-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; webcompy.plugin exports (PluginManager/WebComPyPlugin/WebComPyPluginException), webcompy.app identical class re-exports
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `PluginManager`, `WebComPyPlugin`, and `WebComPyPluginException` import from `webcompy.plugin`, and `PluginManager` and `WebComPyPlugin` import from `webcompy.app` as the same class objects.

#### Scenario: Traced requirement 006 holds
- **WHEN** the api behavior for public exports is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Fetch and RPC middleware declaration verification [TEST-PLUGIN-007]

- **Traces**: `REQ-PLUGIN-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; inert default middleware hooks with providers intact, ordered fetch and RPC middleware append after providers
- **Pass-Criteria**: The traced behavior SHALL hold exactly: default hooks register nothing, declared middlewares append to the fetch and RPC registries in plugin declaration order after providers, and providers remain provided.

#### Scenario: Traced requirement 007 holds
- **WHEN** the contract behavior for fetch and RPC middleware declaration is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: ServerPlugin lifespan verification [TEST-PLUGIN-008]

- **Traces**: `REQ-PLUGIN-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; ordered ServerPlugin startup on server_scope, reverse shutdown before disposal, startup-failure rollback, FastAPI host lifespan nesting
- **Pass-Criteria**: The traced behavior SHALL hold exactly: startup runs in declaration order on one `server_scope`, shutdown runs in reverse order before disposal, a startup failure awaits shutdown of started plugins and disposes `server_scope` before propagating, and the FastAPI host lifespan nests inside the plugin lifespan.

#### Scenario: Traced requirement 008 holds
- **WHEN** the contract behavior for the ServerPlugin lifespan is exercised through the public API
- **THEN** every stated pass criterion SHALL hold with exact value equality
