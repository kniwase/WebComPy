## MODIFIED Requirements

### Requirement: Static type annotations verification [TEST-HTMLDSL-010]

- **Traces**: `REQ-HTMLDSL-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `cls`, `input_` `NumAttr` (`SignalBase`/`None`), `float` `value`, `a`/`button`/`img`/`select`, `elements.raw` (`TEXT`), negative `ref`/`on_click`
- **Pass-Criteria**: `pyright` SHALL report zero errors/warnings on positive `elements` and `elements.raw` fixtures and errors on negative fixtures.

#### Scenario: Traced requirement 010 holds

- **WHEN** `pyright` runs against positive (`input_(type="range", value=0.5, min=0, max=1.5, step=Signal(0.1))`, `input_(min=None)`, `a`, `button`, `img`, `select`, `ClassValue`), raw `TEXT` and helper export, and negative static typing fixtures for `webcompy.elements` and `webcompy.elements.raw`
- **THEN** positive fixtures SHALL pass with zero errors, `ClassValue` and `webcompy.elements.raw` (`TEXT`) imports and calls SHALL pass with zero errors and zero `reportAttributeAccessIssue` warnings, and negative fixtures SHALL trigger type errors on every invalid call
