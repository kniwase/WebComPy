## MODIFIED Requirements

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
