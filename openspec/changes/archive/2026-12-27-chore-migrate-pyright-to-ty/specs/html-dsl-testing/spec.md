## MODIFIED Requirements

### Requirement: Static type annotations verification [TEST-HTMLDSL-010]

- **Traces**: `REQ-HTMLDSL-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: global and tag-specific attrs (`input_`/`a`/`button`/`img`/`select`) on `elements`, `EventHandler`, `elements.raw` (`TEXT`, `DIV`, dict helpers), negative `ref`/`on_click`
- **Pass-Criteria**: `ty` SHALL report zero diagnostics on positive and `elements.raw` fixtures (including `TEXT` with zero errors or warnings) and SHALL report errors on negative fixtures.

#### Scenario: Traced requirement 010 holds

- **WHEN** `ty` runs against positive, raw `TEXT` and helper re-export, and negative static typing fixtures for `webcompy.elements` and `webcompy.elements.raw`
- **THEN** positive fixtures SHALL pass with zero diagnostics, `webcompy.elements.raw` imports and `TEXT` calls SHALL pass with zero errors and zero warnings, and negative fixtures SHALL trigger type errors on every invalid call
