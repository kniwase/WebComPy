## MODIFIED Requirements

### Requirement: Field state verification [TEST-FORMS-001]

- **Traces**: `REQ-FORMS-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; passed signal identity, initial state, Option-C parse-error inclusion in `errors`/`invalid`, clearing on valid input, `reset` restoration
- **Pass-Criteria**: SHALL hold: `field.value` is the passed signal; parse errors surface in `errors`/`invalid`, clear on valid input or `reset()`, and `reset()` restores initial value and clears `touched`/`dirty`.

#### Scenario: Traced requirement 001 holds

- **WHEN** a field is created with `required()`, receives an Option-C parse error, then valid input, and `reset()` is called after `touched`/`dirty` change
- **THEN** every stated pass criterion SHALL hold with exact value equality
- **AND** `reset()` restores the construction value and clears parse errors, `touched`, and `dirty`.
