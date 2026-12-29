## MODIFIED Requirements

### Requirement: Field state verification [TEST-FORMS-001]

- **Traces**: `REQ-FORMS-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; signal identity, Option-C parse-error `errors`/`invalid`, SSR exclusion, same-value recovery, `reset()`
- **Pass-Criteria**: SHALL keep `field.value is signal`, surface parse errors in `errors`/`invalid`, exclude them from SSR transfer, clear on valid write-back or `reset()`.

#### Scenario: Traced requirement 001 holds

- **WHEN** a field receives an Option-C parse error, valid re-entry of the same value, SSR transfer inspection, and `reset()` after `touched`/`dirty` change
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: `:bind` Field interaction verification [TEST-FORMS-003]

- **Traces**: `REQ-FORMS-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; write-back `dirty` ordering before value update, Option-C parse-failure `dirty` + unchanged value, `blur` touched transition, user `blur` handler ordering
- **Pass-Criteria**: The traced behavior SHALL hold exactly: valid and Option-C unparseable write-backs set `dirty` to `True` (with value unchanged on parse failure); `blur` sets `touched` to `True`; a user `blur` handler runs after the touched handler.

#### Scenario: Traced requirement 003 holds

- **WHEN** a numeric `Field` is bound to a fake input, an unparseable edit fires, a valid edit fires, then `blur` fires with a user `blur` handler registered
- **THEN** `dirty`, `touched`, parse-error state, value updates, and handler order SHALL match the stated values exactly
