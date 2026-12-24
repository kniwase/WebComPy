# Spec Delta

## Purpose

Verification specification for `reactive-view`: traces every `REQ-RVIEW-*` requirement 1-to-1 to deterministic, environment-independent pass criteria across unit, invariant/property, acceptance, and browser tiers.

## ADDED Requirements

### Requirement: Block-scoped component and standalone helper transformation verification [TEST-RVIEW-001]

- **Traces**: `REQ-RVIEW-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `@define_component()` with trailing `with reactive_view:`, setup statements before the block, `@reactive_view` standalone helper function, undecorated function executing `with reactive_view:`
- **Pass-Criteria**: Setup code SHALL run exactly once on mount without AST alteration, decorated blocks SHALL update reactively, and undecorated runtime execution SHALL raise `WebComPyComponentException`.

#### Scenario: Traced requirement 001 holds
- **WHEN** component-scoped, standalone `@reactive_view`-decorated, and undecorated `with reactive_view` functions are invoked
- **THEN** setup call counts SHALL equal `1`, reactive bindings SHALL update on signal mutation, and the undecorated call SHALL raise `WebComPyComponentException`

### Requirement: Scoped slot handle partial subview verification [TEST-RVIEW-002]

- **Traces**: `REQ-RVIEW-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `with reactive_view() as box:` single-branch and multi-branch `box.set(...)`, embedding `box` alongside static siblings, active branch omitting `box.set(...)`, active branch calling `box.set(...)` twice
- **Pass-Criteria**: Valid `box.set(...)` branches SHALL swap content in place without replacing outer sibling DOM nodes, and missing or duplicate `box.set(...)` calls SHALL raise `WebComPyComponentException`.

#### Scenario: Traced requirement 002 holds
- **WHEN** valid and invalid `with reactive_view() as box:` blocks are mounted and their controlling signals change
- **THEN** valid blocks SHALL preserve outer sibling DOM node identities across swaps and invalid branches SHALL raise `WebComPyComponentException`

### Requirement: Conditional statement and ternary desugaring verification [TEST-RVIEW-003]

- **Traces**: `REQ-RVIEW-003`
- **Tier**: `tier-2`
- **Boundary-Classes**: reactive `if`/`elif`/`else`, reactive `if` without `else`, nested `if` blocks, reactive ternary `a if cond else b`, static 0-signal `if` and ternary branches
- **Pass-Criteria**: Signal-dependent branches SHALL render via `SwitchElement` and transition across all branches (including empty no-`else` state), while 0-signal conditions SHALL evaluate statically with zero switch subscriptions.

#### Scenario: Traced requirement 003 holds
- **WHEN** reactive and static `if`/`elif`/`else` statements and ternary expressions are rendered and mutated across all branch states
- **THEN** DOM output SHALL match the active branch at every transition and 0-signal conditions SHALL register zero signal consumers

### Requirement: Unfiltered list comprehension and key promotion verification [TEST-RVIEW-004]

- **Traces**: `REQ-RVIEW-004`
- **Tier**: `tier-3`
- **Boundary-Classes**: keyed (element and component roots) and unkeyed `ReactiveList` comprehensions, plain `list`/`range` comprehensions, per-item `on_click` closures across append/remove/reorder
- **Pass-Criteria**: Keyed comprehensions SHALL reuse persisted DOM nodes and bind each item's own loop variable in event closures; unkeyed ones SHALL rebuild on list change; plain iterables SHALL expand statically.

#### Scenario: Traced requirement 004 holds
- **WHEN** keyed, unkeyed, and static list comprehensions render and undergo append, delete, reorder, and click events
- **THEN** keyed DOM node identities and per-item closure arguments SHALL be preserved, and static iterables SHALL produce plain element lists

### Requirement: Filtered and multi-clause list comprehension verification [TEST-RVIEW-005]

- **Traces**: `REQ-RVIEW-005`
- **Tier**: `tier-3`
- **Boundary-Classes**: `[el(key=...) for x in reactive_list if filter_sig.value]`, per-item signal read inside `if` predicate, multi-clause nested comprehension, empty-to-nonempty and nonempty-to-empty filter transitions
- **Pass-Criteria**: Mutating either the source list or any signal read by `if` predicates SHALL update rendered items in exact list order while reusing DOM nodes for persisting keys.

#### Scenario: Traced requirement 005 holds
- **WHEN** source list items and filter predicate signals mutate across arbitrary sequences
- **THEN** rendered DOM children SHALL equal the filtered sequence in order and persisting keys SHALL retain their mounted DOM nodes

### Requirement: ReactiveDict items comprehension verification [TEST-RVIEW-006]

- **Traces**: `REQ-RVIEW-006`
- **Tier**: `tier-3`
- **Boundary-Classes**: `[el for k, v in reactive_dict.items()]` with omitted `key=`, `key=k`, custom `key=`, and an `if` filter across set/delete/clear mutations
- **Pass-Criteria**: Unfiltered `mapping.items()` comprehensions with omitted or `key=k` SHALL bind the 2-arg `(value, key)` dictionary `RepeatElement` path and preserve DOM nodes of untouched keys, while filtered/re-keyed forms SHALL reconcile via computed lists.

#### Scenario: Traced requirement 006 holds
- **WHEN** `ReactiveDict` comprehensions render and undergo key insertion, value signal update, key deletion, and `clear()`
- **THEN** rendered DOM nodes SHALL match dictionary state and untouched keys SHALL preserve DOM node identity

### Requirement: Fine-grained reactive text and attribute expression verification [TEST-RVIEW-007]

- **Traces**: `REQ-RVIEW-007`
- **Tier**: `tier-2`
- **Boundary-Classes**: reactive f-strings, arithmetic/boolean/comparison expressions, signal-reading helper calls, reactive dict `cls`/`style` values, 0-signal helper calls and string expressions
- **Pass-Criteria**: Expressions reading >= 1 signal SHALL update target DOM text or attributes without remounting enclosing elements, and expressions reading 0 signals SHALL allocate zero persistent `Computed` consumers.

#### Scenario: Traced requirement 007 holds
- **WHEN** signal-reading and 0-signal expressions in text and attributes render and their signals mutate
- **THEN** target DOM text and attributes SHALL update in place while enclosing element instances remain unchanged and 0-signal expressions register zero consumers

### Requirement: Static literal and binding identity preservation verification [TEST-RVIEW-008]

- **Traces**: `REQ-RVIEW-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: constant literals, `on_click`/`on_input` callables, `bind=signal` and `bind=field`, `ref=dom_node_ref`, `preserve_children=True`, `key=expr`, purely static subtrees inside `with reactive_view:`
- **Pass-Criteria**: `bind`, `ref`, `on_*`, `preserve_children`, and `key` SHALL receive unwrapped values and operate identically to non-`reactive_view` trees, with zero `Computed` allocations on purely static subtrees.

#### Scenario: Traced requirement 008 holds
- **WHEN** interactive inputs and static subtrees inside `with reactive_view:` are inspected and mounted
- **THEN** two-way binding, `DomNodeRef` capture, and event dispatch SHALL succeed without `Computed` type errors and static subtrees SHALL allocate zero `Computed` nodes

### Requirement: Compile-time purity validation and diagnostics verification [TEST-RVIEW-009]

- **Traces**: `REQ-RVIEW-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `for`, `while`, `try`, non-`reactive_view` `with`, `async for`, `async with`, `await`, `yield`, `global`, `nonlocal`, `del`, `+=`, `obj.attr = x`, `d[k] = x` inside `with reactive_view:`
- **Pass-Criteria**: Every disallowed statement SHALL raise `WebComPyComponentException` at decoration time with message text containing the offending construct, source filename, and exact 1-based line number.

#### Scenario: Traced requirement 009 holds
- **WHEN** each disallowed imperative statement is decorated with `@define_component()` or `@reactive_view`
- **THEN** decoration SHALL raise `WebComPyComponentException` citing the construct, filename, and line number
