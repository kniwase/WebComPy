## MODIFIED Requirements

### Requirement: Field shall wrap a Signal with validation and interaction state [REQ-FORMS-001]

- **Boundary**: `api`

`use_field(signal, validators=[...])` SHALL return a `Field` whose `value` is the passed `Signal`. `errors` (`Computed[list[str]]`) SHALL combine validator messages and Option-C parse-error state; `valid`/`invalid` SHALL derive from `errors`. `touched`/`dirty` SHALL start `False`, SHALL NOT join SSR transfer, and valid input or `reset()` SHALL clear parse errors (`reset()` also restores initial value and clears `touched`/`dirty`). `Field` SHALL NOT be a `SignalBase`.

#### Scenario: [API] Creating a field

- **WHEN** `use_field(Signal(""), validators=[required()])` is called
- **THEN** `field.valid.value` SHALL be `False` and `field.errors.value` SHALL contain the required message
- **AND** `field.touched.value` and `field.dirty.value` SHALL be `False`

#### Scenario: [API] Errors react to value changes

- **WHEN** a field with `required()` has its value set to `"alice"` or a numeric field receives a parse error followed by valid input
- **THEN** a parse error SHALL make `field.invalid.value` `True` and appear in `field.errors.value`, and valid input SHALL clear the parse error so `field.errors.value` becomes `[]` and `field.valid.value` becomes `True`

#### Scenario: [API] Reset restores initial state

- **WHEN** a field's value, parse error, `touched`, and `dirty` have changed and `reset()` is called
- **THEN** the value SHALL return to the construction-time value and parse error, `touched`, and `dirty` SHALL be cleared
