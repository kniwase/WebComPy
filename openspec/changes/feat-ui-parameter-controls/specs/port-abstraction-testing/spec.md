## ADDED Requirements

### Requirement: ClipboardPort verification [TEST-PORT-040]

- **Traces**: `REQ-PORT-040`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `webcompy.ports` exports, `BrowserClipboardPort` `"browser-main"` guard, `ServerClipboardPort` `noop=True` no-op
- **Pass-Criteria**: SHALL hold: `ClipboardPort` and `CLIPBOARD_PORT_KEY` import from `webcompy.ports`; `BrowserClipboardPort()` raises `WebComPyException` outside `"browser-main"`; `ServerClipboardPort().noop` is `True` and `write_text` resolves to `None`.

#### Scenario: Traced requirement 040 holds

- **WHEN** `ClipboardPort` exports, browser environment guard, and `ServerClipboardPort.write_text` are exercised
- **THEN** every stated pass criterion SHALL hold with exact equality
