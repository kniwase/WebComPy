## MODIFIED Requirements

### Requirement: MediaQueryPort verification [TEST-PORT-039]

- **Traces**: `REQ-PORT-039`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser-main guard, server `False`/no-op, `prefers_dark`/`prefers_reduced_motion`/`matches`, `subscribe` teardown
- **Pass-Criteria**: SHALL export from `webcompy.ports`, guard `"browser-main"`, delegate `matchMedia` and remove listeners on unsubscribe, and return `False`/no-op on server.

#### Scenario: Traced requirement 039 holds

- **WHEN** `MediaQueryPort` exports, browser environment guard, `matches()`, `subscribe()` teardown, and `ServerMediaQueryPort` queries are exercised
- **THEN** every stated pass criterion SHALL hold with exact equality

## ADDED Requirements

### Requirement: ClipboardPort verification [TEST-PORT-040]

- **Traces**: `REQ-PORT-040`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; exports, `"browser-main"` / missing `navigator.clipboard` `WebComPyException`, server `noop=True`
- **Pass-Criteria**: SHALL import from `webcompy.ports`, raise `WebComPyException` outside `"browser-main"` or without `navigator.clipboard`, and return `None` (`noop=True`) on server.

#### Scenario: Traced requirement 040 holds

- **WHEN** `ClipboardPort` exports, browser environment and missing-clipboard guards, and `ServerClipboardPort.write_text` are exercised
- **THEN** every stated pass criterion SHALL hold with exact equality
