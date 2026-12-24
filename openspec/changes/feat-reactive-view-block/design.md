# Design: Scoped `with reactive_view:` AST Desugaring for Natural Python Control Flow

## Context

In WebComPy, a component setup function runs once per mount to allocate signals, register lifecycle hooks, and return a reactive `Element` tree. Re-running setup on state changes (React hooks style) would violate WebComPy's fine-grained signal architecture and break SSR transfer IDs, DI scopes, and DOM refs. Conversely, rewriting an entire `@define_component()` setup function via AST would risk altering imperative initialization logic, event handler closures, and async setup calls.

## Alternatives Considered

1. **Nested `@reactive_view` function decorator only**: Requires defining an inner `def render(): ... return render()` boilerplate function and manually reconstructing `__closure__` cells when recompiling nested function ASTs.
2. **Whole-component AST transformation**: Risks miscompiling setup side effects, local state mutations inside event handlers, and async setup awaits.
3. **Scoped `with reactive_view:` inside `@define_component()` (plus `@reactive_view` for standalone helpers)**: Selected. `@define_component()` inspects the function AST only when `"reactive_view"` appears in `fn.__code__.co_names`, transforms solely the AST subtree inside `with reactive_view:` blocks, and compiles the enclosing function in its original module namespace — letting CPython's own compiler bind all local and closure variables naturally with zero cell-surgery hacks.

## Key Decisions

### 1. Same-Function AST Rewriting and `co_names` Fast Path

When `@define_component()` (or `@reactive_view`) decorates `fn`:
1. Fast check: `@define_component()` inspects `fn.__code__.co_names` (and nested code objects) and skips AST parsing entirely when `"reactive_view"` is absent. When present, `@define_component()` transforms only `with reactive_view` blocks inside the setup function. For standalone helper functions outside `@define_component()`, `@reactive_view` transforms `with reactive_view` blocks inside the helper, or transforms the helper's pure return body directly when no inner `with` block is used.
2. Source retrieval uses `inspect.getsource(fn)`, `textwrap.dedent`, `ast.parse`, and `ast.increment_lineno(..., fn.__code__.co_firstlineno - 1)` so tracebacks, debugger breakpoints, and `WebComPyComponentException` diagnostics point to the exact original file and line number.
3. Transformed code objects are cached in a `WeakKeyDictionary` keyed by original `CodeType`. Because both CPython and browser Direct Pyodide wheels include `.py` sources, this works identically in dev server, SSR, SSG, single-file HTML builds, and browser tests.

### 2. Runtime Dependency-Probing Helpers

Because Python variables lack static types at AST time, AST desugaring emits calls to internal runtime helpers rather than guessing which expressions read signals:
- **Expression probe**: Evaluates `thunk()` once inside an isolated reactive tracking scope. If zero `SignalNode` producers were read, the temporary tracking consumer is disposed immediately and the plain static value is returned (preserving static-subtree eligibility and avoiding orphan graph edges). If one or more producers were read, a `Computed(thunk)` is returned.
- **Conditional probe**: Evaluates branch condition `cond_thunk()` via a probe. If static and truthy, immediately returns `branch_thunk()` (skipping subsequent branches); if static and falsy, proceeds to the next `elif`/`else` without allocating a `SwitchElement`. Once any evaluated condition reads a signal, constructs a `SwitchElement` from that reactive branch onward.
- **Comprehension probe (aligned with 3-overload `repeat()`)**:
  - `[body for x in seq]` (single clause, zero `if` filters): inspects `seq` at runtime. If `isinstance(seq, SignalBase)` and its value is a `list`: if `body` carries promoted `key_fn`, calls `RepeatElement(seq, lambda x, _k: body_without_key, key=key_fn)` (2-arg keyed overload); otherwise calls `RepeatElement(seq, lambda x: body)` (1-arg unkeyed overload). If `seq` is not a `SignalBase` and no reactive signal was read while evaluating `seq`, evaluates `[...]` as a plain Python list.
  - `[body for k, v in mapping.items()]` (single `.items()` call on `mapping`, 2-tuple target, zero `if` filters, and `key` omitted or `key=k`): if `isinstance(mapping, SignalBase)` and its value is a `dict`, calls `RepeatElement(mapping, lambda v, k: body_without_key)` (2-arg dict overload, preserving `DictMutation` reconciliation).
  - Filtered or multi-clause comprehensions (`[body for x in seq if pred]` or transformed dict comprehensions): probes reactive reads across iteration; when reactive, wraps list evaluation in `Computed(lambda: ...)` and passes it to `RepeatElement` (using `key_fn` when `key=` is present on `body`).

### 3. Scoped Handle (`with reactive_view() as box:`)

For partial views inside a component, `with reactive_view() as box:` initializes a `ReactiveViewSlot` before the desugared conditional/expression tree, rewrites `box.set(expr)` branches into return leaves of the synthesized `SwitchElement` / expression thunk, and binds `box` to the resulting `ElementAbstract` node so it can be placed directly inside parent `[...]` child brackets.
