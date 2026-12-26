# reactive-view-testing Specification

## Purpose

Verification specification for `reactive-view`: traces every `REQ-RVIEW-*` requirement 1-to-1 to deterministic, environment-independent pass criteria across unit, invariant/property, acceptance, and browser tiers.

## Requirements

### Requirement: Block-scoped component and standalone helper transformation verification [TEST-RVIEW-001]

- **Traces**: `REQ-RVIEW-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `@define_component()` with trailing `with reactive_view:`, setup statements before the block, `@reactive_view` helper with and without an inner block
- **Pass-Criteria**: Setup code SHALL run exactly once on mount without AST alteration, and transformed blocks and helper bodies SHALL update reactively on signal mutation.

#### Scenario: Traced requirement 001 holds
- **WHEN** component-scoped blocks and standalone `@reactive_view` helpers are invoked and their signals mutate
- **THEN** setup call counts SHALL equal `1` and reactive bindings SHALL update on every signal mutation

### Requirement: Scoped slot handle partial subview verification [TEST-RVIEW-002]

- **Traces**: `REQ-RVIEW-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: single-branch and multi-branch handles, `set` with element, `str`, `None`, list, and signal values, handle beside static siblings, handle embedded twice
- **Pass-Criteria**: Handles SHALL swap content without replacing sibling DOM nodes, render each value shape as specified, and raise `WebComPyComponentException` on a second embedding.

#### Scenario: Traced requirement 002 holds
- **WHEN** handles of each value shape are mounted beside static siblings, their controlling signals change, and one handle is embedded twice
- **THEN** sibling DOM node identities SHALL persist across swaps, each shape SHALL render as specified, and the double embedding SHALL raise `WebComPyComponentException`

### Requirement: Conditional statement and ternary desugaring verification [TEST-RVIEW-003]

- **Traces**: `REQ-RVIEW-003`
- **Tier**: `tier-2`
- **Boundary-Classes**: reactive `if`/`elif`/`else`, early-return `if` without `else` followed by `return None`, nested `if` blocks, reactive ternary `a if cond else b`, static 0-signal `if` and ternary branches
- **Pass-Criteria**: Signal-dependent branches SHALL render via `SwitchElement` and transition across all branches (including empty `None` branch), while 0-signal conditions SHALL evaluate statically with zero switch subscriptions.

#### Scenario: Traced requirement 003 holds
- **WHEN** reactive and static `if`/`elif`/`else` statements and ternary expressions are rendered and mutated across all branch states
- **THEN** DOM output SHALL match the active branch at every transition and 0-signal conditions SHALL register zero signal consumers

### Requirement: Unfiltered list comprehension and key promotion verification [TEST-RVIEW-004]

- **Traces**: `REQ-RVIEW-004`
- **Tier**: `tier-3`
- **Boundary-Classes**: keyed element roots, keyed component roots, unkeyed `ReactiveList` comprehensions, per-item `on_click` closures across append/remove/reorder
- **Pass-Criteria**: Keyed comprehensions SHALL reuse persisted DOM nodes and bind each item's loop variable in closures, component roots SHALL receive props without `key`, and unkeyed ones SHALL rebuild on change.

#### Scenario: Traced requirement 004 holds
- **WHEN** keyed and unkeyed comprehensions over a `ReactiveList` render and undergo append, delete, reorder, and click events
- **THEN** keyed DOM node identities and per-item closure arguments SHALL be preserved and component props SHALL exclude `key`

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
- **Pass-Criteria**: Unfiltered `.items()` comprehensions with omitted or `key=k` SHALL use the dict `RepeatElement` path preserving untouched keys' DOM nodes; filtered/re-keyed forms SHALL use computed lists.

#### Scenario: Traced requirement 006 holds
- **WHEN** `ReactiveDict` comprehensions render and undergo key insertion, value signal update, key deletion, and `clear()`
- **THEN** rendered DOM nodes SHALL match dictionary state and untouched keys SHALL preserve DOM node identity

### Requirement: Fine-grained reactive text and attribute expression verification [TEST-RVIEW-007]

- **Traces**: `REQ-RVIEW-007`
- **Tier**: `tier-2`
- **Boundary-Classes**: reactive f-strings, arithmetic/boolean/comparison expressions, signal-reading helper calls, reactive dict `cls`/`style` values, 0-signal helper calls and string expressions
- **Pass-Criteria**: Expressions reading >= 1 signal SHALL update target DOM text or attributes without remounting enclosing elements, and expressions reading 0 signals SHALL allocate zero persistent computed consumers.

#### Scenario: Traced requirement 007 holds
- **WHEN** signal-reading and 0-signal expressions in text and attributes render and their signals mutate
- **THEN** target DOM text and attributes SHALL update in place while enclosing element instances remain unchanged and 0-signal expressions register zero consumers

### Requirement: Static literal and binding identity preservation verification [TEST-RVIEW-008]

- **Traces**: `REQ-RVIEW-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: literals, `on_*` callables, `bind=` signal and field, `ref=`, `preserve_children=`, `key=`, component props, `slot()` generators, handler lambdas, static subtrees
- **Pass-Criteria**: Exempt positions SHALL receive the identical objects passed in, lambda bodies SHALL stay untransformed, and static subtrees SHALL allocate zero computed nodes.

#### Scenario: Traced requirement 008 holds
- **WHEN** interactive inputs, components with signal and f-string props, slot generators, and static subtrees inside `with reactive_view:` are inspected and mounted
- **THEN** exempt arguments SHALL be identity-equal to the supplied objects, binding and event dispatch SHALL succeed, and static subtrees SHALL allocate zero computed nodes

### Requirement: Decoration-time grammar validation and diagnostics verification [TEST-RVIEW-009]

- **Traces**: `REQ-RVIEW-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: each disallowed statement kind per mode, `:=`/`await`/`yield` in expressions, nested `def`, allowed single-name assignment and `pass`, side-effecting calls inside handler lambdas
- **Pass-Criteria**: Every disallowed construct SHALL raise `WebComPyComponentException` at decoration time citing construct, filename, and 1-based line; allowed forms and lambda bodies SHALL pass.

#### Scenario: Traced requirement 009 holds
- **WHEN** blocks containing each disallowed and each allowed construct are decorated with `@define_component()` or `@reactive_view`
- **THEN** disallowed constructs SHALL raise `WebComPyComponentException` citing the construct, filename, and line number, and allowed constructs SHALL decorate successfully

### Requirement: Canonical import and object protocol verification [TEST-RVIEW-010]

- **Traces**: `REQ-RVIEW-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: both import orders, `dir(webcompy)`, fresh-process lazy loading, no re-export on `webcompy.elements`, untransformed `with reactive_view:` and `with reactive_view():`
- **Pass-Criteria**: `webcompy.reactive_view` SHALL be the submodule in every import order, the singleton SHALL be identical across imports, and untransformed entry SHALL raise `WebComPyComponentException`.

#### Scenario: Traced requirement 010 holds
- **WHEN** fresh processes import the submodule and top-level package in different orders and undecorated functions enter `reactive_view`
- **THEN** module and singleton identities SHALL match, the submodule SHALL load only on demand, `webcompy.elements` SHALL NOT expose `reactive_view`, and untransformed entry SHALL raise `WebComPyComponentException`

### Requirement: Closure, defaults, and globals preservation verification [TEST-RVIEW-011]

- **Traces**: `REQ-RVIEW-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: nested definitions capturing a signal and a constant, positional and keyword-only defaults, both decorators, rebound module global, module namespace keys before and after import
- **Pass-Criteria**: Transformed functions SHALL match untransformed closure values, defaults, annotations, and names, observe rebound globals, and add zero module namespace keys.

#### Scenario: Traced requirement 011 holds
- **WHEN** nested and module-level components and helpers using `with reactive_view:` are decorated, rendered, and compared with untransformed equivalents
- **THEN** rendered output, metadata, and module namespace keys SHALL match the expected values exactly with zero `NameError`

### Requirement: Construction and probe evaluation count verification [TEST-RVIEW-012]

- **Traces**: `REQ-RVIEW-012`
- **Tier**: `tier-2`
- **Boundary-Classes**: element, component, and `slot()` construction calls, counted pure helper in text and attribute positions, helper returning an `Element` after reading a signal, zero-dependency helper
- **Pass-Criteria**: Construction calls and zero-dependency helpers SHALL run once, reactive helpers once initially plus once per change, and element-returning helpers SHALL mount once as static children.

#### Scenario: Traced requirement 012 holds
- **WHEN** instrumented construction calls and helpers render inside `with reactive_view:` and their signals mutate a known number of times
- **THEN** recorded call counts SHALL equal the expected counts exactly and element-returning helpers SHALL produce no computed child

### Requirement: Reactive-read sequence comprehension verification [TEST-RVIEW-013]

- **Traces**: `REQ-RVIEW-013`
- **Tier**: `tier-3`
- **Boundary-Classes**: `for x in items.value`, signal-reading helper sequences, `records.value.items()`, keyed and unkeyed bodies, zero-dependency `range` and plain lists
- **Pass-Criteria**: Reactive-read sequences SHALL re-render on append, remove, and replace with keyed node reuse when keyed, and zero-dependency sequences SHALL register zero consumers.

#### Scenario: Traced requirement 013 holds
- **WHEN** comprehensions over each sequence class render and their underlying signals mutate
- **THEN** rendered DOM children SHALL equal the sequence state after every mutation and zero-dependency sequences SHALL remain static

### Requirement: Control-flow completeness verification [TEST-RVIEW-014]

- **Traces**: `REQ-RVIEW-014`
- **Tier**: `tier-1`
- **Boundary-Classes**: return fallthrough, post-`return` statements, non-final block, missing/duplicate `set`, assigning to handle `h`, nested blocks, early return, async setup
- **Pass-Criteria**: Each violation SHALL raise `WebComPyComponentException` at decoration time with zero renders, and valid early-return and async forms SHALL decorate and render.

#### Scenario: Traced requirement 014 holds
- **WHEN** components covering each completeness violation and each valid form are decorated and the valid ones are rendered and refreshed
- **THEN** violations SHALL raise `WebComPyComponentException` before rendering and valid forms SHALL render the expected branch after each refresh

### Requirement: Missing source diagnostics verification [TEST-RVIEW-015]

- **Traces**: `REQ-RVIEW-015`
- **Tier**: `tier-1`
- **Boundary-Classes**: `exec`-defined component, source lookup forced to fail, component without `reactive_view` defined through `exec`
- **Pass-Criteria**: Functions referencing `reactive_view` without retrievable source SHALL raise `WebComPyComponentException` naming the function, and functions without `reactive_view` SHALL decorate normally.

#### Scenario: Traced requirement 015 holds
- **WHEN** components with and without `reactive_view` are decorated while their source is unavailable
- **THEN** only the `reactive_view` component SHALL raise `WebComPyComponentException` mentioning the `.py` source requirement
