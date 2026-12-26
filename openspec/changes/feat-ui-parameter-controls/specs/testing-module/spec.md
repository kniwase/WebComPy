## ADDED Requirements

### Requirement: Testing package shall export FakeClipboardPort and provision it on TestRendererResult [REQ-TESTMOD-025]

- **Boundary**: `api`

`webcompy_testing` SHALL export `FakeClipboardPort` (recording written strings in `written: list[str]` and supporting `fail_with: Exception | None = None`), and `TestRendererResult` SHALL expose the default-provisioned instance as `clipboard_port`.

#### Scenario: [API] FakeClipboardPort records writes and simulates failures on TestRendererResult

- **WHEN** a component rendered with `TestRenderer.render()` injects `CLIPBOARD_PORT_KEY` and calls `write_text("abc")` against default and `fail_with=PermissionError()` instances
- **THEN** `result.clipboard_port.written` SHALL equal `["abc"]` on success and `write_text` SHALL raise `PermissionError` when `fail_with` is set
