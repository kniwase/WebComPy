# Design: Pythonic Call-and-Subscript HTML Expression DSL and Unified Component Slots

## Context

WebComPy runs across standard CPython 3.12+ on the server (SSR, SSG, ASGI, unit/acceptance suites) and Direct Pyodide in the browser. A primary Python view DSL must therefore work identically on Python 3.12, 3.13, and 3.14 without custom file extensions, external preprocessors, or IDE plugins, while producing standard `Element` and `Component` nodes understood by the existing DOM port, hydration, and static-subtree pipelines.

## Alternatives Considered

1. **Python 3.14 Template Strings (PEP 750 `t"..."`)**: Rejected as the primary DSL because requiring Python 3.14 would drop Python 3.12 and 3.13 support on CPython SSR/ASGI servers.
2. **Indentation-driven `with div():` context-manager builder**: Rejected because `with` blocks turn element construction from expressions into side-effecting statements, degrading composability when passing elements as variables, helper return values, conditional expressions, or component slots, and adding `with` boilerplate on every container tag.
3. **Pipe-modifier style (`button("+1") | on_click(inc)`)**: Rejected as unfamiliar to mainstream Python developers compared with keyword arguments and indexing.
4. **Call-and-subscript expression DSL (`tag(**attrs)[children]`)**: Selected. Separating attributes in `(...)` from children in `[...]` removes empty `{}` dictionaries, keeps every node a pure immutable expression, and enables full static keyword typing in `.pyi` stubs.

## Key Decisions

### 1. Tag Catalog, Module Identity, and Void Tags

- **Catalog**: The lowercase catalog mirrors the existing element catalog exactly — the `HtmlTags` literal names plus `br` (which today exists only as the uppercase `BR` / `NewLine` factory). No new tags (`base`, `link`, `meta`, `title`, `script`, `style`, `template`, `search`, HTML `<slot>`) are added in this change, so `HtmlTags`, the uppercase factories, and hydration need no updates. A parity test pins one lowercase and one uppercase factory per catalog tag.
- **Module identity**: `webcompy.html` is a real submodule registered as a lazily loaded top-level submodule, so `from webcompy import html`, `import webcompy.html`, and attribute access on `webcompy` all resolve to the same module object regardless of import order. Because that module is what `from webcompy import html` yields, it also re-exports the uppercase factories, making `html.DIV(...)` and `html.div(...)` available on one namespace. `webcompy.elements.html` gains the same lowercase factory objects (identity-equal). To keep `from webcompy.html import *` from shadowing Python builtins, `__all__` on `webcompy.html` (and `webcompy.elements.html`) includes `del_`, `input_`, `map_`, and `object_` while excluding `input`, `map`, and `object`; those three remain accessible as module attributes (`html.input`, `html.map`, `html.object`) and are declared in the `.pyi` stubs.
- **Void tags**: The void factory set is the catalog intersected with the server HTML serializer's void set: `area`, `br`, `col`, `embed`, `hr`, `img`, `input_`, `param`, `source`, `track`, `wbr`. `base`, `link`, and `meta` are serializer-void but outside the catalog, so they have no factory. A test asserts this equality so the DSL never freezes a third divergent void list. Any uncalled void factory placed in a `[...]` child sequence materializes as a zero-attribute element (`NewLine()` for `br`).

### 2. Immutable `ElementFactory`, Retained Configuration, and `Element.__getitem__`

Each lowercase tag factory is an `ElementFactory` instance implementing `__call__(**kwargs) -> Element` and `__getitem__(children) -> Element`. Element construction expands `bind=` in place (popping it, adding listeners, appending textarea children, and creating radio `checked` computeds that the first owning element claims) and creates element-owned computeds for rich `cls` / `style`. Cloning from the expanded state would therefore share claimed computeds and binding state between elements, violating the at-most-one-owner rule for framework-derived values.

To avoid this, factory-built elements retain their normalized **pre-expansion configuration** (normalized keyword attributes, raw `bind=` / `ref=` / `on_*` values, and the raw rich `cls` / `style` inputs). `element[children]` builds the derived element from that configuration through the normal constructor path, with shallow-copied attribute and event containers, so each derived element re-runs `bind=` expansion and creates its own owned computeds. Discarded intermediate factory-built elements in two-stage `tag(cls=..., style=..., bind=...)[children]` expressions should likewise avoid leaving lingering signal consumer edges (for example, by deferring reactive `cls`/`style` computed creation and `:bind` expansion until render or mount, or by detaching them). Shared base elements (`badge = span(cls={"active": flag})`) can be indexed repeatedly (`badge["New"]`, `badge["Beta"]`) and every derived element owns and tears down its own derived state.

Special cases:
- `ref=` cannot meaningfully target several mounted elements, so the second subscript of a `ref=`-carrying element raises `WebComPyException`.
- `textarea(bind=sig)[...]` conflicts with the binding-generated text child and raises through the existing `:bind` contract.
- Elements built by uppercase factories retain no configuration; subscripting them raises `WebComPyException`.

### 3. Attribute Normalization and Rich `cls` / `style` Compilation

Keyword parsing partitions arguments in a single pass:
- Both `cls` and `class_` normalize to `"class"`; passing both in the same call raises `TypeError`, and colliding with `"class"` inside `attrs={...}` also raises `TypeError`.
- `for_` normalizes to `"for"`; other trailing single underscores are stripped (`async_` -> `"async"`), and remaining underscores convert to hyphens (`aria_expanded` -> `"aria-expanded"`, `data_wc_test` -> `"data-wc-test"`).
- `attrs={...}` merges literal attribute names verbatim (for example `{"hx-get": "/items", "xml:lang": "ja"}`), raising `TypeError` on duplicate effective attribute names.
- Rich `cls` values avoid unnecessary reactive wrappers: purely static lists/dicts compile once into a space-joined string (or omit `"class"` if empty). Omission is identity-based (`is None`, `is False`) plus `""`, so no other falsy value is silently dropped; duplicate tokens keep their first occurrence. Only when at least one item or predicate is a `SignalBase` does the builder create an element-owned computed.
- Rich `style` dictionaries follow the same static-vs-reactive split. Entries whose value `is None`, `is False`, or equals `""` are omitted, numeric `0` serializes (`margin-top: 0`), and `True` raises `TypeError` because it has no CSS meaning.
- `bind=` validation is not re-specified: it delegates to the existing `:bind` contract, which raises `WebComPyException` for non-writable signals and value-type mismatches. `on_*`, `ref=`, and `preserve_children=` type errors raise `TypeError`.

### 4. Unified Component Props, Deferred Setup, `slot()`, and `RouterLink[...]`

**Invocation forms.** `ComponentGenerator.__call__` supports three mutually exclusive prop forms:
1. `Comp()` -> `props = None`
2. `Comp(props_obj)` -> `props = props_obj` (preserving existing `dict`, `TypedDict`, `dataclass`, and `RouterContext` callers)
3. `Comp(key1=val1, key2=val2)` -> `props = {"key1": val1, "key2": val2}`

`slots` and `key` are reserved keywords in every form: `slots=` carries the legacy slot dictionary and `key=` carries reconciliation key metadata, matching the meaning of `key=` on elements. They never become props; a component that needs props named `slots` or `key` uses the positional form. Mixing a positional `props_obj` with keyword props raises `TypeError`. Typing uses overloads — zero-argument, positional `props: PropsType` (statically checked as today), and keyword `**props: Any` (dynamically typed, with `slots` / `key` still typed) — so the new form never weakens checking of existing positional calls.

**Deferred setup.** Today `Component.__init__` runs setup synchronously, so `PanelCard(title="Summary")[...]` would apply slots after setup already read them. `Comp(...)` therefore returns a `Component` whose setup is deferred until it is materialized: adopted as a child by an element or component, rendered, or mounted as the application root. The call captures the active DI scope and component context, and setup runs exactly once inside that captured context, so `provide()` / `inject()` semantics match calling setup eagerly. `component[...]` is valid only before materialization and returns a new deferred `Component` carrying the merged slots; the superseded instance never runs setup, so no transfer IDs, effect scopes, DI scopes, or lifecycle hooks are allocated for it. Subscripting after setup raises `WebComPyComponentException`. Sibling and nested setup order changes from argument-evaluation order to adoption order, but SSR and hydration share the same rule, so transferred state identifiers remain deterministic. Async components follow the same rule; their coroutine starts at materialization.

**Slot partitioning.** `ComponentGenerator.__getitem__` (`Comp[...]`) is shorthand for `Comp()[...]`. Indexing a deferred `Component` with `[...]` partitions flattened children into `SlotEntry` items created by `slot(...)` and regular child nodes:
- Regular child nodes form the `"default"` slot (eager).
- `slot("header")[...]` registers an eager slot; `slot("footer", lambda: ...)` and `slot(lambda: ...)` register lazy `NodeGenerator` callables without evaluating them during parent setup.
- Duplicate slot names (including both regular children and `slot("default", ...)`, or combining `slots={...}` with `[...]`) raise `WebComPyComponentException`.
- A `SlotEntry` is accepted only as a component subscript child. Child normalization rejects it with `WebComPyComponentException` on every other path: DSL element subscripts, legacy uppercase element children, component template roots, and dynamic-element generators (`switch`, `repeat`, slot generators).

**Eager slot materialization.** Eager slot children are evaluated once at the call site, yet a receiver may request the same slot repeatedly (for example inside a conditional branch that opens, closes, and reopens). The eager slot generator returns the original nodes on the first request — a single child as-is, several children wrapped in one `FragmentElement` so the result satisfies the `NodeGenerator` contract — and on every later request re-derives fresh nodes by replaying the retained configuration of factory-built elements and DSL-invoked components (recursively), sharing only caller-owned values such as signals and strings. Nodes without retained configuration (uppercase-built elements, arbitrary `ElementAbstract` instances) cannot be re-derived; a second request then raises `WebComPyComponentException` recommending the lazy form `slot(name, lambda: ...)`.

**`RouterLink`.** `RouterLink` makes `text` default to `None` and implements `__getitem__` returning a new `TypedRouterLink` configured with the flattened child list, rejecting calls that supply both non-empty `text=` and `[...]` children. Because `TypedRouterLink.__init__` in `packages/webcompy/src/webcompy/router/_link.py` currently creates `Computed` objects (`_class_attr`, `_aria_current_attr`, and `_href` via `_generate_attrs()`) eagerly and registers `self._to.on_after_updating(self._refresh)` immediately, implementation must defer reactive wiring until render/mount/adoption (or construct from retained constructor configuration with lazy attribute/`_href` evaluation so direct unit calls like `link._href.value` and `link._generate_attrs()` keep working). That ensures the discarded intermediate `TypedRouterLink` from `RouterLink(to=..., active_class=...)[children]` leaves zero lingering `Computed` or callback consumer edges on `router.current_match`, `to`, `query`, `path_params`, `active_class`, or `attrs["class"]`.
