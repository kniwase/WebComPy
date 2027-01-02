# ui-workbench-and-data Specification

## Purpose

Resizable workbench layout (`SplitPane`) and data exploration UI components (`DataTable`, `Pagination`, `Stat`, `KeyValue`, `EmptyState`, `Chip`) shipped across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` with native `webcompy.data.QueryResult[R]` support.

## Requirements

### Requirement: SplitPane SHALL provide a keyboard- and pointer-resizable two-pane container [REQ-UIDATA-001]

- **Boundary**: `end-user`

`SplitPane` SHALL render two panes separated by a `role="separator"` handle exposing `aria-orientation`, `aria-valuemin`, `aria-valuemax`, and `aria-valuenow` for `horizontal` and `vertical` orientations, clamping split ratios to `[min_ratio, max_ratio]`, adjusting via pointer drag, `ArrowRight`/`ArrowLeft` (horizontal), and `ArrowUp`/`ArrowDown` (vertical).

#### Scenario: [EndUser] Keyboard arrows adjust horizontal and vertical SplitPane ratios within bounds

- **WHEN** a user presses `ArrowRight` on a horizontal `SplitPane` at `0.5` (`max_ratio=0.8`) and `ArrowDown` on a vertical `SplitPane`
- **THEN** `aria-orientation`, `aria-valuemin`, `aria-valuemax`, and `aria-valuenow` SHALL reflect each orientation and remain clamped within `[min_ratio, max_ratio]`

### Requirement: DataTable SHALL normalize Mappings, dataclasses, to_dict objects, and webcompy.data.QueryResult [REQ-UIDATA-002]

- **Boundary**: `api`

`DataTable` SHALL accept `Mapping`, `@dataclass`, `.to_dict()` sequences, or `webcompy.data.QueryResult[R]` (consuming `data`, `error`, `state`, `is_loading`, `is_fetching`, `is_stale`, and scheduling async `refetch()` via `AsyncSchedulerPort`), infer columns from row keys or `ColumnConfig`, render empty `[]`/`None`, loading, fetching/stale indicators, and error/retry states, and raise `TypeError` for non-sequence `data`.

#### Scenario: [API] DataTable renders QueryResult reactive states, dataclass rows, and rejects non-sequences

- **WHEN** `DataTable` receives a `QueryResult[R]` transitioning through `is_loading`, `is_fetching`/`is_stale`, `error` (Retry), `data=None`, `data=[]`, and `@dataclass` rows, plus non-sequence `123`
- **THEN** loading, fetching/stale, error (invoking `refetch()`), empty, and row states SHALL render, and `123` SHALL raise `TypeError`

### Requirement: DataTable SHALL support sorting, filtering, row selection, and CSV export [REQ-UIDATA-003]

- **Boundary**: `end-user`

`DataTable` SHALL reconcile rows by `row_key`, transform in `filter -> sort -> paginate` order cycling `aria-sort` `"none" -> "ascending" -> "descending" -> "none"`, support single/multi-row selection (resetting selection on filter or page change), and export RFC 4180 CSV via `webcompy.files.download_text(..., mime_type="text/csv;charset=utf-8")` (`DownloadPort`, SSR no-op).

#### Scenario: [EndUser] DataTable executes filter-sort-paginate pipeline and DownloadPort CSV export

- **WHEN** a user filters, selects a row, changes page, clicks a sortable header three times, and triggers CSV export under `FakeDownloadPort` (and in SSR)
- **THEN** selection SHALL reset on filter/page change, `aria-sort` SHALL cycle `"ascending" -> "descending" -> "none"`, `FakeDownloadPort.downloads` SHALL record RFC 4180 CSV with `"text/csv;charset=utf-8"`, and SSR export SHALL no-op

### Requirement: Pagination SHALL render bounded page controls with aria-current [REQ-UIDATA-004]

- **Boundary**: `end-user`

`Pagination` SHALL handle `total_pages` of `0` or `1` (both Previous and Next disabled), clamp out-of-range `page` values to `[1, max(1, total_pages)]`, disable Previous on page `1` and Next on `total_pages`, mark the active page with `aria-current="page"`, and collapse distant ranges with ellipsis indicators.

#### Scenario: [EndUser] Pagination disables boundary buttons, clamps page, and advances on click

- **WHEN** `Pagination({"page": 1, "total_pages": 10})` advances, `page=99` renders, and `total_pages=0` or `1` renders
- **THEN** Previous SHALL disable on page `1`, Next SHALL move `aria-current="page"` to `2`, `page=99` SHALL clamp to `10`, and `total_pages <= 1` SHALL disable both buttons

### Requirement: Stat SHALL display KPI metrics with inverse delta semantics and pure-SVG sparklines [REQ-UIDATA-005]

- **Boundary**: `api`

`Stat` SHALL render a KPI label, value, optional `delta` badge (`delta=0` -> `data-trend="neutral"`, `inverse=True` inverting non-zero polarity), and optional pure-SVG `<svg><polyline>` `sparkline` normalized to the series range (rendering a horizontal midline for constant series and omitting `<svg>` when empty).

#### Scenario: [API] Stat renders inverse, neutral delta polarity, and guarded SVG sparkline

- **WHEN** `Stat` renders `delta=-8.5, inverse=True, sparkline=[60, 50, 42]`, `delta=0, sparkline=[5, 5]`, and `sparkline=[]`
- **THEN** trends SHALL be `"positive"` and `"neutral"`, constant series SHALL emit a valid finite midline `<polyline>`, and empty series SHALL omit `<svg>`

### Requirement: KeyValue SHALL render structured key-value pairs as a definition list [REQ-UIDATA-006]

- **Boundary**: `api`

`KeyValue` SHALL render an ordered mapping or sequence of `(key, value)` pairs inside `<dl>` (`<dt>`/`<dd>`) with optional per-item copy actions coercing values via `str()` and scheduling DI `ClipboardPort.write_text` (`CLIPBOARD_PORT_KEY`) via `AsyncSchedulerPort` without unhandled exceptions on failure.

#### Scenario: [API] KeyValue emits dt/dd elements and delegates stringified copy to ClipboardPort

- **WHEN** `KeyValue({"items": [("Model", "v2"), ("Seed", 42)], "copyable": True})` clicks copy on `"Seed"` under succeeding and failing `FakeClipboardPort`
- **THEN** `<dl>` SHALL contain `<dt>`/`<dd>` pairs, `FakeClipboardPort.written` SHALL record `"42"`, and failures SHALL raise zero unhandled task exceptions

### Requirement: EmptyState and Chip SHALL provide fallback states and removable tags [REQ-UIDATA-007]

- **Boundary**: `end-user`

`EmptyState` SHALL display title, description, icon, and action slots; `Chip` SHALL display label text with an optional dismiss button invoking `on_remove` once per click.

#### Scenario: [EndUser] Clicking Chip dismiss button invokes on_remove

- **WHEN** `EmptyState` renders slots and a user clicks the remove button on `Chip({"label": "tag-a"})`
- **THEN** `EmptyState` slots SHALL render and `on_remove` SHALL be invoked once

### Requirement: Workbench and data components SHALL enforce cls hooks and three-namespace parity [REQ-UIDATA-008]

- **Boundary**: `api`

All 7 components in `ui-workbench-and-data` (`SplitPane`, `DataTable`, `Pagination`, `Stat`, `KeyValue`, `EmptyState`, `Chip`) SHALL use `TypedDict` props with `cls`/`cls_*` (`ClassValue`, raising `TypeError` on `class_name`/`class_*`) and export across `webcompy.ui.headless` (`headless-*`), `webcompy.ui.components` (`webcompy-*`), and `webcompy.ui`.

#### Scenario: [API] All 7 workbench and data components satisfy cls and three-namespace parity

- **WHEN** all 7 components render with `TypedDict` `cls`/`cls_*`, receive legacy `class_name`/`class_*`, and are imported from all three namespaces
- **THEN** `cls`/`cls_*` SHALL follow defaults, legacy props SHALL raise `TypeError`, and all 7 SHALL satisfy `ui.<Name> is ui.components.<Name>` (`is not ui.headless.<Name>`) with matching custom-element names

### Requirement: DataTable SHALL normalize duck-typed scientific tabular inputs and preserve empty schemas [REQ-UIDATA-009]

- **Boundary**: `api`

`DataTable` SHALL accept duck-typed scientific tables (`ArrowTableBytes`, PyArrow `Table`/`RecordBatch`, polars/pandas `DataFrame`, non-empty columnar `Mapping`, 1D/2D `ndarray`) without importing optional libraries, converting NumPy 0D scalars and pandas `NA`/`NaT`/`Timestamp`, retaining zero-row schemas for headers and CSV export, honoring optional `max_rows`, and rejecting invalid shapes.

#### Scenario: [API] DataTable renders duck-typed scientific tables, empty schemas, max_rows, and rejections

- **WHEN** `DataTable` receives pandas/polars `DataFrame` mocks (including 0-row frames), PyArrow `Table`/`RecordBatch`, `ArrowTableBytes`, non-empty columnar mappings (equal and mismatched lengths), NumPy 1D/2D/0D/3D `ndarray`s, NumPy 0D scalars, pandas `NA`/`NaT`/`Timestamp`, optional `max_rows` (`2`, `True`, `-1`), empty `{}`, `{"a": 1}`, and `[1, 2, 3]`
- **THEN** supported inputs SHALL render normalized cells and 0-row frames SHALL preserve headers alongside `data-state="empty"` and emit CSV headers on export, `max_rows=2` SHALL cap rows (invalid `max_rows` raising `TypeError`/`ValueError`), mismatched columns and 0D/3D `ndarray`s SHALL raise `ValueError`, `{}`/`{"a": 1}`/`[1, 2, 3]` SHALL raise `TypeError`, and no optional library SHALL be imported

### Requirement: DataTable SHALL support manual and controlled pagination, sorting, export, and SWR flags [REQ-UIDATA-010]

- **Boundary**: `api`

`DataTable` SHALL accept `manual`, `manual_pagination`, `manual_sorting`, `manual_filtering`, `total_rows`, `on_page_change`, `sort_by`, `sort_direction`, `on_sort_change`, `on_export`, `loading`, and `fetching`. Explicit `manual_*` overrides `manual`. Manual pagination skips slicing and keys omitted `row_key` by page-local position. Controlled `page` and sort delegate without pre-writes, `on_export` overrides CSV, and `loading`/`fetching` OR with query flags.

#### Scenario: [API] Controlled pagination, sorting, export, and SWR flags compose without pre-writes

- **WHEN** `DataTable` renders with `manual=True`, explicit `manual_sorting=False`, `total_rows` (`0`, `None`, negative, positive, signal), controlled `page` + `on_page_change` (incl. `ReadonlySignal`), `row_key=None` on page 2, controlled `sort_by`/`sort_direction`/`on_sort_change`, `on_export`, and `loading`/`fetching` with existing rows
- **THEN** explicit `manual_*` SHALL override `manual`, `manual_pagination` SHALL skip slicing with `total_pages=0` for `total_rows<=0` and `len(rows)` for `None`, `row_key=None` SHALL key by page-local `0`-based position, controlled `page` and sort SHALL invoke callbacks without pre-writing external signals or internal state, `on_export` SHALL replace CSV download, and `fetching=True` with `loading=False` SHALL keep rows visible with `data-fetching="true"`, `aria-busy="true"`, and `"Updating…"`

### Requirement: DataTable SHALL support debounced controlled filtering with echo-back suppression and atomic notification [REQ-UIDATA-011]

- **Boundary**: `end-user`

`DataTable` SHALL accept `on_filter_change` and `filter_debounce_ms` (default `0`; `bool`/non-`int` raises `TypeError`, negative raises `ValueError`), keeping the input on a draft state separate from external filter signals. Positive delays SHALL debounce via timeout cancellation on rapid input and unmount, echo-backs of emitted values SHALL be suppressed, and manual filtering with `on_filter_change` SHALL NOT also fire `on_page_change(1)`.

#### Scenario: [EndUser] Debounced filter input cancels stale timers, suppresses echo-backs, and notifies atomically

- **WHEN** a user types rapidly into a `manual_filtering=True` `DataTable` with `filter_debounce_ms=200`, `external_filter_signal`, `on_filter_change`, and `on_page_change`, unmounts during a pending timer, receives a matching echo-back vs programmatic filter update, or passes `True`/`-1` as `filter_debounce_ms`
- **THEN** only the final value SHALL emit after `200` ms without firing `on_page_change(1)`, unmounting SHALL cancel pending timers, matching echo-backs SHALL NOT overwrite draft text or reset state, programmatic external updates SHALL sync draft text and cancel pending timers, and `True`/`-1` SHALL raise `TypeError`/`ValueError`
