## MODIFIED Requirements

### Requirement: Public interfaces carry docstrings [INV-DOCSTR-001]

- **Boundary**: `contract`
- **Scope**: `scripts/check-docstrings.py`

Every public interface of the four published packages SHALL carry an English docstring. Scope SHALL cover re-exported names, public class members, module summaries, and re-exported or allowlisted constants. Non-re-exported private-module constants SHALL NOT require docstrings.

#### Scenario: [Contract] Re-exported definition without a docstring fails

- **WHEN** a re-exported name resolves to a definition site without a docstring
- **THEN** the docstring checker SHALL report a violation and exit non-zero

#### Scenario: [Contract] Re-exported constant without an attribute docstring fails

- **WHEN** a re-exported or allowlisted module constant lacks a string literal immediately following its assignment
- **THEN** the docstring checker SHALL report a violation

#### Scenario: [Contract] Non-exported private constant needs no docstring

- **WHEN** a public-named constant in a private module is neither re-exported nor allowlisted
- **THEN** the checker SHALL NOT require a docstring for it
