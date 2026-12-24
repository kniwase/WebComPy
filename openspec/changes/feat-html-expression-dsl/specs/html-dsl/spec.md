# Spec Delta

## Purpose

Expression-based Python HTML DSL (`webcompy.html` and lowercase factories on `webcompy.elements.html`) enabling developers to construct reactive WebComPy element trees using keyword attributes in `(...)` and child sequences in `[...]` with static type checking, rich class and style bindings, and unified slot projection.

## ADDED Requirements

### Requirement: Dual-surface lowercase HTML tag factories and collision-safe aliases [REQ-HTMLDSL-001]

- **Boundary**: `api`

`webcompy.html` and `webcompy.elements.html` SHALL expose lowercase `ElementFactory` instances for all standard HTML tags, and `webcompy` SHALL lazily re-export `html`. Python reserved or builtin-shadowing tags SHALL be exported as `del_`, `input_`, `map_`, and `object_`, while namespace access on `html` SHALL additionally expose `html.input`, `html.map`, and `html.object` alongside legacy uppercase factories.

#### Scenario: [API] Direct import and namespace access construct equivalent elements

- **WHEN** a caller constructs `div(id="main")["Hello"]` via `webcompy.html` and `html.div(id="main")["Hello"]` via `webcompy`
- **THEN** both expressions SHALL return `Element` instances with tag `"div"`, attribute `id="main"`, and text child `"Hello"`
- **AND** legacy uppercase `html.DIV({"id": "main"}, "Hello")` SHALL remain callable and produce the same rendered HTML

#### Scenario: [API] Collision-safe tag aliases resolve to standard HTML tag names

- **WHEN** a caller invokes `del_["old"]`, `input_(type="text")`, `map_(name="nav")`, `object_(data="x")`, or `html.input(type="text")`
- **THEN** the resulting elements SHALL carry lowercase HTML tag names `"del"`, `"input"`, `"map"`, `"object"`, and `"input"` respectively

### Requirement: Immutable two-stage call-and-subscript element construction [REQ-HTMLDSL-002]

- **Boundary**: `api`

Each non-void `ElementFactory` SHALL support `tag(**attrs)`, `tag[children]`, and `tag(**attrs)[children]`, returning an `Element`. Indexing an already constructed `Element` via `element[children]` SHALL return a new `Element` copy with the supplied children without mutating the original `Element` instance, and indexing an element that already has non-empty children SHALL raise `WebComPyException`.

#### Scenario: [API] Reusing a configured base element across multiple subscripts

- **WHEN** a caller creates `pill = span(cls="pill")` and derives `a = pill["Alpha"]` and `b = pill["Beta"]`
- **THEN** `a` SHALL render `<span class="pill">Alpha</span>` and `b` SHALL render `<span class="pill">Beta</span>`
- **AND** `pill` SHALL retain zero children

#### Scenario: [API] Double-subscripting an element with existing children is rejected

- **WHEN** a caller evaluates `div["First"]["Second"]`
- **THEN** a `WebComPyException` SHALL be raised

### Requirement: Void HTML element factories and bare child placement [REQ-HTMLDSL-003]

- **Boundary**: `api`

Void HTML tag factories (`area`, `base`, `br`, `col`, `embed`, `hr`, `img`, `input_`, `link`, `meta`, `source`, `track`, `wbr`) SHALL reject `[...]` child subscripting with `WebComPyException`. When an uncalled void `ElementFactory` is placed directly inside another element's `[...]` child sequence, it SHALL materialize as a zero-attribute void element (`NewLine` for `br`, `Element` for all other void tags).

#### Scenario: [API] Bare void factories inside a child sequence render void tags

- **WHEN** a caller renders `div["Line 1", br, hr, "Line 2"]`
- **THEN** the rendered markup SHALL contain `Line 1`, `<br>`, `<hr>`, and `Line 2` in document order

#### Scenario: [API] Subscripting a void element raises an error

- **WHEN** a caller evaluates `img(src="/logo.png")["caption"]` or `br["text"]`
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

`cls` and `class_` SHALL accept a `str`, a `SignalBase[str]`, a `list` or `tuple` of strings, `SignalBase[str]`, `None`, or `False`, or a `dict` mapping class token strings to `bool` or `SignalBase[bool]`. Purely static collections SHALL fold into a static string (omitting `"class"` when empty), and collections referencing any `SignalBase` SHALL bind a reactive class computation that updates the DOM `class` attribute on signal change.

#### Scenario: [EndUser] Reactive dictionary and list classes update the DOM on signal changes

- **WHEN** `active = Signal(False)` and `div(cls=["card", None, False], attrs={})` and `div(cls={"btn": True, "is-active": active})` are rendered, and `active.value` is then set to `True`
- **THEN** the first element SHALL render `class="card"` with no signal subscription and the second element's DOM `class` attribute SHALL update from `"btn"` to `"btn is-active"`

### Requirement: Rich reactive and static inline style dictionary composition [REQ-HTMLDSL-006]

- **Boundary**: `end-user`

`style` SHALL accept a `str`, a `SignalBase[str]`, or a `dict` mapping CSS property names (converting underscores to hyphens while preserving leading `--` custom property prefixes) to `str`, `int`, `float`, `None`, `False`, or `SignalBase` values. Entries whose current value is `None` or `False` SHALL be omitted; static dicts SHALL serialize once, and dicts containing any `SignalBase` SHALL update the DOM `style` attribute reactively.

#### Scenario: [EndUser] Reactive style dictionary updates inline declarations and preserves custom properties

- **WHEN** `color = Signal("red")` and `display_mode = Signal("flex")` are bound via `div(style={"margin_top": "8px", "--accent-fg": color, "display": display_mode})` and `color.value` changes to `"blue"` while `display_mode.value` changes to `None`
- **THEN** initial rendering SHALL apply `"margin-top: 8px; --accent-fg: red; display: flex;"`, and after updates `"--accent-fg"` SHALL become `"blue"` and `"display"` SHALL be omitted

### Requirement: Keyword bindings for DOM events, two-way bind, node refs, child preservation, and keys [REQ-HTMLDSL-007]

- **Boundary**: `end-user`

Tag calls SHALL route `on_<event>` callables to DOM event listeners for `<event>`, `bind=` to two-way form binding (`Signal` or form `Field`), `ref=` to `DomNodeRef` capture, `preserve_children=` (`bool`) to hydration child preservation, and `key=` (`str | int`) to reconciliation key metadata without emitting a `"key"` DOM attribute. Passing a non-callable to `on_<event>` or a non-`DomNodeRef` to `ref=` SHALL raise `TypeError`.

#### Scenario: [EndUser] Event, bind, ref, and key keywords wire reactive behavior without leaking key attributes

- **WHEN** `val = Signal("a")`, `node_ref = DomNodeRef()`, and `input_(key="k1", ref=node_ref, bind=val, on_focus=handler)` is mounted in the DOM
- **THEN** `node_ref.element` SHALL reference the mounted `<input>`, `val` SHALL stay two-way bound to the input value, `handler` SHALL fire on `focus`, and no `key` HTML attribute SHALL appear in the DOM

### Requirement: Recursive child sequence flattening and falsy sentinel filtering [REQ-HTMLDSL-008]

- **Boundary**: `api`

Subscript child brackets `[...]` SHALL accept a single child or a tuple of children, recursively flattening nested `list`, `tuple`, and generator iterables in document order. `None` and boolean `False` SHALL be omitted, `int` and `float` values (excluding `bool`) SHALL convert to `str` text nodes (preserving `"0"`), empty strings `""` SHALL be preserved, and boolean `True` or unsupported object types SHALL raise `TypeError`.

#### Scenario: [API] Nested generators, numbers, and short-circuit boolean expressions normalize deterministically

- **WHEN** `ul[[li[i] for i in range(2)], False and li["hidden"], None]` is constructed
- **THEN** the `ul` element SHALL contain exactly two `li` children with text `"0"` and `"1"`
- **AND** evaluating `div[True]` or `div[object()]` SHALL raise `TypeError`

### Requirement: Declarative slot helper for named and lazy component slots [REQ-HTMLDSL-009]

- **Boundary**: `api`

`slot("name")[children]` SHALL construct an eager named `SlotEntry`, `slot("name", generator)` a lazy named one from a zero-argument callable not invoked at parent setup time, and `slot(generator)` a lazy `"default"` one. Indexing a lazy `SlotEntry`, passing a non-callable `generator`, or placing an unpopulated `SlotEntry` directly inside a plain HTML `Element` SHALL raise `WebComPyComponentException`.

#### Scenario: [API] Lazy slot callable defers execution until the receiving component renders the slot

- **WHEN** a parent constructs `Modal(open=False)[slot("header")[h2["Title"]], slot(lambda: expensive_child())]` where the modal omits `"default"` while closed
- **THEN** `expensive_child` SHALL NOT be called during parent construction or closed rendering
- **AND** placing `slot("header")[h2["Title"]]` inside `div[...]` SHALL raise `WebComPyComponentException`

### Requirement: Static type annotations for global and tag-specific HTML attributes [REQ-HTMLDSL-010]

- **Boundary**: `api`

The public type stubs for `webcompy.html` and lowercase `webcompy.elements.html` factories SHALL declare typed keyword signatures covering global HTML attributes, `EventHandler` callbacks on standard `on_*` parameters, `DomNodeRef` on `ref`, reactive or static values on tag-specific attributes (`input_`, `button`, `a`, `form`, `img`, `label`, `select`, `option`, `textarea`), and `attrs: Mapping[str, AttrValue]`.

#### Scenario: [API] Static type checker validates typed tag attributes and event handlers

- **WHEN** `pyright` type-checks valid calls (`input_(type="email", bind=sig, on_input=fn)`, `a(href="/docs")["Docs"]`) and invalid calls (`input_(ref="not-a-ref")`, `button(on_click=123)`)
- **THEN** `pyright` SHALL report zero errors on the valid calls and report type errors on the invalid calls
