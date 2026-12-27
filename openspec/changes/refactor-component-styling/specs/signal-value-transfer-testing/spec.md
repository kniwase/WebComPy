## MODIFIED Requirements

### Requirement: per-instance transfer identity verification [TEST-SIGXFER-005]

- **Traces**: `REQ-SIGXFER-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; creation-order same-name restoration, absence of `webcompy-cid-*` DOM attributes, bare-id fallback without render context
- **Pass-Criteria**: SHALL hold exactly: two same-name instances restore values `1` and `2` in creation order; rendered DOM carries zero `webcompy-cid-*` attributes; a component built without a render context has a bare internal transfer id with no ordinal suffix.

#### Scenario: Traced requirement 005 holds

- **WHEN** two same-name instances are collected and restored in-process in creation order, a styled component is rendered, and a component is constructed with no render context
- **THEN** restored values, absence of `webcompy-cid-*` DOM attributes, and the fallback transfer id SHALL match expectations exactly
