# Delta for ui-file-controls

## REMOVED Requirements

### Requirement: FileInput and FileDropzone shall preserve browser User Activation via native label association and clear input value for same-file re-selection [REQ-UIFILE-002]
**Reason**: Combined `<label for>` User Activation contract with Clear-button / `<input>.value = ""` reset synchronization.
**Migration**: Split into `REQ-UIFILE-002` (User Activation label association) and `REQ-UIFILE-004` (Clear button and `<input>.value = ""` reset).

### Requirement: FileDropzone shall track nested drag_depth, ignore non-file drags, filter dropped files against accept, and expose orthogonal state attributes [REQ-UIFILE-003]
**Reason**: Packed four distinct concerns (`drag_depth` + `preventDefault()`, `accept` filtering + `on_reject`, orthogonal attributes, and slot replacement) into one requirement.
**Migration**: Split into `REQ-UIFILE-003` (`drag_depth` & orthogonal state attributes), `REQ-UIFILE-005` (`accept` filtering & `on_reject`), and `REQ-UIFILE-006` (`default` slot replacement).

## ADDED Requirements

### Requirement: FileInput and FileDropzone preserve User Activation via native label association [REQ-UIFILE-002]

- **Boundary**: `end-user`

Both controls SHALL pair a native `<label for>` with a visually hidden (`sr-only`) `<input type="file">` so pointer or keyboard activation opens the file picker inside the same browser user-activation task. When disabled, `<label>` SHALL omit `for`, set `aria-disabled="true"`, and disable the `<input>`.

#### Scenario: [EndUser] Label activation and disabled state contract

- **WHEN** `FileInput` and `FileDropzone` render enabled vs. disabled
- **THEN** enabled controls SHALL link `<label for>` to the hidden `<input type="file">` id, while disabled controls SHALL omit `for` and set `aria-disabled="true"`

### Requirement: FileDropzone tracks nested drag_depth and exposes orthogonal state attributes [REQ-UIFILE-003]

- **Boundary**: `end-user`

`drag_depth` SHALL increment only on enabled file-payload `dragenter` (`FilePort.has_file_payload`), decrement (floor `0`) on `dragleave`, call `preventDefault()` on `dragover`/`drop`, and reset on `drop`, disablement, or destroy. `data-state` SHALL follow touched-invalid gating; `data-dragging`, `data-has-files`, and `data-disabled` SHALL appear as `"true"` only when active.

#### Scenario: [EndUser] Crossing nested child elements during drag does not clear data-dragging prematurely

- **WHEN** `FileDropzone` receives two file-payload `dragenter` events (outer, then inner child) and one `dragleave` (leaving the child)
- **THEN** the root SHALL retain `data-dragging="true"` until balanced `dragleave` or `drop`, and `dragover`/`drop` SHALL invoke `preventDefault()`

### Requirement: Clear button and input value reset allow same-file re-selection [REQ-UIFILE-004]

- **Boundary**: `end-user`

A clear `<button type="button">` rendered outside the `<label>` SHALL appear only when clearable, enabled, and files exist, resetting the binding to `[]`. The native `<input type="file">.value` SHALL reset to `""` after change extraction and whenever bound state resets to `[]`.

#### Scenario: [EndUser] Resetting a bound Field or clicking Clear empties selection and input value

- **WHEN** a `FileInput` selects a file and either `field.reset()` or the Clear button runs
- **THEN** the bound value SHALL be `[]` and the native `<input type="file">` `value` SHALL equal `""`

### Requirement: FileInput and FileDropzone filter selections against accept and notify on_reject [REQ-UIFILE-005]

- **Boundary**: `api`

When `accept` is non-empty, change and drop selections SHALL filter extracted files through `matches_accept(file, accept)` before updating bound state; rejected files SHALL be passed to `on_reject` when provided without failing the accepted items.

#### Scenario: [API] Dropping rejected and accepted files filters via matches_accept and notifies on_reject

- **WHEN** a `FileDropzone` with `accept=".csv"`, `multiple=True`, and `on_reject` receives `data.csv` and `photo.png`
- **THEN** the bound value SHALL equal `[data.csv]` and `on_reject` SHALL receive `[photo.png]`

### Requirement: FileDropzone supports default slot replacement without breaking input or drag handling [REQ-UIFILE-006]

- **Boundary**: `end-user`

Providing a `default` slot to `FileDropzone` SHALL replace its inner prompt content inside `<label>` while preserving the visually hidden `<input type="file">`, drag-and-drop listeners, and clear button behavior.

#### Scenario: [EndUser] Custom default slot renders inside dropzone label

- **WHEN** `FileDropzone` renders with a custom `default` slot
- **THEN** the custom slot content SHALL render inside the `<label>` alongside the `<input type="file">` and drag-and-drop handlers SHALL remain active
