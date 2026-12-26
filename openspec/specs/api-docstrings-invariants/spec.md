# api-docstrings-invariants Specification

## Purpose

Permanent docstring invariants for all published packages: every public interface carries an English docstring in Google style, docstrings and comments never reference OpenSpec project artifacts, coverage is enforced by a standard-library-only checker, and docstrings stay synchronized with implementation in the same change.

## Requirements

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

### Requirement: Conventional exemptions need no separate docstring [INV-DOCSTR-002]

- **Boundary**: `contract`

Dunder methods, nested functions, overload stubs, and property setters or deleters SHALL NOT require separate docstrings; overload and setter documentation SHALL live on the implementation or getter. Constructor parameters SHALL be documented in the class docstring.

#### Scenario: [Contract] Exempt definition forms are skipped

- **WHEN** a definition is a dunder method, nested function, overload stub, or property setter or deleter
- **THEN** the checker SHALL NOT require a docstring for it

### Requirement: Docstrings follow Google style conventions [INV-DOCSTR-003]

- **Boundary**: `contract`

Module docstrings SHALL be prose summaries without section headers. Public function and method docstrings SHALL document parameters and results, plus raised exceptions when raising is contractual. Public class docstrings SHALL document constructor parameters and public attributes and properties. Structural completeness SHALL be verified in AI code review.

#### Scenario: [Contract] Undocumented parameter is a review must-fix

- **WHEN** a change adds or modifies a public function whose docstring omits signature parameters
- **THEN** AI code review SHALL flag the gap as a must-fix item

### Requirement: Docstrings and comments never reference OpenSpec artifacts [INV-DOCSTR-004]

- **Boundary**: `contract`

Docstrings and code comments under source packages SHALL NOT reference OpenSpec paths, specification or change names, specification documents, or requirement identifiers. References to external standards such as RFCs, CommonMark, and PEPs SHALL remain allowed. Mechanical checker patterns SHALL cover paths and file names; AI review SHALL cover remaining artifact references.

#### Scenario: [Contract] OpenSpec path in a docstring fails the checker

- **WHEN** a comment or docstring contains an OpenSpec specification path
- **THEN** the docstring checker SHALL report a violation and exit non-zero

#### Scenario: [Contract] Uncovered artifact reference is a review must-fix

- **WHEN** a docstring references a change name or requirement identifier outside checker patterns
- **THEN** AI code review SHALL flag it as a must-fix item

### Requirement: Coverage is enforced by a checker with a ratcheting baseline [INV-DOCSTR-005]

- **Boundary**: `contract`
- **Scope**: `scripts/check-docstrings.py`

The repository SHALL provide a standard-library-only checker that exits non-zero on any violation. A baseline file SHALL list migration gaps and ratchet downward: undocumented symbols absent from it SHALL fail, and documented entries SHALL fail until removed. Without a baseline file the checker SHALL run strict in CI and locally.

#### Scenario: [Contract] New undocumented code fails during migration

- **WHEN** a baseline is non-empty and a new undocumented in-scope definition is added
- **THEN** CI SHALL fail because the symbol is not in the baseline

#### Scenario: [Contract] Completed baseline entry forces shrinkage

- **WHEN** a symbol listed in the baseline gains a docstring
- **THEN** CI SHALL fail until the baseline entry is removed

### Requirement: Docstring rule is recorded in project governance [INV-DOCSTR-006]

- **Boundary**: `contract`
- **Scope**: `AGENTS.md`, `openspec/config.yaml`, `.agents/skills/webcompy-review/SKILL.md`

The docstring requirement and the OpenSpec-reference ban SHALL be recorded in project governance documents and as mandatory review perspectives so human and AI contributors follow the same rule.

#### Scenario: [Contract] Review verifies docstring compliance

- **WHEN** a change modifies public source interfaces
- **THEN** AI review SHALL verify docstring presence, Google-style completeness, and absence of OpenSpec references

### Requirement: Docstrings stay consistent with implementation [INV-DOCSTR-007]

- **Boundary**: `contract`

Public-interface docstrings SHALL accurately describe current behavior, parameters, return values, exceptions, and attributes. When implementation changes, its docstring SHALL change in the same change. Implementation-docstring inconsistency SHALL be a must-fix and SHALL block approval.

#### Scenario: [Contract] Behavior change without docstring update blocks approval

- **WHEN** a change modifies public logic or contract without updating the docstring
- **THEN** AI code review SHALL flag the inconsistency as must-fix

#### Scenario: [Contract] Signature change without docstring update fails checks

- **WHEN** a public signature changes without a matching docstring update
- **THEN** structural lint SHALL fail and AI review SHALL flag the gap as must-fix
