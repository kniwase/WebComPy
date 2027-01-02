## ADDED Requirements

### Requirement: DataEditor scientific tabular adapter verification [TEST-UIEDIT-018]

- **Traces**: `REQ-UIEDIT-018`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; pandas/polars/PyArrow/`ArrowTableBytes`, 0-row dynamic add & static reset schema preservation, `{"a": []}` empty state, `max_rows`, live `ValueError` fail-closed, `on_change` `list[dict]`
- **Pass-Criteria**: SHALL hold: supported inputs normalize and emit `list[dict[str, Any]]`; 0-row schemas survive headers, dynamic add, and reset; `{"a": []}` is `"empty"`; live `TypeError`/`ValueError` clears before raising.

#### Scenario: Traced requirement 018 holds

- **WHEN** `DataEditor` renders scientific inputs, 0-row frames with dynamic add and `reset_token`, `{"a": []}`/`ArrowTableBytes` `QueryResult`s, `max_rows`, and live `ValueError` updates
- **THEN** normalized rows, `list[dict[str, Any]]` callbacks, schema retention, empty state, caps, and fail-closed clearing SHALL hold
