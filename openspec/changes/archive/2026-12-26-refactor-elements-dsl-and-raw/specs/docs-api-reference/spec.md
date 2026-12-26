## REMOVED Requirements

### Requirement: API reference generator shall cover webcompy.html and webcompy.reactive_view exports [REQ-DOCSAPI-004]
**Reason**: Replaced because `webcompy.html` is removed and API reference coverage now spans `webcompy.elements`, `webcompy.elements.raw`, and `webcompy.reactive_view`.
**Migration**: Replaced by the updated `REQ-DOCSAPI-004` entry in `ADDED Requirements`.

## ADDED Requirements

### Requirement: API reference generator shall cover webcompy.elements, webcompy.elements.raw, and webcompy.reactive_view exports [REQ-DOCSAPI-004]

- **Boundary**: `api`

The API reference generation pipeline SHALL include `webcompy.elements` (lowercase tag factories, `ElementFactory`, `slot`, and element primitives), `webcompy.elements.raw` (uppercase tag factories, `TEXT`, `BR`, and dict-based helpers) in a separate section, and `webcompy.reactive_view` (`reactive_view`, `ReactiveViewSlot`), failing `--check` mode whenever any public symbol in those modules' `__all__` is undocumented or out of sync.

#### Scenario: [API] Running API reference sync check on elements, elements.raw, and reactive_view

- **WHEN** the API reference check script validates generated markdown against `webcompy.elements`, `webcompy.elements.raw`, and `webcompy.reactive_view`
- **THEN** validation SHALL exit `0` when all exported symbols and separate standard versus raw tag tables match source docstrings and exit non-zero on drift
