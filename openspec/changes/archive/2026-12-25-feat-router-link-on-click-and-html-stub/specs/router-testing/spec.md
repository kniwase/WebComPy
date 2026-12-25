## ADDED Requirements

### Requirement: RouterLink on_click hook verification [TEST-ROUTER-039]

- **Traces**: `REQ-ROUTER-039`
- **Tier**: `tier-2`
- **Boundary-Classes**: sync `on_click` (`[...]`, `text=`, reactive `to`), `async def` hook, sync/async error routing, non-callable `TypeError`, discarded intermediate edges
- **Pass-Criteria**: `on_click` SHALL receive `defaultPrevented` event before route change, survive subscripting/`to` updates, route sync/async errors (aborting navigation on sync raise), raise `TypeError` for non-callables, and leave zero edges.

#### Scenario: Traced requirement 039 holds

- **WHEN** `RouterLink` is clicked with sync and async `on_click` handlers (including raising variants) across subscript, `text=`, and reactive `to` forms, constructed with a non-callable `on_click`, and inspected after discarding an intermediate
- **THEN** every stated pass criterion SHALL hold with exact value equality
