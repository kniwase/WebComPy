## ADDED Requirements

### Requirement: Clipboard port provisioning verification [TEST-PORTPROV-020]

- **Traces**: `REQ-PORTPROV-020`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; `CLIPBOARD_PORT_KEY` resolution in `BrowserRenderContext` and `ServerRenderContext`
- **Pass-Criteria**: SHALL hold: `BrowserRenderContext` resolves `BrowserClipboardPort` and `ServerRenderContext` resolves `ServerClipboardPort` with `noop == True`.

#### Scenario: Traced requirement 020 holds

- **WHEN** `CLIPBOARD_PORT_KEY` is injected in browser and server render contexts
- **THEN** each context SHALL return its corresponding `ClipboardPort` implementation
