# Proposal: Add Controlled and Manual Mode to DataTable

## Why

`DataTable` currently performs filtering, sorting, and pagination exclusively in memory over all rows. Large local SQLite tables (via `SqliteWorkerConnection`) and remote paginated `QueryContract` endpoints returning `PageResult(rows, total_rows)` cannot connect SQL `WHERE ... ORDER BY ... LIMIT ? OFFSET ?` directly without losing built-in pagination controls, `aria-sort` state, debounced filtering, custom export, or SWR loading/fetching indicators.

## What Changes

- Add controlled and manual-mode props uniformly across headless `DataTable`, themed `DataTable`, and `FlowUI.data_table()`:
  - `manual` (shortcut enabling `manual_pagination`, `manual_sorting`, and `manual_filtering` unless explicitly overridden)
  - `manual_pagination`, `manual_sorting`, `manual_filtering`
  - `total_rows`, `on_page_change`
  - `sort_by`, `sort_direction`, `on_sort_change`
  - `on_filter_change`, `filter_debounce_ms`
  - `on_export`
  - `loading`, `fetching`
- Forward `filter_query` on `FlowUI.data_table()` alongside the new controlled-mode arguments across all three selection overloads (`None`, `"single"`, `"multi"`) with zero type-ignore suppressions.
- Preserve existing uncontrolled in-memory `DataTable` behavior as the default when none of the controlled/manual props are supplied.

## Behavior Boundaries

- `api`: Public prop surface and callback contracts on `DataTable` and `FlowUI.data_table()`, validation of `filter_debounce_ms`, non-slicing pagination with `total_rows`, page-local selection indexing when `manual_pagination=True` and `row_key=None`, controlled `page` / `sort_by` / `sort_direction` delegation, `on_export`, explicit `loading` / `fetching` SWR composition, and strict `ty check` overload parity.
- `end-user`: Separated draft filter input state, debounced filter notifications with cancellation on rapid typing and unmount, echo-back suppression for external filter signals, and atomic filter submission without simultaneous `on_page_change(1)` under manual filtering.

## Known Issues Addressed

None.

## Non-goals

- Virtual scrolling (row windowing) is out of scope; large datasets use external pagination.
- No changes to external scientific data adapters (already implemented) or `JsWidget` / demo explorer pages.
- No new runtime dependencies or changes to `tests/.trace-baseline.json`.
