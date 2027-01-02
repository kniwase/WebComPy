## ADDED Requirements

### Requirement: FlowUI SHALL dispatch scientific objects in write and forward adapter options [REQ-FLOW-011]

- **Boundary**: `api`

`FlowUI.write()` SHALL dispatch duck-typed `DataFrame`, PyArrow `Table`/`RecordBatch`, `ArrowTableBytes`, and 1D/2D `ndarray` objects to `data_table()` (keeping `Mapping` routed to `JsonViewer` and 0D/3D+ `ndarray` to `Text`) and Matplotlib `Figure`/`Axes` and PIL `Image` objects to `figure()`. `FlowUI.figure()` SHALL accept `dpi`/`close_figure`, and tabular/chart wrappers SHALL accept `max_rows` with zero type-ignore suppressions.

#### Scenario: [API] FlowUI write auto-dispatches scientific objects and forwards dpi, close_figure, and max_rows

- **WHEN** `FlowUI.write()` receives a pandas/polars `DataFrame`, PyArrow `Table`, `ArrowTableBytes`, 1D/2D `ndarray`, 0D/3D `ndarray`, columnar `dict`, Matplotlib `Figure`/`Axes`, and PIL `Image`, and `FlowUI.figure()`, `FlowUI.data_table()`, `FlowUI.data_editor()`, and chart methods receive `dpi`, `close_figure`, and `max_rows` (including a 0-row DataFrame in `data_editor(num_rows="dynamic")`)
- **THEN** tabular scientific objects SHALL render `DataTable`, figure objects SHALL render `Figure`, `dict` SHALL stay routed to `JsonViewer`, 0D/3D `ndarray`s SHALL render `Text`, `dpi`/`close_figure`/`max_rows` SHALL forward (with 0-row DataFrame schemas preserved in `data_editor`), and `ty check` SHALL pass with zero diagnostics and zero ignore directives
