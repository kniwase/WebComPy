# html-dsl Specification

## Purpose

Expression-based Python HTML DSL (`webcompy.html` and lowercase factories on `webcompy.elements.html`) enabling developers to construct reactive WebComPy element trees using keyword attributes in `(...)` and child sequences in `[...]` with static type checking, rich class and style bindings, and unified slot projection.

## Requirements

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

### Requirement: Void HTML element factories and bare child placement [REQ-HTMLDSL-003]

- **Boundary**: `api`

The void factories SHALL be exactly the catalog tags that the server HTML serializer treats as void: `area`, `br`, `col`, `embed`, `hr`, `img`, `input_`, `param`, `source`, `track`, and `wbr`. They SHALL reject `[...]` with `WebComPyException`. Any uncalled void factory placed directly inside a `[...]` child sequence SHALL materialize as a zero-attribute void element (`NewLine` for `br`, `Element` otherwise).

#### Scenario: [API] Bare void factories inside a child sequence render void tags

- **WHEN** a caller renders `div["Line 1", br, hr, wbr, "Line 2"]`
- **THEN** the rendered markup SHALL contain `Line 1`, `<br>`, `<hr>`, `<wbr>`, and `Line 2` in document order

#### Scenario: [API] Subscripting a void element raises an error

- **WHEN** a caller evaluates `img(src="/logo.png")["caption"]`, `param["x"]`, or `br["text"]`
- **THEN** a `WebComPyException` SHALL be raised

### Requirement: Keyword attribute normalization and escape-hatch collision detection [REQ-HTMLDSL-004]

- **Boundary**: `api`

Tag calls SHALL normalize keyword attribute names by mapping `cls` and `class_` to `"class"`, mapping `for_` to `"for"`, stripping a single trailing underscore on other identifiers, and converting remaining underscores to hyphens. Passing `attrs` as a mapping SHALL merge its keys verbatim; duplicate effective attribute names across `cls`, `class_`, normalized keywords, and `attrs` SHALL raise `TypeError`.

#### Scenario: [API] Underscore keywords normalize to hyphenated and reserved HTML attributes

- **WHEN** a caller constructs `label(cls="field", for_="email", aria_label="Email", data_test_id="lbl")["Email"]`
- **THEN** the element attributes SHALL contain `"class": "field"`, `"for": "email"`, `"aria-label": "Email"`, and `"data-test-id": "lbl"`

#### Scenario: [API] Conflicting class or duplicate escaped attributes raise TypeError

- **WHEN** a caller evaluates `div(cls="a", class_="b")` or `div(aria_label="a", attrs={"aria-label": "b"})`
- **THEN** a `TypeError` SHALL be raised

### Requirement: Rich reactive and static class composition [REQ-HTMLDSL-005]

- **Boundary**: `end-user`

`cls` SHALL accept `str`, `CssClass`, `SignalBase[str]`, recursive `list`/`tuple` of `ClassValue`, `dict` mapping tokens to `bool`/`SignalBase[bool]`, `None`, or `False`. `None`, `False` (by identity), and blanks SHALL be omitted (omitting empty `class`); tokens split on whitespace and deduplicate first-seen. Static inputs fold once with zero signal edges; reactive ones update the DOM `class` attribute.

#### Scenario: [EndUser] Reactive dictionary and list classes update the DOM on signal changes

- **WHEN** `active = Signal(False)` and `div(cls=["card primary", [CardStyles.accent, None, False, ""], "card"])`, `div(cls=[None, False, ""])`, and `div(cls={"btn": True, "is-active": active})` render and `active.value` becomes `True`
- **THEN** the first element SHALL render `f"card primary {CardStyles.accent}"` with zero signal edges, the second SHALL omit `class`, and the third SHALL update from `"btn"` to `"btn is-active"`

### Requirement: Rich reactive and static inline style dictionary composition [REQ-HTMLDSL-006]

- **Boundary**: `end-user`

`style` SHALL accept a `str`, a `SignalBase[str]`, or a `dict` mapping CSS property names (underscores become hyphens; leading `--` kept) to `str`, `int`, `float`, `None`, `False`, or `SignalBase` values. Entries whose value is `None`, `False` (by identity), or `""` SHALL be omitted, `0` SHALL serialize, and `True` SHALL raise `TypeError`. Static dicts SHALL serialize once; dicts holding a `SignalBase` SHALL update the DOM `style` reactively.

#### Scenario: [EndUser] Reactive style dictionary updates inline declarations and preserves custom properties

- **WHEN** `color = Signal("red")` and `display_mode = Signal("flex")` are bound via `div(style={"margin_top": 0, "--accent-fg": color, "display": display_mode})` and `color.value` changes to `"blue"` while `display_mode.value` changes to `None`
- **THEN** initial rendering SHALL apply `"margin-top: 0; --accent-fg: red; display: flex;"`, and after updates `"--accent-fg"` SHALL become `"blue"` and `"display"` SHALL be omitted

### Requirement: Keyword bindings for DOM events, two-way bind, node refs, child preservation, and keys [REQ-HTMLDSL-007]

- **Boundary**: `end-user`

Tag calls SHALL route `on_<event>` callables to DOM listeners, `bind=` to the existing `:bind` contract (including its `WebComPyException` validation), `ref=` to `DomNodeRef` capture, `preserve_children=` to hydration child preservation, and `key=` (`str | int`) to reconciliation metadata never emitted as a DOM attribute. A non-callable `on_<event>`, a non-`DomNodeRef` `ref=`, or a non-`bool` `preserve_children=` SHALL raise `TypeError`.

#### Scenario: [EndUser] Event, bind, ref, and key keywords wire reactive behavior without leaking key attributes

- **WHEN** `val = Signal("a")`, `node_ref = DomNodeRef()`, and `input_(key="k1", ref=node_ref, bind=val, on_focus=handler)` is mounted in the DOM
- **THEN** `node_ref.element` SHALL reference the mounted `<input>`, `val` SHALL stay two-way bound to the input value, `handler` SHALL fire on `focus`, and no `key` HTML attribute SHALL appear in the DOM

#### Scenario: [EndUser] Invalid bind targets follow the existing bind contract

- **WHEN** a caller evaluates `input_(type="checkbox", bind=Signal("text"))` or `textarea(bind=Signal(""))["explicit child"]`
- **THEN** a `WebComPyException` SHALL be raised

### Requirement: Recursive child sequence flattening and falsy sentinel filtering [REQ-HTMLDSL-008]

- **Boundary**: `api`

Subscript child brackets `[...]` SHALL accept a single child or a tuple of children, recursively flattening nested `list`, `tuple`, and generator iterables in document order. `None` and boolean `False` SHALL be omitted, `int` and `float` values (excluding `bool`) SHALL convert to `str` text nodes (preserving `"0"`), empty strings `""` SHALL be preserved, and boolean `True` or unsupported object types SHALL raise `TypeError`.

#### Scenario: [API] Nested generators, numbers, and short-circuit boolean expressions normalize deterministically

- **WHEN** `ul[[li[i] for i in range(2)], False and li["hidden"], None]` is constructed
- **THEN** the `ul` element SHALL contain exactly two `li` children with text `"0"` and `"1"`
- **AND** evaluating `div[True]` or `div[object()]` SHALL raise `TypeError`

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

`webcompy.elements` stubs SHALL declare `cls: ClassValue`, `ClassValue`, `EventHandler` (`on_*`), `DomNodeRef` (`ref`), tag attributes (`input_` `min`/`max`/`step` as `NumAttr` = `int | float | str | SignalBase[Any] | None`, `float` `value`, `button`, `a`, `form`, `img`, `label`, `select`, `option`, `textarea`), and `attrs`; `webcompy.elements.raw` stubs SHALL declare uppercase factories, `TEXT`, `BR`, and dict helpers with zero warnings.

#### Scenario: [API] Static type checker validates typed tag attributes and event handlers

- **WHEN** a static type checker evaluates valid calls (`input_(type="range", value=0.5, min=0, max=1.5, step=Signal(0.1), bind=sig, on_input=fn)`, `input_(min=None)`, `a(href="/docs")["Docs"]`) and invalid calls (`input_(ref="not-a-ref")`, `button(on_click=123)`) from `webcompy.elements`
- **THEN** the static type checker SHALL report zero errors on the valid calls and report type errors on the invalid calls

#### Scenario: [API] Static type checker resolves TEXT re-export with zero warnings

- **WHEN** a static type checker evaluates `from webcompy.elements import ClassValue` and `from webcompy.elements.raw import TEXT, DIV, create_element, event, noderef, break_line` and invokes `TEXT("hello")`
- **THEN** the static type checker SHALL report zero errors and zero unknown-import-symbol warnings

### Requirement: Derived elements re-expand bindings with fresh framework-owned state [REQ-HTMLDSL-011]

- **Boundary**: `contract`

Factory-built elements SHALL retain normalized pre-expansion configuration; each `element[children]` SHALL rebuild from it with fresh `bind=` expansion and fresh owned computeds for rich `cls` and `style`, leaving zero signal consumer edges on the discarded intermediate. Subscripting a `ref=` element more than once SHALL raise `WebComPyException`.

#### Scenario: [Contract] Two clones of a bound or reactive-class base element mount and tear down independently

- **WHEN** `pick = Signal("a")`, `opt = input_(type="radio", value="a", bind=pick)`, `pill = span(cls={"active": flag})`, and `group = select(bind=choice)` are each derived twice via `[...]` (or rendered twice for the void radio), mounted together, and then torn down
- **THEN** each mounted clone SHALL own its own derived computed and update independently on signal changes
- **AND** after teardown `pick`, `flag`, and `choice` SHALL retain zero consumer edges from either clone

#### Scenario: [Contract] Discarded unmounted intermediate DSL elements leave zero consumer edges

- **WHEN** two-stage expressions `span(cls={"active": flag})["A"]`, `div(style={"color": color})["B"]`, and `select(bind=choice)[option["x"]]` are evaluated, mounted, and later torn down
- **THEN** `flag`, `color`, and `choice` SHALL hold zero consumer edges from the discarded unmounted intermediate elements while mounted and zero edges after teardown

#### Scenario: [Contract] Subscripting a ref-carrying base element twice is rejected

- **WHEN** `box = div(ref=node_ref)` is subscripted as `box["A"]` and then as `box["B"]`
- **THEN** the first subscript SHALL succeed and the second SHALL raise `WebComPyException`

### Requirement: Eager slot content materializes fresh nodes on every slot request [REQ-HTMLDSL-012]

- **Boundary**: `api`

`context.slots(name)` for an eager slot SHALL return its single child as-is or several children wrapped in one `FragmentElement`, and SHALL return fresh nodes on every request after the first, re-deriving factory-built elements and components from retained configuration. When the slot holds a node that cannot be re-derived, any request after the first SHALL raise `WebComPyComponentException` recommending `slot(name, generator)`.

#### Scenario: [API] Eager header slot survives open, close, and reopen cycles

- **WHEN** a `Modal` renders `context.slots("header")` inside a conditional branch, receives `slot("header")[h2["Title"], p["Sub"]]`, and is opened, closed, and reopened
- **THEN** each opening SHALL mount a new `FragmentElement` containing new `<h2>` and `<p>` nodes with identical markup
- **AND** an eager slot containing `raw.DIV({}, "raw")` SHALL raise `WebComPyComponentException` on the second opening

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
