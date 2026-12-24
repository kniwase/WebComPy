## ADDED Requirements

### Requirement: Zero-argument and keyword-argument component invocation verification [TEST-COMP-034]

- **Traces**: `REQ-COMP-034`
- **Tier**: `tier-1`
- **Boundary-Classes**: `Comp()` zero-arg, `Comp(props_dict)` legacy positional, `Comp(k=v)` keyword dict, `Comp(k=v, slots={...})` reserved `slots`, `Comp(props_dict, k=v)` mixed call
- **Pass-Criteria**: Zero-arg calls SHALL set `context.props` to `None`, keyword calls SHALL assemble exact prop dicts preserving `Signal` values, legacy positional calls SHALL remain unchanged, and mixed calls SHALL raise `TypeError`.

#### Scenario: Traced requirement 034 holds
- **WHEN** components are invoked across zero-arg, positional, keyword, and mixed argument forms
- **THEN** valid calls SHALL deliver exact `context.props` values and mixed positional+keyword calls SHALL raise `TypeError`

### Requirement: Component subscript slot projection verification [TEST-COMP-035]

- **Traces**: `REQ-COMP-035`
- **Tier**: `tier-1`
- **Boundary-Classes**: `Comp(...)[...]`, `Comp[...]`, default children with eager `slot("name")[...]` and lazy `slot("name", fn)`, conflicts (duplicate named slots, default children + `slot(fn)`, `slots={...}` + `[...]`)
- **Pass-Criteria**: Subscript projection SHALL populate `"default"` and named slots without mutating the unindexed component, and any conflicting slot definition SHALL raise `WebComPyComponentException`.

#### Scenario: Traced requirement 035 holds
- **WHEN** components are subscripted with default, named, lazy, and conflicting slot entries
- **THEN** valid projections SHALL render all slots in their target regions and conflicting definitions SHALL raise `WebComPyComponentException`
