## ADDED Requirements

### Requirement: ui.Input SHALL forward min, max, and step attributes and preserve numeric zero [REQ-UIFORM-009]

- **Boundary**: `api`

`ui.Input` (both headless and themed, taking `TypedDict` props including `input_type`) SHALL accept `min`, `max`, and `step` as `NumAttr` (`int | float | str | SignalBase[Any] | None`), forward them using `is not None` checks (omitting `None`) onto the native `<input>`, and render `"0"` or `"0.0"` rather than `""` when its bound value is `0` or `0.0`.

#### Scenario: [API] ui.Input renders min, max, step, and zero value

- **WHEN** `ui.Input({"input_type": "number", "value": 0, "min": 0, "max": 10, "step": 0.5})` and `ui.Input({"input_type": "number", "value": 0.0, "min": None})` render
- **THEN** the first `<input>` SHALL have `value="0"`, `min="0"`, `max="10"`, and `step="0.5"`, and the second SHALL have `value="0.0"` with `min` omitted
