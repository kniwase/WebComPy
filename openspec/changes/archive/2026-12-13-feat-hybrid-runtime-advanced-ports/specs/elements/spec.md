# Spec Delta

## MODIFIED Requirements

### Requirement: DOM references shall allow direct access to real DOM nodes

Developers SHALL be able to create a `DomNodeRef` and pass it as a `:ref` attribute to any element. After the element is rendered, `ref.element` SHALL return the bound `DOMNode` (`BrowserDOMNode` in `pyscript` mode, `RemoteDOMNode` in `micropython-worker` mode, or `VirtualDOMNode` on the server) supporting imperative operations (`focus()`, `blur()`, `click()`, `scrollIntoView()`, attribute/text mutations), and `await ref.get_bounding_client_rect()` SHALL return a `BoundingClientRect` dictionary (`x`, `y`, `width`, `height`, `top`, `right`, `bottom`, `left` as `float`) resolved via `DOMPort.query_bounding_client_rect()`, raising `WebComPyException` when the ref is not currently bound to a mounted node.

#### Scenario: Focusing an input element
- **WHEN** a developer creates `input_ref = DomNodeRef()` and passes it as `":ref"` on an input element
- **AND** the element is rendered
- **THEN** `input_ref.element` SHALL return the actual DOM input element
- **AND** `input_ref.element.focus()` SHALL focus the input in the browser

#### Scenario: Focusing an input element via DomNodeRef in both runtime modes
- **WHEN** a developer creates `input_ref = DomNodeRef()` and passes it as `":ref"` on an input element in `pyscript` or `micropython-worker` mode
- **AND** the element is rendered
- **THEN** `input_ref.element` SHALL return the bound `DOMNode`
- **AND** `input_ref.element.focus()` SHALL focus the underlying input element in the browser

#### Scenario: Measuring element layout asynchronously via get_bounding_client_rect
- **WHEN** a developer awaits `rect = await box_ref.get_bounding_client_rect()` on a mounted element in `pyscript` or `micropython-worker` mode
- **THEN** `rect` SHALL contain `float` values for `x`, `y`, `width`, `height`, `top`, `right`, `bottom`, and `left` matching the live browser layout box
- **AND** calling `await unmounted_ref.get_bounding_client_rect()` when unbound SHALL raise `WebComPyException`
