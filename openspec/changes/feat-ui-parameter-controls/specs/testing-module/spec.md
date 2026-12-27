## MODIFIED Requirements

### Requirement: Testing package shall export helper fake ports and restore_signal_values [REQ-TESTMOD-024]

- **Boundary**: `api`

`webcompy_testing` SHALL export `FakeAsyncSchedulerPort`, `FakeCustomElementPort`, `FakeHistoryPort`, `FakeMediaQueryPort` (including `set_query(query: str, matches: bool)` driving `matches()` and notifying active `subscribe()` callbacks until unsubscribed), `FakeStoragePort`, `FakeTransitionPort`, and `restore_signal_values` (default-provisioned on `TestRendererResult` as `transition_port`, `media_query_port`, and `storage_port`).

#### Scenario: [API] All helper fake ports and restore_signal_values import from webcompy_testing

- **WHEN** a test imports `FakeAsyncSchedulerPort`, `FakeCustomElementPort`, `FakeHistoryPort`, `FakeMediaQueryPort`, `FakeStoragePort`, `FakeTransitionPort`, and `restore_signal_values` from `webcompy_testing` and toggles `FakeMediaQueryPort.set_query("(max-width: 640px)", True)`
- **THEN** all symbols SHALL import without error, `TestRendererResult` SHALL expose `transition_port`, `media_query_port`, and `storage_port`, and `set_query` SHALL update `matches()` and notify active subscribers until unsubscribed

## ADDED Requirements

### Requirement: Testing package shall export FakeClipboardPort and provision it on TestRendererResult [REQ-TESTMOD-025]

- **Boundary**: `api`

`webcompy_testing` SHALL export `FakeClipboardPort` (`noop: bool = False`, recording written strings in `written: list[str]`, and supporting `fail_with: Exception | None = None` which raises without appending to `written`), and `TestRendererResult` SHALL expose the default-provisioned instance as `clipboard_port`.

#### Scenario: [API] FakeClipboardPort records writes and simulates failures on TestRendererResult

- **WHEN** a component rendered with `TestRenderer.render()` injects `CLIPBOARD_PORT_KEY` and calls `write_text("abc")` against default and `fail_with=PermissionError()` instances
- **THEN** `noop` SHALL be `False`, `result.clipboard_port.written` SHALL equal `["abc"]` on success, and `write_text` SHALL raise `PermissionError` without appending to `written` when `fail_with` is set
