## MODIFIED Requirements

### Requirement: List and dict rendering shall map signal collections to element templates with type-safe overloads [REQ-ELEM-006]

- **Boundary**: `api`

`repeat` SHALL provide three static `@overload` signatures matching runtime arity: dict value+key, unkeyed list single-arg, and custom-key list value+key. Unkeyed lists invoke 1-arg `(value)` templates (rebuilding fully); keyed lists and dicts invoke 2-arg `(value, key)` templates (reusing persisting keys), raising `TypeError` on mismatched runtime arity.

#### Scenario: [API] Rendering a list of items with a key function

- **WHEN** `repeat` renders items with a custom key function and `items.append(new_item)` is called
- **THEN** one item element SHALL exist per item and only the new item element SHALL be created and appended
- **AND** existing item elements SHALL remain in the DOM unchanged

#### Scenario: [API] Rendering a list without keys rebuilds fully

- **WHEN** `repeat` renders a list with a single-argument template and no key, and `items.append(new_item)` is called
- **THEN** the entire list SHALL be regenerated with the new item included

#### Scenario: [API] Rendering a ReactiveDict with a value-only template

- **WHEN** a caller checks a 1-arg value-only lambda with `repeat` on a dict or executes it dynamically
- **THEN** static type checking SHALL reject the 1-arg dict overload and runtime invocation SHALL pass `(value, key)` and raise `TypeError`

#### Scenario: [API] Rendering a ReactiveDict with a value-key template

- **WHEN** `repeat` renders a dict with a value+key template
- **THEN** one element SHALL be rendered per key-value pair, keyed by dict keys for reuse
