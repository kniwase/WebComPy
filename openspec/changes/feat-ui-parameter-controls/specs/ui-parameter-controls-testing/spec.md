# ui-parameter-controls-testing Specification

## Purpose

Verification specification for `ui-parameter-controls`: maps `REQ-UIPARAM-001` through `REQ-UIPARAM-009` 1-to-1 to deterministic tier-1 tests covering sliders, Decimal `NumberInput`, `SegmentedControl`, date/color inputs, `ParameterForm`, `CopyButton`, `DownloadButton` (`DownloadPort`), and three-namespace export parity.

## ADDED Requirements

### Requirement: Slider binding and marks verification [TEST-UIPARAM-001]

- **Traces**: `REQ-UIPARAM-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `min`/`max`/`step`, `0` preservation, marks, formatted readout, `FormField` `aria-invalid`/`aria-describedby` and touched/dirty `data-state="invalid"`
- **Pass-Criteria**: SHALL hold: range input updates bound signal and readout, `marks` render ticks, and `FormField` invalid state gates `data-state="invalid"` on touched/dirty state.

#### Scenario: Traced requirement 001 holds

- **WHEN** `Slider` mounts with marks inside and outside `FormField` and receives range input events
- **THEN** bound signal, readout text, mark labels, and `FormField` invalid gating SHALL match the pass criteria

### Requirement: SelectSlider discrete option mapping verification [TEST-UIPARAM-002]

- **Traces**: `REQ-UIPARAM-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; index-to-option mapping, `aria-valuetext` update, empty options `ValueError`
- **Pass-Criteria**: SHALL hold: moving index updates the bound option and `aria-valuetext`; passing an empty options sequence raises `ValueError`.

#### Scenario: Traced requirement 002 holds

- **WHEN** `SelectSlider` is tested with discrete options and with an empty sequence
- **THEN** option mapping, `aria-valuetext`, and `ValueError` SHALL hold

### Requirement: NumberInput Decimal stepping and clamping verification [TEST-UIPARAM-003]

- **Traces**: `REQ-UIPARAM-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `0.1 + 0.2 == 0.3` Decimal step, `int` fractional step `ValueError`, blur `[min, max]` clamp, disabled bound steppers, Option-C text, `FormField` gating
- **Pass-Criteria**: SHALL hold: Decimal stepping is exact, `int` + fractional step raises `ValueError`, blur clamps out-of-range values, and invalid text sets `FormField`-gated invalid state.

#### Scenario: Traced requirement 003 holds

- **WHEN** `NumberInput` executes stepping, out-of-range blur, invalid text entry, and `int` with fractional step
- **THEN** exact Decimal results, `ValueError`, clamping, and invalid state SHALL hold

### Requirement: SegmentedControl radiogroup and keyboard verification [TEST-UIPARAM-004]

- **Traces**: `REQ-UIPARAM-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role="radiogroup"`, `role="radio"`, `aria-checked`, `ArrowRight`/`ArrowLeft` skipping disabled options
- **Pass-Criteria**: SHALL hold: arrow keys move `aria-checked="true"` to the next enabled option and update the bound signal.

#### Scenario: Traced requirement 004 holds

- **WHEN** `SegmentedControl` receives arrow-key events across enabled and disabled options
- **THEN** selection and ARIA attributes SHALL match the pass criteria

### Requirement: DateInput and DateRangeInput validation verification [TEST-UIPARAM-005]

- **Traces**: `REQ-UIPARAM-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; ISO `YYYY-MM-DD` parsing, `min`/`max` bounds, `start <= end` vs `start > end`, `FormField` context and touched/dirty `data-state="invalid"`
- **Pass-Criteria**: SHALL hold: valid ISO dates update the signal; `start > end` sets `data-state="invalid"` without committing; `FormField` context wires `aria-invalid`/`aria-describedby`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `DateInput` and `DateRangeInput` receive valid and inverted date inputs inside and outside `FormField`
- **THEN** signal updates, `data-state="invalid"` flagging, and `FormField` wiring SHALL hold

### Requirement: ColorInput hex synchronization verification [TEST-UIPARAM-006]

- **Traces**: `REQ-UIPARAM-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; valid `#RRGGBB` sync between text and swatch, invalid hex `data-state="invalid"`, `FormField` context gating
- **Pass-Criteria**: SHALL hold: valid `#RRGGBB` updates both inputs and bound signal; invalid hex sets touched/dirty `data-state="invalid"` without overwriting valid signal.

#### Scenario: Traced requirement 006 holds

- **WHEN** `ColorInput` receives valid and invalid hex strings inside and outside `FormField`
- **THEN** synchronization, validation state, and `FormField` wiring SHALL hold

### Requirement: ParameterForm staging, Reset, and Apply verification [TEST-UIPARAM-007]

- **Traces**: `REQ-UIPARAM-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `dirty` transitions, invalid-staged-field Apply blocking, Reset restoration, valid Apply commit count
- **Pass-Criteria**: SHALL hold: invalid staged fields block `Apply` with zero `on_apply` calls; Reset clears `dirty` and restores values; valid Apply invokes `on_apply` once.

#### Scenario: Traced requirement 007 holds

- **WHEN** `ParameterForm` undergoes edit, invalid Apply, Reset, valid re-edit, and valid Apply transitions
- **THEN** `dirty` state, invalid Apply blocking, and `on_apply` call counts SHALL match the pass criteria

### Requirement: CopyButton ClipboardPort state transition verification [TEST-UIPARAM-008]

- **Traces**: `REQ-UIPARAM-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `FakeClipboardPort` success (`data-state="copied"`), `FakeClipboardPort(fail_with=...)` failure (`data-state="error"`)
- **Pass-Criteria**: SHALL hold: successful write sets `data-state="copied"` and records text in `clipboard_port.written`; failing write sets `data-state="error"` without unhandled exception.

#### Scenario: Traced requirement 008 holds

- **WHEN** `CopyButton` is clicked against succeeding and failing `FakeClipboardPort` instances
- **THEN** `data-state` transitions and recorded clipboard text SHALL hold

### Requirement: DownloadButton DownloadPort delegation and three-namespace parity verification [TEST-UIPARAM-009]

- **Traces**: `REQ-UIPARAM-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `str`/`bytes`/callable `data`, `FakeDownloadPort`, `cls`/`cls_*` ordering, `class_name`/`class_*` `TypeError`, 3-namespace parity for all 10 controls
- **Pass-Criteria**: SHALL hold: callable runs on click via `FakeDownloadPort`; all 10 controls append `cls`/`cls_*` after defaults, reject `class_name`/`class_*` (`TypeError`), and satisfy 3-namespace parity.

#### Scenario: Traced requirement 009 holds

- **WHEN** `DownloadButton` executes with each payload type under `FakeDownloadPort` and all 10 controls are tested for `cls`/`cls_*`, `class_name` rejection, and exports across `webcompy.ui`, `webcompy.ui.components`, and `webcompy.ui.headless`
- **THEN** lazy evaluation, `FakeDownloadPort` recording, `cls` pass-through, `TypeError` rejection, and three-namespace identity/separation parity SHALL hold
