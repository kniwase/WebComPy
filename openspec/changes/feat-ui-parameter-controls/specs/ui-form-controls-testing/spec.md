## ADDED Requirements

### Requirement: ui.Input numeric attributes and zero preservation verification [TEST-UIFORM-009]

- **Traces**: `REQ-UIFORM-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `TypedDict` `input_type="number"`, `min`/`max`/`step` as `int`/`float`/`str`/`SignalBase`/`None`, `is not None` forwarding, bound `0` and `0.0` preservation
- **Pass-Criteria**: SHALL hold: `value=0` and `value=0.0` render `"0"`/`"0.0"` on `<input>`; `min`, `max`, `step` forward via `is not None` (including `0`); `None` omits the attribute.

#### Scenario: Traced requirement 009 holds

- **WHEN** `ui.Input` renders with `TypedDict` props specifying `input_type="number"`, `min`, `max`, `step` (incl. `Signal` and `None`), and `0` / `0.0` values
- **THEN** rendered DOM attributes SHALL match the pass criteria
