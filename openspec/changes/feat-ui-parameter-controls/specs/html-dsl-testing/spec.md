## MODIFIED Requirements

### Requirement: Static type annotations verification [TEST-HTMLDSL-010]

- **Traces**: `REQ-HTMLDSL-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: global (`cls: ClassValue`) and `input_` `NumAttr` `min`/`max`/`step` on `elements`, `ClassValue`, `EventHandler`, `elements.raw` (`TEXT`, `DIV`, dict helpers), negative `ref`/`on_click`
- **Pass-Criteria**: `pyright` SHALL report zero errors on positive `elements` (`NumAttr`, `ClassValue`) and `elements.raw` (`TEXT` zero warnings) fixtures and errors on negative fixtures.

#### Scenario: Traced requirement 010 holds

- **WHEN** `pyright` runs against positive (`input_(type="range", min=0, max=1.5, step=0.1)`, `ClassValue`), raw `TEXT` and helper export, and negative static typing fixtures for `webcompy.elements` and `webcompy.elements.raw`
- **THEN** positive fixtures SHALL pass with zero errors, `ClassValue` and `webcompy.elements.raw` (`TEXT`) imports and calls SHALL pass with zero errors and zero `reportAttributeAccessIssue` warnings, and negative fixtures SHALL trigger type errors on every invalid call
