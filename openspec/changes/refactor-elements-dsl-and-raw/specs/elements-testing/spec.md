## ADDED Requirements

### Requirement: Lazy webcompy.elements.raw low-level API verification [TEST-ELEM-048]

- **Traces**: `REQ-ELEM-048`
- **Tier**: `tier-1`
- **Boundary-Classes**: uppercase catalog vs `HtmlTags`+`BR`, `TEXT`/dict helpers on `elements.raw`, absent from `elements.__all__`, lazy import, both import orders, custom event binding
- **Pass-Criteria**: `elements.raw` SHALL stay unloaded until accessed, keep one module object, expose uppercase factories and helpers, bind `event("sl-change")`, and stay off `elements`.

#### Scenario: Traced requirement 048 holds

- **WHEN** fresh processes import `webcompy.elements` alone and then access `raw` in both import orders, catalog exports are compared against `HtmlTags` plus `BR`, and `raw.DIV` / `raw.create_element` bind `raw.event("sl-change")`
- **THEN** lazy loading, single module identity, uppercase catalog parity, helper presence, exclusion from `webcompy.elements.__all__` and top-level attributes, and custom event listener registration SHALL match the stated values exactly
