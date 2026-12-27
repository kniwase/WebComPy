# Proposal: Workbench Overlays and Data Exploration Components

## Why

Data-driven WebComPy applications need structured data display (`DataTable`, `Pagination`, `Stat`, `KeyValue`, `EmptyState`, `Chip`), resizable multi-pane workspaces (`SplitPane`), and contextual overlays (`Tooltip`, `Popover`). With `webcompy.data` consolidated into core `webcompy`, `DataTable` can accept `webcompy.data.QueryResult[R]` natively (reading its reactive `data`, `error`, `is_loading`, `is_fetching`, `is_stale`, and `refetch()` interface) alongside standard Python mappings, dataclasses, and `.to_dict()` objects without extra adapter boilerplate.

## What Changes

- **Overlay additions & shared anchor helper**: Extract a shared trigger-anchoring helper (`placement` `top`/`bottom`/`left`/`right`, `align` `start`/`end`) used by `Dropdown`, `Tooltip`, and `Popover`, and add three-namespace `Tooltip` and `Popover` components (`webcompy.ui.headless`, `webcompy.ui.components`, `webcompy.ui`) inheriting `Teleport(to="body")`, `Transition`, hydration-stable IDs (omitting dangling `aria-describedby`/`aria-controls` while unmounted), capture-phase outside-click/scroll/resize cleanup (verified at `tier-2` for phase ordering), `positioning="anchor"|"none"`, and `data-state="open"|"closed"`.
- **Workbench layout**: Add `SplitPane` for keyboard- and pointer-resizable two-pane horizontal/vertical layouts.
- **Data display & KPI components (three-namespace headless + themed pairs using `TypedDict` props and `cls`/`cls_*`)**:
  - `DataTable` (`ColumnConfig`, `Mapping`/`@dataclass`/`.to_dict()` duck-typing, direct `webcompy.data.QueryResult[R]` reactive state rendering with `AsyncSchedulerPort`-scheduled `refetch()`, `row_key` reconciliation, filter→sort→paginate pipeline, selection reset on filter/paginate, and `DownloadPort`-backed RFC 4180 CSV export with `mime_type="text/csv;charset=utf-8"`) and `Pagination`.
  - `Stat` (KPI readout, `delta` with `inverse` and `delta=0` neutral semantics, pure-SVG `sparkline` guarded against empty/constant series).
  - `KeyValue` (`AsyncSchedulerPort`-scheduled `ClipboardPort` copy actions with `str()` coercion), `EmptyState`, and `Chip`.

## Behavior Boundaries Affected

- `api`: Adds `Tooltip`, `Popover`, `SplitPane`, `DataTable`, `ColumnConfig`, `Pagination`, `Stat`, `KeyValue`, `EmptyState`, and `Chip` across `webcompy.ui.headless`, `webcompy.ui.components`, and `webcompy.ui`.
- `end-user`: Provides sortable/filterable/exportable tables, keyboard-resizable split panes, accessible tooltips/popovers, and removable chips.
- `contract`: Integrates `DataTable` with `webcompy.data.QueryResult[R]` (`data`, `error`, `state`, `is_loading`, `is_fetching`, `is_stale`, `refetch()`), `DownloadPort` CSV export, `ClipboardPort` copy actions via `AsyncSchedulerPort`, and `ui-overlay` lifecycle invariants.

## Non-goals

- Virtualized million-row canvas grids or server-side pivot-table engines.
- Scientific plots, MathML rendering, or JSON tree viewers (covered by `feat-ui-science-and-rich-views`).
- CSV formula-injection prefix rewriting (preserving raw numeric values such as `-42` per RFC 4180 for scientific tools).
