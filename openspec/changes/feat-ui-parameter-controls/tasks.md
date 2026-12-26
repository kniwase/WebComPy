# Tasks: Interactive Parameter Controls, `:bind` Numeric Fixes, and Clipboard Port

## 1. Core `:bind` Numeric/Range Fixes, `Field`, `NumAttr` Stubs, `ui.Input`, and `ui.composables` (<= 2h)

- [ ] **1.1 (Red)** Add failing tests for `:bind` range + Option-C numeric validation (`TEST-ELEM-028`, `TEST-ELEM-029`, `TEST-ELEM-030`), `Field` parse-error state (`TEST-FORMS-001`), `NumAttr` `.pyi` typing (`TEST-HTMLDSL-010`), `ui.Input` `min`/`max`/`step` + `0` (`TEST-UIFORM-009`), and `webcompy.ui.composables` (`TEST-UICOMP-005`).
  - Verify: `uv run pytest tests/elements/test_bind.py tests/forms/test_forms.py tests/ui/test_form_controls.py tests/ui/test_composables.py` (expected Red).
- [ ] **1.2 (Green)** Fix `:bind` for `range` and Option-C numeric validation, add parse-error state to `Field`, add `NumAttr` to `webcompy.elements` tag `.pyi` stubs (`elements/_tags.pyi`), update `ui.Input`, and implement `use_id`, `use_outside_click`, `use_focus_trap`, and `use_media_query` in `webcompy.ui.composables`.
  - Verify: `uv run pytest tests/elements/test_bind.py tests/forms/test_forms.py tests/ui/test_form_controls.py tests/ui/test_composables.py && uv run pyright`

## 2. Canonical `ClipboardPort`, `CopyButton`, and `DownloadButton` (<= 2h)

- [ ] **2.1 (Red)** Add failing tests for `ClipboardPort`/`CLIPBOARD_PORT_KEY` (`TEST-PORT-040`), context provisioning (`TEST-PORTPROV-020`), `FakeClipboardPort` on `TestRendererResult` (`TEST-TESTMOD-025`), `CopyButton` (`TEST-UIPARAM-008`), and `DownloadButton` via `DownloadPort`/`FakeDownloadPort` (`TEST-UIPARAM-009`).
  - Verify: `uv run pytest tests/ports/test_clipboard_port.py tests/ui/test_clipboard_and_actions.py` (expected Red).
- [ ] **2.2 (Green)** Implement `ClipboardPort`/`CLIPBOARD_PORT_KEY`/`BrowserClipboardPort` in `webcompy.ports`, `ServerClipboardPort` in `webcompy_server.ports`, `FakeClipboardPort` in `webcompy_testing`, and three-namespace `CopyButton` and `DownloadButton` (delegating to `webcompy.files.download_bytes`/`download_text`).
  - Verify: `uv run pytest tests/ports/test_clipboard_port.py tests/ui/test_clipboard_and_actions.py && uv run pyright`

## 3. `Slider`, `SelectSlider`, `NumberInput`, and `SegmentedControl` (<= 2h)

- [ ] **3.1 (Red)** Add failing tests for `Slider`, `SelectSlider`, `NumberInput` (`Decimal` + `int` fractional step rejection + blur clamp), and `SegmentedControl` (`TEST-UIPARAM-001`..`004`).
  - Verify: `uv run pytest tests/ui/test_parameter_sliders_numbers.py` (expected Red).
- [ ] **3.2 (Green)** Implement three-namespace `Slider`, `SelectSlider`, `NumberInput`, and `SegmentedControl` with `FormField` context integration and CSS in `@layer components`.
  - Verify: `uv run pytest tests/ui/test_parameter_sliders_numbers.py && uv run pyright`

## 4. `DateInput`, `DateRangeInput`, `ColorInput`, `ParameterForm`, and Governance Sync (<= 2h)

- [ ] **4.1 (Red)** Add failing tests for `DateInput`, `DateRangeInput`, `ColorInput`, `ParameterForm` (including invalid-staged-field Apply gating), and three-namespace export parity (`TEST-UIPARAM-005`..`009`).
  - Verify: `uv run pytest tests/ui/test_parameter_forms.py` (expected Red).
- [ ] **4.2 (Green)** Implement three-namespace `DateInput`, `DateRangeInput`, `ColorInput`, and `ParameterForm` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`, and sync `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, `docs_app/llms_preamble.md`, `docs_app/_llms.py`, and API reference pages.
  - Verify: `uv run python scripts/check-docstrings.py && uv run python scripts/generate_api_reference.py --check && uv run python scripts/check_llms_docs.py && uv run python scripts/audit_specs.py --strict --check-legacy && uv run pytest && uv run ruff check && uv run pyright`
