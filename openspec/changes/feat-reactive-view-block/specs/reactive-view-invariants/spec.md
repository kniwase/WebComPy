# Spec Delta

## Purpose

Permanent internal mechanisms for `reactive-view` that cannot be pinned purely through public API scenarios: zero-AST-parse fast-path skipping when `reactive_view` is absent, per-code-object compilation caching with preserved Python line tables, and immediate consumer-edge disposal when a probed expression reads zero signals.

## ADDED Requirements

### Requirement: Components without reactive_view shall bypass source inspection and AST parsing [INV-RVIEW-001]

- **Boundary**: `contract`
- **Scope**: `components/_generator.py` (`define_component`), `reactive_view/_transform.py` (`maybe_transform_component_def`)

`maybe_transform_component_def` SHALL inspect `component_def.__code__.co_names` (and nested code constants) before calling `inspect.getsource` or `ast.parse`; when `"reactive_view"` is absent, `define_component` SHALL wrap the original callable untouched with zero source-file I/O or AST compilation.

#### Scenario: [Contract] Component without reactive_view performs zero inspect.getsource calls

- **WHEN** `@define_component()` decorates a setup function that does not reference `reactive_view`
- **THEN** neither `inspect.getsource` nor `ast.parse` SHALL be invoked and the original function object SHALL be preserved on `ComponentGenerator._component_def`

### Requirement: Transformed code objects shall preserve source locations and cache by code identity [INV-RVIEW-002]

- **Boundary**: `contract`
- **Scope**: `reactive_view/_transform.py` (`_COMPILED_VIEW_CACHE`, `transform_function_ast`)

`transform_function_ast` SHALL align AST line offsets to `fn.__code__.co_firstlineno` via `ast.increment_lineno` and `ast.fix_missing_locations`, compile against `fn.__code__.co_filename`, and cache transformed bytecode in `_COMPILED_VIEW_CACHE` (`WeakKeyDictionary` keyed by `CodeType`) so repeated component mounts or factory invocations never re-parse AST.

#### Scenario: [Contract] Repeated component mounts reuse cached transformed code with original file and line metadata

- **WHEN** a component using `with reactive_view:` is instantiated and mounted multiple times and raises an exception inside a branch expression
- **THEN** `ast.parse` SHALL run at most once at decoration time and the traceback frame SHALL report the original `.py` filename and source line number

### Requirement: Zero-dependency expression probes shall detach and dispose tracking nodes immediately [INV-RVIEW-003]

- **Boundary**: `contract`
- **Scope**: `reactive_view/_runtime.py` (`_wc_expr`, `_wc_switch`), `signal/_graph.py` (`consumer_destroy`)

When `_wc_expr` or `_wc_switch` evaluates a thunk inside a temporary tracking consumer and records zero producer `SignalEdge` dependencies, it SHALL call `consumer_destroy` on the probe node before returning the plain value, leaving zero retained consumer references or callbacks in the signal graph.

#### Scenario: [Contract] Zero-signal probed expression leaves zero consumer edges or owned signals

- **WHEN** `_wc_expr(lambda: "static".upper())` evaluates inside `with reactive_view:`
- **THEN** the return value SHALL be the plain `str` `"STATIC"` (not a `SignalBase`) and zero `SignalNode` consumers SHALL remain allocated
