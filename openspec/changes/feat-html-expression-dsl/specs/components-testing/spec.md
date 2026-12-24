## ADDED Requirements

### Requirement: Zero-argument and keyword-argument component invocation verification [TEST-COMP-034]

- **Traces**: `REQ-COMP-034`
- **Tier**: `tier-1`
- **Boundary-Classes**: zero-arg, legacy positional, keyword dict, reserved `slots=`/`key=` keywords, positional props containing `key`/`slots`, mixed positional+keyword
- **Pass-Criteria**: Calls SHALL deliver exact `context.props` (`None`, unchanged positional, keyword dict without `slots`/`key`), and mixed calls SHALL raise `TypeError`.

#### Scenario: Traced requirement 034 holds
- **WHEN** components are invoked as `Comp()`, `Comp(props_dict)`, `Comp(k=v)`, `Comp(k=v, slots={...}, key="x")`, `Comp({"key": 1, "slots": 2})`, and `Comp(props_dict, k=v)`
- **THEN** valid calls SHALL deliver exact `context.props` values preserving `Signal` values, and the mixed call SHALL raise `TypeError`

### Requirement: Component subscript slot projection verification [TEST-COMP-035]

- **Traces**: `REQ-COMP-035`
- **Tier**: `tier-1`
- **Boundary-Classes**: `Comp(...)[...]`, `Comp[...]`, default children with eager `slot("name")[...]` and lazy `slot("name", fn)`, conflicts (duplicate named slots, default children + `slot(fn)`, `slots={...}` + `[...]`)
- **Pass-Criteria**: Subscript projection SHALL return a new not-yet-set-up component populating `"default"` and named slots, and any conflicting slot definition SHALL raise `WebComPyComponentException`.

#### Scenario: Traced requirement 035 holds
- **WHEN** components are subscripted with default, named, lazy, and conflicting slot entries
- **THEN** valid projections SHALL render all slots in their target regions and conflicting definitions SHALL raise `WebComPyComponentException`

### Requirement: Deferred single component setup verification [TEST-COMP-036]

- **Traces**: `REQ-COMP-036`
- **Tier**: `tier-2`
- **Boundary-Classes**: unsubscripted call, call then subscript, generator subscript, root mount, async setup, call-site `provide`/`inject`, SSR then hydration, subscript after mount
- **Pass-Criteria**: Setup counts SHALL be `1` per materialized and `0` per superseded component, injection SHALL use the call-site scope, and transfer identifiers SHALL match across SSR and hydration.

#### Scenario: Traced requirement 036 holds
- **WHEN** `Comp(k=v)`, `Comp(k=v)[...]`, `Comp[...]`, and a root component with instrumented setup counters are adopted, mounted, and hydrated, including an async component using `use_state`
- **THEN** setup counts, injected values, and transfer identifiers SHALL match the expected values exactly, and subscripting a mounted component SHALL raise `WebComPyComponentException`

### Requirement: Component invocation typing overload verification [TEST-COMP-037]

- **Traces**: `REQ-COMP-037`
- **Tier**: `tier-1`
- **Boundary-Classes**: positional `TypedDict` and dataclass props valid and invalid, zero-argument call, keyword props call, typed `slots=` and `key=` arguments with wrong types
- **Pass-Criteria**: `pyright` SHALL report zero diagnostics on valid fixtures and SHALL report errors on invalid positional props and on wrongly typed `slots=` or `key=` arguments.

#### Scenario: Traced requirement 037 holds
- **WHEN** `pyright` runs against positive and negative component invocation fixtures
- **THEN** positive fixtures SHALL pass with zero errors and every negative fixture SHALL trigger a type error
