# Delta for async-rendering

## REMOVED Requirements

### Requirement: Reconcile shall remove replaced children's DOM nodes when removal fails [REQ-ASYNCR-016]
**Reason**: Contained an unrelated orphaned `"Generating HTML for SSG"` scenario from a prior merge; cleaned to preserve only the reconcile fallback removal contract.
**Migration**: Replaced by `Reconcile removes replaced children DOM nodes when primary removal fails [REQ-ASYNCR-016]`.

### Requirement: Tests shall use pytest-asyncio for async test execution [REQ-ASYNCR-017]
**Reason**: Test-runner policy (`pytest-asyncio` strict mode) belongs in `test-execution-paths-invariants`, not an async-rendering behavior spec.
**Migration**: Moved to `INV-TESTPATH-010` in `openspec/specs/test-execution-paths-invariants/spec.md`.

## ADDED Requirements

### Requirement: Reconcile removes replaced children DOM nodes when primary removal fails [REQ-ASYNCR-016]

- **Boundary**: `end-user`

When list reconciliation removes a key, it SHALL remove every DOM node owned by the removed child even if primary removal left a node attached. Only nodes owned by removed children SHALL be removed; following siblings of the container SHALL NOT be touched.

#### Scenario: [EndUser] Orphaned list item remains after reconcile

- **WHEN** reconciliation removes a key but primary removal fails to remove the corresponding list item from its parent list element
- **THEN** the ownership-based fallback SHALL remove the orphaned list item
- **AND** the DOM SHALL match the expected state after reconciliation completes
- **AND** following siblings of the container SHALL remain in place
