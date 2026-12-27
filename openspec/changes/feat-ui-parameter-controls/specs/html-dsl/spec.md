## MODIFIED Requirements

### Requirement: Static type annotations for global and tag-specific HTML attributes [REQ-HTMLDSL-010]

- **Boundary**: `api`

`webcompy.elements` stubs SHALL declare `cls: ClassValue`, `ClassValue`, `EventHandler` (`on_*`), `DomNodeRef` (`ref`), tag attributes (`input_` `min`/`max`/`step` as `NumAttr` = `int | float | str | SignalBase[Any] | None`, `float` `value`, `button`, `a`, `form`, `img`, `label`, `select`, `option`, `textarea`), and `attrs`; `webcompy.elements.raw` stubs SHALL declare uppercase factories, `TEXT`, `BR`, and dict helpers with zero warnings.

#### Scenario: [API] Static type checker validates typed tag attributes and event handlers

- **WHEN** a static type checker evaluates valid calls (`input_(type="range", value=0.5, min=0, max=1.5, step=Signal(0.1), bind=sig, on_input=fn)`, `input_(min=None)`, `a(href="/docs")["Docs"]`) and invalid calls (`input_(ref="not-a-ref")`, `button(on_click=123)`) from `webcompy.elements`
- **THEN** the static type checker SHALL report zero errors on the valid calls and report type errors on the invalid calls

#### Scenario: [API] Static type checker resolves TEXT re-export with zero warnings

- **WHEN** a static type checker evaluates `from webcompy.elements import ClassValue` and `from webcompy.elements.raw import TEXT, DIV, create_element, event, noderef, break_line` and invokes `TEXT("hello")`
- **THEN** the static type checker SHALL report zero errors and zero unknown-import-symbol warnings
