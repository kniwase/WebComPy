## MODIFIED Requirements

### Requirement: Static type annotations for global and tag-specific HTML attributes [REQ-HTMLDSL-010]

- **Boundary**: `api`

Public type stubs for `webcompy.html` and `webcompy.elements.html` SHALL declare typed keyword signatures for global attributes, `EventHandler` on `on_*`, `DomNodeRef` on `ref`, tag-specific attributes (`input_`, `button`, `a`, `form`, `img`, `label`, `select`, `option`, `textarea`), and `attrs: Mapping[str, AttrValue]`. Re-exported uppercase helpers including `TEXT` SHALL be publicly declared with zero unknown-import-symbol warnings.

#### Scenario: [API] Static type checker validates typed tag attributes and event handlers

- **WHEN** `pyright` type-checks valid calls (`input_(type="email", bind=sig, on_input=fn)`, `a(href="/docs")["Docs"]`) and invalid calls (`input_(ref="not-a-ref")`, `button(on_click=123)`)
- **THEN** `pyright` SHALL report zero errors on the valid calls and report type errors on the invalid calls

#### Scenario: [API] Static type checker resolves TEXT re-export with zero warnings

- **WHEN** `pyright` checks `from webcompy.html import TEXT` and `from webcompy.elements.html import TEXT` and invokes `TEXT("hello")`
- **THEN** `pyright` SHALL report zero errors and zero unknown-import-symbol warnings
