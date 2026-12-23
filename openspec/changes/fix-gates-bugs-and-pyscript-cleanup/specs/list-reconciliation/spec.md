## MODIFIED Requirements

### Requirement: repeat() with a ReactiveDict requires a two-argument value-key template at runtime [REQ-LIST-006]

- **Boundary**: `api`

`repeat()` SHALL expose only a two-argument `(V, K)` static `@overload` for `ReactiveDict[K, V]` (`K` in `str | int`), keyed by dict key. Passing `key` with a dict sequence SHALL raise `ValueError`. Runtime execution passes `(value, key)` and raises `TypeError` for dynamic 1-arg callbacks.

#### Scenario: [API] Rendering a ReactiveDict with a two-argument template

- **WHEN** a developer writes `repeat(my_dict, lambda value, key: html.LI({}, value))`
- **THEN** each template call SHALL receive its entry value and dict key, keyed by dict keys for reuse

#### Scenario: [API] Single-argument template with ReactiveDict raises TypeError at runtime

- **WHEN** a developer passes `lambda value: html.LI({}, value)` to `repeat(my_dict, ...)`
- **THEN** static type checking SHALL reject the call and dynamic runtime execution SHALL raise `TypeError`

#### Scenario: [API] Passing key with a dict sequence is rejected

- **WHEN** a developer writes `repeat(my_dict, template, key=lambda value: value)`
- **THEN** a `ValueError` SHALL be raised whose message names the `key` argument
