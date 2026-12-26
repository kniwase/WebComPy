## ADDED Requirements

### Requirement: Low-level dict-based element APIs shall reside in lazy webcompy.elements.raw [REQ-ELEM-048]

- **Boundary**: `api`

`webcompy.elements.raw` SHALL expose every uppercase tag factory (`HtmlTags` uppercased plus `BR`), `TEXT`, `create_element`, `event`, `noderef`, `break_line`, `EventKey`, `DomNodeRefKey`, `PreserveChildrenKey`, and `preserve_children_key`. `webcompy.elements` SHALL lazily load `raw`, omit `"raw"` from `__all__`, and exclude those symbols. `from webcompy.elements import raw`, `elements.raw`, and `from webcompy.elements.raw import ...` SHALL resolve to one module.

#### Scenario: [API] Direct and lazy access resolve to the same raw module

- **WHEN** a caller imports `webcompy.elements` in a fresh process without referencing `raw`, then accesses `from webcompy.elements import raw` and `import webcompy.elements.raw as raw_mod`
- **THEN** `webcompy.elements.raw` SHALL NOT be loaded before `raw` is accessed
- **AND** both references SHALL resolve to the identical module object regardless of import order

#### Scenario: [API] Raw module exposes uppercase catalog and dict-based helpers excluded from elements

- **WHEN** a caller inspects `webcompy.elements.raw.__all__` and `webcompy.elements.__all__`
- **THEN** `webcompy.elements.raw` SHALL expose every catalog uppercase factory (`A`..`WBR`, `BR`), `TEXT`, `create_element`, `event`, `noderef`, `break_line`, `EventKey`, `DomNodeRefKey`, `PreserveChildrenKey`, and `preserve_children_key`
- **AND** `webcompy.elements` SHALL omit `"raw"`, uppercase tag factories, and those helpers from its top-level attributes and `__all__`

#### Scenario: [API] Raw dict-based helpers bind custom hyphenated DOM events

- **WHEN** a caller builds `raw.DIV({raw.event("sl-change"): handler}, "value")` or `raw.create_element("div", {raw.event("sl-change"): handler}, "value")`
- **THEN** both calls SHALL return `Element` instances registering a listener for `"sl-change"`

## MODIFIED Requirements

### Requirement: Signal values in elements shall update the DOM automatically [REQ-ELEM-003]

- **Boundary**: `end-user`

A reactive value used as an element attribute or text content SHALL update its DOM node automatically when the value changes, with no developer intervention.

#### Scenario: [EndUser] Using a signal attribute

- **WHEN** a developer writes `input_(value=my_reactive_text)` (or `raw.INPUT({"value": my_reactive_text})`)
- **AND** later sets `my_reactive_text.value = "new text"`
- **THEN** the input element `value` attribute SHALL update in the DOM

#### Scenario: [EndUser] Using signal text content

- **WHEN** a developer writes text content from a reactive count
- **AND** later increments the count
- **THEN** the text content in the DOM SHALL update to the new count
