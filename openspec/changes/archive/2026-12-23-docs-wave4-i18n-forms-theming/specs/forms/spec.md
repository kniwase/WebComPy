# Spec Delta

## ADDED Requirements

### Requirement: Field shall wrap a Signal with validation and interaction state [REQ-FORMS-001]

- **Boundary**: `api`

`use_field(signal, validators=[...])` SHALL return a `Field` whose `value` is the passed `Signal` object. `errors` (`Computed[list[str]]`) SHALL re-evaluate on value change; `valid`/`invalid` SHALL derive from `errors`. `touched`/`dirty` SHALL start `False`, SHALL NOT join SSR transfer, and `reset()` SHALL restore the construction value and clear both. `Field` SHALL NOT be a `SignalBase`.

#### Scenario: [API] Creating a field

- **WHEN** `use_field(Signal(""), validators=[required()])` is called
- **THEN** `field.valid.value` SHALL be `False` and `field.errors.value` SHALL contain the required message
- **AND** `field.touched.value` and `field.dirty.value` SHALL be `False`

#### Scenario: [API] Errors react to value changes

- **WHEN** a field with `required()` has its value set to `"alice"`
- **THEN** `field.errors.value` SHALL become `[]` and `field.valid.value` SHALL become `True`

#### Scenario: [API] Reset restores initial state

- **WHEN** a field's value, `touched`, and `dirty` have changed and `reset()` is called
- **THEN** the value SHALL return to the construction-time value and `touched`/`dirty` SHALL be `False`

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

When `:bind` receives a `Field`, it SHALL bind `field.value` per element rules, set `dirty` to `True` before each successful write-back updates the value, and chain a `blur` handler that sets `touched` to `True` before any user `blur` handler.

#### Scenario: [EndUser] Blur marks touched

- **WHEN** a `Field` is bound to an input via `:bind` and the input fires `blur`
- **THEN** `field.touched.value` SHALL become `True`

#### Scenario: [EndUser] Edit marks dirty

- **WHEN** a bound field's write-back handler runs
- **THEN** `field.dirty.value` SHALL become `True` before the value update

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

## REMOVED Requirements

### Requirement: Field shall wrap a Signal with validation and interaction state
**Reason**: Replaced by refreshed `REQ-FORMS-001` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FORMS-001` in ADDED Requirements above.

### Requirement: Built-in validators shall cover common rules
**Reason**: Replaced by refreshed `REQ-FORMS-002` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FORMS-002` in ADDED Requirements above.

### Requirement: `:bind` shall wire Field interaction state
**Reason**: Replaced by refreshed `REQ-FORMS-003` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FORMS-003` in ADDED Requirements above.

### Requirement: Form shall aggregate fields and orchestrate submission
**Reason**: Replaced by refreshed `REQ-FORMS-004` with Boundary declaration, scenario prefixes, and a body under 400 chars.
**Migration**: See `REQ-FORMS-004` in ADDED Requirements above.
