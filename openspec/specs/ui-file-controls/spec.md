# ui-file-controls Specification

## Purpose

Defines the first-party headless and themed `FileInput` and `FileDropzone` controls in `webcompy.ui`, including unified `list[LocalFile]` binding without `:bind`, native `<label for>` + `sr-only <input type="file">` Transient User Activation preservation across `pyodide` and `micropython-worker` modes, `drag_depth` flicker-free drag-and-drop tracking, `FilePort.has_file_payload` and `matches_accept` filtering with `on_reject`, orthogonal state attributes, and deterministic `<input>.value = ""` reset synchronization.

## Requirements

### Requirement: FileInput and FileDropzone shall bind unified LocalFile lists in Field or raw mode without :bind

`FileInput` and `FileDropzone` SHALL bind to `list[LocalFile]` values (defaulting to `[]` when empty and normalizing to at most one element `[files[0]]` when `multiple` is `False`) through either a `field: Field[list[LocalFile]]` prop or `value: list[LocalFile] | Signal[list[LocalFile]]` plus optional `on_change: Callable[[list[LocalFile]], None]`. Supplying both `field` and `value` SHALL raise `WebComPyException`. All file extraction on `@change` and `@drop` SHALL delegate to the injected `FilePort.extract_files(event)` without accessing raw JavaScript `FileList` properties directly.

#### Scenario: Field-bound FileInput updates dirty, touched, and value on selection
- **WHEN** a `FileInput` bound to a required `Field[list[LocalFile]]` receives a `"change"` event carrying two `LocalFile` items while `multiple=False`
- **THEN** `field.value.value` SHALL contain `[first_file]`, `field.dirty.value` SHALL be `True`, and `field.touched.value` SHALL be `True`

#### Scenario: Supplying both field and value raises WebComPyException
- **WHEN** `FileDropzone({"field": field, "value": []})` is rendered
- **THEN** `WebComPyException` SHALL be raised identifying the binding mode conflict

### Requirement: FileInput and FileDropzone shall preserve browser User Activation via native label association and clear input value for same-file re-selection

Both headless controls SHALL render an interactive `<label>` linked via `for` to a visually hidden native `<input type="file">` carrying the resolved control `id` (omitting `for` and setting `aria-disabled="true"` when `disabled` is truthy) so mouse clicks and native `<input>` keyboard interaction (`Space` / `Enter`) invoke the browser file picker directly on the main thread in both `pyodide` and `micropython-worker` modes. When `clearable` is `True` (default) and at least one file is selected, a sibling `<button type="button">` rendered outside the `<label>` SHALL clear the bound value to `[]` without triggering the file picker. After every `@change` extraction and whenever the bound list becomes `[]` (including via `field.reset()`), the hidden `<input>` DOM `.value` property SHALL be reset to `""`.

#### Scenario: Resetting a bound Field clears the underlying native file input value
- **WHEN** a `FileInput` bound to `field` selects a file and `field.reset()` is subsequently called
- **THEN** `field.value.value` SHALL equal `[]` and the underlying `<input type="file">` node's `value` property SHALL equal `""`

### Requirement: FileDropzone shall track nested drag_depth, ignore non-file drags, filter dropped files against accept, and expose orthogonal state attributes

`FileDropzone` SHALL maintain a `drag_depth` counter incremented on `dragenter` only when not `disabled` and `FilePort.has_file_payload(event)` is `True`, decremented (`max(0, depth - 1)`) on `dragleave`, and reset to `0` on `drop`, when `disabled` becomes truthy, or on component destruction. On both `change` (file picker selection, where users can bypass native `accept` hints) and `drop`, when `accept` is non-empty, `FileInput` and `FileDropzone` SHALL filter extracted files with `webcompy.files.matches_accept(file, accept)` and invoke `on_reject(rejected_files)` if any files are rejected and `on_reject` is provided. Both controls SHALL expose `data-state="invalid"` when `field` is touched and invalid and `data-state="valid"` otherwise, alongside orthogonal boolean presence attributes `data-dragging="true"` (`FileDropzone` while `drag_depth > 0`), `data-has-files="true"` (while `len(files) > 0`), and `data-disabled="true"` (while `disabled` is truthy).

#### Scenario: Crossing nested child elements during drag does not clear data-dragging prematurely
- **WHEN** `FileDropzone` receives two `dragenter` events (outer zone then inner child) followed by one `dragleave` event (leaving inner child)
- **THEN** the root element SHALL retain `data-dragging="true"` until the final matching `dragleave` or `drop` event fires

#### Scenario: Dropping rejected and accepted files filters via matches_accept and notifies on_reject
- **WHEN** `FileDropzone({"value": files_sig, "accept": ".csv", "multiple": True, "on_reject": rejected.extend})` receives a `drop` event with `data.csv` and `photo.png`
- **THEN** `files_sig.value` SHALL contain only `[data.csv]`, `rejected` SHALL contain `[photo.png]`, and `data-dragging` SHALL be absent after the drop
