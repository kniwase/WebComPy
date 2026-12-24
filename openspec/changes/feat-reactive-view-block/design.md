# Design: Scoped `with reactive_view:` AST Desugaring for Natural Python Control Flow

## Context

In WebComPy, a component setup function runs once per mount to allocate signals, register lifecycle hooks, and return a reactive `Element` tree. Re-running setup on state changes (React hooks style) would violate WebComPy's fine-grained signal architecture and break SSR transfer IDs, DI scopes, and DOM refs. Conversely, rewriting an entire `@define_component()` setup function via AST would risk altering imperative initialization logic, event handler closures, and async setup calls.

## Alternatives Considered

1. **Nested `@reactive_view` function decorator only**: Requires defining an inner `def render(): ... return render()` boilerplate function for every component view.
2. **Whole-component AST transformation**: Risks miscompiling setup side effects, local state mutations inside event handlers, and async setup awaits.
3. **Scoped `with reactive_view:` inside `@define_component()` (plus `@reactive_view` for standalone helpers)**: Selected. `@define_component()` inspects the function AST only when `"reactive_view"` appears in `fn.__code__.co_names`, `co_freevars`, or `co_varnames` (recursively across nested code objects), transforms solely the AST subtree inside `with reactive_view:` blocks, and rebuilds the function with its original closure cells, defaults, and globals (see §2).

## Key Decisions

### 1. The `reactive_view` Object and Its Single Import Path

- `reactive_view` lives only in the `webcompy.reactive_view` submodule, which is registered as a lazily loaded top-level submodule. Because PEP 562 submodule resolution and `import webcompy.reactive_view` both bind the package attribute `webcompy.reactive_view` to the module, re-exporting a same-named function from `webcompy` (or from `webcompy.html`) would be shadowed or import-order dependent. The canonical spelling is therefore `from webcompy.reactive_view import reactive_view`.
- The object is a stateless singleton instance of a small class implementing:
  - `__enter__` / `__exit__`, so `with reactive_view:` (no parentheses) is syntactically valid. Transformed code never executes these, so `__enter__` always raises `WebComPyComponentException` with guidance to use `@define_component()` or `@reactive_view`.
  - `__call__()` with no arguments returning a new `ReactiveViewSlot` context manager for `with reactive_view() as h:`. Its `__enter__` raises the same exception when untransformed.
  - `__call__(fn)` with one callable returning the transformed function, so `@reactive_view` works as a decorator. Typing uses overloads (`() -> ReactiveViewSlot`, `(F) -> F`).
- The transform recognizes blocks by the bare name `reactive_view` (the same token the bytecode fast path checks across `co_names`, `co_freevars`, and `co_varnames`); aliased imports are not recognized and fall through to the runtime `__enter__` error. Holding no runtime state keeps the singleton free of app-scoped state.

### 2. AST Rewriting, Closure-Preserving Reconstruction, and the Bytecode Fast Path

When `@define_component()` (or `@reactive_view`) decorates `fn`:
1. **Fast check**: for `@define_component()`, inspect `fn.__code__.co_names`, `co_freevars`, and `co_varnames` (recursively across nested code constants in `co_consts`) and skip AST work entirely when `"reactive_view"` is absent from all three. Checking `co_freevars` ensures closure-captured imports inside factory or test functions (which Python compiles to `LOAD_DEREF` rather than `LOAD_GLOBAL`) are never silently skipped. If `fn` is a wrapper produced by another decorator, its code lacks the name, so the fast path skips it and any block inside the wrapped function surfaces the runtime `__enter__` error. Standalone `@reactive_view` explicitly opts into transformation and therefore bypasses the bytecode skip even when the function body contains no inner `with reactive_view:` block.
2. **Source retrieval**: `inspect.getsource(fn)`, `textwrap.dedent`, `ast.parse`, and `ast.increment_lineno(..., fn.__code__.co_firstlineno - 1)` so tracebacks, breakpoints, and diagnostics point to the original file and line. If source lookup fails (interactive sessions, `exec`-defined code, `.pyc`-only distributions), decoration raises `WebComPyComponentException` naming the function and the `.py` source requirement instead of a raw `OSError`.
3. **Reconstruction**: Compiling the rewritten function at module level would turn its free variables into globals, breaking components defined inside factories or test functions. Instead the rewritten `def` is compiled inside a synthetic outer function whose parameters are the original free-variable names plus the `_wc_*` runtime helpers. The inner code object taken from the outer code's constants therefore has the right free variables; the final function is built with `types.FunctionType(code, fn.__globals__, fn.__name__, fn.__defaults__, closure)`, where `closure` maps each name in the new `co_freevars` to the original cell (for captured variables) or to a fresh cell holding the helper. `__kwdefaults__`, `__annotations__`, `__qualname__`, `__module__`, `__doc__`, and `__dict__` are copied. Module globals stay live (the real module dictionary is used, never a snapshot) and no helper name is written into it.
4. **Caching**: transformed `CodeType` objects are cached in a `WeakKeyDictionary` keyed by the original `CodeType`. Only code is cached; functions are rebuilt per decoration so nested definitions decorated repeatedly get fresh closures while parsing happens once per code object. Because application wheels ship `.py` sources, this works identically in the dev server, SSR, SSG, browser tests, and single-file HTML builds; the single-file case is covered by a verification task.

### 3. Grammar per Mode and Decoration-Time Completeness

Inside a block only a small statement grammar is allowed, so the transform never has to guess imperative semantics:

| Mode | Allowed statements | Path rule (checked at decoration time) |
| --- | --- | --- |
| Return (`with reactive_view:`) | `if` / `elif` / `else`, `return expr`, single-name assignment, `pass` | The block is the last statement of the function; every path ends in exactly one `return` (an `if` without `else` followed by a trailing `return` is the usual early-return form) |
| Handle (`with reactive_view() as h:`) | `if` / `elif` / `else`, `h.set(expr)` as a statement, single-name assignment (excluding `h`), `pass` | Every path calls `h.set(...)` exactly once; assigning to `h` is rejected |
| Standalone helper (`@reactive_view` without inner block) | Same as Return mode (`if` / `elif` / `else`, `return expr`, single-name assignment, `pass`) | Applies Return-mode completeness rules to the entire function body (when an `@reactive_view` helper contains a `with reactive_view:` block, only that block is transformed and preceding setup statements remain untouched) |

- Expressions outside lambda bodies may not use `:=`, `await`, or `yield`; nested `def` / `class`, loops, `try`, `with`, `del`, `global`, `nonlocal`, imports, augmented and attribute/subscript assignments, and nested `reactive_view` blocks are rejected.
- Lambda bodies are neither validated nor transformed: they are where event handlers legitimately call side-effecting functions.
- Because missing and duplicate `set` calls (and return-mode fallthrough) are detected statically, no such error can surface later during a switch refresh or through error-boundary routing.
- Blocks may appear in `async def` setup functions after awaited statements; the block itself cannot await.
- Single-name assignments inside a branch become locals of that branch's synthesized thunk. Inside `with reactive_view() as h:`, assigning to the handle identifier `h` itself (`h = ...`) is rejected at decoration time with `WebComPyComponentException` so locals cannot shadow `h` while syntactic `h.set(expr)` rewriting still targets the slot.

### 4. Position Classification and Runtime Dependency Probes

Because Python variables lack static types at AST time, the transform classifies AST positions and emits calls to internal runtime helpers that probe actual signal reads:

| Position inside a block | Treatment |
| --- | --- |
| Element, component, or `slot()` construction call (`tag(...)`, `tag[...]`, `Comp(...)`, `Comp[...]`, `slot(...)[...]`) | Executed exactly once, never probed; its arguments are classified by this table |
| Child item in `[...]` that is not a construction call, literal, conditional, or comprehension | Probed as a text/child leaf |
| Element attribute keyword value, and each value of a literal `cls` / `style` / `attrs` dict or list | Probed |
| `on_*`, `bind`, `ref`, `key`, `preserve_children` values; component props (positional or keyword); `slot()` generator arguments | Passed raw, never probed |
| Lambda bodies | Untransformed |
| `if` / ternary conditions | Conditional probe |
| Comprehensions | Comprehension probe |

- **Expression probe and evaluation count**: the probe creates a framework-owned computed and performs its first evaluation inside it. If zero producers were read, the computed is destroyed immediately and the plain value is returned (keeping static-subtree eligibility and leaving no edges). Otherwise that first result seeds the computed, so the expression is evaluated exactly once at initial render and once per dependency change afterwards. If a probed child evaluates to an `ElementAbstract` (or a list of them, e.g. a helper returning an element), tracking is discarded and the nodes are used as static children, since a computed element is not a valid child.
- **Ownership**: every probe computed is the framework-owned computed kind that elements already claim, and is claimed by exactly one owner — the element whose attribute or text it drives, the `SwitchElement` it conditions, or the `RepeatElement` it feeds. Teardown and branch replacement therefore destroy it, and repeated toggles leave no lingering consumer edges.
- **Conditional probe**: evaluates branch conditions in order. A static truthy condition returns that branch directly; a static falsy one moves on. Once a condition reads a signal, a `SwitchElement` is built from that branch onward, with each condition and branch thunk owned by the switch.
- **Comprehension probe (aligned with the 3-overload `repeat()`)**:
  - `[body for x in seq]` with `seq` a list `SignalBase`: `RepeatElement(seq, lambda x, _k: body, key=key_fn)` when `body`'s root call carries `key=`, otherwise `RepeatElement(seq, lambda x: body)`.
  - `[body for k, v in mapping.items()]` with `mapping` a dict `SignalBase`, no filter, and `key` omitted or `key=k`: the 2-argument dict overload, preserving `DictMutation` reconciliation.
  - Any other comprehension (filters, multiple clauses, re-keyed dict comprehensions, or an iterable that is not a `SignalBase` such as `items.value`, `get_items()`, or `records.value.items()`): the whole list evaluation is probed. If it reads signals, a framework-owned computed list feeds `RepeatElement`, keyed by the promoted `key=` when present; if it reads none, the list expands statically.
- **Key promotion**: `key=` on the root element or component call of `body` is removed from the node and becomes the repeat key function. For components, `key` is a reserved invocation keyword, so it never reaches props.

### 5. Scoped Handle (`with reactive_view() as h:`)

`with reactive_view() as h:` creates a `ReactiveViewSlot`. The transform rewrites each `h.set(expr)` leaf into the return value of the synthesized conditional/expression thunk and binds `h` to the resulting embeddable node. `set` accepts anything a single `[...]` child accepts (elements, strings, numbers, signals, `None` rendering nothing); lists and tuples are wrapped in one `FragmentElement`. Like any node, a handle can be adopted only once; embedding it a second time raises `WebComPyComponentException`.
