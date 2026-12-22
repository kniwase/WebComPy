# Spec Delta

## ADDED Requirements

### Requirement: Generated skeletons shall back the API Reference pages [REQ-DOCSAPI-001]

- **Boundary**: `api`

A generator SHALL resolve the public API surface through the shared resolver and emit skeleton sections with heading, signature, and docstring-derived parameter, return, and exception listings per symbol, leaving author regions untouched. Its check mode SHALL exit non-zero when any committed generated region differs from current code.

#### Scenario: [API] API change without refresh fails the check

- **WHEN** a public signature changes and the generator check runs
- **THEN** the check SHALL fail listing the drifted pages and symbols

#### Scenario: [API] Author prose survives regeneration

- **WHEN** the generator runs against a page with author regions
- **THEN** only generated regions SHALL be rewritten and author regions SHALL be preserved verbatim

### Requirement: The API Reference category shall cover all six packages [REQ-DOCSAPI-002]

- **Boundary**: `contract`

The docs app SHALL register an API Reference category covering all six workspace packages: core runtime and UI, server and CLI, testing, and the two data packages, with symbols listed alphabetically within topic clusters and cross-links to conceptual pages. Routing reference SHALL document the router registration and hook methods, and data reference SHALL cover the data client and server packages.

#### Scenario: [Contract] Complete coverage check passes with zero drift

- **WHEN** the generator check and its coverage tests run
- **THEN** every resolved public symbol across all six packages SHALL appear on exactly one reference page with zero unmapped or drifted symbols

#### Scenario: [Contract] Router exports are documented

- **WHEN** coverage tests run after the sub-router export
- **THEN** the sub-router type and every public router method SHALL appear on the elements-and-routing reference page

### Requirement: The reference layer shall not duplicate conceptual prose [REQ-DOCSAPI-003]

- **Boundary**: `end-user`

API Reference pages SHALL confine hand-written content to lookup aids such as links and deprecation notes. Explanatory prose SHALL live on conceptual pages and be referenced by link.

#### Scenario: [EndUser] Explanation is linked, not restated

- **WHEN** a reference page needs to explain a concept
- **THEN** it SHALL link to the conceptual page instead of restating the explanation

## REMOVED Requirements

### Requirement: Generated skeletons shall back the API Reference pages
**Reason**: Refreshed in place with ID and boundary; script paths removed from the normative body.
**Migration**: See the ADDED requirement with the same title (`REQ-DOCSAPI-001`).

### Requirement: The API Reference category shall cover all four packages
**Reason**: Title corrected to six packages matching verified coverage; refreshed with ID and boundary.
**Migration**: See the ADDED requirement `The API Reference category shall cover all six packages` (`REQ-DOCSAPI-002`).

### Requirement: The reference layer shall not duplicate conceptual prose
**Reason**: Refreshed in place with ID and boundary.
**Migration**: See the ADDED requirement with the same title (`REQ-DOCSAPI-003`).
