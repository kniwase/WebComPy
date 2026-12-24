## REMOVED Requirements

### Requirement: The inspect query command shall retrieve DOM element properties [REQ-INSPECT-005]

## ADDED Requirements

### Requirement: The inspect query command shall validate properties and retrieve DOM element properties [REQ-INSPECT-005]

- **Boundary**: `api`

`query <url> <selector>` SHALL return `{"results": [...]}` for `--property` values `text` (default), `html`, `attr:NAME` (non-empty `NAME`), `visible`, or `count`. The command SHALL validate `--property` before iterating elements, exiting `1` with a JSON error for unknown values even on zero matches. `count` SHALL return `[len(elements)]`, including `[0]` when zero elements match.

#### Scenario: [API] Querying element text

- **WHEN** a developer runs `webcompy inspect query http://localhost:8080/ "h1" --property text`
- **THEN** JSON output SHALL include `{"results": ["Hello World"]}`

#### Scenario: [API] Querying element visibility

- **WHEN** a developer runs `webcompy inspect query http://localhost:8080/ "#webcompy-app" --property visible`
- **THEN** JSON output SHALL include `{"results": [true]}`

#### Scenario: [API] Querying multiple elements

- **WHEN** a developer runs `webcompy inspect query http://localhost:8080/ "li" --property text` and three `<li>` elements exist
- **THEN** JSON output SHALL include `{"results": ["Item 1", "Item 2", "Item 3"]}`

#### Scenario: [API] Zero-match count query returns zero

- **WHEN** `webcompy inspect query http://localhost:8080/ ".nonexistent" --property count` runs with zero matched elements
- **THEN** JSON output SHALL equal `{"results": [0]}`

#### Scenario: [API] Unknown property fails even with zero matches

- **WHEN** `webcompy inspect query http://localhost:8080/ ".nonexistent" --property bogus` or `--property attr:` runs with zero matched elements
- **THEN** the command SHALL emit a JSON error and exit `1`
