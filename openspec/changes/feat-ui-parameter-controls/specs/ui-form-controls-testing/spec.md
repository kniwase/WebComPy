## ADDED Requirements

### Requirement: ui.Input numeric attributes and zero preservation verification [TEST-UIFORM-009]

- **Traces**: `REQ-UIFORM-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `min`/`max`/`step` as `int`, `float`, `str`; bound value `0` and `0.0` vs `None`
- **Pass-Criteria**: SHALL hold: `value=0` and `value=0.0` render non-empty `"0"`/`"0.0"` on `<input>`; `min`, `max`, `step` appear as exact string attributes; `None` omits the attribute.

#### Scenario: Traced requirement 009 holds

- **WHEN** `ui.Input` renders with `min`, `max`, `step`, and `0` / `0.0` / `None` values
- **THEN** rendered DOM attributes SHALL match the pass criteria
