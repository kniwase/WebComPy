## ADDED Requirements

### Requirement: CLIPBOARD_PORT_KEY shall provision across BrowserRenderContext and ServerRenderContext [REQ-PORTPROV-020]

- **Boundary**: `contract`

`CLIPBOARD_PORT_KEY` SHALL be provisioned via lazy callable factory in `BrowserRenderContext` (`BrowserClipboardPort`) and `ServerRenderContext` (`ServerClipboardPort`, `noop=True`) when no parent scope provides the key, and `TestRenderer` SHALL supply `FakeClipboardPort` as the fallback so UI components inject clipboard access via DI without importing browser globals.

#### Scenario: [Contract] Clipboard port resolves in browser, server, and test contexts

- **WHEN** `CLIPBOARD_PORT_KEY` is resolved from `BrowserRenderContext`, `ServerRenderContext`, and `TestRenderer` without an explicit override
- **THEN** they SHALL lazily provide `BrowserClipboardPort`, `ServerClipboardPort` (`noop == True`), and `FakeClipboardPort` respectively, while an explicit parent-scope override SHALL win
