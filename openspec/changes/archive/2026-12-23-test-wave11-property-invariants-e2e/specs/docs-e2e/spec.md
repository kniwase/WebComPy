# Spec Delta

## MODIFIED Requirements

### Requirement: Each docs page shall have a dedicated test file [REQ-DOCSE2E-005]
- **Boundary**: `contract`

Each docs route requiring a real browser SHALL have a dedicated test file in the docs E2E suite, named from the route path. Route checks replaceable by `webcompy-testing` SHALL live in the acceptance suite instead of a browser test file.

#### Scenario: [Contract] Test file organization
- **WHEN** the docs routes include `/`, `/documents`, `/documents/examples/hello-world`, `/documents/examples/todo`, `/documents/examples/matplotlib`, and `/documents/examples/http-fetch`
- **THEN** each browser-required route SHALL have a correspondingly named test file in the docs E2E suite
- **AND** route checks replaceable by `webcompy-testing` SHALL be covered in the acceptance suite

### Requirement: Docs E2E CI matrix shall cover active test groups [REQ-DOCSE2E-012]
- **Boundary**: `contract`

The CI matrix SHALL include docs E2E groups docs-home, docs-documents, docs-demos, docs-matplotlib, docs-fetch, and docs-data. The docs-documents group SHALL run in prod and static modes; the other five groups SHALL run in static mode. Mode-mismatched tests SHALL be deselected at collection, never skipped at runtime.

#### Scenario: [Contract] CI matrix configuration for docs E2E
- **WHEN** the CI workflow runs
- **THEN** the matrix SHALL contain entries for docs-home, docs-documents, docs-demos, docs-matplotlib, docs-fetch, and docs-data
- **AND** docs-documents SHALL run with prod and static serving modes while docs-home, docs-demos, docs-matplotlib, docs-fetch, and docs-data run in static mode
