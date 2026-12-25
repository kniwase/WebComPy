## MODIFIED Requirements

### Requirement: Static type annotations verification [TEST-HTMLDSL-010]

- **Traces**: `REQ-HTMLDSL-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: global and tag-specific attrs (`input_`/`a`/`button`/`img`/`select`), `EventHandler`, `TEXT` re-exports, negative `ref`/`on_click` fixtures
- **Pass-Criteria**: `pyright` SHALL report zero errors on positive fixtures, zero errors or `reportAttributeAccessIssue` warnings on `TEXT` re-exports, and errors on negative fixtures.

#### Scenario: Traced requirement 010 holds

- **WHEN** `pyright` runs against positive, `TEXT` re-export, and negative static typing fixtures for `webcompy.html` and `webcompy.elements.html`
- **THEN** positive fixtures SHALL pass with zero errors, `TEXT` re-export imports and calls SHALL pass with zero errors and zero `reportAttributeAccessIssue` warnings, and negative fixtures SHALL trigger type errors on every invalid call
