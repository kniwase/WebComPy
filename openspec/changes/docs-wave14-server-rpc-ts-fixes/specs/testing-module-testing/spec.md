# Delta for testing-module-testing

## ADDED Requirements

### Requirement: Helper fake ports and restore_signal_values verification [TEST-TESTMOD-024]

- **Traces**: `REQ-TESTMOD-024`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; importability of all 7 symbols from `webcompy_testing`, `TestRendererResult` port exposure (`transition_port`, `media_query_port`, `storage_port`)
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `FakeAsyncSchedulerPort`, `FakeCustomElementPort`, `FakeHistoryPort`, `FakeMediaQueryPort`, `FakeStoragePort`, `FakeTransitionPort`, and `restore_signal_values` import from `webcompy_testing`, and `TestRendererResult` exposes non-`None` `transition_port`, `media_query_port`, and `storage_port`.

#### Scenario: Traced requirement 024 holds

- **WHEN** the helper fake ports and `restore_signal_values` are imported from `webcompy_testing` and a component is rendered with `TestRenderer.render()`
- **THEN** every stated pass criterion SHALL hold with exact equality
