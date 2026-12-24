# Proposal: Pythonic Call-and-Subscript HTML Expression DSL and Unified Component Slots

## Why

WebComPy currently offers two view authoring surfaces with opposing trade-offs: uppercase factory calls (`html.DIV({}, ...)`) require empty attribute dictionaries on every container, string-keyed `@event` / `:bind` / `:ref` directives, and verbose `slots={"name": lambda: ...}` dictionaries on components, whereas HTML string templates (`render_template(...)`) require manual context dictionaries and forfeit static type checking, IDE autocomplete, and symbol refactoring inside markup. Introducing an expression-based call-and-subscript Python DSL (`div(cls="card")[h1["Title"], p["Body"]]`) unifies HTML elements, components, slots, and `RouterLink` under idiomatic Python 3.12+ syntax with full `pyright` type safety while preserving 100% compatibility with existing `Element` trees.

## What Changes

- **Dual-import lowercase HTML tag factories (`webcompy.html` and `html.<tag>`)**
  - Add `webcompy.html` as a lazily loaded top-level submodule (`from webcompy.html import div, span, button, input_, del_` or `from webcompy import html` -> `html.div(...)`, `html.input(...)`) that also re-exports the legacy uppercase factories, and add the identical lowercase factory objects to `webcompy.elements.html`, keeping `html.DIV({...}, ...)` intact.
  - Mirror the existing element catalog exactly (the `HtmlTags` names plus `br`, one lowercase factory per uppercase factory); no new tags are introduced.
  - Support two-stage call-and-subscript construction: `tag(**attrs)[children]` when attributes are present, `tag[children]` when attributes are omitted, and any bare void factory (`area`, `br`, `col`, `embed`, `hr`, `img`, `input_`, `param`, `source`, `track`, `wbr`) directly inside child sequences without parentheses.
  - Ensure subscript application (`factory[...]` and `element[...]`) is immutable: factory-built elements retain their pre-expansion configuration and each `element[...]` builds a new `Element` that re-expands `bind=` and owns fresh derived computeds, never sharing framework-owned state with the base element.
- **Typed keyword attributes, rich `cls` / `style` values, and directive keywords**
  - Normalize keyword attributes: `cls` and `class_` map to `"class"` (preferring `cls` in documentation and raising `TypeError` if both are passed on the same call); `for_` maps to `"for"`; trailing single underscores are stripped and internal underscores convert to hyphens (`aria_label` -> `"aria-label"`, `data_testid` -> `"data-testid"`).
  - Support rich `cls` / `class_` inputs: strings, reactive signals, lists/tuples (omitting `None` and `False` by identity and `""`, de-duplicating tokens), and dictionaries mapping class names to booleans or `SignalBase[bool]` values that update the DOM `class` attribute reactively.
  - Support rich `style` inputs: strings, reactive signals, and dictionaries mapping snake_case CSS properties or `--custom-property` tokens to static strings/numbers or `SignalBase` values (omitting `None`, `False`, and `""`, serializing `0`).
  - Map `on_<event>` keywords to DOM event listeners, `bind=` to two-way `:bind` (delegating validation to the existing `:bind` contract), `ref=` to `DomNodeRef`, `preserve_children=` to `:preserve_children`, `key=` to element reconciliation key metadata, and `attrs={...}` as an explicit dictionary escape hatch for arbitrary attribute names.
- **Child flattening, falsy sentinel filtering, and `slot()` projection**
  - Flatten nested lists, tuples, and generators inside `[...]` child brackets in document order; omit `None` and boolean `False` sentinels (enabling `cond and badge["New"]`) while rendering numeric `0` and empty strings `""`.
  - Introduce `slot()` in `webcompy.elements` (re-exported in `webcompy.html`) supporting named eager subscript slots (`slot("header")[...]`), named lazy generator slots (`slot("footer", lambda: ...)`), and default lazy generator slots (`slot(lambda: ...)`); eager slots return fresh re-derived nodes on every request after the first, and `SlotEntry` is rejected on every non-component child path.
- **Unified component and `RouterLink` invocation**
  - Extend `ComponentGenerator` to accept zero arguments (`MyComp()`, passing `None` as `context.props`), keyword props (`MyComp(title="Tasks", count=3)`, assembling a props dictionary while reserving `slots=` and `key=`), legacy single positional `props` (`MyComp(props_obj)`, with statically checked typing overloads preserved), and subscript slot projection (`MyComp(...)[...]` and `MyComp[...]`).
  - Defer component setup until the component is adopted, rendered, or mounted, running it exactly once in the DI scope captured at the call, so subscript slots are visible to setup and superseded intermediates never run setup.
  - Extend `RouterLink` to make `text=` optional and accept `[...]` subscript children (`RouterLink(to="/docs")["Docs", icon]`), raising `WebComPyRouterException` when non-empty `text=` and subscript children are both supplied.
- **Static `.pyi` type stubs**
  - Provide tag-specific `.pyi` overloads covering global HTML attributes, `on_*` `EventHandler` callbacks, and tag-specific attributes for form, link, media, and interactive elements under strict `pyright`.

## Behavior Boundaries Affected

- `end-user`: Reactive dictionary/list `cls` bindings, reactive dictionary `style` bindings, `on_<event>` listeners, `bind=` two-way form bindings, `ref=` node capture, flattened child sequences, component subscript slots, and `RouterLink[...]` children render and update identical DOM structures across server SSR/SSG and browser Direct Pyodide hydration.
- `api`: `webcompy.html` (lazily loaded submodule of `webcompy`), lowercase `webcompy.elements.html` factories, `Element.__getitem__`, `slot()`, `ComponentGenerator` zero-arg/keyword/subscript invocation with deferred setup, `RouterLink` optional `text=` with subscript children, and `.pyi` static typing overloads are added to the public API.
- `contract`: Derived elements own fresh binding expansions and derived computeds, leaving zero lingering consumer edges after teardown.

## Known Issues Addressed

- Eliminates mandatory `None` positional arguments on zero-prop components (such as `DocsSidebar(None)` and `ThemeToggle(None)`), empty `{}` attribute dictionaries on container elements, and untyped string keys for standard attributes and DOM events.

## Non-goals

- Deprecating or removing uppercase `html.DIV({...}, ...)` factories or `render_template(...)` / `render_markdown(...)`.
- Block-scoped AST desugaring of Python `if` statements, list comprehensions, or f-strings (`with reactive_view:`), which is delivered in the companion change `feat-reactive-view-block`.
- Operator overloading on `Signal` / `Computed` instances (rejected because built-in functions such as `len()`, `max()`, and user helper arguments break reactive propagation).
- Subscript wrapper syntax for `suspense()`, `Teleport`, `Transition`, or `ErrorBoundary`, which retain their existing callable APIs.
- Adding tags outside the existing catalog (`base`, `link`, `meta`, `title`, `script`, `style`, `template`, `search`, HTML `<slot>`).

## Capabilities

### New Capabilities

- `html-dsl` (`REQ-HTMLDSL-001` through `REQ-HTMLDSL-012`) and `html-dsl-testing` (`TEST-HTMLDSL-001` through `TEST-HTMLDSL-012`)

### Modified Capabilities

- `components` (`REQ-COMP-034` through `REQ-COMP-037`) and `components-testing` (`TEST-COMP-034` through `TEST-COMP-037`)
- `router` (`REQ-ROUTER-038`) and `router-testing` (`TEST-ROUTER-038`)
