## ADDED Requirements

### Requirement: API reference generator shall cover webcompy.html and webcompy.reactive_view exports [REQ-DOCSAPI-004]

- **Boundary**: `api`

The API reference generation pipeline SHALL include `webcompy.html` (`ElementFactory`, `slot`, and the exported HTML tag factory catalog) and `webcompy.reactive_view` (`reactive_view`, `ReactiveViewSlot`), failing `--check` mode whenever any public symbol in either module's `__all__` is undocumented or out of sync.

#### Scenario: [API] Running API reference sync check on webcompy.html and webcompy.reactive_view

- **WHEN** the API reference check script validates generated markdown against `webcompy.html` and `webcompy.reactive_view`
- **THEN** validation SHALL exit `0` when all exported symbols and grouped tag tables match source docstrings and exit non-zero on drift
