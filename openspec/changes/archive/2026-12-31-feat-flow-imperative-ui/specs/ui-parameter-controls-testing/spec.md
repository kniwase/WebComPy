## ADDED Requirements

### Requirement: External ParameterFormController injection and registration verification [TEST-UIPARAM-011]

- **Traces**: `REQ-UIPARAM-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; optional `fields`, `register()` validation (incl. `Field.value` `is_bind_target`), reactive `dirty`, `dispose()`, `fields={}`/`on_apply` conflict
- **Pass-Criteria**: SHALL hold: `controller` drives reactive `dirty`, Apply, Reset, idempotent `dispose()`; dup, non-writable (`Field.value`), mismatch, and conflicts raise `WebComPyException`.

#### Scenario: Traced requirement 011 holds

- **WHEN** `ParameterForm` uses an external controller with `register()`, triggers duplicate/mismatched/non-writable `Field.value` errors, unmounts twice, uses `controller` with `fields=None`/`on_apply=None`, and combines `controller` with `fields={}` or `on_apply=cb` (headless and themed)
- **THEN** reactive `dirty` invalidation, delegation, idempotent `dispose()`, and `WebComPyException` rejections SHALL hold
