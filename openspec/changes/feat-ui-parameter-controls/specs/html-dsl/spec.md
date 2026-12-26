## MODIFIED Requirements

### Requirement: Static type annotations for global and tag-specific HTML attributes [REQ-HTMLDSL-010]

- **Boundary**: `api`

Public type stubs on `webcompy.elements` SHALL declare global attributes (`cls: ClassValue`), `ClassValue`, `EventHandler` on `on_*`, `DomNodeRef` on `ref`, tag-specific attributes (`input_` with `NumAttr` (`int | float | str`) on `min`/`max`/`step`, `button`, `a`, `form`, `img`, `label`, `select`, `option`, `textarea`), and `attrs: Mapping[str, AttrValue]`; `webcompy.elements.raw` stubs SHALL declare uppercase factories, `TEXT`, `BR`, and dict helpers with zero warnings.

#### Scenario: [API] Static type checker validates typed tag attributes and event handlers

- **WHEN** `pyright` type-checks valid calls (`input_(type="range", min=0, max=1.5, step=0.1, bind=sig, on_input=fn)`, `a(href="/docs")["Docs"]`) and invalid calls (`input_(ref="not-a-ref")`, `button(on_click=123)`) from `webcompy.elements`
- **THEN** `pyright` SHALL report zero errors on the valid calls and report type errors on the invalid calls

#### Scenario: [API] Static type checker resolves TEXT re-export with zero warnings

- **WHEN** `pyright` checks `from webcompy.elements import ClassValue` and `from webcompy.elements.raw import TEXT, DIV, create_element, event, noderef, break_line` and invokes `TEXT("hello")`
- **THEN** `pyright` SHALL report zero errors and zero unknown-import-symbol warnings
