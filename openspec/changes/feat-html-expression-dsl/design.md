# Design: Pythonic Call-and-Subscript HTML Expression DSL and Unified Component Slots

## Context

WebComPy runs across standard CPython 3.12+ on the server (SSR, SSG, ASGI, unit/acceptance suites) and Direct Pyodide in the browser. A primary Python view DSL must therefore work identically on Python 3.12, 3.13, and 3.14 without custom file extensions, external preprocessors, or IDE plugins, while producing standard `Element` and `Component` nodes understood by the existing DOM port, hydration, and static-subtree pipelines.

## Alternatives Considered

1. **Python 3.14 Template Strings (PEP 750 `t"..."`)**: Rejected as the primary DSL because requiring Python 3.14 would drop Python 3.12 and 3.13 support on CPython SSR/ASGI servers.
2. **Indentation-driven `with div():` context-manager builder**: Rejected because `with` blocks turn element construction from expressions into side-effecting statements, degrading composability when passing elements as variables, helper return values, conditional expressions, or component slots, and adding `with` boilerplate on every container tag.
3. **Pipe-modifier style (`button("+1") | on_click(inc)`)**: Rejected as unfamiliar to mainstream Python developers compared with keyword arguments and indexing.
4. **Call-and-subscript expression DSL (`tag(**attrs)[children]`)**: Selected. Separating attributes in `(...)` from children in `[...]` removes empty `{}` dictionaries, keeps every node a pure immutable expression, and enables full static keyword typing in `.pyi` stubs.

## Key Decisions

### 1. Immutable `ElementFactory` and `Element.__getitem__`

Each lowercase tag factory is an `ElementFactory` instance implementing both `__call__(**kwargs) -> Element` and `__getitem__(children) -> Element`. Calling `div(cls="card")` returns an `Element` with normalized attributes and empty children; indexing that `Element` with `[h1["Title"], p["Body"]]` clones the element configuration with the flattened child tuple rather than mutating `_children` in place. Consequently, shared base elements (for example `badge = span(cls="badge")`) can be indexed multiple times (`badge["New"]`, `badge["Beta"]`) without cross-instance mutation.

For void HTML elements (`area`, `base`, `br`, `col`, `embed`, `hr`, `img`, `input_`, `link`, `meta`, `source`, `track`, `wbr`), attempting to attach children via `[...]` raises `WebComPyException` immediately. When an `ElementFactory` for a void tag is placed directly inside a parent's `[...]` child sequence without calling `()` (such as `p["Line 1", br, "Line 2"]`), child normalization materializes a zero-attribute element (`NewLine()` for `br`, `Element(tag, ...)` for `hr` / `wbr`).

### 2. Attribute Normalization and Rich `cls` / `style` Compilation

Keyword parsing partitions arguments in a single pass:
- Both `cls` and `class_` normalize to `"class"`; passing both in the same call raises `TypeError`, and colliding with `"class"` inside `attrs={...}` also raises `TypeError`.
- `for_` normalizes to `"for"`; other trailing single underscores are stripped (`async_` -> `"async"`), and remaining underscores convert to hyphens (`aria_expanded` -> `"aria-expanded"`, `data_wc_test` -> `"data-wc-test"`).
- `attrs={...}` merges literal attribute names verbatim (for example `{"hx-get": "/items", "xml:lang": "ja"}`), raising `TypeError` on duplicate effective attribute names.
- Rich `cls` values avoid unnecessary reactive wrappers: if a list or dict contains only static strings/booleans, it compiles once at element construction into a space-joined string (or omits `"class"` if empty). Only when at least one list item or dict predicate is a `SignalBase` does the builder create an element-owned `Computed[str]` joining active tokens.
- Rich `style` dictionaries follow the same static-vs-reactive split: pure static dictionaries serialize once (`"margin-top: 8px; color: red;"`), whereas dictionaries containing any `SignalBase` value create an element-owned `Computed[str]` omitting entries whose current value is `None` or `False`.

### 3. Unified Component Props, `slot()`, and `RouterLink[...]`

`ComponentGenerator.__call__` supports three mutually exclusive prop forms:
1. `Comp()` -> `props = None`
2. `Comp(props_obj)` -> `props = props_obj` (preserving existing `dict`, `TypedDict`, `dataclass`, and `RouterContext` callers)
3. `Comp(key1=val1, key2=val2)` -> `props = {"key1": val1, "key2": val2}` (with `slots=` reserved for legacy slot dictionaries; passing both a positional `props_obj` and extra `**kwargs` raises `TypeError`)

`ComponentGenerator.__getitem__` (`Comp[...]`) is shorthand for `Comp()[...]`. Indexing a `Component` with `[...]` partitions flattened children into `SlotEntry` items created by `slot(...)` and regular child nodes:
- Regular child nodes assemble into the `"default"` slot generator `lambda: children_tuple` (or single child).
- `slot("header")[...]` registers `"header"` with an eager tuple-backed generator; `slot("footer", lambda: ...)` and `slot(lambda: ...)` register lazy `NodeGenerator` callables without evaluating them during parent setup.
- Duplicate slot names (including providing both regular children and `slot("default", ...)` or combining `slots={...}` with `[...]`) raise `WebComPyComponentException`.

`RouterLink` makes `text` default to `None` and implements `__getitem__` returning a new `TypedRouterLink` configured with the flattened child list, rejecting calls that supply both non-empty `text=` and `[...]` children.
