## ADDED Requirements

### Requirement: FakeClipboardPort verification [TEST-TESTMOD-025]

- **Traces**: `REQ-TESTMOD-025`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `FakeClipboardPort` import, `written` recording, `fail_with` exception simulation, `TestRendererResult.clipboard_port` provisioning
- **Pass-Criteria**: SHALL hold: `FakeClipboardPort` imports from `webcompy_testing`, records `written` strings, raises `fail_with` when configured, and is exposed on `TestRendererResult.clipboard_port`.

#### Scenario: Traced requirement 025 holds

- **WHEN** `FakeClipboardPort` is imported and exercised through `TestRenderer.render()` in success and failure modes
- **THEN** every stated pass criterion SHALL hold with exact equality
