## ADDED Requirements

### Requirement: FlowUI data_table SHALL expose filter_query and controlled-mode options with zero ignores [REQ-FLOW-012]

- **Boundary**: `api`

`FlowUI.data_table()` SHALL forward `filter_query` and all 14 `DataTable` controlled-mode options across all three `selection` overloads (`None`, `"single"`, `"multi"`), resolving page-local rows when `manual_pagination=True` and `row_key=None`, with zero type-ignore suppressions under `ty check`.

#### Scenario: [API] FlowUI data_table forwards controlled options and resolves page-2 selection

- **WHEN** `FlowUI.data_table()` runs on page 2 with `manual=True`, `row_key=None`, `selection="single"` or `"multi"`, `filter_query`, `total_rows`, `sort_by`/`sort_direction`, callbacks, `filter_debounce_ms`, `loading`/`fetching`, and `ty check` inspects all three overloads
- **THEN** all props SHALL forward, `"single"`/`"multi"` selection SHALL resolve rows from the current page by page-local index, and `ty check` SHALL pass with zero diagnostics and zero ignore directives
