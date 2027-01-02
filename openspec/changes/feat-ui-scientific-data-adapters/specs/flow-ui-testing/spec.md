## ADDED Requirements

### Requirement: FlowUI scientific adapter dispatch and option forwarding verification [TEST-FLOW-011]

- **Traces**: `REQ-FLOW-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `write()` dispatch (`DataFrame`/Arrow/1D-2D vs 0D-3D `ndarray`/`dict`/Matplotlib/PIL), `dpi`/`close_figure`, `max_rows`, 0-row schema, zero ignores
- **Pass-Criteria**: SHALL hold: dispatch matches target component; options forward; 0-row `data_editor` keeps schema; `ty check` passes with zero ignores.

#### Scenario: Traced requirement 011 holds

- **WHEN** `FlowUI.write()`, `FlowUI.figure()`, `FlowUI.data_table()`, `FlowUI.data_editor()`, and chart wrappers run with scientific objects and adapter options under unit tests and `ty check`
- **THEN** component dispatch, option forwarding, 0-row schema preservation, and zero-ignore strict typing SHALL hold
