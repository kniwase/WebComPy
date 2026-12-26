## MODIFIED Requirements

### Requirement: Single canonical reactive_view import and object protocol [REQ-RVIEW-010]

- **Boundary**: `api`

`reactive_view` SHALL be exported only by the lazily loaded `webcompy.reactive_view` submodule, which `webcompy.reactive_view` SHALL resolve to in every import order; neither `webcompy` nor `webcompy.elements` SHALL re-export the object. It SHALL be a stateless singleton supporting `with reactive_view:`, `reactive_view()` returning a `ReactiveViewSlot`, and `@reactive_view`; entering either untransformed SHALL raise `WebComPyComponentException`.

#### Scenario: [API] Import order does not change what the names resolve to

- **WHEN** a fresh process evaluates `import webcompy`, then `from webcompy.reactive_view import reactive_view`, then `import webcompy.reactive_view as mod`, and inspects `dir(webcompy)`
- **THEN** `webcompy.reactive_view` SHALL be the submodule `mod`, `mod.reactive_view` SHALL be the imported singleton, `dir(webcompy)` SHALL list `reactive_view`, and importing `webcompy` alone SHALL NOT load the submodule

#### Scenario: [API] Untransformed execution outside define_component or reactive_view raises an error

- **WHEN** a plain undecorated function executes `with reactive_view:` or `with reactive_view() as box:` at runtime
- **THEN** a `WebComPyComponentException` SHALL be raised instructing the caller to use `@define_component()` or `@reactive_view`
