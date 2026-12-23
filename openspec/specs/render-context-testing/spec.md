# render-context-testing Specification

## Purpose

Verification specification for render contexts: each requirement traces exactly one `REQ-CTX-*` requirement to deterministic, environment-independent pass criteria, without wall-clock thresholds.

## Requirements

### Requirement: Per-request isolation verification [TEST-CTX-001]

- **Traces**: `REQ-CTX-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; concurrent SSR path isolation, sequential transfer-payload isolation with shared component generators, single browser session context
- **Pass-Criteria**: The traced behavior SHALL hold exactly: SSR and concurrent contexts have independent DI, router, head, transfer, and signal state; browser creation yields one session context; later contexts see all component generators.

#### Scenario: Traced requirement 001 holds

- **WHEN** server contexts for two paths, a browser context, and a sequential second request are created
- **THEN** state, payloads, and outputs SHALL match each context exactly with no shared mutation

### Requirement: Disposal cleanup verification [TEST-CTX-002]

- **Traces**: `REQ-CTX-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; SSR disposal of DI children/effect scopes/signal consumers and circular refs, browser run() non-auto-disposal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: SSR disposal disposes DI children, effect scopes, and signal consumers and releases circular references; browser `run()` does not auto-dispose.

#### Scenario: Traced requirement 002 holds

- **WHEN** a server context renders then disposes, and a browser context is created by `run()`
- **THEN** server cleanup SHALL be complete and the browser context SHALL remain active

### Requirement: Server HTML rendering verification [TEST-CTX-003]

- **Traces**: `REQ-CTX-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; history-mode route HTML with head and scoped CSS, identical hash-mode HTML, browser render_html WebComPyException
- **Pass-Criteria**: The traced behavior SHALL hold exactly: history HTML includes the route tree, head, and scoped CSS; hash HTML is identical per request; browser `render_html()` raises `WebComPyException`.

#### Scenario: Traced requirement 003 holds

- **WHEN** history and hash server contexts render and browser `render_html()` is called
- **THEN** HTML contents SHALL match exactly and the browser call SHALL raise `WebComPyException`

### Requirement: App immutability verification [TEST-CTX-004]

- **Traces**: `REQ-CTX-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; immutable app definitions across sequential contexts, zero rendering state prior to context creation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: configuration, root definition, and plugin classes are identical across context creations, and app construction creates no DI scope, router instance, document root, or ports.

#### Scenario: Traced requirement 004 holds

- **WHEN** an app is constructed and two contexts are created sequentially
- **THEN** definitions SHALL be identical and no rendering state SHALL exist before context creation

### Requirement: New mutable state placement verification [TEST-CTX-005]

- **Traces**: `REQ-CTX-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; ambiguous mutable framework state placed on RenderContext rather than shared on WebComPyApp
- **Pass-Criteria**: The traced behavior SHALL hold exactly: newly added ambiguous mutable framework state is stored on the render context, never shared on the app.

#### Scenario: Traced requirement 005 holds

- **WHEN** a new mutable attribute of unclear ownership is added to the framework
- **THEN** the attribute SHALL reside on the render context instance

### Requirement: Testing integration verification [TEST-CTX-006]

- **Traces**: `REQ-CTX-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; render_app_html context create-and-dispose finally cleanup, removed scope-helper ImportError, create_test_app override filtering
- **Pass-Criteria**: The traced behavior SHALL hold exactly: test helpers create and dispose a fresh context per render in `finally`; removed scope helpers are not importable; `create_test_app` filters overrides and configures server rendering.

#### Scenario: Traced requirement 006 holds

- **WHEN** `render_app_html` renders, generation fails, and removed helpers are imported
- **THEN** disposal SHALL occur in both cases and the removed imports SHALL fail

### Requirement: Signal async isolation verification [TEST-CTX-007]

- **Traces**: `REQ-CTX-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; concurrent async signal tracking/notification isolation, monotonic non-resetting epoch on disposal, host-callback fallback tracking
- **Pass-Criteria**: The traced behavior SHALL hold exactly: concurrent contexts isolate tracking and notification state, disposal destroys owned consumers without resetting epoch order, and host callbacks still track consumers.

#### Scenario: Traced requirement 007 holds

- **WHEN** two async contexts compute signals concurrently, one disposes, and a host callback fires
- **THEN** tracking SHALL remain isolated and correct in every case

### Requirement: ABC hierarchy verification [TEST-CTX-008]

- **Traces**: `REQ-CTX-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; abstract port-registration method only, inherited base/browser render_html WebComPyException, ServerRenderContext HTML override
- **Pass-Criteria**: The traced behavior SHALL hold exactly: only port registration is abstract, base rendering raises `WebComPyException`, the browser subclass inherits that behavior, and the server subclass returns HTML.

#### Scenario: Traced requirement 008 holds

- **WHEN** the class hierarchy is inspected and both subclasses render
- **THEN** abstract members, inherited error, and server HTML SHALL match exactly

### Requirement: Server configuration prerequisite verification [TEST-CTX-009]

- **Traces**: `REQ-CTX-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; configure_server_context switching app to ServerRenderContext and enabling render_html success
- **Pass-Criteria**: The traced behavior SHALL hold exactly: after `configure_server_context(app)`, context creation yields a server context and `render_html()` succeeds.

#### Scenario: Traced requirement 009 holds

- **WHEN** the server helper is called before creating and rendering a context
- **THEN** a server context SHALL be created and rendering SHALL succeed

### Requirement: Live-client binding verification [TEST-CTX-010]

- **Traces**: `REQ-CTX-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; browser True vs server/worker False is_live_client, overlapping live contexts in-order and out-of-order disposal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `BrowserRenderContext` reports `True`, `ServerRenderContext` and compute workers report `False`, and overlapping live contexts keep `is_live_client()` `True` until the last disposal.

#### Scenario: Traced requirement 010 holds

- **WHEN** browser, server, and two overlapping live contexts are created and disposed in either order
- **THEN** `is_live_client` and `is_live_client()` SHALL match at every step

### Requirement: Environment port registration verification [TEST-CTX-011]

- **Traces**: `REQ-CTX-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser vs server port provisioning across all seven ports, server cookie header forwarding, missing-override TypeError
- **Pass-Criteria**: The traced behavior SHALL hold exactly: ports resolve to browser or server implementations by context, the server cookie port receives the header, and missing registration raises `TypeError`.

#### Scenario: Traced requirement 011 holds

- **WHEN** DOM, fetch, FFI, history, host, cookie, and media-query ports are injected in both contexts and an incomplete subclass is instantiated
- **THEN** implementation types SHALL match the environment and instantiation SHALL raise `TypeError`

### Requirement: Context class selection verification [TEST-CTX-012]

- **Traces**: `REQ-CTX-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; default BrowserRenderContext selection, explicit context class override, configure_server_context replacement
- **Pass-Criteria**: The traced behavior SHALL hold exactly: no supplied class yields a browser context, a supplied class is used unchanged, and the server helper replaces the selection with the server class.

#### Scenario: Traced requirement 012 holds

- **WHEN** contexts are created with no class, with a supplied class, and after the server helper
- **THEN** context types SHALL equal browser, supplied, and server respectively

### Requirement: Disposal contract verification [TEST-CTX-013]

- **Traces**: `REQ-CTX-013`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; idempotent repeat dispose(), post-disposal state access RuntimeError, failed construction partial disposal
- **Pass-Criteria**: The traced behavior SHALL hold exactly: repeated disposal is a silent no-op, post-disposal state access raises `RuntimeError`, and failed construction leaves no active context.

#### Scenario: Traced requirement 013 holds

- **WHEN** a context is disposed twice, accessed after disposal, and construction is forced to fail
- **THEN** no error SHALL occur on repeat disposal, `RuntimeError` SHALL occur on access, and no context SHALL remain active
