# Design: Zero-Dependency Duck-Typed Scientific Data Adapters

## Context

`DataTable`, `DataEditor`, and SVG charts each maintain duplicated row normalization helpers accepting only row sequences. `Figure` reads `src` at five sites (setup, signal mirror, URL resolution, `data-state`, and download), which would invoke `savefig()` repeatedly and hold strong references to Matplotlib figures if coercion were not centralized into a single pass.

## Goals / Non-Goals

- Pure Python standard library only in `webcompy.ui._adapters`; zero imports of scientific libraries.
- Preserve existing `TypeError` behavior for `{}`, `{"a": 1}`, `{"a": "abc"}`, `[1, 2, 3]`, strings, and binary buffers.
- Avoid spurious Y-axis series when plotting 1D NumPy arrays in charts.
- Avoid duplicate `savefig()` calls, strong `Figure` retention, or importing `matplotlib.pyplot` when closing figures.

## Key Decisions

### 1. Detection Priority Order

Tabular inputs are checked in this deterministic order (every duck-type check guards `not isinstance(value, type)`):

| Priority | Input Shape | Output |
|---|---|---|
| 1 | `None` | `rows=[]`, `columns=None` |
| 2 | `str` / `bytes` / `bytearray` / `memoryview` | Raise `TypeError` |
| 3 | `ArrowTableBytes` (`to_pyarrow()` + `bytes` `data`) | Delegate `to_pyarrow()` to #4 |
| 4 | PyArrow `Table` / `RecordBatch` (`to_pylist()` + `column_names` or `schema.names`) | `columns` from schema, rows normalized |
| 5 | polars `DataFrame` (`to_dicts()` + `columns`) | `columns` from schema, rows normalized |
| 6 | pandas `DataFrame` (non-`Mapping`, `to_dict()`, `columns`, and `iterrows` or `dtypes`) | `columns` from schema, `to_dict(orient="records")` |
| 7 | Non-empty columnar `Mapping[str, Sequence \| 1D ndarray]` | Validate equal column lengths (`ValueError`), transpose; empty `{}` or scalar/str/bytes/Mapping column raises `TypeError` |
| 8 | NumPy-like 1D/2D `ndarray` (`ndim`, `shape`, callable `tolist`) | 1D -> `columns=["value"]`; 2D -> `columns=["col_0", ...]`; 0D/3D+ -> `ValueError` |
| 9 | Row `Sequence` (`Mapping`, `@dataclass`, `.to_dict()`) | `columns=None`, scalar cells normalized; scalar elements raise `TypeError` |

The pandas guard checks `(iterrows or dtypes)` and excludes `Mapping` to prevent false positives on custom classes that define `columns` and a zero-argument `to_dict()`.

### 2. Why 1D `ndarray` Uses Single Column `["value"]`

In chart axis resolution, omitted `x` and `y` default to row-index `x` and plot every inferred numeric column as a Y series. Naming a 1D array's columns `["index", "value"]` would plot a diagonal `y = index` line beside `y = value` and flatten the Y scale. Using `["value"]` plots a single series over index `0..n-1`.

### 3. Single-Pass Figure Coercion and `close_figure`

`Figure` calls `coerce_figure_source()` only at setup and inside its signal-mirror callback. The coerced `(bytes, mime) | str | None` result is stored in local reactive state; URL resolution, `data-state`, and download handlers read only that local state. This ensures at most one `savefig()` call per assignment and releases the raw Matplotlib `Figure` reference immediately. When `close_figure=True`, closing looks up `sys.modules.get("matplotlib.pyplot")` instead of importing `matplotlib.pyplot`.

### 4. Empty Schema Preservation

0-row DataFrames, PyArrow tables, and columnar mappings still carry column names. Carrying `NormalizedTabular.columns` separately lets `DataTable` render a header-only table alongside the `data-state="empty"` message (and emit a CSV header row on export), and lets `DataEditor` display headers, append rows under `num_rows="dynamic"`, and preserve schema on static `reset_token` resets while keeping failed re-baseline states headerless.

### 5. `max_rows` Policy

`max_rows: int | None = None` defaults to unlimited (`None`) across the adapter and public component/FlowUI props so large inputs are never silently truncated. When provided, `bool` and non-`int` values raise `TypeError` and negative values raise `ValueError`. Column-length validation on columnar mappings runs before slicing so mismatched lengths are always caught.

### 6. Worker Boundary Trade-Off

Live Matplotlib `Figure` objects cannot cross Web Worker RPC or Transferable channels. Worker code continues returning PNG or SVG `bytes`, which `Figure` accepts directly.

## Alternatives Considered

- **Auto-truncating DataFrames at a default row limit**: Rejected because silent data loss surprises users and breaks deterministic chart/export expectations.
- **Routing columnar mappings to `DataTable` in `FlowUI.write()`**: Rejected because `FlowUI.write(dict)` already routes mappings to `JsonViewer`; changing that breaks existing behavior.
- **Importing `matplotlib.pyplot` in `close_figure=True`**: Rejected because OO-only Matplotlib usage avoids loading `pyplot` state and side effects.
