# ui-file-controls Specification

## Purpose

Defines the first-party headless and themed `FileInput` and `FileDropzone` controls in `webcompy.ui`, including unified `list[LocalFile]` binding without `:bind`, native `<label for>` + `sr-only <input type="file">` Transient User Activation preservation on main-thread Pyodide, `drag_depth` flicker-free drag-and-drop tracking, `FilePort.has_file_payload` and `matches_accept` filtering with `on_reject`, orthogonal state attributes, and deterministic `<input>.value = ""` reset synchronization.

## Requirements

### Requirement: FileInput and FileDropzone shall bind unified LocalFile lists in Field or raw mode without :bind [REQ-UIFILE-001]

- **Boundary**: `api`

`FileInput` and `FileDropzone` SHALL bind `list[LocalFile]` via `field` or `value` (plain seed or `Signal`) plus optional `on_change`, without `:bind`; seeded/selected files SHALL normalize to `[files[0]]` when `multiple` is false and empty SHALL be `[]`. Both modes SHALL raise `WebComPyException`. Extraction SHALL delegate to the injected file port.

#### Scenario: [API] Field-bound FileInput updates dirty, touched, and value on selection

- **WHEN** a `FileInput` bound to a required `Field[list[LocalFile]]` receives a `"change"` event with two files while `multiple=False`
- **THEN** the field value SHALL be `[first_file]`, `dirty` SHALL be true, and `touched` SHALL be true

#### Scenario: [API] Supplying both field and value raises WebComPyException

- **WHEN** `FileDropzone({"field": field, "value": []})` is rendered
- **THEN** `WebComPyException` SHALL be raised identifying the binding conflict

### Requirement: FileInput and FileDropzone shall preserve browser User Activation via native label association and clear input value for same-file re-selection [REQ-UIFILE-002]

- **Boundary**: `end-user`

Both SHALL pair a `<label for>` with a visually hidden `<input type="file">` (no `for`, `aria-disabled="true"` when disabled) so activation opens the picker in the same user-activation task. A clear `<button type="button">` outside the label SHALL show only when clearable, enabled, and files exist. Input `value` SHALL reset to `""` after change and on empty-list resets.

#### Scenario: [EndUser] Resetting a bound Field clears the underlying native file input value

- **WHEN** a `FileInput` bound to a field selects a file and `field.reset()` is called
- **THEN** the field value SHALL be `[]` and the native `<input type="file">` `value` SHALL be `""`

### Requirement: FileDropzone shall track nested drag_depth, ignore non-file drags, filter dropped files against accept, and expose orthogonal state attributes [REQ-UIFILE-003]

- **Boundary**: `end-user`

Drag counter SHALL increment only on enabled file-payload `dragenter`, decrement (floor `0`) on `dragleave`, and reset on `drop`, disablement, or destroy. Non-empty `accept` SHALL filter change/drop selections; rejects SHALL go to `on_reject` when provided. `data-state` SHALL follow touched-invalid gating; `data-dragging`/`data-has-files`/`data-disabled` SHALL be `"true"` only while true.

#### Scenario: [EndUser] Crossing nested child elements during drag does not clear data-dragging prematurely

- **WHEN** `FileDropzone` receives two `dragenter` events (outer, then inner child) and one `dragleave` (leaving the child)
- **THEN** the root SHALL retain `data-dragging="true"` until the final `dragleave` or `drop`

#### Scenario: [EndUser] Dropping rejected and accepted files filters via matches_accept and notifies on_reject

- **WHEN** a `FileDropzone` with `accept=".csv"`, `multiple=True`, and `on_reject` receives a `drop` of `data.csv` and `photo.png`
- **THEN** the bound value SHALL be `[data.csv]`, rejects SHALL be `[photo.png]`, and `data-dragging` SHALL be absent after drop
