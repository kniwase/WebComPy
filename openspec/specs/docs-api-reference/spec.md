# Docs API Reference

## Purpose

Maintains the generated-plus-authored API Reference documentation layer under `/documents/api/`: a single-source-of-truth AST skeleton generator shared with the docstring coverage checker, CI drift detection (`--check`), complete public API surface coverage across all six workspace packages, and strict separation between lookup reference pages and conceptual Basic/Advanced guides.

## Requirements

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

### Requirement: API reference generator shall cover webcompy.html and webcompy.reactive_view exports [REQ-DOCSAPI-004]

- **Boundary**: `api`

The API reference generation pipeline SHALL include `webcompy.html` (`ElementFactory`, `slot`, and the exported HTML tag factory catalog) and `webcompy.reactive_view` (`reactive_view`, `ReactiveViewSlot`), failing `--check` mode whenever any public symbol in either module's `__all__` is undocumented or out of sync.

#### Scenario: [API] Running API reference sync check on webcompy.html and webcompy.reactive_view

- **WHEN** the API reference check script validates generated markdown against `webcompy.html` and `webcompy.reactive_view`
- **THEN** validation SHALL exit `0` when all exported symbols and grouped tag tables match source docstrings and exit non-zero on drift
