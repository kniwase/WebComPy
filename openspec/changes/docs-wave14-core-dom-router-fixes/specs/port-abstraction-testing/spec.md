# Delta for port-abstraction-testing

## MODIFIED Requirements

### Requirement: browser port implementations verification [TEST-PORT-002]

- **Traces**: `REQ-PORT-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: contract
- **Pass-Criteria**: The traced behavior SHALL hold exactly: in `"browser-main"`, element and text creation return native nodes, FFI `create_proxy` is invoked, history `value` reads the normalized location, and teardown/finalization of `BrowserHistoryPort` removes the `popstate` listener and destroys its proxy.

#### Scenario: Traced requirement 002 holds

- **WHEN** the browser DOM, FFI, and history ports run in `"browser-main"` and the history port is then finalized or torn down
- **THEN** every stated pass criterion SHALL hold with exact node kinds, call records, path value, and listener removal

### Requirement: DOMEvent protocol location verification [TEST-PORT-012]

- **Traces**: `REQ-PORT-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: api
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `DOMEvent` is importable from `webcompy.elements` exposing all listed members, and importing `DOMEvent` from `webcompy.ports` raises `ImportError`.

#### Scenario: Traced requirement 012 holds

- **WHEN** `DOMEvent` import is executed from `webcompy.elements` and attempted from `webcompy.ports`
- **THEN** `webcompy.elements.DOMEvent` SHALL expose all listed members and `from webcompy.ports import DOMEvent` SHALL raise `ImportError`

## ADDED Requirements

### Requirement: TransitionPort verification [TEST-PORT-038]

- **Traces**: `REQ-PORT-038`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser-main vs non-browser guard, server enabled=False no-op, async resolve_computed_style delegation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `TransitionPort` and `TRANSITION_PORT_KEY` import from `webcompy.ports`; `BrowserTransitionPort()` raises `WebComPyException` outside `"browser-main"`; `ServerTransitionPort.enabled` is `False` with empty `get_property_value` and `resolve_computed_style` delegation matching `get_computed_style`.

#### Scenario: Traced requirement 038 holds

- **WHEN** `TransitionPort` exports, browser environment guard, and `ServerTransitionPort` methods are exercised
- **THEN** every stated pass criterion SHALL hold with exact equality

### Requirement: MediaQueryPort verification [TEST-PORT-039]

- **Traces**: `REQ-PORT-039`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; browser-main vs non-browser guard, server False defaults, dark/reduced-motion matchMedia reads
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `MediaQueryPort` and `MEDIA_QUERY_PORT_KEY` import from `webcompy.ports`; `BrowserMediaQueryPort()` raises `WebComPyException` outside `"browser-main"`, and queries `(prefers-color-scheme: dark)` / `(prefers-reduced-motion: reduce)` against `window.matchMedia`; `ServerMediaQueryPort.prefers_dark()` and `prefers_reduced_motion()` both return `False`.

#### Scenario: Traced requirement 039 holds

- **WHEN** `MediaQueryPort` exports, browser environment guard, and `ServerMediaQueryPort` queries are exercised
- **THEN** every stated pass criterion SHALL hold with exact equality
