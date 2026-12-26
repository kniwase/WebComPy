# Proposal: Interactive Parameter Controls, `:bind` Numeric Fixes, and Clipboard Port

## Why

Interactive data exploration and scientific apps rely heavily on parameter widgets (`Slider`, `SelectSlider`, `NumberInput`, `SegmentedControl`, `DateInput`, `ColorInput`, `ParameterForm`) and one-click output actions (`CopyButton`, `DownloadButton`). Before implementing these controls, two core gaps must be resolved: (1) `:bind` currently lacks `input[type="range"]` support, mishandles numeric `0` values as falsy in `ui.Input`, and overwrites intermediate invalid numeric input instead of preserving user edits with validation state (Option-C); and (2) clipboard access needs a canonical DI port (`ClipboardPort` in `webcompy.ports`, provisioned via `CLIPBOARD_PORT_KEY` and faked via `FakeClipboardPort` in `webcompy_testing`).

## What Changes

- **Core `:bind`, `Field`, `html-dsl`, & `ui.Input` fixes**:
  - Support `input[type="range"]` in `:bind` alongside `number` (`elements` `REQ-ELEM-028`/`029`/`030`).
  - Apply Option-C numeric validation: preserve intermediate unparseable text while recording parse-error state on the bound `Field` (`forms` `REQ-FORMS-001`) instead of resetting the input text, and preserve numeric `0` / `0.0` values.
  - Widen `min`, `max`, `step` attribute types to `NumAttr` (`int | float | str`) in `webcompy.elements` tag `.pyi` stubs (`elements/_tags.pyi`, `html-dsl` `REQ-HTMLDSL-010`) and forward them on `ui.Input`.
- **Public UI composables**: Extend `ui-composables` (`REQ-UICOMP-005`) to export `use_id`, `use_outside_click`, `use_focus_trap`, and `use_media_query` from `webcompy.ui.composables` with outside-setup warnings, async-setup cleanup, and `MediaQueryPort` backing.
- **Canonical Clipboard DI port**: Add `ClipboardPort` / `CLIPBOARD_PORT_KEY` / `BrowserClipboardPort` / `ServerClipboardPort` (`port-abstraction` `REQ-PORT-040`), provision `CLIPBOARD_PORT_KEY` across `BrowserRenderContext` and `ServerRenderContext` (`port-provisioning` `REQ-PORTPROV-020`), and export `FakeClipboardPort` on `webcompy_testing` / `TestRendererResult.clipboard_port` (`testing-module` `REQ-TESTMOD-025`).
- **Parameter & action controls (three-namespace headless + themed pairs across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`)**:
  - `Slider`, `SelectSlider`, `NumberInput` (`Decimal`-backed), `SegmentedControl`, `DateInput`, `DateRangeInput`, `ColorInput`, `ParameterForm`, `CopyButton`, and `DownloadButton` (delegating to `webcompy.files.download_bytes` / `download_text` via `DownloadPort`).

## Behavior Boundaries Affected

- `api`: Updates `:bind` numeric/range behavior, `Field` parse-error state, and `NumAttr` typing; adds `min`/`max`/`step` to `ui.Input`; exports `webcompy.ui.composables`, `ClipboardPort` (`webcompy.ports`) / `FakeClipboardPort` (`webcompy_testing`), and 10 new three-namespace parameter and action components.
- `end-user`: Enables keyboard-accessible parameter tuning, batched Apply/Reset form submission with invalid-field gating, clipboard copy feedback, and `DownloadPort`-backed client-side file downloads.
- `contract`: Enforces `ClipboardPort` and `DownloadPort` DI boundaries, `CLIPBOARD_PORT_KEY` provisioning, and Option-C numeric input preservation.

## Non-goals

- Dual-thumb `RangeSlider` and searchable `Combobox` (covered by Change 7 `feat-ui-advanced-and-chat`).
- Data tables or figure viewers (covered by Changes 5 and 6).
