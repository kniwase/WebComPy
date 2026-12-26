# ui-parameter-controls Specification

## Purpose

Interactive parameter tuning controls (`Slider`, `SelectSlider`, `NumberInput`, `SegmentedControl`, `DateInput`, `DateRangeInput`, `ColorInput`, `ParameterForm`) and one-click output controls (`CopyButton`, `DownloadButton`) shipped across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

## ADDED Requirements

### Requirement: Slider SHALL bind numeric values to an accessible range control with optional marks [REQ-UIPARAM-001]

- **Boundary**: `end-user`

`Slider` SHALL wrap `<input type="range">` bound to a numeric `Signal` or `Field`, support `min`, `max`, `step`, optional labeled `marks`, and a formatted readout, and respect enclosing `FormField` context (`aria-invalid`/`aria-describedby`, gating `data-state="invalid"` on touched/dirty invalid state).

#### Scenario: [EndUser] Moving Slider updates bound signal and formatted readout

- **WHEN** a user changes `Slider` from `0.2` to `0.8` inside or outside a `FormField`
- **THEN** the bound signal SHALL update to `0.8`, the readout SHALL display the formatted value, and `FormField` invalid state SHALL gate `data-state="invalid"` on touched/dirty state

### Requirement: SelectSlider SHALL map ordered discrete options onto a range control [REQ-UIPARAM-002]

- **Boundary**: `end-user`

`SelectSlider` SHALL accept a non-empty ordered sequence of options, map each option index to an `<input type="range">` position with `aria-valuetext` set to the selected option label, and raise `ValueError` on an empty option sequence.

#### Scenario: [EndUser] SelectSlider updates selected option and aria-valuetext

- **WHEN** a user moves `SelectSlider` with options `["low", "medium", "high"]` to index `2`
- **THEN** the bound value SHALL equal `"high"` and `aria-valuetext` SHALL equal `"high"`

### Requirement: NumberInput SHALL perform Decimal step arithmetic and preserve invalid intermediate edits [REQ-UIPARAM-003]

- **Boundary**: `end-user`

`NumberInput` SHALL step via exact `Decimal` arithmetic clamped to `[min, max]`, reject fractional steps on `int`-bound signals with `ValueError`, clamp out-of-range typed input to `[min, max]` on blur/commit, disable steppers at bounds, apply Option-C intermediate text preservation, and respect `FormField` touched/dirty invalid gating.

#### Scenario: [EndUser] Decimal stepping avoids float drift and clamps on blur

- **WHEN** a user increments `NumberInput(value=0.1, step=0.2)`, types an out-of-range value then blurs, or constructs `NumberInput` with an `int` signal and fractional `step=0.5`
- **THEN** stepping SHALL yield exact `0.3`, blur SHALL clamp typed input to `[min, max]`, and `int` with fractional step SHALL raise `ValueError`

### Requirement: SegmentedControl SHALL implement a single-selection radiogroup [REQ-UIPARAM-004]

- **Boundary**: `end-user`

`SegmentedControl` SHALL render options inside `role="radiogroup"` with `role="radio"` items, `aria-checked`, and arrow-key navigation across enabled options.

#### Scenario: [EndUser] Arrow key moves selection across SegmentedControl options

- **WHEN** a user presses `ArrowRight` on the active option in `SegmentedControl`
- **THEN** the next enabled option SHALL become selected with `aria-checked="true"`

### Requirement: DateInput and DateRangeInput SHALL validate ISO dates and enforce range ordering [REQ-UIPARAM-005]

- **Boundary**: `end-user`

`DateInput` SHALL bind ISO `YYYY-MM-DD` strings (or `datetime.date`) with `min`/`max` bounds, `DateRangeInput` SHALL enforce `start <= end` by reporting invalid state when `start > end`, and both SHALL integrate with enclosing `FormField` context (`aria-invalid`/`aria-describedby` and touched/dirty `data-state="invalid"` gating).

#### Scenario: [EndUser] DateRangeInput flags inverted date ranges as invalid

- **WHEN** a user sets `start` to `"2026-05-10"` and `end` to `"2026-05-01"`
- **THEN** `DateRangeInput` SHALL expose `data-state="invalid"` and SHALL NOT emit a valid range commit

### Requirement: ColorInput SHALL synchronize a hex text input and native color picker [REQ-UIPARAM-006]

- **Boundary**: `end-user`

`ColorInput` SHALL synchronize `<input type="color">` and a hex text input (`#RRGGBB`), validate hex syntax, integrate with enclosing `FormField` context, and gate `data-state="invalid"` on touched/dirty invalid state.

#### Scenario: [EndUser] Valid hex text updates swatch and invalid hex sets invalid state

- **WHEN** a user enters `"#1a2b3c"` and then `"#zzz"` into `ColorInput`
- **THEN** `"#1a2b3c"` SHALL update the bound signal and swatch, while `"#zzz"` SHALL set `data-state="invalid"` without overwriting the valid signal

### Requirement: ParameterForm SHALL stage parameter edits until explicit Apply or Reset [REQ-UIPARAM-007]

- **Boundary**: `end-user`

`ParameterForm` SHALL track staged values and a `dirty` signal, block `Apply` (invoking zero `on_apply` calls) while any staged field is invalid, invoke `on_apply` with committed values only when all staged fields are valid, and restore committed values on Reset.

#### Scenario: [EndUser] ParameterForm gates Apply on validity and reverts on Reset

- **WHEN** a user edits a staged field inside `ParameterForm`, attempts Apply while invalid, clicks Reset, then enters valid values and clicks Apply
- **THEN** invalid Apply and Reset SHALL produce zero `on_apply` calls, Reset SHALL restore committed values, and valid Apply SHALL invoke `on_apply` once

### Requirement: CopyButton SHALL copy text via ClipboardPort and reflect copied or error state [REQ-UIPARAM-008]

- **Boundary**: `end-user`

`CopyButton` SHALL invoke the DI-provided `ClipboardPort.write_text` (`CLIPBOARD_PORT_KEY`), transition to `data-state="copied"` on success, and transition to `data-state="error"` with an accessible status announcement when `ClipboardPort` raises.

#### Scenario: [EndUser] CopyButton transitions to copied on success and error on failure

- **WHEN** `CopyButton` is clicked with a succeeding `FakeClipboardPort` and then with a failing `FakeClipboardPort`
- **THEN** it SHALL expose `data-state="copied"` on success and `data-state="error"` on failure

### Requirement: DownloadButton SHALL delegate downloads to DownloadPort and all controls SHALL export across three namespaces [REQ-UIPARAM-009]

- **Boundary**: `api`

`DownloadButton` SHALL accept `data` (`str`, `bytes`, or callable returning `str | bytes`), `filename`, and `mime_type`, evaluate callables on click, and delegate to `webcompy.files.download_text`/`download_bytes` (`DownloadPort`). All 10 controls SHALL accept `cls`/`cls_*` (`ClassValue`, rejecting `class_name`/`class_*` with `TypeError`) and export across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

#### Scenario: [API] DownloadButton delegates to DownloadPort and three-namespace cls parity holds

- **WHEN** `DownloadButton` with a callable `data` factory and `filename="export.csv"` is clicked under `FakeDownloadPort` and all 10 controls are tested for `cls`/`cls_*`, `class_name` rejection, and exports
- **THEN** the callable SHALL run on click, `FakeDownloadPort` SHALL record `"export.csv"`, `cls`/`cls_*` SHALL append after defaults (`class_name` raising `TypeError`), and all 10 controls SHALL satisfy `ui.<Name> is ui.components.<Name>` and `ui.<Name> is not ui.headless.<Name>`
