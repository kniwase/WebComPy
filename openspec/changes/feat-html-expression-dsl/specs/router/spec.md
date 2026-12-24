## ADDED Requirements

### Requirement: RouterLink shall accept subscript children when text is omitted [REQ-ROUTER-038]

- **Boundary**: `api`

`RouterLink` SHALL allow `text` to be omitted (defaulting to empty children) and SHALL support `RouterLink(to=...)[children]` returning a new `RouterLink` containing flattened child elements, strings, and reactive signals. Supplying both a non-empty `text=` argument and `[...]` subscript children SHALL raise `WebComPyRouterException`.

#### Scenario: [API] Subscript children render text and nested elements inside RouterLink

- **WHEN** a component renders `RouterLink(to="/docs", active_class="active")[span["Docs"], " Guide"]`
- **THEN** the rendered `<a>` element SHALL navigate via the router on click, apply `active_class` when matched, and render `<span>Docs</span> Guide` as its children

#### Scenario: [API] Combining non-empty text= and subscript children raises an error

- **WHEN** a caller evaluates `RouterLink(to="/docs", text=["Docs"])["Duplicate"]`
- **THEN** a `WebComPyRouterException` SHALL be raised
