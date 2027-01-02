# Proposal: Zero-Dependency Duck-Typed Scientific Data Adapters

## Why

WebComPy's data, chart, and figure components currently require callers to convert scientific Python objects into row dictionaries or raw image bytes manually:

- `DataTable`, `DataEditor`, and SVG charts only accept row sequences (`Mapping`, `@dataclass`, `.to_dict()`). Passing pandas or polars `DataFrame` objects, PyArrow `Table`/`RecordBatch` objects, `ArrowTableBytes`, columnar mappings, or NumPy `ndarray` objects raises `TypeError`.
- `Figure` only accepts URL strings or binary buffers (`bytes`, `bytearray`, `memoryview`), forcing manual `io.BytesIO()` boilerplate for Matplotlib `Figure`/`Axes` and PIL `Image` objects.
- `FlowUI.write()` falls back to `text(str(arg))` for scientific tabular and figure objects.

## What Changes

1. Add a shared, pure-stdlib, duck-typed scientific adapter module inside `webcompy.ui` (no new runtime dependencies) covering tabular inputs (`ArrowTableBytes`, PyArrow `Table`/`RecordBatch`, polars `DataFrame`, pandas `DataFrame`, non-empty columnar `Mapping`, NumPy 1D/2D `ndarray`, NumPy 0D scalars, pandas `NA`/`NaT`/`Timestamp`) and figure inputs (Matplotlib `Figure`/`Axes`, PIL `Image`).
2. Integrate tabular normalization into `DataTable`, `DataEditor`, and all four SVG charts (`LineChart`, `BarChart`, `AreaChart`, `ScatterChart`), preserving empty column schemas at 0 rows (for headers, CSV header export, dynamic row addition, and static resets), adding optional `max_rows: int | None = None`, and aligning live `(TypeError, ValueError)` fail-closed clearing.
3. Integrate single-pass figure coercion into `Figure` (storing only coerced bytes or URL strings in local reactive state without retaining raw figure objects), adding optional `dpi: int | None = None` and `close_figure: bool = False` (closing via already-loaded `matplotlib.pyplot` only, without importing it), and defaulting `downloadable` to `True` for coerced binary output.
4. Integrate scientific object auto-dispatch into `FlowUI.write()` (keeping generic `Mapping` routed to `JsonViewer`), expose `dpi`/`close_figure` on `FlowUI.figure()`, and expose `max_rows` on `FlowUI.data_table()`, `FlowUI.data_editor()`, and chart wrappers with zero `# type: ignore` suppressions.

## Affected Capabilities

- `ui-workbench-and-data` (`REQ-UIDATA-009` / `TEST-UIDATA-009`)
- `ui-charts-and-media` (`REQ-UICHART-008` / `TEST-UICHART-008`)
- `ui-data-editor-and-selection` (`REQ-UIEDIT-018` / `TEST-UIEDIT-018`)
- `ui-science-and-rich-views` (`REQ-UISCI-008` / `TEST-UISCI-008`)
- `flow-ui` (`REQ-FLOW-011` / `TEST-FLOW-011`)

## Behavior Boundaries

- `api` (public component props, duck-typed input acceptance, `max_rows`, `dpi`, `close_figure`, `FlowUI.write()` dispatch, and validation error types)

## Known Issues Addressed

- N/A — none of the tracked repository known issues (MD5 component IDs, `BrowserHistoryPort.__del__`, module-level browser fallbacks) are modified by this change.

## Non-goals

- Adding `pandas`, `polars`, `pyarrow`, `numpy`, `matplotlib`, or `Pillow` as required or optional package dependencies of `webcompy`.
- Implicitly truncating or warning on large DataFrames (`max_rows` defaults to `None`).
- Controlled server/Worker pagination, sorting, filtering, or virtual scrolling for `DataTable` (tracked in a separate change).
- Changing `FlowUI.write(mapping)` routing away from `JsonViewer`.
- Serializing live Matplotlib `Figure` objects across Web Worker RPC boundaries (Workers continue returning PNG or SVG `bytes`).
