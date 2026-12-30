# ui-parameter-controls Specification

## Purpose

Interactive parameter tuning controls (`Slider`, `SelectSlider`, `NumberInput`, `SegmentedControl`, `DateInput`, `DateRangeInput`, `ColorInput`, `ParameterForm`) and one-click output controls (`CopyButton`, `DownloadButton`) shipped across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

## Requirements

### Requirement: Slider SHALL bind numeric values to an accessible range control with optional marks [REQ-UIPARAM-001]

- **Boundary**: `end-user`

`Slider` SHALL wrap `<input type="range">` bound to a numeric `Signal` or `Field` (preserving `0`/`0.0`, excluding dual `field`+`value`), support `min`, `max`, `step`, optional labeled `marks`, and a formatted readout, and follow enclosing `FormField` canonical `touched and invalid` gating (`aria-invalid`, `aria-describedby`, `data-state="invalid"`).

#### Scenario: [EndUser] Moving Slider updates bound signal and formatted readout

- **WHEN** a user moves `Slider` from `0` to `0.8` inside a `FormField` before and after blur
- **THEN** the bound signal and readout SHALL reflect `0` and `0.8`, and `data-state="invalid"` / `aria-invalid` SHALL appear only when `touched and invalid`

### Requirement: SelectSlider SHALL map ordered discrete options onto a range control [REQ-UIPARAM-002]

- **Boundary**: `end-user`

`SelectSlider` SHALL map each index of a non-empty ordered sequence (including single-option length `1` and duplicate labels resolved by index) onto `<input type="range">` with `aria-valuetext` matching the selected option label; an initial value absent from `options` SHALL fall back to index `0`.

#### Scenario: [EndUser] SelectSlider updates selected option and aria-valuetext

- **WHEN** a user moves `SelectSlider` with `["low", "medium", "high"]` to index `2`, or renders a single-option or missing-initial slider
- **THEN** the bound value and `aria-valuetext` SHALL equal `"high"`, single-option SHALL stay at index `0`, and missing initial SHALL select index `0`

### Requirement: NumberInput SHALL perform Decimal step arithmetic and preserve invalid intermediate edits [REQ-UIPARAM-003]

- **Boundary**: `end-user`

`NumberInput` SHALL accept `int`/`float` signals, step internally via exact `Decimal` arithmetic clamped to `[min, max]` (supporting unbounded `min=None`/`max=None`), disable steppers at bounds, clamp out-of-range finite input on blur/commit, reject `NaN`/`Inf` and keep unparseable intermediate text intact under Option-C (leaving signal unchanged until valid), and follow canonical `Field` `touched and invalid` gating.

#### Scenario: [EndUser] Decimal stepping avoids float drift and clamps on blur

- **WHEN** a user increments `NumberInput({"value": 0.1, "step": 0.2})`, types an out-of-range number or `"NaN"`/`"-"` then blurs, or reaches a bound
- **THEN** stepping SHALL yield exact `0.3`, finite out-of-range blur SHALL clamp to `[min, max]`, `"NaN"`/`"-"` SHALL keep the prior signal value, and the bound stepper SHALL be disabled

### Requirement: SegmentedControl SHALL implement a single-selection radiogroup [REQ-UIPARAM-004]

- **Boundary**: `end-user`

`SegmentedControl` SHALL render options inside `role="radiogroup"` with `role="radio"` items and `aria-checked`. `ArrowRight`/`ArrowLeft` SHALL wrap across enabled options (skipping disabled items), `Home`/`End` SHALL focus first/last enabled items, and an all-disabled group SHALL ignore key navigation.

#### Scenario: [EndUser] Arrow, Home, and End keys move selection across SegmentedControl options

- **WHEN** a user presses `ArrowRight`, `ArrowLeft`, `Home`, and `End` across enabled and disabled options, and in an all-disabled group
- **THEN** selection and `aria-checked="true"` SHALL wrap across enabled options only, and the all-disabled group SHALL remain unchanged

### Requirement: DateInput and DateRangeInput SHALL validate ISO dates and enforce range ordering [REQ-UIPARAM-005]

- **Boundary**: `end-user`

`DateInput` SHALL validate real calendar ISO `YYYY-MM-DD` strings (rejecting dates like `"2026-02-30"`) and handle cleared empty values within optional `min`/`max` bounds; `DateRangeInput` SHALL accept `start == end`, flag `start > end` or out-of-bounds `min`/`max` as invalid without committing, and both SHALL use canonical `touched and invalid` gating in `Field` mode (raw mode exposes invalid state directly on invalid input).

#### Scenario: [EndUser] DateRangeInput flags inverted or impossible calendar dates as invalid

- **WHEN** a user enters `"2026-02-30"` in `DateInput`, clears an optional date, sets `start == end`, or sets `start > end` in `DateRangeInput`
- **THEN** impossible dates and `start > end` SHALL expose `data-state="invalid"` without committing, `start == end` SHALL remain valid, and clearing SHALL clear the draft

### Requirement: ColorInput SHALL synchronize a hex text input and native color picker [REQ-UIPARAM-006]

- **Boundary**: `end-user`

`ColorInput` SHALL synchronize `<input type="color">` and a hex text input expecting full `#RRGGBB` (normalizing uppercase to lowercase `#rrggbb`, rejecting 3-digit `#fff` shorthand and invalid strings without overwriting the signal), and use canonical `touched and invalid` gating in `Field` mode (direct `data-state="invalid"` in raw mode).

#### Scenario: [EndUser] Valid hex text updates swatch and invalid hex sets invalid state

- **WHEN** a user enters `"#1A2B3C"`, `"#fff"`, and `"#zzz"` into raw `ColorInput`
- **THEN** `"#1A2B3C"` SHALL normalize to `"#1a2b3c"` updating both inputs and signal, while `"#fff"` and `"#zzz"` SHALL expose `data-state="invalid"` without overwriting the valid signal

### Requirement: ParameterForm SHALL stage parameter edits until explicit Apply or Reset [REQ-UIPARAM-007]

- **Boundary**: `end-user`

`ParameterForm` SHALL accept registered staged draft fields/signals, track `dirty`, treat Apply while `dirty == False` as a no-op (zero `on_apply` calls), block Apply when any staged field is invalid (even untouched — calling `touch_all()` to surface errors with zero `on_apply` calls), invoke `on_apply` once when dirty and valid, and revert drafts on Reset.

#### Scenario: [EndUser] ParameterForm gates Apply on validity and reverts on Reset

- **WHEN** a user clicks Apply while clean, edits a staged field to invalid (untouched) and clicks Apply, clicks Reset, then enters valid values and clicks Apply
- **THEN** clean Apply, invalid Apply (touching all fields), and Reset SHALL produce zero `on_apply` calls, Reset SHALL restore committed values, and valid Apply SHALL invoke `on_apply` once

### Requirement: CopyButton SHALL copy text via ClipboardPort and reflect copied or error state [REQ-UIPARAM-008]

- **Boundary**: `end-user`

`CopyButton` SHALL invoke DI-provided `ClipboardPort.write_text` (`CLIPBOARD_PORT_KEY`) via `AsyncSchedulerPort`, handle empty text without raising, transition to `data-state="copied"` on success or `data-state="error"` with an accessible status announcement on failure, return to `"idle"` on reset trigger/prop change, and stay `"idle"` without error when `noop=True` (SSR/server).

#### Scenario: [EndUser] CopyButton transitions across idle, copied, error, and noop states

- **WHEN** `CopyButton` is clicked against succeeding, failing, and `noop=True` `ClipboardPort` instances (including empty text)
- **THEN** it SHALL expose `data-state="copied"` on success, `data-state="error"` on failure without unhandled exceptions, and remain `"idle"` under `noop=True`

### Requirement: DownloadButton SHALL delegate downloads to DownloadPort [REQ-UIPARAM-009]

- **Boundary**: `end-user`

`DownloadButton` SHALL accept `data` (`str`, `bytes`, or callable returning `str | bytes`), `filename`, and optional `mime_type` (defaulting to `"text/plain;charset=utf-8"` for `str` and `"application/octet-stream"` for `bytes`), evaluate callables on click, permit empty `""`/`b""` payloads, and dispatch `str` to `webcompy.files.download_text` and `bytes` to `download_bytes`.

#### Scenario: [EndUser] DownloadButton dispatches str and bytes callables to DownloadPort

- **WHEN** `DownloadButton` with a `str` callable, a `bytes` callable, and empty `""` payload is clicked under `FakeDownloadPort`
- **THEN** callables SHALL execute on click, `str` and `bytes` SHALL dispatch with matching default MIME types, and `FakeDownloadPort.downloads` SHALL record each file

### Requirement: Parameter controls SHALL enforce API validation and three-namespace parity [REQ-UIPARAM-010]

- **Boundary**: `api`

Construction SHALL raise `ValueError` for invalid bounds/step/empty options/blank `filename` (`Slider`, `SelectSlider`, `SegmentedControl`, `NumberInput`, `DownloadButton`), and `WebComPyException` for dual `field`+`value`. All 10 controls SHALL use `TypedDict` props with `cls`/`cls_*` (`class_name`/`class_*` `TypeError`) and export from `ui.headless` (`headless-*`), `ui.components` (`webcompy-*`), and `ui`.

#### Scenario: [API] API validation errors and three-namespace cls parity hold for all 10 controls

- **WHEN** `Slider` (`min>=max`/`step<=0`), `SelectSlider`/`SegmentedControl` (empty), `NumberInput` (`step<=0`/`min>max`/`int`+fractional step), `DownloadButton` (blank `filename`), dual `field`+`value`, and all 10 controls' `cls`/`cls_*`, `class_name`/`class_*`, and 3-namespace imports run
- **THEN** every `ValueError`/`WebComPyException`/`TypeError` SHALL be raised, `cls`/`cls_*` SHALL append after defaults, and all 10 SHALL satisfy `ui.<Name> is ui.components.<Name>` (`is not ui.headless.<Name>`) with matching custom-element names

### Requirement: ParameterForm SHALL accept an optional pre-constructed ParameterFormController [REQ-UIPARAM-011]

- **Boundary**: `api`

`ParameterForm` SHALL accept `controller: ParameterFormController` (`controller is not None`; w/ `fields is not None` or `on_apply is not None`→`WebComPyException`), delegating Apply/Reset/`dirty` and idempotent `dispose()`. `ParameterFormController(fields=None, on_apply=None)` `register(key, committed, draft)` SHALL reject dup/non-writable (incl. `Field.value` failing `is_bind_target`)/mismatch (`WebComPyException`) and bump a reactive `dirty` version signal.

#### Scenario: [API] External ParameterFormController registers staged pairs and rejects conflicting props

- **WHEN** `ParameterForm` uses an external controller via `register(...)` (reading `dirty` before/after registration, applying, resetting, unmounting twice), registers a duplicate/mismatched pair or non-writable `Field.value` failing `is_bind_target`, uses `controller` with `fields=None`/`on_apply=None` vs combines `controller` with `fields={}` or `on_apply=cb` (headless and themed)
- **THEN** `dirty`, Apply, Reset, and idempotent `dispose()` SHALL work, and duplicate/mismatched/conflicting calls SHALL raise `WebComPyException`
