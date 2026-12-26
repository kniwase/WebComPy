## RENAMED Requirements

- FROM: `### Requirement: Dual-surface lowercase HTML tag factories over the existing tag catalog [REQ-HTMLDSL-001]`
- TO: `### Requirement: Unified lowercase HTML tag factories on webcompy.elements [REQ-HTMLDSL-001]`

## MODIFIED Requirements

### Requirement: Unified lowercase HTML tag factories on webcompy.elements [REQ-HTMLDSL-001]

- **Boundary**: `api`

`webcompy.elements` SHALL be a lazily loaded `webcompy` submodule exposing one lowercase `ElementFactory` per catalog tag (`HtmlTags` plus `br`) alongside element primitives, with uppercase factories excluded from `webcompy.elements`. `__all__` SHALL list `del_`, `input_`, `map_`, and `object_` and omit `input`, `map`, and `object`, which remain module attributes. `webcompy.html` and `webcompy.elements.html` SHALL NOT exist.

#### Scenario: [API] Direct import and namespace access construct equivalent elements

- **WHEN** a caller constructs `div(id="main")["Hello"]` via `from webcompy.elements import div` and `elements.div(id="main")["Hello"]` via `from webcompy import elements`
- **THEN** both expressions SHALL return `Element` instances with tag `"div"`, attribute `id="main"`, and text child `"Hello"`
- **AND** importing `webcompy.html` or `webcompy.elements.html` SHALL raise `ModuleNotFoundError`

#### Scenario: [API] Lowercase and uppercase catalogs stay in one-to-one parity

- **WHEN** the lowercase factories of `webcompy.elements` are enumerated and compared against `HtmlTags` names plus `br` and uppercase factories on `webcompy.elements.raw`
- **THEN** every catalog tag SHALL have exactly one lowercase `ElementFactory` on `webcompy.elements` and one uppercase factory on `webcompy.elements.raw`
- **AND** no uppercase tag factory and no factory outside the catalog (for example `base`, `meta`, or `script`) SHALL be exposed on `webcompy.elements`

#### Scenario: [API] Collision-safe tag aliases resolve to standard HTML tag names

- **WHEN** a caller invokes `del_["old"]`, `input_(type="text")`, `map_(name="nav")`, `object_(data="x")`, or `elements.input(type="text")` and inspects `webcompy.elements.__all__`
- **THEN** the resulting elements SHALL carry lowercase HTML tag names `"del"`, `"input"`, `"map"`, `"object"`, and `"input"` respectively
- **AND** `webcompy.elements.__all__` SHALL include `del_`, `input_`, `map_`, and `object_` and SHALL exclude `input`, `map`, and `object`

### Requirement: Declarative slot helper for named and lazy component slots [REQ-HTMLDSL-009]

- **Boundary**: `api`

`slot("name")[children]` SHALL construct an eager named `SlotEntry`, `slot("name", generator)` a lazy named one whose zero-argument callable is not invoked at parent setup, and `slot(generator)` a lazy `"default"` one. Indexing a lazy `SlotEntry` or passing a non-callable `generator` SHALL raise `WebComPyComponentException`, as SHALL a `SlotEntry` reaching any non-component child position (element children, template roots, or dynamic generators).

#### Scenario: [API] Lazy slot callable defers execution until the receiving component renders the slot

- **WHEN** a parent constructs `Modal(open=False)[slot("header")[h2["Title"]], slot(lambda: expensive_child())]` where the modal omits `"default"` while closed
- **THEN** `expensive_child` SHALL NOT be called during parent construction or closed rendering

#### Scenario: [API] Slot entries outside component subscripts are rejected on every child path

- **WHEN** `slot("header")[h2["Title"]]` is placed inside `div[...]`, passed as a child to `raw.DIV({}, ...)`, or returned as a component template root
- **THEN** a `WebComPyComponentException` SHALL be raised

### Requirement: Static type annotations for global and tag-specific HTML attributes [REQ-HTMLDSL-010]

- **Boundary**: `api`

Public type stubs SHALL declare typed keyword signatures on `webcompy.elements` for global attributes, `EventHandler` on `on_*`, `DomNodeRef` on `ref`, tag-specific attributes (`input_`, `button`, `a`, `form`, `img`, `label`, `select`, `option`, `textarea`), and `attrs: Mapping[str, AttrValue]`. Public type stubs for `webcompy.elements.raw` SHALL declare uppercase tag factories, `TEXT`, `BR`, and low-level dict-based helpers with zero unknown-import-symbol warnings.

#### Scenario: [API] Static type checker validates typed tag attributes and event handlers

- **WHEN** `pyright` type-checks valid calls (`input_(type="email", bind=sig, on_input=fn)`, `a(href="/docs")["Docs"]`) and invalid calls (`input_(ref="not-a-ref")`, `button(on_click=123)`) from `webcompy.elements`
- **THEN** `pyright` SHALL report zero errors on the valid calls and report type errors on the invalid calls

#### Scenario: [API] Static type checker resolves TEXT re-export with zero warnings

- **WHEN** `pyright` checks `from webcompy.elements.raw import TEXT, DIV, create_element, event, noderef, break_line` and invokes `TEXT("hello")`
- **THEN** `pyright` SHALL report zero errors and zero unknown-import-symbol warnings

### Requirement: Eager slot content materializes fresh nodes on every slot request [REQ-HTMLDSL-012]

- **Boundary**: `api`

`context.slots(name)` for an eager slot SHALL return its single child as-is or several children wrapped in one `FragmentElement`, and SHALL return fresh nodes on every request after the first, re-deriving factory-built elements and components from retained configuration. When the slot holds a node that cannot be re-derived, any request after the first SHALL raise `WebComPyComponentException` recommending `slot(name, generator)`.

#### Scenario: [API] Eager header slot survives open, close, and reopen cycles

- **WHEN** a `Modal` renders `context.slots("header")` inside a conditional branch, receives `slot("header")[h2["Title"], p["Sub"]]`, and is opened, closed, and reopened
- **THEN** each opening SHALL mount a new `FragmentElement` containing new `<h2>` and `<p>` nodes with identical markup
- **AND** an eager slot containing `raw.DIV({}, "raw")` SHALL raise `WebComPyComponentException` on the second opening

## REMOVED Requirements

### Requirement: Immutable two-stage call-and-subscript element construction [REQ-HTMLDSL-002]
**Reason**: Replace scenario wording referring to `html.DIV` and a "legacy element" with `raw.DIV` and a raw dict-built element.
**Migration**: Replaced by the updated `REQ-HTMLDSL-002` entry in `ADDED Requirements`.

## ADDED Requirements

### Requirement: Immutable two-stage call-and-subscript DSL construction [REQ-HTMLDSL-002]

- **Boundary**: `api`

Each non-void `ElementFactory` SHALL support `tag(**attrs)`, `tag[children]`, and `tag(**attrs)[children]`, returning an `Element`. Indexing a factory-built `Element` via `element[children]` SHALL return a new `Element` with the supplied children without mutating the original. Indexing an element that already has children, or an element not built by an `ElementFactory`, SHALL raise `WebComPyException`.

#### Scenario: [API] Reusing a configured base element across multiple subscripts

- **WHEN** a caller creates `pill = span(cls="pill")` and derives `a = pill["Alpha"]` and `b = pill["Beta"]`
- **THEN** `a` SHALL render `<span class="pill">Alpha</span>` and `b` SHALL render `<span class="pill">Beta</span>`
- **AND** `pill` SHALL retain zero children

#### Scenario: [API] Double-subscripting or subscripting a raw dict-built element is rejected

- **WHEN** a caller evaluates `div["First"]["Second"]` or `raw.DIV({})["Child"]`
- **THEN** a `WebComPyException` SHALL be raised
