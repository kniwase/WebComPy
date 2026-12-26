## MODIFIED Requirements

### Requirement: Helper fake ports and restore_signal_values verification [TEST-TESTMOD-024]

- **Traces**: `REQ-TESTMOD-024`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; importability of all 7 symbols from `webcompy_testing`, `TestRendererResult` port exposure, `FakeMediaQueryPort.set_query` notification and unsubscribe
- **Pass-Criteria**: SHALL hold: all 7 symbols import from `webcompy_testing`; `TestRendererResult` exposes non-`None` `transition_port`, `media_query_port`, and `storage_port`; `set_query` updates `matches()` and notifies subscribers only while subscribed.

#### Scenario: Traced requirement 024 holds

- **WHEN** the helper fake ports and `restore_signal_values` are imported, `TestRenderer.render()` runs, and `FakeMediaQueryPort.set_query` fires before and after unsubscribe
- **THEN** every stated pass criterion SHALL hold with exact equality

## ADDED Requirements

### Requirement: FakeClipboardPort verification [TEST-TESTMOD-025]

- **Traces**: `REQ-TESTMOD-025`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `FakeClipboardPort` import, `noop == False`, `written` recording, `fail_with` exception without append, `TestRendererResult.clipboard_port` provisioning
- **Pass-Criteria**: SHALL hold: `FakeClipboardPort` imports from `webcompy_testing` with `noop == False`, records `written` strings on success, raises `fail_with` without appending on failure, and is exposed on `TestRendererResult.clipboard_port`.

#### Scenario: Traced requirement 025 holds

- **WHEN** `FakeClipboardPort` is imported and exercised through `TestRenderer.render()` in success and failure modes
- **THEN** every stated pass criterion SHALL hold with exact equality
