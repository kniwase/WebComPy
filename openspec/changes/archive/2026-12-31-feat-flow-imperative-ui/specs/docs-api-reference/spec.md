## ADDED Requirements

### Requirement: API reference generator SHALL cover webcompy.flow public exports [REQ-DOCSAPI-006]

- **Boundary**: `api`

The API reference generator and drift check SHALL inspect `webcompy.flow.__all__` and generate the dedicated `/documents/api/flow` reference page covering `FlowUI`, `@define_flow_component`, and all exported helpers without duplicating conceptual guide prose.

#### Scenario: [API] API reference drift check validates webcompy.flow exports

- **WHEN** the API reference generator check runs after adding `webcompy.flow`
- **THEN** every symbol in `webcompy.flow.__all__` SHALL appear on `/documents/api/flow` and the check SHALL exit `0`
