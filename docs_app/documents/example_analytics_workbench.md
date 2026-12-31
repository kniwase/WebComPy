---
title: Analytics Workbench
description: Offline KPI workbench with staged ParameterForm filters, reactive Stat cards and charts, and inline DataEditor editing.
---

# Analytics Workbench

This example combines a `Grid` of `Stat` KPI cards, a staged `ParameterForm` filter panel, reactive `LineChart` and `BarChart` views, and an inline `DataEditor` over realistic offline orders. Editing a row updates every KPI and chart immediately, while filter edits stay staged until you press Apply.

## What this demonstrates

- **Reactive KPIs from filtered, edited rows**: `Grid` lays out four themed `Stat` cards (Total Revenue, Avg Order Value, Active Rows, High-Value Orders). Each card receives `value`, `delta`, and `sparkline` computed signals derived from the committed filters and the current `DataEditor` rows (with a fixed `delta_label`), so amount edits, Active toggles, and added or deleted rows recalculate instantly.
- **Staged Apply/Reset filtering**: `ParameterForm` binds `Pills` (`selection_mode="multi"`, `clearable=True`), a `Slider`, and a `DateRangeInput` to controller drafts. A dirty indicator reads `controller.dirty`; only Apply commits drafts to the filter signals, while Reset restores the drafts from the committed values.
- **Charts that follow the same pipeline**: Revenue-by-date (`LineChart`) and revenue-by-region (`BarChart`) aggregate the active filtered rows into computed signals passed as chart `data`, and sit side by side in a responsive `Grid` inside `Card` sections.
- **Inline editing without feedback loops**: `DataEditor` uses `num_rows="dynamic"` with `EditorColumnConfig` columns for date (`text`), region (`select`), product (`text`), amount (`number`), and active (`bool`). The `on_change` handler only writes back when the incoming rows differ from the bound signal, matching the guard used by the shared DataEditor examples.
- **Fully offline and theme-token based**: All seed orders live in component state with no network calls and no module-level mutable state. Layout uses `webcompy.css.StyleSheet` theme tokens and media queries so the demo fits narrow iframes in light and dark themes.

## Key mechanisms and how to adapt

1. **Swap the seed data**: Replace the rows held by the `use_state` signal with your own orders; keep the same keys (`date`, `region`, `product`, `amount`, `active`) so the filter, KPI, and chart aggregations keep working. New rows use the column `default_value` entries, so choose defaults that represent a valid order.
2. **Retune KPIs and thresholds**: The high-value cut-off ($200), the first-half versus second-half delta split, and the per-date sparkline aggregation are small local helpers inside the component. Change them to match your reporting definitions, and keep revenue counting active rows only if that is your business rule.
3. **Add or rename filters**: Register committed signals in the `ParameterForm` `fields` mapping, then bind new controls to `controller.drafts` in the builder. Committed filters are the only filter inputs the KPI and chart computations read, which is what makes Apply-gating work.
4. **Restyle**: Adjust the `StyleSheet` classes (`aw-kpi-grid`, `aw-charts-grid`, `aw-filter-grid`) or pass `cls` props to `Grid`, `Card`, and `Stat` parts. Keep token-based colors (`--color-fg`, `--color-border`, `--color-bg-card`) to preserve contrast in both themes.

## Next steps

- Explore table and editor patterns in [Data components](/documents/ui/data).
- See chart variants and science views in [Charts and science](/documents/ui/charts-and-science).
- Compare staged and field-bound controls in [Inputs](/documents/ui/inputs).
- Follow a live-updating counterpart in [Streaming chat](/documents/examples/streaming-chat).
- Look up exact props in the [UI API reference](/documents/api/ui).
