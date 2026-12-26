# ui-workbench-and-data Specification

## Purpose

Resizable workbench layout (`SplitPane`) and data exploration UI components (`DataTable`, `Pagination`, `Stat`, `KeyValue`, `EmptyState`, `Chip`) shipped across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui` with native `webcompy.data.QueryResult[R]` support.

## ADDED Requirements

### Requirement: SplitPane SHALL provide a keyboard- and pointer-resizable two-pane container [REQ-UIDATA-001]

- **Boundary**: `end-user`

`SplitPane` SHALL render two panes separated by a `role="separator"` handle supporting `horizontal` and `vertical` orientations, clamping split ratios to `[min_ratio, max_ratio]`, and adjusting ratio via pointer drag and arrow keys.

#### Scenario: [EndUser] Keyboard arrow adjusts SplitPane ratio within bounds

- **WHEN** a user focuses the `SplitPane` separator at ratio `0.5` with `max_ratio=0.8` and presses `ArrowRight`
- **THEN** the split ratio and `aria-valuenow` SHALL increment and remain clamped at or below `0.8`

### Requirement: DataTable SHALL normalize Mappings, dataclasses, to_dict objects, and webcompy.data.QueryResult [REQ-UIDATA-002]

- **Boundary**: `api`

`DataTable` SHALL accept `Mapping`, `@dataclass`, `.to_dict()` sequences, or `webcompy.data.QueryResult[R]` (consuming `data`, `error`, `state`, `is_loading`, `is_fetching`, `is_stale`, and `refetch()`), infer columns from row keys or `ColumnConfig`, and render dedicated loading, fetching, error (with retry via `refetch()`), and empty/`None` states.

#### Scenario: [API] DataTable renders QueryResult reactive states and dataclass rows

- **WHEN** `DataTable` receives a `webcompy.data.QueryResult[R]` transitioning through `is_loading`, `error`, `data=None`, and resolved rows, or a list of `@dataclass` rows
- **THEN** it SHALL render loading/error/empty states accordingly and render columns from `ColumnConfig` or inferred row keys once rows are present

### Requirement: DataTable SHALL support sorting, filtering, row selection, and CSV export [REQ-UIDATA-003]

- **Boundary**: `end-user`

`DataTable` SHALL reconcile rows by `row_key`, evaluate transformations in deterministic `filter -> sort -> paginate` order with `aria-sort` (`"ascending"`/`"descending"`/`"none"`), support single/multi-row selection, and export RFC 4180 CSV via `webcompy.files.download_text` (`DownloadPort`, no-op during SSR).

#### Scenario: [EndUser] DataTable executes filter-sort-paginate pipeline and DownloadPort CSV export

- **WHEN** a user filters, toggles a sortable column header twice, and triggers CSV export under `FakeDownloadPort` (and in SSR)
- **THEN** rows SHALL reconcile by `row_key` in `filter -> sort -> paginate` order, `aria-sort` SHALL transition `"ascending"` to `"descending"`, `FakeDownloadPort` SHALL record RFC 4180 CSV, and SSR export SHALL no-op

### Requirement: Pagination SHALL render bounded page controls with aria-current [REQ-UIDATA-004]

- **Boundary**: `end-user`

`Pagination` SHALL render previous/next controls disabled at page `1` and `total_pages`, mark the active page with `aria-current="page"`, and collapse distant page ranges with ellipsis indicators.

#### Scenario: [EndUser] Pagination disables previous button on page 1 and advances on next click

- **WHEN** `Pagination(page=1, total_pages=10)` renders and the user clicks Next
- **THEN** Previous SHALL be disabled on page `1`, clicking Next SHALL emit page `2`, and page `2` SHALL carry `aria-current="page"`

### Requirement: Stat SHALL display KPI metrics with inverse delta semantics and pure-SVG sparklines [REQ-UIDATA-005]

- **Boundary**: `api`

`Stat` SHALL render a KPI label, value, optional `delta` badge with `inverse=True` inverting positive/negative visual polarity, and an optional pure-SVG `<svg><polyline>` `sparkline` normalized to the numeric series range.

#### Scenario: [API] Stat renders inverse delta polarity and SVG sparkline

- **WHEN** `Stat(label="Latency", value="42 ms", delta=-8.5, inverse=True, sparkline=[60, 50, 42])` renders
- **THEN** the delta badge SHALL expose positive polarity (`data-trend="positive"`) and an `<svg>` containing a `<polyline>` SHALL render

### Requirement: KeyValue SHALL render structured key-value pairs as a definition list [REQ-UIDATA-006]

- **Boundary**: `api`

`KeyValue` SHALL render an ordered mapping or sequence of `(key, value)` pairs inside a semantic `<dl>` (`<dt>`/`<dd>`) with optional per-item copy actions delegating to DI-provided `ClipboardPort` (`CLIPBOARD_PORT_KEY`).

#### Scenario: [API] KeyValue emits dt/dd elements and delegates copy to ClipboardPort

- **WHEN** `KeyValue(items=[("Model", "v2"), ("Seed", 42)], copyable=True)` renders and a copy button is clicked under `FakeClipboardPort`
- **THEN** the `<dl>` SHALL contain `<dt>`/`<dd>` pairs for `"Model"` and `"Seed"` and `FakeClipboardPort.written` SHALL record the copied value

### Requirement: EmptyState and Chip SHALL provide fallback states, removable tags, and three-namespace parity [REQ-UIDATA-007]

- **Boundary**: `end-user`

`EmptyState` SHALL display title, description, icon, and action slots; `Chip` SHALL display label text with an optional dismiss button invoking `on_remove`; all 7 components in `ui-workbench-and-data` SHALL accept `cls`/`cls_*` (`ClassValue`, rejecting `class_name`/`class_*` with `TypeError`) and export across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.

#### Scenario: [EndUser] Clicking Chip dismiss button invokes on_remove and three-namespace cls parity holds

- **WHEN** a user clicks the remove button on `Chip(label="tag-a")` and all 7 components are tested for `cls`/`cls_*`, `class_name` rejection, and three-namespace exports
- **THEN** `on_remove` SHALL be invoked once, `cls`/`cls_*` SHALL append after defaults (`class_name` raising `TypeError`), and every component SHALL satisfy `ui.<Name> is ui.components.<Name>` and `ui.<Name> is not ui.headless.<Name>`
