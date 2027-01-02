## ADDED Requirements

### Requirement: Chart components SHALL normalize duck-typed scientific tabular inputs and fail closed on live errors [REQ-UICHART-008]

- **Boundary**: `api`

All four chart components SHALL accept duck-typed scientific tabular inputs without importing optional libraries, map 1D `ndarray`s to a single `"value"` column (avoiding a spurious index Y series), honor optional `max_rows` (`None` unlimited), and clear state to `"empty"` before re-raising live `TypeError` or `ValueError` via reactive error reporting.

#### Scenario: [API] Charts plot scientific inputs, single-series 1D arrays, max_rows, and fail closed on live errors

- **WHEN** charts receive pandas/polars `DataFrame` mocks, PyArrow `Table`/`RecordBatch`, `ArrowTableBytes`, non-empty columnar mappings, 1D/2D `ndarray`s, optional `max_rows` (`2`, `True`, `-1`), empty `{}`, `{"a": 1}`, `[1, 2, 3]`, and live `Signal`/`QueryResult` updates switching to mismatched columnar lengths or 3D `ndarray`s
- **THEN** 1D `ndarray`s SHALL plot exactly one Y series named `"value"` over index x, columnar/DataFrame/Arrow/2D inputs SHALL plot normalized values, `max_rows` SHALL cap rows or reject invalid values (`TypeError`/`ValueError`), invalid static inputs SHALL raise `TypeError`/`ValueError`, and live `TypeError`/`ValueError` updates SHALL clear to `data-state="empty"` before raising via reactive error reporting
