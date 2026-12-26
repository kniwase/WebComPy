## ADDED Requirements

### Requirement: CLIPBOARD_PORT_KEY shall provision across BrowserRenderContext and ServerRenderContext [REQ-PORTPROV-020]

- **Boundary**: `contract`

`CLIPBOARD_PORT_KEY` SHALL be provisioned in `BrowserRenderContext` with `BrowserClipboardPort` and in `ServerRenderContext` with `ServerClipboardPort`, allowing UI components to inject clipboard access via DI without importing browser globals.

#### Scenario: [Contract] Clipboard port resolves in browser and server contexts

- **WHEN** `CLIPBOARD_PORT_KEY` is resolved from `BrowserRenderContext` and `ServerRenderContext`
- **THEN** `BrowserRenderContext` SHALL provide `BrowserClipboardPort` and `ServerRenderContext` SHALL provide `ServerClipboardPort` with `noop == True`
