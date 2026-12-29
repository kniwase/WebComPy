# Forms

## Purpose

Field-first form abstraction built on top of the reactive Signal system. A `Field` wraps a single writable `Signal` with validation state (`errors`/`valid`/`invalid`) and interaction state (`touched`/`dirty`); a `Form` aggregates fields flatly and orchestrates submission (preventDefault, touch-all, validity gate, async handler, `submitting`/`submit_error`). The `:bind` attribute (see `elements`) accepts a `Field` and wires interaction state automatically. `touched`/`dirty` are transient UI state and never participate in SSR transfer, so error displays gated on `touched` never flash on page load.

## Requirements

### Requirement: Field shall wrap a Signal with validation and interaction state [REQ-FORMS-001]

- **Boundary**: `api`

`use_field(signal, validators=[...])` SHALL return a `Field` (`value` is `signal`, not a `SignalBase`). `errors` (`Computed[list[str]]`) SHALL merge validator messages and transient Option-C parse errors (`valid`/`invalid` derive from `errors`). `touched`, `dirty`, and parse errors start unset, skip SSR transfer, and clear on `reset()` (parse errors also clear on valid write-back).

#### Scenario: [API] Creating a field

- **WHEN** `use_field(Signal(""), validators=[required()])` is called
- **THEN** `field.valid.value` SHALL be `False` and `field.errors.value` SHALL contain the required message
- **AND** `field.touched.value` and `field.dirty.value` SHALL be `False`

#### Scenario: [API] Errors react to value changes

- **WHEN** a field with `required()` has its value set to `"alice"`
- **THEN** `field.errors.value` SHALL become `[]` and `field.valid.value` SHALL become `True`

#### Scenario: [API] Option-C parse error clears on same valid value

- **WHEN** a numeric field holding `5` receives an Option-C parse error followed by valid input `"5"`
- **THEN** the parse error SHALL make `field.invalid.value` `True` and appear in `field.errors.value`, and valid input `"5"` SHALL clear it so `field.errors.value` becomes `[]` and `field.valid.value` becomes `True`

#### Scenario: [API] Reset restores initial state

- **WHEN** a field's value, parse error, `touched`, and `dirty` have changed and `reset()` is called
- **THEN** the value SHALL return to the construction-time value and parse error, `touched`, and `dirty` SHALL be cleared

### Requirement: Built-in validators shall cover common rules [REQ-FORMS-002]

- **Boundary**: `api`

Factories `required`, `min_length`, `max_length`, `pattern`, `email`, `min_value`, `max_value` SHALL accept an optional custom message and return `(value) -> str | None`. `required` SHALL reject `None`, blank strings, and `False`; `email` SHALL require a `user@domain.tld` shape. `pattern` SHALL search, not full-match; wrong-type inputs SHALL raise `WebComPyException`.

#### Scenario: [API] Required with checkbox

- **WHEN** `required()` validates `False`
- **THEN** the required message SHALL be returned

#### Scenario: [API] Custom message

- **WHEN** `min_length(8, message="Too short")` validates `"abc"`
- **THEN** `"Too short"` SHALL be returned

#### Scenario: [API] Multiple validators accumulate

- **WHEN** a field has `[required(), min_length(8)]` and the value is `""`
- **THEN** `errors` SHALL contain the required message and every other failing message

### Requirement: `:bind` shall wire Field interaction state [REQ-FORMS-003]

- **Boundary**: `end-user`

When `:bind` receives a `Field`, it SHALL bind `field.value` per element rules, set `dirty` to `True` before each write-back attempt (including Option-C empty/unparseable numeric inputs that record transient parse-error state without mutating `field.value`), and chain a `blur` handler that sets `touched` to `True` before any user `blur` handler.

#### Scenario: [EndUser] Blur marks touched

- **WHEN** a `Field` is bound to an input via `:bind` and the input fires `blur`
- **THEN** `field.touched.value` SHALL become `True`

#### Scenario: [EndUser] Edit marks dirty

- **WHEN** a bound field's write-back handler runs
- **THEN** `field.dirty.value` SHALL become `True` before the value update

#### Scenario: [EndUser] Option-C parse failure marks dirty without mutating value

- **WHEN** a bound numeric field's write-back handler runs for an unparseable numeric edit (`""` or `"-"`)
- **THEN** `field.dirty.value` SHALL become `True` before parse-error recording, and `field.value` SHALL remain unchanged

### Requirement: Form shall aggregate fields and orchestrate submission [REQ-FORMS-004]

- **Boundary**: `api`

`use_form(**fields)` SHALL return a `Form` with all-valid `valid`/`invalid`, any-field `touched`/`dirty`, `touch_all()`, `reset()`, `values()`, `submitting`, `submit_error`. `submit(handler)` SHALL prevent default, touch all fields, skip `handler` when invalid, and otherwise run `handler(values())`, awaiting awaitables, with `submitting` toggled and exceptions stored in `submit_error`.

#### Scenario: [API] Submit blocked when invalid

- **WHEN** `form.submit(handler)` fires and any field is invalid
- **THEN** all fields SHALL be touched, `handler` SHALL NOT be called, and `submitting` SHALL remain `False`

#### Scenario: [API] Successful async submit

- **WHEN** all fields are valid and the submit handler is an async function
- **THEN** `submitting` SHALL be `True` during the await and `False` after, and `handler` SHALL receive the values dict

#### Scenario: [API] Handler exception captured

- **WHEN** the submit handler raises
- **THEN** the exception SHALL be stored in `submit_error` and `submitting` SHALL return to `False`
