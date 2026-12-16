# Proposal: First-Party Headless and Themed FileInput and FileDropzone Controls

## Why

With `FilePort`, `LocalFile`, and `matches_accept` established in `feat-blob-and-file-ports`, developers building Local-First scientific and data analysis applications still need accessible, hydration-safe, theme-integrated UI primitives for selecting and dropping local files (CSV, Parquet, SQLite `.db`, images, and configuration bundles):

1. **Native `<input type="file">` incompatibilities with `:bind`**: Browser security rules forbid programmatic writes to a file input's DOM `value` property (allowing only empty-string `""` clearing), meaning `elements/_bind.py` cannot treat file inputs like text or number inputs. Furthermore, re-selecting the exact same file twice in a row silently fails to fire `@change` unless `.value = ""` is cleared after extraction and on `Field.reset()`.
2. **Drag-and-drop flicker & non-file drag false positives**: Naive `dragenter` / `dragleave` listeners flicker whenever the pointer crosses child elements inside a dropzone, and in-page text selections or dragged links erroneously light up dropzones unless guarded by `FilePort.has_file_payload(event)`.
3. **Hybrid runtime (`micropython-worker`) Transient User Activation preservation**: Delegating clicks from a `<div role="button">` through an asynchronous App Worker round-trip (`["call", id, "click", []]`) risks losing browser Transient User Activation in Safari, Firefox, and during Phase 1 Event Replay—blocking the OS file picker from opening.
4. **Orthogonal validation and interaction styling**: File dropzones simultaneously carry `FormField` validation state (`"valid"` / `"invalid"`) and transient interaction flags (`dragging`, `has-files`, `disabled`) that must compose cleanly without colliding on a single overloaded attribute.

## What Changes

- **Add Headless `FileInput` and `FileDropzone` primitives (`webcompy.ui.headless`)**:
  - `FileInput` (`headless-file-input` in `ui/headless/_file_input.py`): Compact inline form-row file selector rendering a native `<label for={control_id}>` trigger, visually hidden (`sr-only`) native `<input type="file" id={control_id}>` receiving direct keyboard focus (`:focus-within` on the container), selected filename summary, and an optional sibling `<button type="button">` clear action outside the `<label>`.
  - `FileDropzone` (`headless-file-dropzone` in `ui/headless/_file_dropzone.py`): Drag-and-drop surface + click/keyboard file selector built on the same native `<label for={control_id}>` + `sr-only` `<input type="file">` activation pattern (zero async Worker `.click()` round-trip required), supporting custom default-slot content, `drag_depth` counter management, `FilePort.has_file_payload(event)` filtering, and client-side `matches_accept` filtering on dropped files with optional `on_reject` notification.
  - Shared binding & reset helper (`ui/headless/_file_utils.py`): Unified `list[LocalFile]` value contract across both `multiple=False` (default, normalized to at most 1 item `[files[0]]`) and `multiple=True`, exclusive `field: Field[list[LocalFile]]` vs raw `value` / `on_change` binding, `FormFieldContext` (`control_id` / gated `error_id`) integration, and automatic `<input>.value = ""` clearing after `@change` extraction and whenever the bound list transitions to `[]` (`field.reset()` or clear button).
- **Add Themed `FileInput` and `FileDropzone` components (`webcompy.ui.components` & `webcompy.ui`)**:
  - `webcompy-file-input` and `webcompy-file-dropzone` composing the headless primitives with zero behavior logic, styled in `ui/_styles/primitives.css` (`@layer components`) using semantic design tokens (`var(--color-*)`, `var(--space-*)`, `var(--radius-*)`), WCAG 2.1 AA light/dark contrast, `:focus-within` visible focus rings, invalid/dragging/disabled visual states, and `prefers-reduced-motion: reduce` compliance.
- **PEP 562 lazy export compliance across `webcompy.ui` namespaces**:
  - Export `FileInput`, `FileInputProps`, `FileDropzone`, and `FileDropzoneProps` from `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` following PEP 562 lazy module attribute loading.
- **Comprehensive unit and dual-mode Playwright E2E coverage**:
  - Browserless `TestRenderer` + `FakeFilePort` unit tests (nested `dragenter`/`dragleave` depth accounting, non-file drag ignoring, `accept` filtering & `on_reject`, `field.reset()` `input.value == ""` clearing, `FormField` ARIA wiring) plus Playwright E2E tests across both `pyodide` and `micropython-worker` runtime modes.

## Capabilities

### New Capabilities

- `ui-file-controls`: Headless and themed `FileInput` and `FileDropzone` components, unified `list[LocalFile]` binding, native `<label>` + `sr-only <input type="file">` User Activation preservation, `drag_depth` state tracking, orthogonal `data-state` / `data-dragging` / `data-has-files` / `data-disabled` styling hooks, and `<input value="">` reset synchronization.

### Modified Capabilities

- `ui-primitives`: Register `FileInput` and `FileDropzone` across the three `webcompy.ui` import paths (with PEP 562 lazy loading) and deliver tokenized `@layer components` styles honoring WCAG 2.1 AA contrast and reduced-motion preferences.
- `ui-form-controls`: Extend `FormField` `FormFieldContext` association (`control_id`, touched-invalid `aria-invalid` / `aria-describedby`, and `data-state="valid"|"invalid"`) to `FileInput` and `FileDropzone` without extending `:bind` to `<input type="file">`.
- `docs-site-documents`: Add UI documentation, interactive file-control examples, API reference entries, and dual-mode Playwright E2E tests.

## Known Issues Addressed

- **Explicit listener/effect cleanup**: Reactive clear-synchronization effects and drag state resets clean up deterministically with component lifecycle hooks without global state.
- **Unaddressed known issues**: `ReactiveList` element-level granularity, MD5 component IDs, general VDOM diffing, and `BrowserHistoryPort.__del__` remain unchanged.

## Non-goals

- Adding `<input type="file">` support to `webcompy/elements/_bind.py` (intentionally excluded due to read-only browser `HTMLInputElement.value` security constraints).
- Built-in HTTP upload progress bars, multi-part upload orchestration, or automatic image thumbnail generation inside core UI primitives (composable via `use_blob_url`, `Progress`, and custom dropzone slots).
- Directory selection (`webkitdirectory`) or File System Access API integration.

## Impact

- **Prerequisite**: `feat-blob-and-file-ports` (`FilePort`, `LocalFile`, `matches_accept`, `FakeFilePort`, `FakeDOMNode.click()`, and `RemoteDOMNode` `dragover`/`drop` `EVENT_FLAG_PREVENT_DEFAULT`). Coordinates cleanly with PEP 562 lazy loading in `webcompy/ui`.
- `packages/webcompy`: New `ui/headless/_file_utils.py`, `ui/headless/_file_input.py`, `ui/headless/_file_dropzone.py`, `ui/components/_file_input.py`, `ui/components/_file_dropzone.py`; updates to `ui/headless/__init__.py`, `ui/components/__init__.py`, `ui/__init__.py`, and `ui/_styles/primitives.css`.
- `docs_app/`, `tests/`, & `e2e/`: New unit tests, dual-mode Playwright E2E tests, UI component documentation, API reference, and `llms.txt` sync.
