# forms-testing Specification

## Purpose

Verification specification for `forms`: each requirement traces exactly one `REQ-FORMS-*` requirement to deterministic tier-1 pass criteria, exercisable in-process with signals, fake events, and a fake scheduler.

## Requirements

### Requirement: Field state verification [TEST-FORMS-001]

- **Traces**: `REQ-FORMS-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; signal identity, Option-C parse-error `errors`/`invalid`, SSR exclusion, same-value recovery, `reset()`
- **Pass-Criteria**: SHALL keep `field.value is signal`, surface parse errors in `errors`/`invalid`, exclude them from SSR transfer, clear on valid write-back or `reset()`.

#### Scenario: Traced requirement 001 holds

- **WHEN** a field receives an Option-C parse error, valid re-entry of the same value, SSR transfer inspection, and `reset()` after `touched`/`dirty` change
- **THEN** every stated pass criterion SHALL hold with exact value equality

### Requirement: Built-in validators verification [TEST-FORMS-002]

- **Traces**: `REQ-FORMS-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `required` falsy rejection and zero acceptance, custom message verbatim, multiple validator accumulation, `pattern` search without full match and `email` shape, wrong-type `WebComPyException`
- **Pass-Criteria**: SHALL hold: `required()` rejects `None`, blank strings, and `False` and accepts `0`; custom messages return verbatim; multiple failing validators accumulate messages; `pattern` searches without full-match.

#### Scenario: Traced requirement 002 holds

- **WHEN** each validator is called with passing, failing, custom-message, and wrong-type inputs
- **THEN** returned messages and raised exceptions SHALL equal the stated values exactly
- **AND** Wrong-type sized, string, and orderable inputs raise `WebComPyException`; `email` accepts `alice@example.com` and rejects `a@b`.

### Requirement: `:bind` Field interaction verification [TEST-FORMS-003]

- **Traces**: `REQ-FORMS-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; write-back `dirty` ordering before value update, Option-C parse-failure `dirty` + unchanged value, `blur` touched transition, user `blur` handler ordering
- **Pass-Criteria**: The traced behavior SHALL hold exactly: valid and Option-C unparseable write-backs set `dirty` to `True` (with value unchanged on parse failure); `blur` sets `touched` to `True`; a user `blur` handler runs after the touched handler.

#### Scenario: Traced requirement 003 holds

- **WHEN** a numeric `Field` is bound to a fake input, an unparseable edit fires, a valid edit fires, then `blur` fires with a user `blur` handler registered
- **THEN** `dirty`, `touched`, parse-error state, value updates, and handler order SHALL match the stated values exactly

### Requirement: Form aggregation and submission verification [TEST-FORMS-004]

- **Traces**: `REQ-FORMS-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; field aggregation and `values()` mapping, invalid submit touch-all without handler, async submit `submitting` toggling, handler exception capture in `submit_error`
- **Pass-Criteria**: SHALL hold: aggregation mirrors member fields; `values()` equals the name-to-value dict; invalid submit touches all, skips the handler, keeps `submitting == False`.

#### Scenario: Traced requirement 004 holds

- **WHEN** submit fires invalid, valid-async, and raising cases with fake events and a fake scheduler
- **THEN** every stated pass criterion SHALL hold with exact value equality
- **AND** Valid async submit observes `submitting == True` during and `False` after, receiving `values()`; a raising handler stores the exact exception in `submit_error`.
