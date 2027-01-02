## ADDED Requirements

### Requirement: FlowUI data_table controlled-mode and typing verification [TEST-FLOW-012]

- **Traces**: `REQ-FLOW-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; 3 selection overloads, `filter_query` and 14 controlled args forwarded, page-2 `manual_pagination=True` + `row_key=None` selection, zero ignores under `ty check`
- **Pass-Criteria**: SHALL hold: all options forward across all overloads; page-2 selection returns current-page rows; `ty check` passes with zero diagnostics and zero ignore directives.

#### Scenario: Traced requirement 012 holds

- **WHEN** `FlowUI.data_table()` renders controlled page-2 single/multi selection and `ty check` inspects all three overloads
- **THEN** forwarded props, selected row payloads, and zero-ignore strict typing SHALL match pass criteria
