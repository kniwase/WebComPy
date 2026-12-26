## ADDED Requirements

### Requirement: Clipboard port provisioning verification [TEST-PORTPROV-020]

- **Traces**: `REQ-PORTPROV-020`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; lazy factory, `BrowserRenderContext`/`ServerRenderContext`/`TestRenderer` resolution, parent-scope override
- **Pass-Criteria**: SHALL lazily supply `BrowserClipboardPort`, `ServerClipboardPort` (`noop=True`), and `FakeClipboardPort`, with explicit parent-scope override winning.

#### Scenario: Traced requirement 020 holds

- **WHEN** `CLIPBOARD_PORT_KEY` is resolved in browser, server, and test render contexts with and without a parent-scope override
- **THEN** each context SHALL lazily return its expected implementation or the explicit override
