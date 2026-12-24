## MODIFIED Requirements

### Requirement: RenderContext shall integrate with the testing module [REQ-CTX-006]

- **Boundary**: `api`

SSR tests using `create_test_app` and `render_app_html` from `webcompy_testing` SHALL rely on render-context creation to provision ports without manual scope helpers. Removed scope helpers `create_browser_scope` and `create_server_scope` SHALL NOT be importable, and the removed legacy `webcompy.testing` namespace SHALL raise `ImportError`.

#### Scenario: [API] Testing SSR with render-context isolation

- **WHEN** `create_test_app(root_component=MyRoot)` returns an app and a render context is created in a test
- **THEN** port provisioning SHALL be handled automatically according to the render context subclass
- **AND** the test SHALL NOT need to manually create DI scopes or wire ports

#### Scenario: [API] render_app_html convenience function

- **WHEN** `render_app_html(app, path="/about")` is called
- **THEN** a render context SHALL be created, HTML SHALL be generated from it, and `dispose()` SHALL be called in a `finally` block

#### Scenario: [API] Testing module scope helpers are removed

- **WHEN** importing removed scope helpers from `webcompy_testing` or importing `webcompy.testing`
- **THEN** `create_browser_scope`, `create_server_scope`, and `webcompy.testing` SHALL raise `ImportError`
- **AND** `create_test_app` SHALL remain importable from `webcompy_testing`, filtering overrides to declared configuration fields and configuring the app for server rendering
