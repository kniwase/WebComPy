# Delta for render-context

## MODIFIED Requirements

### Requirement: RenderContext shall integrate with the testing module [REQ-CTX-006]

- **Boundary**: `api`

SSR tests using `create_test_app` and `render_app_html` from `webcompy_testing` SHALL rely on render-context creation to provision ports without manual scope helpers. Removed scope helpers `create_browser_scope` and `create_server_scope` SHALL NOT be importable; `webcompy.testing` is an empty shim package with no test helpers.

#### Scenario: [API] Testing SSR with render-context isolation

- **WHEN** `create_test_app(root_component=MyRoot)` returns an app and a render context is created in a test
- **THEN** port provisioning SHALL be handled automatically according to the render context subclass
- **AND** the test SHALL NOT need to manually create DI scopes or wire ports

#### Scenario: [API] render_app_html convenience function

- **WHEN** `render_app_html(app, path="/about")` is called
- **THEN** a render context SHALL be created, HTML SHALL be generated from it, and `dispose()` SHALL be called in a `finally` block

#### Scenario: [API] Testing module scope helpers are removed

- **WHEN** importing from `webcompy_testing` or `webcompy.testing`
- **THEN** `create_browser_scope` and `create_server_scope` SHALL NOT be importable from either package
- **AND** `create_test_app` SHALL remain importable from `webcompy_testing` (while `webcompy.testing` exports nothing), filtering overrides to declared configuration fields and configuring the app for server rendering

### Requirement: RenderContext shall bind per-context live-client execution state [REQ-CTX-010]

- **Boundary**: `api`

`RenderContext.is_live_client` SHALL be read-only: `True` for `BrowserRenderContext` and `False` for `ServerRenderContext` and compute workers. The active context SHALL determine `is_live_client()`; overlapping live contexts SHALL keep it `True` while any remains undisposed, in either disposal order.

#### Scenario: [API] BrowserRenderContext activates live-client state

- **WHEN** a `BrowserRenderContext` is entered
- **THEN** `ctx.is_live_client` SHALL be `True`
- **AND** `is_live_client()` SHALL return `True` while active and revert when disposed

#### Scenario: [API] ServerRenderContext enforces non-live-client state

- **WHEN** a `ServerRenderContext` is entered while a live-client context is active
- **THEN** `ctx.is_live_client` SHALL be `False`
- **AND** `is_live_client()` SHALL return `False` inside the server context and restore the outer value on exit

#### Scenario: [API] Overlapping live-client contexts restore state on out-of-order disposal

- **WHEN** live-client contexts `A` and `B` are both entered and disposed either `B` then `A` or `A` then `B`
- **THEN** `is_live_client()` SHALL remain `True` until both are disposed and revert to the non-live baseline afterward
