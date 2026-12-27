## MODIFIED Requirements

### Requirement: Static type annotations for global and tag-specific HTML attributes [REQ-HTMLDSL-010]

- **Boundary**: `api`

Public type stubs SHALL declare typed keyword signatures on `webcompy.elements` for global attributes, `EventHandler` on `on_*`, `DomNodeRef` on `ref`, tag-specific attributes (`input_`, `button`, `a`, `form`, `img`, `label`, `select`, `option`, `textarea`), and `attrs: Mapping[str, AttrValue]`. Public type stubs for `webcompy.elements.raw` SHALL declare uppercase tag factories, `TEXT`, `BR`, and low-level dict-based helpers with zero unknown-import-symbol warnings.

#### Scenario: [API] Static type checker validates typed tag attributes and event handlers

- **WHEN** a static type checker evaluates valid calls (`input_(type="email", bind=sig, on_input=fn)`, `a(href="/docs")["Docs"]`) and invalid calls (`input_(ref="not-a-ref")`, `button(on_click=123)`) from `webcompy.elements`
- **THEN** the static type checker SHALL report zero errors on the valid calls and report type errors on the invalid calls

#### Scenario: [API] Static type checker resolves TEXT re-export with zero warnings

- **WHEN** a static type checker evaluates `from webcompy.elements.raw import TEXT, DIV, create_element, event, noderef, break_line` and invokes `TEXT("hello")`
- **THEN** the static type checker SHALL report zero errors and zero unknown-import-symbol warnings
