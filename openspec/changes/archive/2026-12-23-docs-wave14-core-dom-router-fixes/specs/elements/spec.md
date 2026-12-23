# Delta for elements

## MODIFIED Requirements

### Requirement: List and dict rendering shall map signal collections to element templates with type-safe overloads [REQ-ELEM-006]

- **Boundary**: `api`

`repeat` SHALL provide five static `@overload` signatures (dict value-only, dict value+key, list unkeyed single-arg, list index, list custom-key). At `v0.0.20` runtime, unkeyed lists invoke 1-arg `(value)` templates (rebuilding fully) while keyed lists and dicts invoke 2-arg `(value, key)` templates (reusing persisting keys), raising `TypeError` on mismatched runtime arity.

#### Scenario: [API] Rendering a list of items with a key function

- **WHEN** `repeat` renders items with a custom key function and `items.append(new_item)` is called
- **THEN** one item element SHALL exist per item and only the new item element SHALL be created and appended
- **AND** existing item elements SHALL remain in the DOM unchanged

#### Scenario: [API] Rendering a list without keys rebuilds fully

- **WHEN** `repeat` renders a list with a single-argument template and no key, and `items.append(new_item)` is called
- **THEN** the entire list SHALL be regenerated with the new item included

#### Scenario: [API] Rendering a ReactiveDict with a value-only template

- **WHEN** `repeat` renders a dict with a 1-arg value-only lambda in `v0.0.20`
- **THEN** runtime invocation SHALL pass `(value, key)` and raise `TypeError` (static overload divergence from runtime)

#### Scenario: [API] Rendering a ReactiveDict with a value-key template

- **WHEN** `repeat` renders a dict with a value+key template
- **THEN** one element SHALL be rendered per key-value pair, keyed by dict keys for reuse

### Requirement: DOM references shall allow direct access to browser DOM nodes [REQ-ELEM-042]

- **Boundary**: `api`

`DomNodeRef` passed as `:ref` SHALL expose the bound node via `ref.element` for imperative calls after rendering, and `await ref.get_bounding_client_rect()` SHALL return a `BoundingClientRect` (`x`, `y`, `width`, `height`, `top`, `right`, `bottom`, `left` floats) from live layout, raising `WebComPyException` when unbound.

#### Scenario: [API] Focusing an input element via its reference

- **WHEN** a developer passes a `DomNodeRef` as `:ref` on an input and the element renders
- **THEN** `ref.element` SHALL return the actual bound DOM node and `ref.element.focus()` SHALL focus it in the browser

#### Scenario: [API] Measuring layout via bounding rect

- **WHEN** `await ref.get_bounding_client_rect()` is awaited on a mounted element in the browser
- **THEN** the returned `BoundingClientRect` SHALL expose float values matching the live layout box for all eight fields
- **WHEN** `ref` is unbound
- **THEN** `WebComPyException` SHALL be raised
