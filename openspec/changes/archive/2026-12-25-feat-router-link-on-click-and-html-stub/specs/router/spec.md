## ADDED Requirements

### Requirement: RouterLink shall accept an optional on_click hook executed before navigation [REQ-ROUTER-039]

- **Boundary**: `api`

`RouterLink` SHALL accept optional `on_click` (default `None`), raising `TypeError` for non-callables, and preserve it across `[...]` and reactive `to` updates. On click, after `preventDefault()`, it SHALL call `on_click(ev)` before navigating. Sync errors SHALL abort navigation and route to event-error handling; coroutines SHALL schedule via the async scheduler with identical error routing while navigation proceeds.

#### Scenario: [API] Sync on_click hook runs before navigation across subscript, text, and reactive to forms

- **WHEN** a user clicks a `RouterLink` constructed with `on_click=hook` using `[...]`, `text=`, or a reactive `to` signal after `to` updates
- **THEN** `hook` SHALL receive the click `DOMEvent` with `defaultPrevented` set while the router still holds the previous path
- **AND** the router SHALL then navigate to the link target path

#### Scenario: [API] Async on_click hook schedules without blocking navigation and routes errors

- **WHEN** a user clicks a `RouterLink` with an `async def` or coroutine-returning `on_click` handler
- **THEN** navigation SHALL proceed synchronously and the coroutine SHALL execute on the framework async scheduler
- **AND** any exception raised by the coroutine SHALL route through `on_error_captured`, `ErrorBoundary(catch_events=True)`, or `WebComPyAppConfig.on_error`

#### Scenario: [API] Synchronous error in on_click skips navigation and routes to event error handling

- **WHEN** a user clicks a `RouterLink` whose synchronous `on_click` handler raises an exception
- **THEN** the router SHALL remain on the current path without navigating
- **AND** the exception SHALL route through framework event-error handling

#### Scenario: [API] Non-callable on_click raises TypeError and discarded intermediates leave zero edges

- **WHEN** a caller passes a non-callable `on_click` value, or discards an unmounted intermediate `RouterLink(to=to_sig, active_class="active", on_click=hook)["Docs"]`
- **THEN** the non-callable call SHALL raise `TypeError`
- **AND** `to_sig` and the router active-match signal SHALL hold zero consumer edges from the discarded intermediate
