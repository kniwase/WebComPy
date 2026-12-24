# Spec Delta

## Purpose

Opt-in block-scoped AST desugaring (`with reactive_view:` inside `@define_component()` and `@reactive_view` on standalone view helpers) that compiles standard Python conditionals, list/dict comprehensions, and expressions into fine-grained WebComPy reactive nodes (`SwitchElement`, `RepeatElement`, and `Computed`) while keeping component setup run-once and statically type-checkable.

## ADDED Requirements

### Requirement: Block-scoped reactive_view inside components and standalone view helpers [REQ-RVIEW-001]

- **Boundary**: `api`

`@define_component()` SHALL transform `with reactive_view:` blocks inside the decorated setup function while leaving all statements outside those blocks untouched. Applying `@reactive_view` to a standalone helper function SHALL transform its `with reactive_view:` blocks, or its pure return body when no block is used. Blocks SHALL be recognized by the bare name `reactive_view`.

#### Scenario: [API] Setup code outside with reactive_view executes once without AST wrapping

- **WHEN** a component initializes signals, registers lifecycle hooks, defines event handlers, and ends with `with reactive_view: return div[...]`
- **THEN** setup statements above `with reactive_view:` SHALL execute once on mount with standard Python semantics and the returned subtree SHALL reactively bind signal reads

#### Scenario: [API] Standalone helper decorated with reactive_view renders reactively

- **WHEN** `@reactive_view def status(flag): return p["On"] if flag.value else p["Off"]` is embedded as `div[status(flag)]` and `flag.value` toggles
- **THEN** the embedded paragraph SHALL switch between `On` and `Off` without recreating the enclosing `<div>`

### Requirement: Scoped slot handle mode for partial reactive subviews [REQ-RVIEW-002]

- **Boundary**: `api`

`with reactive_view() as handle:` SHALL bind `handle` to an embeddable node whose content is the value passed to `handle.set(value)` on the active branch. `set` SHALL accept any single child accepted by `[...]` (elements, strings, numbers, signals, `None` rendering nothing) and SHALL wrap lists or tuples in one `FragmentElement`. Embedding the same handle at a second position SHALL raise `WebComPyComponentException`.

#### Scenario: [API] Partial reactive subview embeds inside a static outer layout

- **WHEN** a component writes `with reactive_view() as banner:` assigning `banner.set(p["Loading"])` or `banner.set(p["Ready"])` by signal state and returns `section[h1["Title"], banner]`
- **THEN** `banner` SHALL render inside `<section>` and swap between `<p>Loading</p>` and `<p>Ready</p>` when the controlling signal changes without recreating `<h1>Title</h1>`

#### Scenario: [API] Handle values of every accepted shape render and double embedding is rejected

- **WHEN** branches call `banner.set(None)`, `banner.set("text")`, and `banner.set([p["A"], p["B"]])`, and the handle is then placed as `div[banner, banner]`
- **THEN** the branches SHALL render nothing, a text node, and one fragment containing both paragraphs, and the double placement SHALL raise `WebComPyComponentException`

### Requirement: Reactive and static conditional statement and ternary desugaring [REQ-RVIEW-003]

- **Boundary**: `end-user`

Inside `with reactive_view:`, `if` / `elif` / `else` blocks and conditional expressions (`a if cond else b`) SHALL swap rendered DOM branches dynamically via `SwitchElement` whenever evaluating `cond` reads one or more signals (rendering nothing when no branch matches and `else` is omitted). When `cond` reads zero signals, the matching branch SHALL evaluate statically without creating a reactive switch subscription.

#### Scenario: [EndUser] Multi-branch if/elif/else updates DOM when condition signals change

- **WHEN** `mode = use_state("idle")` controls an `if mode.value == "loading": ... elif mode.value == "error": ... else: ...` block inside `with reactive_view:` and `mode.value` changes from `"idle"` to `"loading"` and then `"error"`
- **THEN** the DOM SHALL display only the `"idle"` branch initially, replace it with the `"loading"` branch, and then replace it with the `"error"` branch

### Requirement: Unfiltered list comprehension desugaring and key promotion [REQ-RVIEW-004]

- **Boundary**: `end-user`

An unfiltered single-clause list comprehension `[expr for item in seq]` inside `with reactive_view:` SHALL bind to `RepeatElement` when `seq` is a list `SignalBase`. When the root element or component call in `expr` sets `key=k_expr`, it SHALL promote to keyed reconciliation so persisting keys reuse DOM nodes and per-item closures capture each iteration's `item` without late-binding aliasing.

#### Scenario: [EndUser] Keyed list comprehension reuses DOM nodes and isolates per-item event closures

- **WHEN** `[li(key=item["id"], on_click=lambda ev: select(item["id"]))[item["label"]] for item in items]` renders a `ReactiveList` of two items, a third item is appended, and the first item is clicked
- **THEN** the existing two `<li>` DOM nodes SHALL be preserved in place while appending one new `<li>`, and clicking the first `<li>` SHALL pass the first item's `"id"` rather than the last item's `"id"`

#### Scenario: [EndUser] Component roots promote key to reconciliation

- **WHEN** `[TodoRow(key=t["id"], todo=t) for t in todos]` renders a `ReactiveList` that is reordered
- **THEN** each `TodoRow` SHALL keep its mounted DOM nodes across the reorder and SHALL receive `{"todo": t}` as props without a `key` entry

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

Non-literal child expressions and attribute value expressions inside `with reactive_view:` (including f-strings, attribute/subscript reads, comparisons, boolean operators, and helper calls) SHALL track signal reads on initial evaluation: expressions reading one or more signals SHALL bind an element-owned computed updating only the target node or attribute, whereas expressions reading zero signals SHALL pass their evaluated static value directly.

#### Scenario: [EndUser] Reactive f-string child and boolean attribute expression update surgically

- **WHEN** `draft = use_state("")` is rendered inside `with reactive_view:` via `div[span[f"Length: {len(draft.value)}"], button(disabled=not draft.value)["Save"]]` and `draft.value` changes to `"hello"`
- **THEN** the `<span>` text SHALL update from `"Length: 0"` to `"Length: 5"` and the `<button>` `disabled` attribute SHALL be removed without recreating `<div>`, `<span>`, or `<button>`

### Requirement: Preservation of static literals and non-evaluated binding arguments [REQ-RVIEW-008]

- **Boundary**: `contract`

Inside `with reactive_view:`, constant literals and the values passed to `on_<event>`, `bind`, `ref`, `preserve_children`, `key`, component props, and `slot()` generators SHALL NOT be wrapped in reactive thunks, and lambda bodies SHALL stay untransformed, preserving callback identity, writable binding targets, `DomNodeRef` instances, prop types, and static-subtree eligibility.

#### Scenario: [Contract] Two-way bind, node ref, and event callbacks receive raw objects inside reactive_view

- **WHEN** `input_(ref=input_ref, bind=draft, on_input=on_type)` and a purely static `footer[p["Copyright"]]` are constructed inside `with reactive_view:`
- **THEN** `input_` SHALL receive the raw `DomNodeRef`, writable `draft` signal, and `on_type` callable without computed wrapping, and `footer` SHALL contain no reactive computed wrappers

#### Scenario: [Contract] Component props are passed without probing

- **WHEN** `Badge(count=count, label=f"{name.value}")` is constructed inside `with reactive_view:` where `count` and `name` are signals
- **THEN** `Badge` SHALL receive the `count` signal object itself and the plain `str` evaluated once for `label`

### Requirement: Decoration-time grammar validation and source-located diagnostics [REQ-RVIEW-009]

- **Boundary**: `api`

`@define_component()` and `@reactive_view` SHALL validate each `with reactive_view` block at decoration time: statements SHALL be limited to `if`/`elif`/`else`, single-name assignment, `pass`, and `return expr` (return mode) or `h.set(expr)` (handle mode), and expressions outside lambda bodies SHALL NOT use `:=`, `await`, or `yield`. Violations SHALL raise `WebComPyComponentException` citing construct, filename, and line; lambda bodies are exempt.

#### Scenario: [API] Imperative loop or mutation statement inside reactive_view fails at definition time

- **WHEN** a module defines a `@define_component()` containing `for x in items:`, `state.value = 1`, `def inner(): ...`, or `(n := 1)` inside `with reactive_view:`
- **THEN** decoration SHALL immediately raise `WebComPyComponentException` containing the offending construct name, source filename, and line number

#### Scenario: [API] Handler lambdas with side-effecting calls are accepted

- **WHEN** a block contains `button(on_click=lambda ev: items.append(new_item()))["Add"]`
- **THEN** decoration SHALL succeed and clicking the button SHALL call `items.append` with the lambda body untransformed

### Requirement: Single canonical reactive_view import and object protocol [REQ-RVIEW-010]

- **Boundary**: `api`

`reactive_view` SHALL be exported only by the lazily loaded `webcompy.reactive_view` submodule, which `webcompy.reactive_view` SHALL resolve to in every import order; neither `webcompy` nor `webcompy.html` SHALL re-export the object. It SHALL be a stateless singleton supporting `with reactive_view:`, `reactive_view()` returning a `ReactiveViewSlot`, and `@reactive_view`; entering either untransformed SHALL raise `WebComPyComponentException`.

#### Scenario: [API] Import order does not change what the names resolve to

- **WHEN** a fresh process evaluates `import webcompy`, then `from webcompy.reactive_view import reactive_view`, then `import webcompy.reactive_view as mod`, and inspects `dir(webcompy)`
- **THEN** `webcompy.reactive_view` SHALL be the submodule `mod`, `mod.reactive_view` SHALL be the imported singleton, `dir(webcompy)` SHALL list `reactive_view`, and importing `webcompy` alone SHALL NOT load the submodule

#### Scenario: [API] Untransformed execution outside define_component or reactive_view raises an error

- **WHEN** a plain undecorated function executes `with reactive_view:` or `with reactive_view() as box:` at runtime
- **THEN** a `WebComPyComponentException` SHALL be raised instructing the caller to use `@define_component()` or `@reactive_view`

### Requirement: Transformed functions shall preserve closures, defaults, and module globals [REQ-RVIEW-011]

- **Boundary**: `api`

A transformed function SHALL keep the original closure cells, positional and keyword-only defaults, annotations, name, qualified name, and module, and SHALL resolve module globals live from the original module namespace without adding names to it, so components and helpers defined inside other functions behave as their untransformed definitions.

#### Scenario: [API] Nested component captures enclosing signals, constants, and defaults

- **WHEN** a factory function defines `prefix = "Item"` and `count = Signal(0)`, then defines `@define_component() def Counter(context, step=1): ...` and `@reactive_view def label(n=0): ...` whose blocks read `prefix`, `count.value`, `step`, and `n`
- **THEN** rendering SHALL use the captured `prefix`, react to `count` changes, apply the defaults `1` and `0`, and raise no `NameError`

#### Scenario: [API] Module namespace stays untouched and globals stay live

- **WHEN** a module defining a `with reactive_view:` component is imported, a module global read by the block is rebound, and the component is rendered
- **THEN** the module namespace SHALL contain no names added by the transform and rendering SHALL observe the rebound global value

### Requirement: Construction positions run once and probed expressions evaluate once per change [REQ-RVIEW-012]

- **Boundary**: `contract`

Element, component, and `slot()` construction calls inside `with reactive_view:` SHALL run exactly once and SHALL NOT be probed; only their arguments are classified. A probed child or attribute expression SHALL evaluate once initially, seeding any resulting computed without re-evaluation, and once per dependency change. A probed child yielding elements SHALL be used as static nodes.

#### Scenario: [Contract] Pure helper calls evaluate exactly once at initial render

- **WHEN** `span[fmt(total.value)]` and `div[card_for(user)]` render inside `with reactive_view:`, where `fmt` counts calls and `card_for` returns an `Element` after reading a signal
- **THEN** `fmt` SHALL be called once initially and once per `total` change, and the `Element` returned by `card_for` SHALL be mounted once as a static child

### Requirement: Comprehensions over reactive-read sequences render through RepeatElement [REQ-RVIEW-013]

- **Boundary**: `end-user`

When the iterable of a comprehension inside `with reactive_view:` is not a `SignalBase` but evaluating it reads one or more signals (for example `items.value`, a signal-reading helper, or `records.value.items()`), the comprehension SHALL render through `RepeatElement` fed by a computed list that re-evaluates on dependency change, using promoted `key=` when present. Iterables reading zero signals SHALL expand statically.

#### Scenario: [EndUser] Comprehension over items.value reacts to appends

- **WHEN** `ul[[li[x] for x in items.value]]` and `ul[[li[x] for x in visible_items()]]` render inside `with reactive_view:`, where `visible_items()` reads `items`, and an item is appended to `items`
- **THEN** both lists SHALL render the appended item, and a comprehension over `range(3)` SHALL render three static items with zero signal consumers

### Requirement: Every control-flow path shall produce exactly one view result [REQ-RVIEW-014]

- **Boundary**: `api`

A return-mode block SHALL be the final statement of its function and every control-flow path in it SHALL end in exactly one `return`; in handle mode every path SHALL call `h.set(...)` exactly once and no statement SHALL assign to `h`. Violations and nested `reactive_view` blocks SHALL raise `WebComPyComponentException` at decoration time. Blocks MAY follow awaited statements in async setup functions.

#### Scenario: [API] Fallthrough, missing set, duplicate set, and handle reassignment fail at decoration time

- **WHEN** components define a return-mode `if` branch that falls through without `return`, a handle-mode branch omitting `banner.set(...)`, a handle-mode branch calling `banner.set(...)` twice, and a handle-mode block containing `banner = ...`
- **THEN** decoration of each component SHALL raise `WebComPyComponentException` naming the offending line, before any render or switch refresh occurs

#### Scenario: [API] Early return followed by a trailing return is accepted

- **WHEN** a return-mode block contains `if loading.value: return p["Loading"]` followed by `return ul[...]`, inside an async setup that awaited data before the block
- **THEN** decoration SHALL succeed and the component SHALL switch between the loading paragraph and the list as `loading` changes

### Requirement: Missing source shall fail decoration with guidance [REQ-RVIEW-015]

- **Boundary**: `api`

When a function referencing `reactive_view` is decorated but its source cannot be retrieved (interactive sessions, `exec`-defined code, or `.pyc`-only distributions), decoration SHALL raise `WebComPyComponentException` naming the function and stating that `with reactive_view:` requires importable `.py` source, instead of propagating the underlying lookup error.

#### Scenario: [API] Decorating an exec-defined component reports guidance

- **WHEN** a component using `with reactive_view:` is defined through `exec` of a source string and decorated with `@define_component()`
- **THEN** decoration SHALL raise `WebComPyComponentException` whose message names the function and mentions the `.py` source requirement
