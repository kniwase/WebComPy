# ui-form-controls-testing Specification

## Purpose

Verification specification for `ui-form-controls`: each requirement traces exactly one `REQ-UIFORM-*` requirement to deterministic tier-1 fake-DOM pass criteria, without wall-clock thresholds.

## Requirements

### Requirement: Field and raw binding verification [TEST-UIFORM-001]

- **Traces**: `REQ-UIFORM-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; field-mode input/blur write-back, plain-seed raw mode with change callback, `Signal` value both-direction sync, both-modes `WebComPyException`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: field edits set `dirty` then blur sets `touched`; plain values seed only; `Signal` values sync both ways; both modes raise.

#### Scenario: Traced requirement 001 holds

- **WHEN** fake-DOM renders field-bound, plain-value, `Signal`-value, and both-modes `Input` cases and dispatches input/blur events
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Native element rendering verification [TEST-UIFORM-002]

- **Traces**: `REQ-UIFORM-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; native `input`/`textarea`/`select`/`option`/checkbox/radio tags, `Select` selected-option reflection, light-DOM label `for` resolution to the native element
- **Pass-Criteria**: The traced behavior SHALL hold exactly: tag names, option count/order, selected state, and label-to-control id resolution match the stated values.

#### Scenario: Traced requirement 002 holds

- **WHEN** fake-DOM renders each control kind with three `Select` options and an external label referencing the `Input` id
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Switch ARIA pattern verification [TEST-UIFORM-003]

- **Traces**: `REQ-UIFORM-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role="switch"`, `aria-checked` `"false"`/`"true"` on toggle and on programmatic value change, bound-value write-back
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `aria-checked` equals `"true"` exactly when the bound value is true.

#### Scenario: Traced requirement 003 holds

- **WHEN** fake-DOM toggles a bound `Switch` on and off and changes its bound value programmatically
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: RadioGroup rendering verification [TEST-UIFORM-004]

- **Traces**: `REQ-UIFORM-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `fieldset` with/without `legend`, one radio per option, shared generated `name` distinct per instance, selection write-back, standalone `Radio` shared-`name`/`option_value` requirements
- **Pass-Criteria**: The traced behavior SHALL hold exactly: legend presence follows legend text, radios share one generated name per instance, and selection writes the option value.

#### Scenario: Traced requirement 004 holds

- **WHEN** fake-DOM renders two `RadioGroup` instances with legend and without, selects an option in each, and renders standalone `Radio` cases
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: FormField ARIA composition verification [TEST-UIFORM-005]

- **Traces**: `REQ-UIFORM-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; label `for`, untouched suppression, touched-invalid ARIA, id parity, explicit/DSL-subscript sibling confinement, standalone control without context, vertical error CSS, missing-`field` error
- **Pass-Criteria**: SHALL hold: errors and linkage appear only when touched-invalid, ids match across renders, DSL subscript children adopt ids while siblings stay isolated, error CSS stacks vertically.

#### Scenario: Traced requirement 005 holds

- **WHEN** fake-DOM renders `FormField` with slotted controls (explicit `slots` and DSL subscript) plus sibling controls, checks untouched then touched-invalid states, re-renders with the same instance ids, and inspects the themed stylesheet
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: data-state gating verification [TEST-UIFORM-006]

- **Traces**: `REQ-UIFORM-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `data-state` `"valid"`/`"invalid"` transitions per control kind and `RadioGroup` `fieldset`, raw-mode `"valid"`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `data-state` is `"invalid"` exactly when the bound field is touched and invalid.

#### Scenario: Traced requirement 006 holds

- **WHEN** fake-DOM renders each bound control kind and a raw-mode control, then flips touched and value states
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Headless/themed pair verification [TEST-UIFORM-007]

- **Traces**: `REQ-UIFORM-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; three import paths identity, `headless-*`/`webcompy-*` registration names, themed stylesheet rules for invalid/focus-visible/disabled with semantic tokens
- **Pass-Criteria**: The traced behavior SHALL hold exactly: headless imports differ from themed imports, themed names re-export from `webcompy.ui`, and stated stylesheet rules are present.

#### Scenario: Traced requirement 007 holds

- **WHEN** the three import paths for each control are resolved and the primitives stylesheet text is inspected
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: FormField file-control association verification [TEST-UIFORM-008]

- **Traces**: `REQ-UIFORM-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; slotted `FileDropzone`/`FileInput` hidden-input id adoption, explicit `id` override, touched-invalid `aria-invalid`/`aria-describedby`/root `data-state`, sibling non-observation
- **Pass-Criteria**: The traced behavior SHALL hold exactly: slotted file inputs adopt the context id unless an explicit `id` is given, and linkage appears only when touched-invalid.

#### Scenario: Traced requirement 008 holds

- **WHEN** fake-DOM renders slotted and sibling file controls inside and outside `FormField`, then marks their fields touched-invalid
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: ui.Input numeric attributes and zero preservation verification [TEST-UIFORM-009]

- **Traces**: `REQ-UIFORM-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `TypedDict` `input_type="number"`, `min`/`max`/`step` as `int`/`float`/`str`/`SignalBase`/`None`, `is not None` forwarding, bound `0` and `0.0` preservation
- **Pass-Criteria**: SHALL hold: `value=0` and `value=0.0` render `"0"`/`"0.0"` on `<input>`; `min`, `max`, `step` forward via `is not None` (including `0`); `None` omits the attribute.

#### Scenario: Traced requirement 009 holds

- **WHEN** `ui.Input` renders with `TypedDict` props specifying `input_type="number"`, `min`, `max`, `step` (incl. `Signal` and `None`), and `0` / `0.0` values
- **THEN** rendered DOM attributes SHALL match the pass criteria
