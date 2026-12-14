# Design: First-Party Headless and Themed FileInput and FileDropzone Controls

## Context

`feat-blob-and-file-ports` introduces `FilePort` (`extract_files`, `has_file_payload`), `LocalFile`, `matches_accept`, and `FakeFilePort`, along with synchronous `EVENT_FLAG_PREVENT_DEFAULT` handling for `dragover` and `drop` on `RemoteDOMNode`. Building on that foundation, `webcompy.ui` needs first-party file selection controls that conform strictly to the `ui-primitives` two-layer architecture (`headless-*` + `webcompy-*`), integrate with `forms.Field` and `FormField`, and operate identically in both `runtime_mode="pyodide"` and `runtime_mode="micropython-worker"`.

## Goals / Non-Goals

**Goals:**
- Provide two complementary headless/themed pairs: `FileInput` (compact single-row form control) and `FileDropzone` (drag-and-drop area + click/keyboard picker with customizable slot content).
- Preserve browser Transient User Activation in 100% of browsers (including Safari, Firefox, and `micropython-worker` mode) without relying on asynchronous Worker-to-Main `.click()` round-trips.
- Eliminate nested-element `dragenter`/`dragleave` flicker and ignore non-file drags (selected text or URLs) via `drag_depth` + `FilePort.has_file_payload(event)`.
- Keep `data-state="valid" | "invalid"` 100% consistent with `ui-form-controls` while exposing orthogonal `data-dragging`, `data-has-files`, and `data-disabled` attributes.
- Guarantee same-file re-selection and `field.reset()` synchronization by clearing the underlying `<input type="file">` `.value = ""` property.

**Non-Goals:**
- Extending `elements/_bind.py` `:bind` to `<input type="file">`.
- Coupling UI controls to network upload transports or image preview codecs.

## Decisions

### Decision 1: Unified `list[LocalFile]` Binding Model Without `:bind`

**Choice**:
- Both `FileInput` and `FileDropzone` bind to a `list[LocalFile]` value regardless of whether `multiple=False` (default) or `multiple=True`.
  - Unselected / cleared state is always `[]`.
  - When `multiple=False` and one or more files are selected or dropped, the list is normalized to `[accepted[0]]` (or `[]` if none matched).
- Binding accepts either `field: Field[list[LocalFile]]` or `value: list[LocalFile] | Signal[list[LocalFile]]` + optional `on_change: Callable[[list[LocalFile]], None]`; supplying both raises `WebComPyException` (matching `resolve_bind_target` in `ui/headless/_form_utils.py`).
- When bound to a `Field`, user file selection or clearing sets `field.dirty.value = True`, marks `field.touched.value = True`, writes the new `list[LocalFile]` into `field.value`, and invokes `on_change` if supplied in raw mode. Blurring the native `<input type="file">` marks `field.touched.value = True`.

**Rationale**: Returning `list[LocalFile]` unconditionally eliminates `LocalFile | None | list[LocalFile]` union branching in user code and works seamlessly with standard `Field` validators (e.g., `required` checking `len(files) > 0`).

### Decision 2: Native `<label for>` + `sr-only <input type="file">` + `:focus-within` Activation Architecture

**Choice**:
- Render the interactive trigger (`FileInput` trigger area and `FileDropzone` drop surface) as a native `<label>` element linked via `for={control_id}` (when not `disabled`; when `disabled` is truthy, `for` is omitted, `aria-disabled="true"` is applied, and the native `disabled` attribute is set on the hidden `<input type="file">` so keyboard Tab focus skips it) alongside a visually hidden (`position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%)`) native `<input type="file" id={control_id}>`.
- Keyboard Tab navigation lands directly on the native `<input type="file">`, where pressing `Space` or `Enter` invokes the browser's native file picker directly on the main thread, while themed CSS styles the outer control frame via `:focus-within` / `:has(input:focus-visible)`.
- When `clearable=True` (default) and `len(files) > 0` and not `disabled`, render the Clear button as a sibling `<button type="button">` **outside** the `<label>` element so clicking Clear resets the file list to `[]` without opening the OS file picker.
- For programmatic/keyboard test parity on custom dropzone key handlers, pressing `Enter` or `Space` when focus is on the dropzone wrapper itself (if focused programmatically) invokes `input_ref.element.click()` as a fallback.

**Rationale**: In `micropython-worker` mode, a native `<label for={control_id}>` click and native `<input>` keyboard activation open the OS file dialog synchronously on the browser main thread with zero Worker RPC latency—working even during Phase 1 before Pyodide finishes booting and never losing Safari/Firefox Transient User Activation.

### Decision 3: `drag_depth` Counter + `has_file_payload` Guard + Consistent Client-Side `matches_accept` Filtering on `@change` and `@drop`

**Choice**:
- `FileDropzone` maintains an internal integer `drag_depth` signal/state:
  - `@dragenter`: If `disabled` is truthy or `not file_port.has_file_payload(ev)`, ignore. Otherwise increment `drag_depth += 1`.
  - `@dragover`: `RemoteDOMNode` (and direct browser handler `ev.preventDefault()`) cancels default navigation so dropping is permitted.
  - `@dragleave`: If `drag_depth > 0`, decrement `drag_depth = max(0, drag_depth - 1)`.
  - `@drop`: Reset `drag_depth = 0`. If `disabled` is truthy, return early. Extract raw files via `file_port.extract_files(ev)`.
- When `accept` prop is non-empty on either `@change` (native `<input type="file">`) or `@drop` (`FileDropzone`), partition extracted files using `webcompy.files.matches_accept(f, accept)` into `(accepted, rejected)`:
  - If `rejected` is non-empty and `on_reject` callback is provided, invoke `on_reject(rejected)`.
  - Apply `multiple=False` slicing (`accepted[:1]`) to `accepted`, and update the bound signal/field when `accepted` is non-empty (leaving any previously selected valid files intact if 100% of selected/dropped files were rejected, while still firing `on_reject` and marking `field.touched.value = True`).
- Reactive transition of `disabled` to `True` or component destruction resets `drag_depth = 0`.

**Rationale**: Browsers do not filter drag-and-drop `DataTransfer.files` against `accept`, and treat `<input accept="...">` only as a file-dialog hint that users can bypass via "All Files (*.*)". Applying `matches_accept` + `on_reject` uniformly on both `@change` and `@drop` guarantees consistent UX and prevents invalid file types from polluting bound state.

### Decision 4: Orthogonal State Data Attributes

**Choice**:
- Root wrapper carries:
  - `data-state`: `"invalid"` when `field is not None and field.touched.value and field.invalid.value`, else `"valid"` (100% identical to `Input`, `Select`, `Textarea`, `Checkbox`, `Switch`, and `RadioGroup`).
  - `data-dragging`: `"true"` while `drag_depth > 0`, omitted (`False`) otherwise (`FileDropzone`).
  - `data-has-files`: `"true"` while `len(bound_files) > 0`, omitted (`False`) otherwise.
  - `data-disabled`: `"true"` while `disabled` is truthy, omitted (`False`) otherwise.

**Rationale**: Keeps `[data-state="invalid"]` rules uniform across every control in `ui-form-controls` while allowing CSS selectors such as `.webcompy-file-dropzone[data-state="invalid"][data-dragging="true"]` to compose error borders and active drag highlights without state-machine collisions.

### Decision 5: Deterministic `<input>.value = ""` Reset Synchronization

**Choice**:
- Immediately after extracting files in the `@change` handler on `<input type="file">`, assign `input_ref.element.value = ""` (emitting `["pr", id, "value", ""]` in `RemoteDOMPort` and storing `_dom_properties["value"] = ""` on `FakeDOMNode`).
- Additionally, watch the resolved `Signal[list[LocalFile]]` so whenever its value becomes `[]` (via `field.reset()`, external `sig.value = []`, or the Clear button) while mounted, `input_ref.element.value = ""` is enforced.

**Rationale**: Guarantees that selecting `report.csv`, clicking Clear (or `form.reset()`), and selecting the modified `report.csv` again always fires `@change` in every browser and is verifiable in browserless `TestRenderer` unit tests.

## Risks / Trade-offs

- **[Risk] `webcompy/ui` PEP 562 lazy export refactoring running in parallel on the UI track** → **Mitigation**: If `ui/__init__.py`, `ui/components/__init__.py`, and `ui/headless/__init__.py` have already migrated to `_LAZY_ATTRS` + `__getattr__` when this change lands, add `FileInput` / `FileDropzone` entries directly to `_LAZY_ATTRS`; if not yet migrated, implement the PEP 562 pattern cleanly for these exports without breaking existing imports.
- **[Risk] Browser leaves `drag_depth > 0` if a drag operation is cancelled outside the browser window without firing `dragleave` on the dropzone** → **Mitigation**: Also reset `drag_depth = 0` on `document` `"dragend"` / `"drop"` or window blur when `drag_depth > 0` so a stuck highlight automatically clears.
