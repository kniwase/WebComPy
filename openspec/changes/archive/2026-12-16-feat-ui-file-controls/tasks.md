# Tasks: First-Party Headless and Themed FileInput and FileDropzone Controls

> **Prerequisite**: Execute after `feat-blob-and-file-ports` is merged into `main`.

## 1. Shared File Control Binding & Reset Utilities (`ui/headless/_file_utils.py`)

- [x] 1.1 Create `packages/webcompy/src/webcompy/ui/headless/_file_utils.py` implementing `FileBindSpec`, `resolve_file_bind_target(props, control)` (enforcing `list[LocalFile]` default `[]` and rejecting simultaneous `field` + `value`), `FormFieldContext` fallback ID generation via `component_dom_id`, reactive `<input>.value = ""` clearing on empty list / `@change`, and `accept` + `multiple` normalization helpers.
- [x] 1.2 Add unit tests for `resolve_file_bind_target` covering `Field[list[LocalFile]]`, `Signal[list[LocalFile]]`, static seed `list[LocalFile]`, unbound mode, and conflict errors.

## 2. Headless `FileInput` and `FileDropzone` Components

- [x] 2.1 Implement `FileInput` (`custom_element_name="headless-file-input"`) and `FileInputProps` in `packages/webcompy/src/webcompy/ui/headless/_file_input.py` with native `<label for={control_id}>`, visually hidden `<input type="file">`, `FilePort.extract_files` integration, filename/count display, sibling Clear `<button type="button">` (`clearable=True`), `data-state` / `data-has-files` / `data-disabled` attributes, and `class_name` + part class pass-through (`class_trigger`, `class_file_list`, `class_clear_button`).
- [x] 2.2 Implement `FileDropzone` (`custom_element_name="headless-file-dropzone"`) and `FileDropzoneProps` in `packages/webcompy/src/webcompy/ui/headless/_file_dropzone.py` adding `drag_depth` counter management, `FilePort.has_file_payload` non-file drag guard, `@drop` `matches_accept` filtering with `on_reject`, custom default-slot support, `data-dragging="true"` orthogonal attribute, and keyboard/click activation parity.
- [x] 2.3 Add browserless `TestRenderer` + `FakeFilePort` unit tests covering `@change` selection, `multiple=False` vs `multiple=True`, nested `dragenter`×2 → `dragleave`×1 → `dragleave`×1 flicker immunity, non-file drag rejection (`has_file_payload=False`), `accept` filtering + `on_reject`, Clear button and `field.reset()` setting `input_node.value == ""`, and `FormField` `aria-invalid` / `aria-describedby` touched-invalid gating (plus sibling isolation).

## 3. Themed Components, `primitives.css` Token Styling, and PEP 562 Exports

- [x] 3.1 Implement themed `FileInput` (`custom_element_name="webcompy-file-input"`) in `packages/webcompy/src/webcompy/ui/components/_file_input.py` and themed `FileDropzone` (`custom_element_name="webcompy-file-dropzone"`) in `ui/components/_file_dropzone.py` with zero behavior logic and user class pass-through ordering.
- [x] 3.2 Add `@layer components` rules for `.webcompy-file-input` and `.webcompy-file-dropzone` (and sub-parts) in `packages/webcompy/src/webcompy/ui/_styles/primitives.css` using framework design tokens (`--color-*`, `--space-*`, `--radius-*`), `:focus-within` focus rings, `[data-state="invalid"]`, `[data-dragging="true"]`, `[data-disabled="true"]`, WCAG 2.1 AA light/dark contrast, and `@media (prefers-reduced-motion: reduce)`.
- [x] 3.3 Export `FileInput`, `FileInputProps`, `FileDropzone`, and `FileDropzoneProps` from `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` (adopting/maintaining PEP 562 lazy attribute loading).

## 4. Dual-Mode E2E Tests, Documentation, and Metadata Sync

- [x] 4.1 Add Playwright E2E tests verifying file picker selection (`set_input_files`), drag-and-drop file Transfer without page navigation, `accept` rejection, clear/re-select of the same file, and light/dark theme contrast across both `runtime_mode="pyodide"` and `runtime_mode="micropython-worker"`.
- [x] 4.2 Document `FileInput` and `FileDropzone` in `docs_app/`, regenerate API reference skeletons (`python3 scripts/generate_api_reference.py`), update `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`, and `docs_app/llms_preamble.md`, and verify `python3 scripts/check-docstrings.py`, `python3 scripts/check-doc-spec-refs.py`, `python3 scripts/check_llms_docs.py`, `uv run ruff check .`, `uv run pyright`, and all test suites pass.
