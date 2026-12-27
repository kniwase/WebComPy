# Tasks: Interactive Parameter Controls, `:bind` Numeric Fixes, and Clipboard Port

## 1. Core `:bind` Numeric/Range Fixes, `Field`, `NumAttr` Stubs, `ui.Input`, and `ui.composables` (<= 2h)

- [ ] **1.1 (Red)** Add interface/stub updates (`min`/`max`/`step` `NumAttr` and `float` `value` in `elements/_tags.pyi`, `Field` internal parse-error slot, `ui.Input` `min`/`max`/`step` props, `MediaQueryPort.matches`/`subscribe`, `FakeMediaQueryPort.set_query`, `webcompy.ui.composables` signatures) passing `uv run ty check`, plus failing tests in `tests/unit/test_bind.py`, `tests/unit/test_forms.py`, `tests/acceptance/html_dsl/test_type_stubs.py` (additive assertions for `TEST-HTMLDSL-010` without weakening existing checks), `tests/unit/test_ui_form_controls.py`, and `tests/unit/test_ui_composables.py` (new) covering `TEST-ELEM-028`..`030`, `TEST-FORMS-001`/`003`, `TEST-HTMLDSL-010` (incl. `a`/`button`/`img`/`select`, `SignalBase`/`None`), `TEST-UIFORM-009`, `TEST-PORT-039`, `TEST-TESTMOD-024`, and `TEST-UICOMP-005`.
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_bind.py tests/unit/test_forms.py tests/acceptance/html_dsl/test_type_stubs.py tests/unit/test_ui_form_controls.py tests/unit/test_ui_composables.py` (expected Red).
- [ ] **1.2 (Green)** Fix `:bind` for `range`, `"42" -> 42.0` float coercion, and Option-C numeric validation; update `Field` transient parse-error state and `dirty` timing (`REQ-FORMS-001`/`003`); widen `elements/_tags.pyi` `NumAttr` (`int | float | str | SignalBase[Any] | None`) and `value`; forward `ui.Input` attrs via `is not None` in both headless and themed `_input.py`; extend `MediaQueryPort`/`BrowserMediaQueryPort`/`ServerMediaQueryPort`/`FakeMediaQueryPort`; and implement `use_id`, `use_outside_click`, `use_focus_trap`, and `use_media_query` in `webcompy.ui.composables` without weakening protected tests.
  - Verify: `uv run python -m pytest tests/unit/test_bind.py tests/unit/test_forms.py tests/acceptance/html_dsl/test_type_stubs.py tests/unit/test_ui_form_controls.py tests/unit/test_ui_composables.py && uv run ty check`

## 2. Canonical `ClipboardPort`, `CopyButton`, and `DownloadButton` (<= 2h)

- [ ] **2.1 (Red)** Add `ClipboardPort`/`CLIPBOARD_PORT_KEY`/`FakeClipboardPort` stubs (plus `Navigator.clipboard` in `packages/webcompy/src/webcompy/ports/_browser/_raw.pyi`) and `TypedDict` stubs for `CopyButton` and `DownloadButton` passing `uv run ty check`, plus failing tests in `tests/unit/test_clipboard_port.py` (new) and `tests/unit/test_ui_clipboard_actions.py` (new) covering `TEST-PORT-040`, `TEST-PORTPROV-020` (lazy factory + override + `TestRenderer` fallback), `TEST-TESTMOD-025` (`noop == False`, non-append `fail_with`), `TEST-UIPARAM-008`, and `TEST-UIPARAM-009` (dispatch/MIME/empty payloads).
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_clipboard_port.py tests/unit/test_ui_clipboard_actions.py` (expected Red).
- [ ] **2.2 (Green)** Implement `ClipboardPort`/`CLIPBOARD_PORT_KEY`/`BrowserClipboardPort` in `webcompy.ports`, `ServerClipboardPort` in `webcompy_server.ports`, lazy provisioning across render contexts, `FakeClipboardPort` in `webcompy_testing` (`TestRendererResult.clipboard_port`), and three-namespace `CopyButton` (`AsyncSchedulerPort`) and `DownloadButton` (`download_text`/`download_bytes`).
  - Verify: `uv run python -m pytest tests/unit/test_clipboard_port.py tests/unit/test_ui_clipboard_actions.py && uv run ty check`

## 3. `Slider`, `SelectSlider`, `NumberInput`, and `SegmentedControl` (<= 2h)

- [ ] **3.1 (Red)** Add `TypedDict` props and custom-element stubs (`headless-*`/`webcompy-*`) for `Slider`, `SelectSlider`, `NumberInput`, and `SegmentedControl` passing `uv run ty check`, plus failing tests in `tests/unit/test_ui_parameter_sliders.py` (new) covering `TEST-UIPARAM-001`..`004` (incl. edge cases and canonical `touched and invalid` gating).
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_parameter_sliders.py` (expected Red).
- [ ] **3.2 (Green)** Implement three-namespace `Slider`, `SelectSlider`, `NumberInput` (internal `Decimal` arithmetic over `int`/`float`), and `SegmentedControl` with `FormField` context integration and CSS in `@layer components`.
  - Verify: `uv run python -m pytest tests/unit/test_ui_parameter_sliders.py && uv run ty check`

## 4. `DateInput`, `DateRangeInput`, `ColorInput`, and `ParameterForm` (<= 2h)

- [ ] **4.1 (Red)** Add `TypedDict` props and custom-element stubs for `DateInput`, `DateRangeInput`, `ColorInput`, and `ParameterForm` passing `uv run ty check`, plus failing tests in `tests/unit/test_ui_parameter_forms.py` (new) covering `TEST-UIPARAM-005`..`007` and `TEST-UIPARAM-010` (API `ValueError`/`WebComPyException`/`TypeError` and 3-namespace parity across all 10 controls).
  - Verify: `uv run ty check && uv run python -m pytest tests/unit/test_ui_parameter_forms.py` (expected Red).
- [ ] **4.2 (Green)** Implement three-namespace `DateInput`, `DateRangeInput`, `ColorInput`, and `ParameterForm` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` (`_SUBMODULES`/`_LAZY_ATTRS`/`__all__`).
  - Verify: `uv run python -m pytest tests/unit/test_ui_parameter_forms.py && uv run ty check`

## 5. Docs, Governance Sync & Full Suite Verification (<= 1h)

- [ ] **5.1** Register `UIPARAM` in `openspec/SPEC_INDEX.md`, refresh `ui-composables` `Purpose`, update `openspec/SPEC_INDEX.md` mappings, `.agents/skills/webcompy-review/SKILL.md`, `docs_app/llms_preamble.md`, `docs_app/_llms.py`, and API reference pages (`python3 scripts/generate_api_reference.py`).
  - Verify: `python3 scripts/check-doc-spec-refs.py && python3 scripts/check-docstrings.py && python3 scripts/generate_api_reference.py --check && python3 scripts/check_llms_docs.py && python3 scripts/audit_specs.py --strict --check-legacy && uv run ruff check . && uv run ruff format --check . && uv run ty check && uv run python -m pytest tests/ --tb=short`
