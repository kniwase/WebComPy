## MODIFIED Requirements

### Requirement: Python packages and CLI help SHALL surface llms.txt discovery references [REQ-DOCSLLMS-005]

- **Boundary**: `contract`

All four published packages SHALL reference the LLM index URL in top-level and primary entry-point docstrings and in package URL metadata, and the CLI help epilog SHALL display the bundle URLs. Docstring checks SHALL continue to pass with no specification-artifact references.

#### Scenario: [Contract] Docstring rules still pass everywhere

- **WHEN** docstring and structure checks run after the reference update
- **THEN** all checks SHALL pass and help on each package and entry point SHALL expose the index URL

#### Scenario: [Contract] Metadata and CLI help surface the URLs

- **WHEN** package metadata or CLI help output is inspected
- **THEN** documentation and LLM Docs URLs SHALL be present

### Requirement: LLM preamble and checker SHALL cover data package idioms and guardrails [REQ-DOCSLLMS-007]

- **Boundary**: `contract`

The preamble and checker SHALL include `webcompy.data` and `webcompy_server.data` in the architectural overview, guardrails, and cheat-sheet export verification, including the shared-worker pinning rule and external connection-config placement, within both byte budgets.

#### Scenario: [Contract] Data exports and demo sources verify

- **WHEN** the LLM documentation checker runs
- **THEN** every `webcompy.data` and `webcompy_server.data` cheat-sheet symbol SHALL resolve, the SQLite analytics demo sources SHALL inline, all manifest and demo-backed pages SHALL be included, and all checks SHALL pass
