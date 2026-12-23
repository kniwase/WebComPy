# ui-file-controls-testing Specification

## Purpose

Verification specification for `ui-file-controls`: each requirement traces exactly one `REQ-UIFILE-*` requirement to deterministic pass criteria. `TEST-UIFILE-001` and `TEST-UIFILE-003` are tier-1 with a fake DOM and fake file port; `TEST-UIFILE-002` is tier-2 because picker activation under Transient User Activation requires a real browser file input.

## Requirements

### Requirement: Unified LocalFile binding verification [TEST-UIFILE-001]

- **Traces**: `REQ-UIFILE-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; field-mode change with `multiple=False` truncation, `Signal` value mode, plain-seed truncation, unbound empty list, both-modes `WebComPyException`, fake-port extraction
- **Pass-Criteria**: The traced behavior SHALL hold exactly: field selections set value/`dirty`/`touched`, seeds normalize to at most one file, and both modes raise.

#### Scenario: Traced requirement 001 holds

- **WHEN** fake-DOM renders field-bound, `Signal`, plain-seed, unbound, and both-modes file controls and dispatches staged change events
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: User Activation and input-value reset verification [TEST-UIFILE-002]

- **Traces**: `REQ-UIFILE-002`
- **Tier**: `tier-2`
- **Boundary-Classes**: `end-user`; label `for` to hidden input id, disabled `for` omission with `aria-disabled`, clear button outside label, input `value` reset after change and on field reset, real picker activation from click/keyboard
- **Pass-Criteria**: The traced behavior SHALL hold exactly: activation dispatches to the associated input in the same task, clear empties the binding, and the input `value` equals `""` after change and reset.

#### Scenario: Traced requirement 002 holds

- **WHEN** a real browser renders both controls, activates each label by click and keyboard, selects then clears, and resets a bound field
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Drag tracking, accept filtering, and state attributes verification [TEST-UIFILE-003]

- **Traces**: `REQ-UIFILE-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; non-file `dragenter` ignored, nested enter/leave counter, drop reset, disable/destroy reset, change/drop `accept` filtering with `on_reject`, orthogonal `data-*` presence and `data-state` gating
- **Pass-Criteria**: The traced behavior SHALL hold exactly: `data-dragging` persists across nested crossings until balanced, accepted files bind, rejects are reported, and boolean attributes appear only while true.

#### Scenario: Traced requirement 003 holds

- **WHEN** fake-DOM dispatches non-file and nested file drag events, a mixed accepted/rejected drop, and disable/destroy transitions
- **THEN** every stated pass criterion SHALL hold with exact value equality
