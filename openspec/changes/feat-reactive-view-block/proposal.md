# Proposal: Scoped `with reactive_view:` AST Desugaring for Natural Python Control Flow

## Why

Even with the `tag(**attrs)[children]` expression DSL, WebComPy's run-once component setup model requires developers to manually wrap reactive expressions in `use_computed(lambda: ...)`, conditionals in `switch({"case": ..., "generator": lambda: ...})`, and loops in `repeat(seq, lambda item, key: ..., key=...)`. Adding an opt-in, block-scoped `with reactive_view:` construct processed by `@define_component()` (and an opt-in `@reactive_view` decorator for standalone view helpers) lets developers write standard Python `if`/`elif`/`else`, conditional expressions, list comprehensions, and f-strings that compile to fine-grained `SwitchElement`, `RepeatElement`, and `Computed` bindings while keeping setup initialization completely untouched and preserving 100% `pyright` / `ruff` compatibility.

## What Changes

- **Block-scoped `with reactive_view:` and `with reactive_view() as handle:`**
  - Export `reactive_view` from `webcompy.reactive_view` (and re-export on `webcompy` and `webcompy.html`).
  - Support return-block mode (`with reactive_view: return ...`) at the end of `@define_component()` setup functions and scoped-handle mode (`with reactive_view() as section_box:` with `section_box.set(...)`) for local reactive subviews embedded into larger trees.
  - Support `@reactive_view` as a function decorator for standalone helper functions outside `@define_component()`. Executing `with reactive_view` inside an undecorated function raises `WebComPyComponentException` with guidance.
- **Thin AST desugaring + runtime dependency probing**
  - Without attempting fragile static type inference in Python AST, desugar syntax inside `with reactive_view:` into lightweight runtime helpers that probe actual `Signal` reads on initial evaluation:
    - `if` / `elif` / `else` and `a if cond else b` become `SwitchElement` when evaluating a branch condition reads >= 1 signal, or collapse to the static branch value when 0 signals are read.
    - Unfiltered list comprehensions `[expr for x in seq]` bind directly to `RepeatElement(seq, ...)` when `seq` is a list `SignalBase`, extracting root `key=` metadata onto `RepeatElement`'s `key` callable (preserving `ListMutation` fast paths and eliminating Python loop-variable late-binding bugs), or evaluate as a static list when `seq` is a plain iterable.
    - Filtered or multi-clause list comprehensions `[expr for x in seq if pred]` wrap evaluation in a `Computed` list passed to `RepeatElement` with promoted `key=` reconciliation when reactive dependencies exist.
    - Unfiltered 2-variable dictionary comprehensions `[expr for k, v in mapping.items()]` (with omitted `key` or `key=k`) bind directly to the 2-argument `(value, key)` `RepeatElement` dictionary fast path when `mapping` is a `ReactiveDict` / dict `SignalBase` (aligned with the 3-overload `repeat()` contract).
    - Non-literal child and attribute expressions (including f-strings, comparisons, boolean `not`/`and`/`or`, and function calls) probe signal reads once and either bind an element-owned `Computed` or collapse to the plain static result when 0 signals are read.
- **Static identity preservation and strict compile-time purity diagnostics**
  - Leave constant literals, `on_*` event callbacks, `bind=`, `ref=`, and `key=` unwrapped so handler identity, two-way binding, DOM refs, and static-subtree optimizations remain intact.
  - Reject imperative statements (`for`, `while`, `try`, `with` other than `reactive_view`, `yield`, `await`, `nonlocal`, `global`, augmented assignments, and attribute/subscript mutations) inside `with reactive_view:` at decoration time with `WebComPyComponentException` reporting the source file and line number.

## Behavior Boundaries Affected

- `end-user`: Components authored with `with reactive_view:` update DOM text, attributes, conditional branches, and keyed list/dict items reactively across SSR, SSG, Direct Pyodide hydration, and live browser interactions with zero full-component re-execution.
- `api`: `reactive_view` (context manager + helper decorator) and `ReactiveViewSlot` (`handle.set(...)`) are added to the public API; invalid imperative constructs inside `with reactive_view:` raise `WebComPyComponentException` at definition time.
- `contract`: `@define_component()` performs zero-cost `co_names` short-circuiting when `reactive_view` is absent, caches transformed code objects per function code object with preserved filenames/line numbers, and disposes 0-dependency probe consumers without leaking signal-graph edges.

## Known Issues Addressed

- Bridges the ergonomics gap between run-once component setup and reactive DOM authoring without resorting to whole-component re-rendering or fragile `Signal` operator overloading.

## Non-goals

- Build-time AST rewriting inside `webcompy_cli` wheel building or `prebuild` (application wheels bundle `.py` sources, so runtime `inspect.getsource()` + per-code-object caching works across CPython and Direct Pyodide without extra build steps; `.pyc`-only precompilation is deferred).
- Imperative `for` loop statements inside `with reactive_view:` (list comprehensions are the single supported loop syntax).
- Operator overloading on `Signal` / `Computed` objects outside `with reactive_view:`.

## Capabilities

### New Capabilities

- `reactive-view` (`REQ-RVIEW-001` through `REQ-RVIEW-009`), `reactive-view-testing` (`TEST-RVIEW-001` through `TEST-RVIEW-009`), and `reactive-view-invariants` (`INV-RVIEW-001` through `INV-RVIEW-003`)
