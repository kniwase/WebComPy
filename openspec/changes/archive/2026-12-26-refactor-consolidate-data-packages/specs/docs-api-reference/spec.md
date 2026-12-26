## ADDED Requirements

### Requirement: The API Reference category shall cover all four workspace packages [REQ-DOCSAPI-005]

- **Boundary**: `contract`

The docs app SHALL register an API Reference category covering all four workspace packages (`webcompy` including `webcompy.ui` and `webcompy.data`, `webcompy-server` including `webcompy_server.data`, `webcompy-cli`, and `webcompy-testing`), with alphabetical symbols and conceptual cross-links.

#### Scenario: [Contract] Complete coverage check passes with zero drift

- **WHEN** the generator check and its coverage tests run
- **THEN** every resolved public symbol across all four packages SHALL appear on exactly one reference page with zero unmapped or drifted symbols

#### Scenario: [Contract] Router exports are documented

- **WHEN** coverage tests run after the sub-router export
- **THEN** the sub-router type and every public router method SHALL appear on the elements-and-routing reference page

## REMOVED Requirements

### Requirement: The API Reference category shall cover all six packages [REQ-DOCSAPI-002]
**Reason**: Replaced by `REQ-DOCSAPI-005` after consolidating the workspace from six to four packages.
**Migration**: Verify API Reference coverage across the four consolidated workspace packages.
