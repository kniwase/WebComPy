# Proposal: Interactive Parameter Controls, `:bind` Numeric Fixes, and Clipboard Port

## Why

Interactive data exploration and scientific apps rely heavily on parameter widgets (`Slider`, `SelectSlider`, `NumberInput`, `SegmentedControl`, `DateInput`, `ColorInput`, `ParameterForm`) and one-click output actions (`CopyButton`, `DownloadButton`). Before implementing these controls, three core gaps must be resolved: (1) `:bind` currently lacks `input[type="range"]` support, mishandles numeric `0` values as falsy in `ui.Input`, and overwrites intermediate invalid numeric input instead of preserving user edits with validation state (Option-C); (2) `use_media_query` requires arbitrary-query matching and change subscription on `MediaQueryPort`/`FakeMediaQueryPort`; and (3) clipboard access needs a canonical DI port (`ClipboardPort` in `webcompy.ports`, provisioned via `CLIPBOARD_PORT_KEY` and faked via `FakeClipboardPort` in `webcompy_testing`).

## What Changes

- **Core `:bind`, `Field`, `html-dsl`, & `ui.Input` fixes**:
  - Support `input[type="range"]` in `:bind` alongside `number` (`elements` `REQ-ELEM-028`/`029`/`030`).
  - Apply Option-C numeric validation: preserve intermediate unparseable text while marking `dirty` and recording transient internal parse-error state on the bound `Field` (`forms` `REQ-FORMS-001`, `REQ-FORMS-003`) instead of resetting the input text, clear parse errors on valid write-back even when equal to unchanged `field.value`, and preserve numeric `0` / `0.0` values.
  - Widen `min`, `max`, `step` attribute types to `NumAttr` (`int | float | str | SignalBase[Any] | None`) and `input_` `value` to accept `float` in `webcompy.elements` tag `.pyi` stubs (`elements/_tags.pyi`, `html-dsl` `REQ-HTMLDSL-010`), and forward them via `is not None` checks on `ui.Input` (`input_type="number"`).
- **Extend `MediaQueryPort` / `FakeMediaQueryPort` & export UI composables**: Extend `MediaQueryPort` (`REQ-PORT-039`) and `FakeMediaQueryPort` (`REQ-TESTMOD-024`) with `matches(query)` and `subscribe(query, callback)`, and extend `ui-composables` (`REQ-UICOMP-005`) to export `use_id`, `use_outside_click`, `use_focus_trap`, and `use_media_query` with exact signatures, SSR fallbacks, outside-setup warnings, and async-setup cleanup.
- **Canonical Clipboard DI port**: Add `ClipboardPort` / `CLIPBOARD_PORT_KEY` / `BrowserClipboardPort` / `ServerClipboardPort` (`port-abstraction` `REQ-PORT-040`), lazily provision `CLIPBOARD_PORT_KEY` across `BrowserRenderContext`, `ServerRenderContext`, and `TestRenderer` fallback (`port-provisioning` `REQ-PORTPROV-020`), and export `FakeClipboardPort` on `webcompy_testing` / `TestRendererResult.clipboard_port` (`testing-module` `REQ-TESTMOD-025`).
- **Parameter & action controls (three-namespace headless + themed pairs using `TypedDict` props and `cls`/`cls_*` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`)**:
  - `Slider`, `SelectSlider`, `NumberInput` (internal `Decimal` step arithmetic over `int`/`float` signals), `SegmentedControl`, `DateInput`, `DateRangeInput`, `ColorInput`, `ParameterForm`, `CopyButton`, and `DownloadButton` (delegating to `webcompy.files.download_bytes` / `download_text` via `DownloadPort`).

## Behavior Boundaries Affected

- `api`: Updates `:bind` numeric/range behavior, `Field` Option-C `dirty`/parse-error state, `NumAttr` typing, `ui.Input` `min`/`max`/`step`, `MediaQueryPort`/`FakeMediaQueryPort` arbitrary queries, `webcompy.ui.composables`, `ClipboardPort` (`webcompy.ports`) / `FakeClipboardPort` (`webcompy_testing`), and 10 new three-namespace parameter and action components.
- `end-user`: Enables keyboard-accessible parameter tuning (canonical `touched`-and-`invalid` gating in `Field` mode), batched Apply/Reset form submission with invalid-field gating and `touch_all()`, clipboard copy feedback, and `DownloadPort`-backed client-side file downloads.
- `contract`: Enforces `ClipboardPort`, `DownloadPort`, and `MediaQueryPort` DI boundaries, `CLIPBOARD_PORT_KEY` lazy provisioning, and Option-C numeric input preservation.

## Non-goals

- Dual-thumb `RangeSlider` and searchable `Combobox` (covered by `feat-ui-advanced-and-chat`).
- Data tables or figure viewers (covered by `feat-ui-workbench-and-data` and `feat-ui-science-and-rich-views`).
- Binding `Decimal`-typed signals directly through `:bind` (`NumberInput` keeps `int`/`float` signals per `REQ-ELEM-029`/`030` while performing internal `Decimal` step arithmetic).
- Changing `ui-form-controls` canonical `touched and invalid` gating rules (`REQ-UIFORM-005`/`REQ-UIFORM-006`).
