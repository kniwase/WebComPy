# Delta for ui-file-controls-testing

## REMOVED Requirements

### Requirement: User Activation and input-value reset verification [TEST-UIFILE-002]
**Reason**: Split into `TEST-UIFILE-002` (User Activation label) and `TEST-UIFILE-004` (Clear button and input value reset).
**Migration**: Replaced by `TEST-UIFILE-002` and `TEST-UIFILE-004`.

### Requirement: Drag tracking, accept filtering, and state attributes verification [TEST-UIFILE-003]
**Reason**: Split into `TEST-UIFILE-003`, `TEST-UIFILE-005`, and `TEST-UIFILE-006`.
**Migration**: Replaced by `TEST-UIFILE-003`, `TEST-UIFILE-005`, and `TEST-UIFILE-006`.

## ADDED Requirements

### Requirement: User Activation native label verification [TEST-UIFILE-002]

- **Traces**: `REQ-UIFILE-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; enabled `<label for>` association to hidden `<input type="file">`, disabled `for` omission with `aria-disabled`, real browser picker activation via click and keyboard
- **Pass-Criteria**: The traced behavior SHALL hold exactly: enabled labels bind `for` to the hidden input id and trigger activation in the same task; disabled labels omit `for` and set `aria-disabled="true"`.

#### Scenario: Traced requirement 002 holds

- **WHEN** a real browser renders enabled and disabled controls and activates each label by click and keyboard
- **THEN** every stated pass criterion SHALL hold with exact equality

### Requirement: Nested drag_depth and orthogonal state attributes verification [TEST-UIFILE-003]

- **Traces**: `REQ-UIFILE-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; non-file `dragenter` ignored, nested `dragenter`/`dragleave` counter, `dragover`/`drop` `preventDefault()`, disable/destroy reset, orthogonal `data-*` and `data-state`
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `data-dragging` persists across nested crossings until balanced; `dragover`/`drop` set `defaultPrevented`; disable/destroy resets depth; boolean attributes appear only while true.

#### Scenario: Traced requirement 003 holds

- **WHEN** fake-DOM dispatches non-file and nested file drag events (`dragenter`, `dragover`, `dragleave`, `drop`) and disable/destroy transitions
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Clear button and input value reset verification [TEST-UIFILE-004]

- **Traces**: `REQ-UIFILE-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; clear button outside `<label>`, hidden when empty/disabled/not clearable, `<input>.value == ""` after change and on empty/field reset
- **Pass-Criteria**: The traced behavior SHALL hold exactly: Clear button sits outside `<label>`, appears only when clearable, enabled, and non-empty, empties the bound list, and sets `<input>.value` to `""`.

#### Scenario: Traced requirement 004 holds

- **WHEN** files are selected, cleared via button or `field.reset()`, and rendered empty or disabled
- **THEN** button placement/visibility, bound list `[]`, and `<input>.value == ""` SHALL hold with exact equality

### Requirement: accept filtering and on_reject verification [TEST-UIFILE-005]

- **Traces**: `REQ-UIFILE-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; mixed accepted/rejected change and drop events, empty `accept` pass-through, `on_reject` absent vs present
- **Pass-Criteria**: The traced behavior SHALL hold exactly: accepted files bind via `matches_accept` while rejected files pass to `on_reject` in order; absent `on_reject` still filters without raising.

#### Scenario: Traced requirement 005 holds

- **WHEN** change and drop events carry mixed `.csv` and `.png` files under `accept=".csv"` with and without `on_reject`
- **THEN** bound files and rejected lists SHALL hold with exact equality

### Requirement: FileDropzone default slot verification [TEST-UIFILE-006]

- **Traces**: `REQ-UIFILE-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; default prompt fallback vs custom `default` slot with preserved `<input type="file">` and drop behavior
- **Pass-Criteria**: The traced behavior SHALL hold exactly: a custom `default` slot renders inside `<label>` replacing default text while `<input type="file">` and drop handling stay active.

#### Scenario: Traced requirement 006 holds

- **WHEN** `FileDropzone` renders with a custom `default` slot and receives a staged drop event
- **THEN** custom slot markup, `<input type="file">`, and bound dropped files SHALL hold with exact equality
