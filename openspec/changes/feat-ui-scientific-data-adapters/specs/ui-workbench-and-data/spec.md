## ADDED Requirements

### Requirement: DataTable SHALL normalize duck-typed scientific tabular inputs and preserve empty schemas [REQ-UIDATA-009]

- **Boundary**: `api`

`DataTable` SHALL accept duck-typed scientific tables (`ArrowTableBytes`, PyArrow `Table`/`RecordBatch`, polars/pandas `DataFrame`, non-empty columnar `Mapping`, 1D/2D `ndarray`) without importing optional libraries, converting NumPy 0D scalars and pandas `NA`/`NaT`/`Timestamp`, retaining zero-row schemas for headers and CSV export, honoring optional `max_rows`, and rejecting invalid shapes.

#### Scenario: [API] DataTable renders duck-typed scientific tables, empty schemas, max_rows, and rejections

- **WHEN** `DataTable` receives pandas/polars `DataFrame` mocks (including 0-row frames), PyArrow `Table`/`RecordBatch`, `ArrowTableBytes`, non-empty columnar mappings (equal and mismatched lengths), NumPy 1D/2D/0D/3D `ndarray`s, NumPy 0D scalars, pandas `NA`/`NaT`/`Timestamp`, optional `max_rows` (`2`, `True`, `-1`), empty `{}`, `{"a": 1}`, and `[1, 2, 3]`
- **THEN** supported inputs SHALL render normalized cells and 0-row frames SHALL preserve headers alongside `data-state="empty"` and emit CSV headers on export, `max_rows=2` SHALL cap rows (invalid `max_rows` raising `TypeError`/`ValueError`), mismatched columns and 0D/3D `ndarray`s SHALL raise `ValueError`, `{}`/`{"a": 1}`/`[1, 2, 3]` SHALL raise `TypeError`, and no optional library SHALL be imported
