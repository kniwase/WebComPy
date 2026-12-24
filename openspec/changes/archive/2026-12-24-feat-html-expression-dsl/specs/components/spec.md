## ADDED Requirements

### Requirement: Components shall support zero-argument and keyword-argument props invocation [REQ-COMP-034]

- **Boundary**: `api`

Calling a component with zero arguments (`MyComponent()`) SHALL pass `None` as `context.props`, and keyword arguments (`MyComponent(title="Tasks", count=2)`) SHALL pass a `dict[str, Any]`. The keywords `slots` and `key` SHALL be reserved (slot dictionary and reconciliation key) and never become props; props using those names SHALL use the positional form. Passing a positional `props` together with keyword props SHALL raise `TypeError`.

#### Scenario: [API] Zero-argument call on a component with no props

- **WHEN** a parent invokes `ThemeToggle()` with no positional arguments
- **THEN** `ThemeToggle` setup SHALL receive `context.props is None` and render its wrapper and children

#### Scenario: [API] Keyword-argument props invocation and positional mixing rejection

- **WHEN** a parent invokes `GreetingCard(name="Alice", count=3)`
- **THEN** `GreetingCard` setup SHALL receive `{"name": "Alice", "count": 3}` in `context.props`
- **AND** invoking `GreetingCard({"name": "Alice"}, count=3)` SHALL raise `TypeError`

#### Scenario: [API] Reserved keyword names stay available through the positional form

- **WHEN** a parent invokes `Pager(key="p1", page=2)` and `Pager({"key": "p1", "slots": 3})`
- **THEN** the first call SHALL receive `{"page": 2}` as props with `"p1"` as reconciliation key, and the second SHALL receive `{"key": "p1", "slots": 3}` unchanged as props

### Requirement: Components shall support subscript slot projection [REQ-COMP-035]

- **Boundary**: `api`

Indexing a not-yet-set-up `Component` (`MyComponent(...)[...]`) or a `ComponentGenerator` (`MyComponent[...]`, equivalent to `MyComponent()[...]`) SHALL return a new not-yet-set-up `Component` whose `"default"` slot renders the regular child items and whose named slots come from `slot(...)` entries. Duplicate slot names, or combining subscript slots with a non-empty `slots=` argument, SHALL raise `WebComPyComponentException`.

#### Scenario: [API] Projecting default and named slots via subscript syntax

- **WHEN** a parent renders `PanelCard(title="Summary")[slot("header")[strong["Top"]], p["Body"], slot("footer", lambda: span["End"])]`
- **THEN** `context.slots("header")`, `context.slots("default")`, and `context.slots("footer")` SHALL render the projected header, body, and lazy footer content respectively

#### Scenario: [API] Duplicate slot names or mixing slots= with subscript raises an exception

- **WHEN** a parent evaluates `PanelCard(slots={"default": lambda: p["A"]})[p["B"]]` or `PanelCard()[slot("header")[p["A"]], slot("header")[p["B"]]]`
- **THEN** a `WebComPyComponentException` SHALL be raised

### Requirement: Component setup shall be deferred until materialization and run exactly once [REQ-COMP-036]

- **Boundary**: `api`

Calling a `ComponentGenerator` SHALL return a `Component` whose setup is deferred until it is adopted as a child, rendered, or mounted as the root, and SHALL then run exactly once inside the DI scope active at the call. A component superseded by `[...]` before materialization SHALL never run setup. Subscripting a component after its setup has run SHALL raise `WebComPyComponentException`.

#### Scenario: [API] Keyword props with subscript slots run setup once

- **WHEN** a parent renders `PanelCard(title="Summary")[p["Body"]]` where `PanelCard` counts setup invocations and reads `context.slots("default")` during setup
- **THEN** the setup count SHALL equal `1` and setup SHALL observe the projected `"default"` slot

#### Scenario: [API] Deferred async setup and SSR-to-hydration transfer stay deterministic

- **WHEN** an async component using `use_state` is rendered via `AsyncPanel(title="A")[p["Body"]]` on the server and then hydrated in the browser
- **THEN** its setup SHALL run once per environment, and the transferred state identifiers SHALL match between SSR output and hydration

#### Scenario: [API] Subscripting an already set-up component is rejected

- **WHEN** a component instance has been mounted and the caller then evaluates `instance[p["Late"]]`
- **THEN** a `WebComPyComponentException` SHALL be raised

### Requirement: Component invocation overloads shall preserve static props typing [REQ-COMP-037]

- **Boundary**: `api`

The public type signature of `ComponentGenerator` calls SHALL keep the positional `props: PropsType` overload statically checked, provide a zero-argument overload, and provide a keyword overload whose props are dynamically typed while `slots` and `key` remain typed. Adding the keyword overload SHALL NOT relax type checking of existing positional calls.

#### Scenario: [API] Positional TypedDict props keep their static checks

- **WHEN** `pyright` checks `Card({"title": "A"})` and `Card({"title": 1})` for a component declared with a `TypedDict` props type requiring `title: str`
- **THEN** `pyright` SHALL accept the first call and report a type error on the second
