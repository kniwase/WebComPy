# reactive-view-invariants Specification

## Purpose

Permanent internal mechanisms for `reactive-view` that cannot be pinned purely through public API scenarios: zero-AST-parse fast-path skipping when `reactive_view` is absent, per-code-object compilation caching with preserved Python line tables, closure-preserving function reconstruction without module namespace writes, immediate disposal of zero-dependency probes, and framework ownership of every probe-created computed.

## Requirements

### Requirement: Components without reactive_view shall bypass source inspection and AST parsing [INV-RVIEW-001]

- **Boundary**: `contract`
- **Scope**: `components/_generator.py` (`define_component`), `reactive_view/_transform.py` (`maybe_transform_component_def`)

`maybe_transform_component_def` SHALL check `co_names`, `co_freevars`, and `co_varnames` across `component_def.__code__` and nested code constants before `inspect.getsource` or `ast.parse`; if `"reactive_view"` is absent, `define_component` SHALL keep the callable untouched with zero source I/O or parsing.

#### Scenario: [Contract] Component without reactive_view performs zero inspect.getsource calls

- **WHEN** `@define_component()` decorates a setup function that does not reference `reactive_view`
- **THEN** neither `inspect.getsource` nor `ast.parse` SHALL be invoked and the original function object SHALL be preserved on `ComponentGenerator._component_def`

#### Scenario: [Contract] Closure-captured reactive_view in co_freevars is still transformed

- **WHEN** a factory function imports `reactive_view` locally and defines a `@define_component()` referencing `with reactive_view:` so `"reactive_view"` appears in `co_freevars` rather than `co_names`
- **THEN** `maybe_transform_component_def` SHALL NOT skip the component and SHALL transform its `with reactive_view:` block

### Requirement: Transformed code objects shall preserve source locations and cache by code identity [INV-RVIEW-002]

- **Boundary**: `contract`
- **Scope**: `reactive_view/_transform.py` (`_COMPILED_VIEW_CACHE`, `transform_function_ast`)

`transform_function_ast` SHALL align line offsets to `co_firstlineno`, compile against `co_filename`, and cache only transformed `CodeType` objects (never functions or closures) in `_COMPILED_VIEW_CACHE`, a `WeakKeyDictionary` keyed by the original `CodeType`. This pure process-wide memo holds no app-scoped state and is exempt from `INV-ARCH-004`.

#### Scenario: [Contract] Repeated component mounts reuse cached transformed code with original file and line metadata

- **WHEN** a component using `with reactive_view:` is instantiated and mounted multiple times and raises an exception inside a branch expression
- **THEN** `ast.parse` SHALL run at most once at decoration time and the traceback frame SHALL report the original `.py` filename and source line number

#### Scenario: [Contract] Re-decorating a nested definition reuses cached code with fresh closures

- **WHEN** a factory function defining a nested `with reactive_view:` component is called twice with different captured values
- **THEN** `ast.parse` SHALL run once in total and the two resulting functions SHALL share one transformed `CodeType` while holding distinct closure cells

### Requirement: Zero-dependency expression probes shall detach and dispose tracking nodes immediately [INV-RVIEW-003]

- **Boundary**: `contract`
- **Scope**: `reactive_view/_runtime.py` (`_wc_expr`, `_wc_switch`, `_wc_repeat`), `signal/_graph.py` (`consumer_destroy`)

When `_wc_expr`, `_wc_switch`, or `_wc_repeat` evaluates a thunk inside a temporary tracking consumer and records zero producer `SignalEdge` dependencies, it SHALL call `consumer_destroy` on the probe node before returning the plain value, leaving zero retained consumer references or callbacks in the signal graph.

#### Scenario: [Contract] Zero-signal probed expression leaves zero consumer edges or owned signals

- **WHEN** `_wc_expr(lambda: "static".upper())` evaluates inside `with reactive_view:`
- **THEN** the return value SHALL be the plain `str` `"STATIC"` (not a `SignalBase`) and zero `SignalNode` consumers SHALL remain allocated

### Requirement: Probe-created computeds shall be framework-owned and destroyed with their owner [INV-RVIEW-004]

- **Boundary**: `contract`
- **Scope**: `reactive_view/_runtime.py`, `signal/_computed.py` (`_OwnedComputed`, `_claim_owned_computed`)

Each computed that `_wc_expr`, `_wc_switch`, or `_wc_repeat` creates for a reactive probe SHALL be an `_OwnedComputed` claimed through `_claim_owned_computed` by exactly one owning element, `SwitchElement`, or `RepeatElement`, so owner teardown or branch replacement destroys it.

#### Scenario: [Contract] Repeated branch toggles and teardown leave zero lingering consumer edges

- **WHEN** a `with reactive_view:` component with reactive text, attribute, conditional, and comprehension probes toggles its branches 100 times and is then unmounted
- **THEN** the number of consumer edges on the source signals SHALL return to the pre-mount count after every toggle cycle and SHALL be zero after unmount

### Requirement: Reconstruction shall bind helpers through closure cells and keep original globals [INV-RVIEW-005]

- **Boundary**: `contract`
- **Scope**: `reactive_view/_transform.py` (`_rebuild_function`)

`_rebuild_function` SHALL compile the transformed AST inside a synthetic outer function whose locals are the original free variables and the `_wc_*` helpers, then call `types.FunctionType` with the original `__globals__`, defaults, and closure cells ordered by the new `co_freevars`, copying the remaining metadata. Helpers SHALL bind via new cells, never `__globals__` writes.

#### Scenario: [Contract] Helper names never appear in module globals

- **WHEN** a module defining nested and module-level `with reactive_view:` components is imported and every component is rendered
- **THEN** no `_wc_*` name SHALL exist in the module's `__dict__` and each transformed function's `__globals__` SHALL be the original module dictionary object
