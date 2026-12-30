# ui-parameter-controls-testing Specification

## Purpose

Verification specification for `ui-parameter-controls`: maps `REQ-UIPARAM-001` through `REQ-UIPARAM-010` 1-to-1 to deterministic tier-1 tests covering sliders, Decimal `NumberInput`, `SegmentedControl`, date/color inputs, `ParameterForm`, `CopyButton`, `DownloadButton` (`DownloadPort`), API validation, and three-namespace export parity.

## Requirements

### Requirement: Slider binding and marks verification [TEST-UIPARAM-001]

- **Traces**: `REQ-UIPARAM-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `min`/`max`/`step`, `0`/`0.0` preservation, marks, formatted readout, `FormField` canonical `touched and invalid` gating
- **Pass-Criteria**: SHALL hold: range input preserves `0`/`0.0`, updates bound signal and readout, renders marks, and surfaces `data-state="invalid"` / `aria-invalid` only when `touched and invalid`.

#### Scenario: Traced requirement 001 holds

- **WHEN** `Slider` mounts at `0` with marks inside `FormField` and moves before and after blur
- **THEN** bound signal, readout text, mark labels, and canonical `touched and invalid` gating SHALL match the pass criteria

### Requirement: SelectSlider discrete option mapping verification [TEST-UIPARAM-002]

- **Traces**: `REQ-UIPARAM-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; index-to-option mapping, `aria-valuetext`, single-option length `1`, duplicate labels by index, missing initial fallback to index `0`
- **Pass-Criteria**: SHALL hold: moving index updates bound option and `aria-valuetext`; single-option stays at index `0`; duplicate labels track index; missing initial selects index `0`.

#### Scenario: Traced requirement 002 holds

- **WHEN** `SelectSlider` runs with discrete options, duplicate labels, length `1`, and missing initial value
- **THEN** option mapping, index tracking, fallback, and `aria-valuetext` SHALL hold

### Requirement: NumberInput Decimal stepping and clamping verification [TEST-UIPARAM-003]

- **Traces**: `REQ-UIPARAM-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `0.1+0.2==0.3` Decimal step, `min=None`/`max=None`, blur clamp, disabled steppers, `NaN`/`Inf`, Option-C text, `touched and invalid`
- **Pass-Criteria**: SHALL step in Decimal, clamp finite out-of-range blur, preserve signal on `NaN`/`Inf`/bad text, disable bound steppers, and gate `Field` on `touched and invalid`.

#### Scenario: Traced requirement 003 holds

- **WHEN** `NumberInput` executes stepping, unbounded stepping, out-of-range blur, `"NaN"`/`"-"`, and bound disabling
- **THEN** exact Decimal results, clamping, preserved signal, disabled steppers, and canonical gating SHALL hold

### Requirement: SegmentedControl radiogroup and keyboard verification [TEST-UIPARAM-004]

- **Traces**: `REQ-UIPARAM-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `role="radiogroup"`, `role="radio"`, `aria-checked`, `ArrowRight`/`ArrowLeft` wrap skipping disabled, `Home`/`End`, all-disabled no-op
- **Pass-Criteria**: SHALL hold: arrows wrap across enabled options only; `Home`/`End` pick first/last enabled; all-disabled group stays unchanged.

#### Scenario: Traced requirement 004 holds

- **WHEN** `SegmentedControl` receives `ArrowRight`, `ArrowLeft`, `Home`, and `End` across enabled/disabled and all-disabled option lists
- **THEN** selection and `aria-checked` attributes SHALL match the pass criteria

### Requirement: DateInput and DateRangeInput validation verification [TEST-UIPARAM-005]

- **Traces**: `REQ-UIPARAM-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; ISO `YYYY-MM-DD`, impossible date (`"2026-02-30"`), cleared empty value, `min`/`max`, `start == end`, `start > end`, `Field` `touched and invalid` vs raw invalid
- **Pass-Criteria**: SHALL hold: valid dates and `start == end` commit; impossible dates and `start > end` flag invalid without committing; cleared optional value clears draft; `Field` gates on `touched and invalid`.

#### Scenario: Traced requirement 005 holds

- **WHEN** `DateInput` and `DateRangeInput` receive valid, impossible, cleared, equal, and inverted date inputs in raw and `Field` modes
- **THEN** signal updates, validation state, and gating SHALL hold

### Requirement: ColorInput hex synchronization verification [TEST-UIPARAM-006]

- **Traces**: `REQ-UIPARAM-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `#RRGGBB` uppercase-to-lowercase normalization, `#fff` shorthand rejection, invalid hex, `Field` `touched and invalid` vs raw invalid
- **Pass-Criteria**: SHALL hold: `"#1A2B3C"` normalizes to `"#1a2b3c"` syncing both inputs; `"#fff"` and `"#zzz"` flag invalid without overwriting valid signal; `Field` gates on `touched and invalid`.

#### Scenario: Traced requirement 006 holds

- **WHEN** `ColorInput` receives `"#1A2B3C"`, `"#fff"`, and `"#zzz"` in raw and `Field` modes
- **THEN** synchronization, normalization, invalid flagging, and gating SHALL hold

### Requirement: ParameterForm staging, Reset, and Apply verification [TEST-UIPARAM-007]

- **Traces**: `REQ-UIPARAM-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; clean Apply (`dirty == False`) no-op, untouched-invalid Apply block + `touch_all()`, Reset restoration, dirty valid Apply commit count
- **Pass-Criteria**: SHALL hold: clean Apply, invalid Apply (touching all staged fields), and Reset invoke `on_apply` zero times; Reset clears `dirty` and restores values; valid dirty Apply invokes `on_apply` once.

#### Scenario: Traced requirement 007 holds

- **WHEN** `ParameterForm` receives clean Apply, invalid Apply (untouched), Reset, valid re-edit, and valid Apply
- **THEN** `dirty`, `touched`, and `on_apply` call counts SHALL match the pass criteria

### Requirement: CopyButton ClipboardPort state transition verification [TEST-UIPARAM-008]

- **Traces**: `REQ-UIPARAM-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `AsyncSchedulerPort` execution, `FakeClipboardPort` success (`"copied"`), `fail_with` error (`"error"`), empty string, reset to `"idle"`, `noop=True` (`"idle"`)
- **Pass-Criteria**: SHALL hold: success sets `data-state="copied"` and appends to `written`; failure sets `data-state="error"` without unhandled exception; reset returns to `"idle"`; `noop=True` stays `"idle"`.

#### Scenario: Traced requirement 008 holds

- **WHEN** `CopyButton` is clicked against succeeding, failing, and `noop=True` `ClipboardPort` instances including empty text and reset
- **THEN** `data-state` transitions and recorded clipboard text SHALL hold

### Requirement: DownloadButton DownloadPort delegation verification [TEST-UIPARAM-009]

- **Traces**: `REQ-UIPARAM-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `str`/`bytes`/callable `data`, empty `""`/`b""` payload, default MIME types (`text/plain;charset=utf-8` / `application/octet-stream`), `FakeDownloadPort.downloads`
- **Pass-Criteria**: SHALL hold: callables execute on click; `str` dispatches to `download_text` and `bytes` to `download_bytes` with matching default MIME types; empty payloads are recorded verbatim.

#### Scenario: Traced requirement 009 holds

- **WHEN** `DownloadButton` executes with `str`, `bytes`, callable, and empty payloads under `FakeDownloadPort`
- **THEN** lazy evaluation, MIME dispatch, and `FakeDownloadPort.downloads` recording SHALL hold

### Requirement: Parameter controls API validation and three-namespace parity verification [TEST-UIPARAM-010]

- **Traces**: `REQ-UIPARAM-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; invalid `ValueError`, dual `field`+`value`, `cls`/`cls_*`, legacy `TypeError`, 3-namespace parity (10 controls)
- **Pass-Criteria**: SHALL hold: invalid inputs raise `ValueError`/`WebComPyException`; all 10 controls append `cls`/`cls_*`, reject `class_name`/`class_*`, register `headless-*`/`webcompy-*`, and match 3-namespace parity.

#### Scenario: Traced requirement 010 holds

- **WHEN** invalid construction calls run and all 10 controls are tested with `TypedDict` props, `cls`/`cls_*`, `class_name`/`class_*`, and imports from all three namespaces
- **THEN** every exception, class order, custom-element tag, and namespace identity check SHALL hold exactly

### Requirement: External ParameterFormController injection and registration verification [TEST-UIPARAM-011]

- **Traces**: `REQ-UIPARAM-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; optional `fields`, `register()` validation (incl. `Field.value` `is_bind_target`), reactive `dirty`, `dispose()`, `fields={}`/`on_apply` conflict
- **Pass-Criteria**: SHALL hold: `controller` drives reactive `dirty`, Apply, Reset, idempotent `dispose()`; dup, non-writable (`Field.value`), mismatch, and conflicts raise `WebComPyException`.

#### Scenario: Traced requirement 011 holds

- **WHEN** `ParameterForm` uses an external controller with `register()`, triggers duplicate/mismatched/non-writable `Field.value` errors, unmounts twice, uses `controller` with `fields=None`/`on_apply=None`, and combines `controller` with `fields={}` or `on_apply=cb` (headless and themed)
- **THEN** reactive `dirty` invalidation, delegation, idempotent `dispose()`, and `WebComPyException` rejections SHALL hold
