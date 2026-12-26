## MODIFIED Requirements

### Requirement: MediaQueryPort ABC and browser/server user-preference implementations [REQ-PORT-039]

- **Boundary**: `contract`

`MediaQueryPort` and `MEDIA_QUERY_PORT_KEY` (`webcompy.ports`) SHALL expose `prefers_dark() -> bool`, `prefers_reduced_motion() -> bool`, `matches(query: str) -> bool`, and `subscribe(query: str, callback: Callable[[bool], None]) -> Callable[[], None]`. `BrowserMediaQueryPort` requires `"browser-main"` (`WebComPyException` else) using `window.matchMedia`; `ServerMediaQueryPort` returns `False` and a no-op unsubscribe.

#### Scenario: [Contract] Browser and server MediaQueryPort contract

- **WHEN** `MEDIA_QUERY_PORT_KEY` is resolved in browser-main vs server contexts and `matches("(max-width: 640px)")` plus `subscribe(...)` are invoked
- **THEN** `BrowserMediaQueryPort` SHALL query `window.matchMedia` and remove listeners on unsubscribe, and `ServerMediaQueryPort` SHALL return `False` for queries and a no-op unsubscribe callable

## ADDED Requirements

### Requirement: ClipboardPort ABC and browser/server clipboard implementations [REQ-PORT-040]

- **Boundary**: `contract`

`ClipboardPort` and `CLIPBOARD_PORT_KEY` SHALL be exported from `webcompy.ports`, defining `noop: bool = False` and async `write_text(text: str) -> None`. `BrowserClipboardPort` SHALL require `"browser-main"` and available `navigator.clipboard` (`WebComPyException` otherwise, e.g., insecure contexts) and call `writeText`; `ServerClipboardPort` SHALL set `noop = True` and resolve to `None` without raising.

#### Scenario: [Contract] Browser and server ClipboardPort contract

- **WHEN** `ClipboardPort` is exercised in browser-main (with and without `navigator.clipboard`), non-browser, and server contexts and `write_text("hello")` is awaited
- **THEN** `BrowserClipboardPort` SHALL raise `WebComPyException` outside `"browser-main"` or when `navigator.clipboard` is absent, and delegate to `writeText` otherwise; `ServerClipboardPort` SHALL report `noop == True` and return `None`
