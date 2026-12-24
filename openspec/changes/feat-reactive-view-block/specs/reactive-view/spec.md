# Spec Delta

## Purpose

Opt-in block-scoped AST desugaring (`with reactive_view:` inside `@define_component()` and `@reactive_view` on standalone view helpers) that compiles standard Python conditionals, list/dict comprehensions, and expressions into fine-grained WebComPy reactive nodes (`SwitchElement`, `RepeatElement`, and `Computed`) while keeping component setup run-once and statically type-checkable.

## ADDED Requirements

### Requirement: Block-scoped reactive_view inside components and standalone view helpers [REQ-RVIEW-001]

- **Boundary**: `api`

`@define_component()` SHALL transform `with reactive_view:` blocks inside the decorated setup function while leaving all statements outside `with reactive_view:` untouched. Applying `@reactive_view` to a standalone helper function SHALL transform `with reactive_view:` blocks (or the function's pure return body when no `with` block is used), and executing `with reactive_view` at runtime inside an untransformed function SHALL raise `WebComPyComponentException`.

#### Scenario: [API] Setup code outside with reactive_view executes once without AST wrapping

- **WHEN** a component initializes signals, registers lifecycle hooks, defines event handlers, and ends with `with reactive_view: return div[...]`
- **THEN** setup statements above `with reactive_view:` SHALL execute once on mount with standard Python semantics and the returned subtree SHALL reactively bind signal reads

#### Scenario: [API] Untransformed execution outside define_component or reactive_view raises an error

- **WHEN** a plain undecorated function executes `with reactive_view:` at runtime
- **THEN** a `WebComPyComponentException` SHALL be raised instructing the caller to use `@define_component()` or `@reactive_view`

### Requirement: Scoped slot handle mode for partial reactive subviews [REQ-RVIEW-002]

- **Boundary**: `api`

`with reactive_view() as handle:` SHALL bind `handle` to an embeddable `ElementAbstract` node whose active content is assigned via `handle.set(node)` across branches inside the block. Executing an active branch that completes without calling `handle.set(...)`, or calling `handle.set(...)` more than once in the same execution branch, SHALL raise `WebComPyComponentException`.

#### Scenario: [API] Partial reactive subview embeds inside a static outer layout

- **WHEN** a component writes `with reactive_view() as banner:` assigning `banner.set(p["Loading"])` or `banner.set(p["Ready"])` by signal state and returns `section[h1["Title"], banner]`
- **THEN** `banner` SHALL render inside `<section>` and swap between `<p>Loading</p>` and `<p>Ready</p>` when the controlling signal changes without recreating `<h1>Title</h1>`

#### Scenario: [API] Missing or duplicate handle.set call in an active branch raises an error

- **WHEN** an active branch inside `with reactive_view() as banner:` omits `banner.set(...)` or invokes `banner.set(...)` twice
- **THEN** a `WebComPyComponentException` SHALL be raised

### Requirement: Reactive and static conditional statement and ternary desugaring [REQ-RVIEW-003]

- **Boundary**: `end-user`

Inside `with reactive_view:`, `if` / `elif` / `else` blocks and conditional expressions (`a if cond else b`) SHALL swap rendered DOM branches dynamically via `SwitchElement` whenever evaluating `cond` reads one or more signals (rendering nothing when no branch matches and `else` is omitted). When `cond` reads zero signals, the matching branch SHALL evaluate statically without creating a reactive switch subscription.

#### Scenario: [EndUser] Multi-branch if/elif/else updates DOM when condition signals change

- **WHEN** `mode = use_state("idle")` controls an `if mode.value == "loading": ... elif mode.value == "error": ... else: ...` block inside `with reactive_view:` and `mode.value` changes from `"idle"` to `"loading"` and then `"error"`
- **THEN** the DOM SHALL display only the `"idle"` branch initially, replace it with the `"loading"` branch, and then replace it with the `"error"` branch

### Requirement: Unfiltered list comprehension desugaring and key promotion [REQ-RVIEW-004]

- **Boundary**: `end-user`

An unfiltered single-clause list comprehension `[expr for item in seq]` inside `with reactive_view:` SHALL bind to `RepeatElement` when `seq` is a list `SignalBase` and expand statically when `seq` is a plain iterable. When the root element or component in `expr` sets `key=k_expr`, it SHALL promote to keyed reconciliation so persisting keys reuse DOM nodes and per-item closures capture each iteration's `item` without late-binding aliasing.

#### Scenario: [EndUser] Keyed list comprehension reuses DOM nodes and isolates per-item event closures

- **WHEN** `[li(key=item["id"], on_click=lambda ev: select(item["id"]))[item["label"]] for item in items]` renders a `ReactiveList` of two items, a third item is appended, and the first item is clicked
- **THEN** the existing two `<li>` DOM nodes SHALL be preserved in place while appending one new `<li>`, and clicking the first `<li>` SHALL pass the first item's `"id"` rather than the last item's `"id"`

### Requirement: Filtered and multi-clause list comprehension reactivity [REQ-RVIEW-005]

- **Boundary**: `end-user`

A list comprehension with one or more `if` filter clauses (`[expr for item in seq if pred]`) or multiple `for` clauses inside `with reactive_view:` SHALL track reactive reads across both `seq` and `pred`, feeding a reactive computed list into `RepeatElement` (with promoted `key=` when specified on `expr`) so mutating either `seq` or signals read in `pred` updates the rendered list while reusing persisted keyed DOM nodes.

#### Scenario: [EndUser] Toggling a filter signal updates visible items while preserving matching keyed nodes

- **WHEN** `[li(key=t["id"])[t["title"]] for t in todos if (not hide_done.value) or (not t["done"].value)]` is mounted and `hide_done.value` toggles from `False` to `True`
- **THEN** completed items SHALL be removed from the DOM, incomplete items SHALL retain their existing `<li>` DOM nodes, and toggling `hide_done.value` back to `False` SHALL re-insert completed items in list order

### Requirement: ReactiveDict items comprehension fast path [REQ-RVIEW-006]

- **Boundary**: `end-user`

An unfiltered comprehension of the form `[expr for k, v in mapping.items()]` inside `with reactive_view:` (where `key` on `expr` is omitted or equals `k`) SHALL bind directly to the 2-argument `(value, key)` `RepeatElement` dictionary overload when `mapping` is a dict `SignalBase` (`ReactiveDict`), reconciling insertions and deletions by dictionary key; filtered or re-keyed dictionary comprehensions SHALL reconcile via a computed list.

#### Scenario: [EndUser] ReactiveDict items comprehension reconciles insertions and deletions by dict key

- **WHEN** `[span(cls="entry")[f"{k}: {v.value}"] for k, v in records.items()]` renders a `ReactiveDict` and a new key is inserted while an existing key is deleted
- **THEN** untouched dictionary keys SHALL preserve their existing `<span>` DOM nodes while the inserted key adds one `<span>` and the deleted key removes its `<span>`

### Requirement: Fine-grained reactive text and attribute expression wrapping [REQ-RVIEW-007]

- **Boundary**: `end-user`

Non-literal child expressions and attribute value expressions inside `with reactive_view:` (including f-strings, attribute/subscript reads, comparisons, boolean operators, and helper calls) SHALL track signal reads on initial evaluation: expressions reading one or more signals SHALL bind an element-owned `Computed` updating only the target text node or attribute, whereas expressions reading zero signals SHALL pass their evaluated static value directly.

#### Scenario: [EndUser] Reactive f-string child and boolean attribute expression update surgically

- **WHEN** `draft = use_state("")` is rendered inside `with reactive_view:` via `div[span[f"Length: {len(draft.value)}"], button(disabled=not draft.value)["Save"]]` and `draft.value` changes to `"hello"`
- **THEN** the `<span>` text SHALL update from `"Length: 0"` to `"Length: 5"` and the `<button>` `disabled` attribute SHALL be removed without recreating `<div>`, `<span>`, or `<button>`

### Requirement: Preservation of static literals and non-evaluated binding arguments [REQ-RVIEW-008]

- **Boundary**: `contract`

Inside `with reactive_view:`, constant literals (`str`, `int`, `float`, `bool`, `None`) and arguments passed to `on_<event>`, `bind`, `ref`, `preserve_children`, and `key` SHALL NOT be wrapped in reactive expression thunks, preserving callback identity, writable `Signal` / `Field` binding targets, `DomNodeRef` instances, and static-subtree optimization eligibility on purely static subtrees.

#### Scenario: [Contract] Two-way bind, node ref, and event callbacks receive raw objects inside reactive_view

- **WHEN** `input_(ref=input_ref, bind=draft, on_input=on_type)` and a purely static `footer[p["Copyright"]]` are constructed inside `with reactive_view:`
- **THEN** `input_` SHALL receive the raw `DomNodeRef`, writable `draft` signal, and `on_type` callable without `Computed` wrapping, and `footer` SHALL contain no reactive computed wrappers

### Requirement: Compile-time purity validation and source-located diagnostics [REQ-RVIEW-009]

- **Boundary**: `api`

`@define_component()` and `@reactive_view` SHALL validate the AST of every `with reactive_view` block at decoration time and raise `WebComPyComponentException` (including the source filename and 1-based line number) if the block contains imperative `for`, `while`, `try`, non-`reactive_view` `with`, `async for`, `async with`, `await`, `yield`, `yield from`, `global`, `nonlocal`, `del`, augmented assignment, or attribute/subscript assignment statements.

#### Scenario: [API] Imperative loop or mutation statement inside reactive_view fails at definition time

- **WHEN** a module defines a `@define_component()` containing `for x in items:` or `state.value = 1` inside `with reactive_view:`
- **THEN** decoration SHALL immediately raise `WebComPyComponentException` containing the offending construct name, source filename, and line number
