# Delta for list-reconciliation

## REMOVED Requirements

### Requirement: repeat() with a ReactiveDict shall accept value-only and value-key templates [REQ-LIST-006]
**Reason**: Incorrectly claimed `repeat(my_dict, lambda value: ...)` succeeds at runtime; in `v0.0.20` `_repeat.py` unconditionally invokes the template with `(value, key)` for dicts and raises `TypeError` on a 1-argument dict template.
**Migration**: Replaced by `repeat() with a ReactiveDict requires a two-argument value-key template at runtime [REQ-LIST-006]`.

## ADDED Requirements

### Requirement: repeat() with a ReactiveDict requires a two-argument value-key template at runtime [REQ-LIST-006]

- **Boundary**: `api`

`repeat()` SHALL accept a `ReactiveDict[K, V]` (`K` in `str | int`) with a two-argument `(V, K)` template keyed by dict key; passing `key` with a dict sequence SHALL raise `ValueError`. Although static `@overload` annotations include a 1-arg dict form, runtime execution passes `(value, key)` and raises `TypeError` on 1-arg dict callbacks.

#### Scenario: [API] Rendering a ReactiveDict with a two-argument template

- **WHEN** a developer writes `repeat(my_dict, lambda value, key: html.LI({}, value))`
- **THEN** each template call SHALL receive its entry value and dict key, keyed by dict keys for reuse

#### Scenario: [API] Single-argument template with ReactiveDict raises TypeError at runtime

- **WHEN** a developer executes `repeat(my_dict, lambda value: html.LI({}, value))` and the dict renders
- **THEN** `TypeError` SHALL be raised because runtime invokes the template with `(value, key)`

#### Scenario: [API] Passing key with a dict sequence is rejected

- **WHEN** a developer writes `repeat(my_dict, template, key=lambda value: value)`
- **THEN** a `ValueError` SHALL be raised whose message names the `key` argument
