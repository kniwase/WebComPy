## ADDED Requirements

### Requirement: DataEditor SHALL normalize duck-typed scientific tabular inputs and preserve empty schemas [REQ-UIEDIT-018]

- **Boundary**: `api`

`DataEditor` SHALL accept duck-typed scientific tabular inputs without importing optional libraries (emitting `list[dict[str, Any]]` from `on_change`), preserve zero-row column schemas across headers, dynamic row addition, and static resets, honor optional `max_rows` (`None` unlimited), evaluate non-sequence empty states without calling `len()`, and clear state before reporting live `TypeError` or `ValueError`.

#### Scenario: [API] DataEditor edits scientific inputs, empty schemas, max_rows, and fails closed on live ValueError

- **WHEN** `DataEditor` receives pandas/polars `DataFrame` mocks (including 0-row frames with `num_rows="dynamic"` and static `reset_token`), PyArrow `Table`/`RecordBatch`, `ArrowTableBytes`, empty and non-empty columnar mappings (`{"a": []}`, mismatched lengths), 1D/2D/0D/3D `ndarray`s, optional `max_rows`, `QueryResult` wrapping `{"a": []}` or `ArrowTableBytes`, and live `Signal`/`QueryResult` updates with mismatched columns or 3D `ndarray`s
- **THEN** supported inputs SHALL normalize with `on_change` returning `list[dict[str, Any]]`, 0-row schemas SHALL preserve headers across empty render, dynamic row addition, and static reset, `{"a": []}` SHALL report `data-state="empty"`, `max_rows` SHALL cap rows or reject invalid values, and live `TypeError`/`ValueError` updates SHALL clear diffs, errors, inferred columns, and rows to `data-state="empty"` before raising
