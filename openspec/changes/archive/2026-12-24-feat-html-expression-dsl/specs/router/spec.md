## ADDED Requirements

### Requirement: RouterLink shall accept subscript children when text is omitted [REQ-ROUTER-038]

- **Boundary**: `api`

`RouterLink` SHALL allow `text` to be omitted (defaulting to empty children) and SHALL support `RouterLink(to=...)[children]` returning a new `RouterLink` containing flattened child elements, strings, and reactive signals. Supplying both a non-empty `text=` argument and `[...]` subscript children SHALL raise `WebComPyRouterException`. Subscripting SHALL leave zero reactive subscriptions or callbacks on the discarded intermediate `RouterLink`.

#### Scenario: [API] Subscript children render text and nested elements inside RouterLink

- **WHEN** a component renders `RouterLink(to="/docs", active_class="active")[span["Docs"], " Guide"]`
- **THEN** the rendered `<a>` element SHALL navigate via the router on click, apply `active_class` when matched, and render `<span>Docs</span> Guide` as its children

#### Scenario: [API] Discarded intermediate RouterLink leaves zero reactive edges

- **WHEN** a component renders and later unmounts `RouterLink(to=to_sig, active_class="active")["Docs"]` where `to_sig` is a reactive signal
- **THEN** the router's active-match signal and `to_sig` SHALL hold zero consumer edges from the discarded intermediate `RouterLink`, and zero edges from either instance after unmount

#### Scenario: [API] Combining non-empty text= and subscript children raises an error

- **WHEN** a caller evaluates `RouterLink(to="/docs", text=["Docs"])["Duplicate"]`
- **THEN** a `WebComPyRouterException` SHALL be raised
