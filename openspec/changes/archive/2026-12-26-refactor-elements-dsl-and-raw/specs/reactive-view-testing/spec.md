## MODIFIED Requirements

### Requirement: Canonical import and object protocol verification [TEST-RVIEW-010]

- **Traces**: `REQ-RVIEW-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: both import orders, `dir(webcompy)`, fresh-process lazy loading, no re-export on `webcompy.elements`, untransformed `with reactive_view:` and `with reactive_view():`
- **Pass-Criteria**: `webcompy.reactive_view` SHALL be the submodule in every import order, the singleton SHALL be identical across imports, and untransformed entry SHALL raise `WebComPyComponentException`.

#### Scenario: Traced requirement 010 holds
- **WHEN** fresh processes import the submodule and top-level package in different orders and undecorated functions enter `reactive_view`
- **THEN** module and singleton identities SHALL match, the submodule SHALL load only on demand, `webcompy.elements` SHALL NOT expose `reactive_view`, and untransformed entry SHALL raise `WebComPyComponentException`
