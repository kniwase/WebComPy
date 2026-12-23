# Delta for port-abstraction

## REMOVED Requirements

### Requirement: Browser port implementations exist [REQ-PORT-002]
**Reason**: Pinned internal `__del__` finalizer mechanism in a behavior spec; replaced with observable cleanup contract.
**Migration**: Replaced by `Direct Pyodide browser port implementations satisfy core port ABCs [REQ-PORT-002]`.

### Requirement: DOMEvent Protocol shall be defined with the port DOM types [REQ-PORT-012]
**Reason**: Falsely stated `DOMEvent` is importable from `webcompy.ports`; `DOMEvent` is defined internally with port DOM types and exported only from `webcompy.elements`.
**Migration**: Replaced by `DOMEvent Protocol defines the cross-environment event interface [REQ-PORT-012]`.

## ADDED Requirements

### Requirement: Direct Pyodide browser port implementations satisfy core port ABCs [REQ-PORT-002]

- **Boundary**: `contract`

The system SHALL provide Direct Pyodide browser implementations for core ports in `"browser-main"`, with network ports also available in `"browser-worker"`. `BrowserDOMPort` SHALL return native nodes satisfying `DOMNode`, `BrowserFFIPort` SHALL use Pyodide FFI, and `BrowserHistoryPort` SHALL unregister its `popstate` listener and proxy on teardown.

#### Scenario: [Contract] BrowserDOMPort creates real DOM elements

- **WHEN** `BrowserDOMPort.create_element("div")` is called in `"browser-main"`
- **THEN** a native browser `HTMLDivElement` SHALL be returned
- **AND** `create_text_node("hello")` SHALL return a native browser `Text` node satisfying `DOMNode` structurally

#### Scenario: [Contract] BrowserFFIPort uses Pyodide FFI

- **WHEN** `BrowserFFIPort.create_proxy(some_func)` is called
- **THEN** the Pyodide FFI `create_proxy` function SHALL be invoked with `some_func`

#### Scenario: [Contract] BrowserHistoryPort reads from window.location

- **WHEN** a `BrowserHistoryPort` is constructed in `"browser-main"` with `mode="history"`
- **THEN** its `value` SHALL equal the normalized current `window.location` path and search string

#### Scenario: [Contract] BrowserHistoryPort teardown removes its popstate listener

- **WHEN** a `BrowserHistoryPort` instance is finalized or torn down
- **THEN** the window `popstate` listener SHALL be removed and its proxy SHALL be destroyed

### Requirement: DOMEvent Protocol defines the cross-environment event interface [REQ-PORT-012]

- **Boundary**: `api`

`DOMEvent` SHALL be exported from `webcompy.elements` (and NOT from `webcompy.ports`), exposing `type`, `bubbles`, `cancelable`, `target`, `currentTarget`, `defaultPrevented`, `eventPhase`, and `timeStamp`, plus `preventDefault()` and `stopPropagation()`.

#### Scenario: [API] DOMEvent is exported from elements and excluded from ports top level

- **WHEN** `DOMEvent` is imported from `webcompy.elements` and attempted from `webcompy.ports`
- **THEN** `from webcompy.elements import DOMEvent` SHALL succeed with the protocol attributes and methods
- **AND** `from webcompy.ports import DOMEvent` SHALL raise `ImportError`

### Requirement: TransitionPort ABC and browser/server implementations [REQ-PORT-038]

- **Boundary**: `contract`

`TransitionPort` and `TRANSITION_PORT_KEY` SHALL be exported from `webcompy.ports`, defining `enabled`, `requires_async_computed_style`, `schedule_next_frame()`, `schedule_timeout()`, `get_computed_style()`, and `async resolve_computed_style()`. `BrowserTransitionPort` SHALL require `"browser-main"` (`WebComPyException` otherwise) with `enabled=True`; `ServerTransitionPort` SHALL set `enabled=False` and execute no-op/empty style fallbacks.

#### Scenario: [Contract] Browser and server TransitionPort contract

- **WHEN** `TRANSITION_PORT_KEY` is resolved in browser-main vs server contexts
- **THEN** `BrowserTransitionPort.enabled` SHALL be `True` (requiring `"browser-main"`) and `ServerTransitionPort.enabled` SHALL be `False` returning empty computed properties and a no-op cancel handle

### Requirement: MediaQueryPort ABC and browser/server user-preference implementations [REQ-PORT-039]

- **Boundary**: `contract`

`MediaQueryPort` and `MEDIA_QUERY_PORT_KEY` SHALL be exported from `webcompy.ports`, defining `prefers_dark() -> bool` and `prefers_reduced_motion() -> bool`. `BrowserMediaQueryPort` SHALL require `"browser-main"` (`WebComPyException` otherwise) and read `window.matchMedia`; `ServerMediaQueryPort` SHALL return `False` for both queries.

#### Scenario: [Contract] Browser and server MediaQueryPort contract

- **WHEN** `MEDIA_QUERY_PORT_KEY` is resolved in browser-main vs server contexts
- **THEN** `BrowserMediaQueryPort` SHALL query `(prefers-color-scheme: dark)` and `(prefers-reduced-motion: reduce)` via `window.matchMedia` and `ServerMediaQueryPort` SHALL return `False` for both
