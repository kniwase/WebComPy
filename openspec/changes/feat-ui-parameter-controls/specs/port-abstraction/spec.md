## ADDED Requirements

### Requirement: ClipboardPort ABC and browser/server clipboard implementations [REQ-PORT-040]

- **Boundary**: `contract`

`ClipboardPort` and `CLIPBOARD_PORT_KEY` SHALL be exported from `webcompy.ports`, defining `noop: bool = False` and async `write_text(text: str) -> None`. `BrowserClipboardPort` SHALL require `"browser-main"` (`WebComPyException` otherwise) and call `navigator.clipboard.writeText`; `ServerClipboardPort` SHALL set `noop = True` and resolve as a no-op without raising.

#### Scenario: [Contract] Browser and server ClipboardPort contract

- **WHEN** `ClipboardPort` is instantiated in browser-main vs non-browser vs server contexts and `write_text("hello")` is awaited
- **THEN** `BrowserClipboardPort` SHALL require `"browser-main"` (`WebComPyException` otherwise) and delegate to `navigator.clipboard.writeText`, while `ServerClipboardPort` SHALL report `noop == True` and return `None` without error
