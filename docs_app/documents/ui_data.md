---
title: Data Display & Editor
description: Display, edit, and summarize data with DataTable, DataEditor, Stat, KeyValue, JsonViewer, StatusBox, and EmptyState.
---

# Data Display & Editor

Data components from `webcompy.ui` render tabular data, edit rows inline, summarize metrics, and show structured values and empty states. Each ships as a headless behavior core with a token-themed skin of the same name.

## Component overview

| Component | Purpose | Key props |
|---|---|---|
| `DataTable` | Filterable, sortable, selectable, paginated table (in-memory or controlled/manual) | `data`, `columns`, `row_key`, `max_rows`, `manual`, `total_rows`, `page_size`, `on_page_change`, `on_sort_change`, `on_filter_change`, `filter_debounce_ms`, `on_export`, `loading`, `fetching`, `on_selection_change` |
| `DataEditor` | Inline editable grid with dynamic rows and diff reporting | `value`, `columns`, `max_rows`, `num_rows`, `on_change`, `on_diff` |
| `Stat` | KPI card with delta badge and sparkline | `label`, `value`, `delta`, `delta_label`, `inverse`, `sparkline` |
| `KeyValue` | Definition-list pairs, optionally copyable | `items`, `copyable`, `layout` |
| `JsonViewer` | Collapsible JSON tree with copy support | `data`, `expand_depth`, `copyable`, `root_name` |
| `StatusBox` | Collapsible multi-step status region | `label`, `state`, `steps`, `expanded`, `on_toggle`, slot: `default` |
| `EmptyState` | Placeholder for empty collections with an action area | `title`, `description`, slots: `icon`, `action` |

## Live example

Interact with the live `DataTable`, `DataEditor`, `Stat`, `KeyValue`, `JsonViewer`, `StatusBox`, and `EmptyState` examples below. Sort and filter the table, select rows, edit cells and add or delete editor rows, switch the statusbox state, and clear the sample rows to see the empty state.

## Notes & caveats

- `DataTable` structural props (`filterable`, `sortable`, `selectable`, and the presence of `page_size`) are read once at setup; toggling them after mount does not add or remove the toolbar, sort buttons, checkboxes, or footer pagination. Selection resets when the filter query or page changes.
- `DataTable` and `DataEditor` accept pandas or polars `DataFrame` objects, PyArrow `Table`/`RecordBatch` objects, `ArrowTableBytes`, non-empty columnar mappings, and 1D/2D NumPy `ndarray` objects directly without extra dependencies. Zero-row schemas keep their column headers (including header-only CSV export in `DataTable`, dynamic row addition in `DataEditor`, and static `reset_token` resets), and `max_rows` defaults to `None` (no implicit truncation).
- `DataTable` supports both in-memory exploration and controlled/manual mode for large SQLite or remote paginated queries. Set `manual=True` (or override `manual_pagination`, `manual_sorting`, and `manual_filtering` individually), pass `total_rows` and `on_page_change` for pagination without slicing, `sort_by`/`sort_direction`/`on_sort_change` for sorting, `filter_query`/`on_filter_change`/`filter_debounce_ms` for debounced filtering, and `on_export` to replace the built-in CSV download. When `manual_filtering=True` and `on_filter_change` is provided, only `on_filter_change` fires so your handler can update the query and reset to page 1 in a single request. Pair `use_query(..., keep_previous_data=True)` with explicit `loading` and `fetching` flags when rows and `total_rows` arrive separately; `fetching=True` with `loading=False` keeps existing rows visible while showing the `Updating…` indicator.
- When `manual_pagination=True` and `row_key` is omitted, row indices are page-local (0-based), so selection resolves rows on the current page. Supply a stable `row_key` for production tables.
- `DataEditor` writes staged edits back to a writable bound signal and reports fresh `list[dict[str, Any]]` copies through `on_change`; `on_diff` receives an `added`/`edited`/`deleted` payload. Columns use `editor_type` values `text`, `number`, `bool`, and `select` — `select` columns require a non-empty `options` list.
- `Stat` colors the delta by polarity and `inverse=True` flips that meaning, which suits metrics where a decrease is good news. A zero delta is neutral.
- `StatusBox` accepts `state` values `running`, `complete`, and `error`, and auto-expands or collapses on state transitions until the user toggles it manually.
- `EmptyState` renders its `title`/`description` props as fallbacks; supplied slots override them, and the `action` slot is where a recovery button belongs.

## Next steps

- Navigate pages and hierarchies in [Navigation](/documents/ui/navigation).
- Explore form controls in [Inputs](/documents/ui/inputs).
- Visualize data in [Charts & Science](/documents/ui/charts-and-science).
- Inspect `data-state` contracts and styling hooks in the [UI Headless Contract](/documents/advanced/ui-headless-contract).
- Full API: [UI & Theme API](/documents/api/ui).
