# Proposal: Scoped `with reactive_view:` AST Desugaring for Natural Python Control Flow

## Why

Even with the `tag(**attrs)[children]` expression DSL, WebComPy's run-once component setup model requires developers to manually wrap reactive expressions in `use_computed(lambda: ...)`, conditionals in `switch({"case": ..., "generator": lambda: ...})`, and loops in `repeat(seq, lambda item, key: ..., key=...)`. Adding an opt-in, block-scoped `with reactive_view:` construct processed by `@define_component()` (and an opt-in `@reactive_view` decorator for standalone view helpers) lets developers write standard Python `if`/`elif`/`else`, conditional expressions, list comprehensions, and f-strings that compile to fine-grained `SwitchElement`, `RepeatElement`, and `Computed` bindings while keeping setup initialization completely untouched and preserving 100% `pyright` / `ruff` compatibility.

## What Changes

- **Single canonical import and object protocol**
  - Export `reactive_view` and `ReactiveViewSlot` only from the lazily loaded `webcompy.reactive_view` submodule; `webcompy.reactive_view` always resolves to that submodule regardless of import order, and neither `webcompy` nor `webcompy.html` re-exports the object.
  - `reactive_view` is a stateless singleton supporting `with reactive_view:` (return-block mode), `with reactive_view() as handle:` (scoped-handle mode returning a `ReactiveViewSlot`), and `@reactive_view` (standalone helper decorator). Executing either block form in an untransformed function raises `WebComPyComponentException` with guidance.
- **Block-scoped modes and handles**
  - Return-block mode (`with reactive_view: return ...`) is the final statement of a `@define_component()` setup function (async setups may await before the block).
  - Scoped-handle mode (`with reactive_view() as section_box:` with `section_box.set(...)`) embeds a local reactive subview into a larger tree. `set` accepts any single child accepted by `[...]` (`None` renders nothing; lists/tuples wrap in one fragment); embedding the same handle twice raises `WebComPyComponentException`.
- **Closure-preserving reconstruction**
  - Transformed functions keep their closure cells, defaults, annotations, names, and module, and resolve globals live from the original module namespace without writing helper names into it, so nested components and factory-defined helpers behave like their untransformed definitions.
- **Thin AST desugaring + runtime dependency probing**
  - Positions are classified: element, component, and `slot()` construction calls run exactly once and are never probed; only their arguments are classified. Constant literals, `on_*`, `bind`, `ref`, `preserve_children`, `key`, component props, `slot()` generators, and lambda bodies are passed through unwrapped.
  - Probed child and attribute expressions (f-strings, comparisons, boolean operators, helper calls) evaluate once initially, seed any resulting element-owned `Computed` without re-evaluation, and re-evaluate once per dependency change; zero-read expressions collapse to their static value.
  - `if` / `elif` / `else` and `a if cond else b` become `SwitchElement` when the condition reads ≥ 1 signal, or collapse to the static branch otherwise.
  - Unfiltered list comprehensions over a list `SignalBase` bind directly to `RepeatElement` with root `key=` promotion (HTML DSL elements and components); filtered/multi-clause comprehensions feed a computed list; unfiltered `mapping.items()` comprehensions over a `ReactiveDict` use the 2-argument dictionary overload.
  - Comprehensions whose iterable is not a `SignalBase` but reads signals when evaluated (for example `items.value` or a signal-reading helper) render through `RepeatElement` fed by a re-evaluating computed list; zero-read iterables expand statically.
  - Probe-created computeds are framework-owned, claimed by exactly one owner, and destroyed with that owner.
- **Per-mode grammar and decoration-time diagnostics**
  - Each block is validated against an allow-list grammar: statements are limited to `if`/`elif`/`else`, single-name assignment, `pass`, and `return expr` (return mode) or `h.set(expr)` (handle mode); `:=`, `await`, and `yield` are rejected outside lambda bodies.
  - Every control-flow path must end in exactly one `return` (return mode) or call `h.set(...)` exactly once (handle mode); nested `reactive_view` blocks are rejected.
  - Violations raise `WebComPyComponentException` at decoration time naming the construct, filename, and line. Decorating a function whose source cannot be retrieved (interactive sessions, `exec`, `.pyc`-only) raises `WebComPyComponentException` stating the `.py` source requirement.

## Behavior Boundaries Affected

- `end-user`: Components authored with `with reactive_view:` update DOM text, attributes, conditional branches, and keyed list/dict items reactively across SSR, SSG, single-file HTML builds, Direct Pyodide hydration, and live browser interactions with zero full-component re-execution.
- `api`: `reactive_view` (context manager, handle factory, and helper decorator) and `ReactiveViewSlot` (`handle.set(...)`) are added to the public API under `webcompy.reactive_view`; grammar, completeness, and missing-source violations raise `WebComPyComponentException` at definition time.
- `contract`: `@define_component()` performs zero-cost bytecode name short-circuiting (`co_names`/`co_freevars`/`co_varnames`) when `reactive_view` is absent, caches transformed code objects per function code object with preserved filenames/line numbers, rebuilds functions through closure cells without mutating module globals, runs construction calls once, and keeps probe-created computeds owned by exactly one element so teardown and 0-dependency probes leave no signal-graph edges.

## Known Issues Addressed

- Bridges the ergonomics gap between run-once component setup and reactive DOM authoring without resorting to whole-component re-rendering or fragile `Signal` operator overloading.

## Non-goals

- Build-time AST rewriting inside `webcompy_cli` wheel building or `prebuild` (application wheels bundle `.py` sources, so runtime `inspect.getsource()` + per-code-object caching works across CPython and Direct Pyodide without extra build steps; `.pyc`-only precompilation is deferred and reported by the missing-source error).
- Imperative `for` loop statements inside `with reactive_view:` (list comprehensions are the single supported loop syntax).
- Recognizing aliased imports of `reactive_view` (blocks are recognized by the bare name `reactive_view` only).
- Operator overloading on `Signal` / `Computed` objects outside `with reactive_view:`.

## Capabilities

### New Capabilities

- `reactive-view` (`REQ-RVIEW-001` through `REQ-RVIEW-015`), `reactive-view-testing` (`TEST-RVIEW-001` through `TEST-RVIEW-015`), and `reactive-view-invariants` (`INV-RVIEW-001` through `INV-RVIEW-005`)
