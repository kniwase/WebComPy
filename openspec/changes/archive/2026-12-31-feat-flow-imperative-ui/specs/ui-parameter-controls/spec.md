## ADDED Requirements

### Requirement: ParameterForm SHALL accept an optional pre-constructed ParameterFormController [REQ-UIPARAM-011]

- **Boundary**: `api`

`ParameterForm` SHALL accept `controller: ParameterFormController` (`controller is not None`; w/ `fields is not None` or `on_apply is not None`→`WebComPyException`), delegating Apply/Reset/`dirty` and idempotent `dispose()`. `ParameterFormController(fields=None, on_apply=None)` `register(key, committed, draft)` SHALL reject dup/non-writable (incl. `Field.value` failing `is_bind_target`)/mismatch (`WebComPyException`) and bump a reactive `dirty` version signal.

#### Scenario: [API] External ParameterFormController registers staged pairs and rejects conflicting props

- **WHEN** `ParameterForm` uses an external controller via `register(...)` (reading `dirty` before/after registration, applying, resetting, unmounting twice), registers a duplicate/mismatched pair or non-writable `Field.value` failing `is_bind_target`, uses `controller` with `fields=None`/`on_apply=None` vs combines `controller` with `fields={}` or `on_apply=cb` (headless and themed)
- **THEN** `dirty`, Apply, Reset, and idempotent `dispose()` SHALL work, and duplicate/mismatched/conflicting calls SHALL raise `WebComPyException`
