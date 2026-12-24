## ADDED Requirements

### Requirement: Components shall support zero-argument and keyword-argument props invocation [REQ-COMP-034]

- **Boundary**: `api`

Calling a component with zero arguments (`MyComponent()`) SHALL pass `None` as `context.props`. Calling a component with keyword arguments other than the reserved `slots` keyword (`MyComponent(title="Tasks", count=2)`) SHALL pass those keyword arguments as a `dict[str, Any]` in `context.props`, while passing both a positional `props` argument and extra keyword prop arguments SHALL raise `TypeError`.

#### Scenario: [API] Zero-argument call on a component with no props

- **WHEN** a parent invokes `ThemeToggle()` with no positional arguments
- **THEN** `ThemeToggle` setup SHALL receive `context.props is None` and render its wrapper and children

#### Scenario: [API] Keyword-argument props invocation and positional mixing rejection

- **WHEN** a parent invokes `GreetingCard(name="Alice", count=3)`
- **THEN** `GreetingCard` setup SHALL receive `{"name": "Alice", "count": 3}` in `context.props`
- **AND** invoking `GreetingCard({"name": "Alice"}, count=3)` SHALL raise `TypeError`

### Requirement: Components shall support subscript slot projection [REQ-COMP-035]

- **Boundary**: `api`

Indexing a `Component` instance (`MyComponent(...)[...]`) or a zero-prop `ComponentGenerator` (`MyComponent[...]`) SHALL return a new `Component` whose `"default"` slot renders regular child items and whose named slots are populated from `slot(...)` entries. Duplicate slot names or combining subscript slots with a non-empty `slots=` keyword argument SHALL raise `WebComPyComponentException`.

#### Scenario: [API] Projecting default and named slots via subscript syntax

- **WHEN** a parent renders `PanelCard(title="Summary")[slot("header")[strong["Top"]], p["Body"], slot("footer", lambda: span["End"])]`
- **THEN** `context.slots("header")`, `context.slots("default")`, and `context.slots("footer")` SHALL render the projected header, body, and lazy footer content respectively

#### Scenario: [API] Duplicate slot names or mixing slots= with subscript raises an exception

- **WHEN** a parent evaluates `PanelCard(slots={"default": lambda: p["A"]})[p["B"]]` or `PanelCard()[slot("header")[p["A"]], slot("header")[p["B"]]]`
- **THEN** a `WebComPyComponentException` SHALL be raised
