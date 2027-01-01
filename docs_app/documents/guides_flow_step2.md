---
title: Flow Step 2 — Tables & Charts
description: Add ui.tabs([...]) with top-level RunsTableTab and ChartsTab flow components receiving hoisted signals via ComponentContext props, a selectable DataTable, and native SVG line_chart and bar_chart bound to Signal data.
---

# Flow Step 2 — Tables & Charts

In this step (~10 minutes), you add tabbed detail views to the Experiment Metrics Dashboard: a selectable runs table and two native SVG charts, switched with `ui.tabs([...])`. The filter signals and computeds stay hoisted in `ExperimentStep2App`, and each tab is a top-level Flow component that receives those signals through `ComponentContext` props — no state is created inside tab callbacks.

The live interactive demo and complete source for this step appear at the bottom of the page.

## Defining top-level tab components

Define each tab as its own top-level `@define_flow_component()` function taking `(ui, context)`. Read the shared signals and callbacks from `context.props` so the tab bodies stay declarative about their inputs and create no new state:

```python
from typing import Any

from webcompy.components import ComponentContext
from webcompy.flow import FlowUI, define_flow_component


@define_flow_component()
def RunsTableTab(ui: FlowUI, context: ComponentContext[dict[str, Any]]) -> None:
    filtered_runs = context.props["filtered_runs"]
    selected_summary = context.props["selected_summary"]
    on_selection_change = context.props["on_selection_change"]
    ui.data_table(
        filtered_runs,
        selection="single",
        row_key="run",
        filterable=True,
        sortable=True,
        on_selection_change=on_selection_change,
    )
    ui.text(selected_summary)


@define_flow_component()
def ChartsTab(ui: FlowUI, context: ComponentContext[dict[str, Any]]) -> None:
    filtered_runs = context.props["filtered_runs"]
    ui.line_chart(
        data=filtered_runs,
        x="run",
        y="accuracy",
        title="Accuracy by run",
        aria_label="Accuracy by run",
        legend=False,
    )
    ui.bar_chart(
        data=filtered_runs,
        x="run",
        y="latency_ms",
        title="Latency (ms) by run",
        aria_label="Latency by run",
        legend=False,
    )
```

`ui.data_table` takes the `filtered_runs` computed directly, with `selection="single"` and `row_key="run"` identifying the selected row by its run id.

## Switching tabs with `ui.tabs([...])`

`ui.tabs([...])` is a regular method taking a list of tab item dicts (each with `key`, `label`, and a `content` callable) — it is not a context manager. Each `content` lambda mounts the matching top-level tab component with the hoisted signals passed as props:

```python
ui.tabs(
    [
        {
            "key": "table",
            "label": "Runs Table",
            "content": lambda: RunsTableTab(
                {
                    "filtered_runs": filtered_runs,
                    "selected_summary": selected_summary,
                    "on_selection_change": _on_selection_change,
                }
            ),
        },
        {
            "key": "charts",
            "label": "Charts",
            "content": lambda: ChartsTab({"filtered_runs": filtered_runs}),
        },
    ]
)
```

Because the props are the very signals hoisted at the top of `ExperimentStep2App`, switching filters updates the table and both charts in place whichever tab is active.

## Normalizing table selection

With `selection="single"`, `on_selection_change` receives the selected row keys. Normalize that value into the single `selected_run` signal hoisted in the parent builder, tolerating list, tuple, and set payloads:

```python
from typing import Any

from webcompy.signal import Signal, use_computed, use_state

selected_run: Signal[Any] = use_state(lambda: None)
selected_summary = use_computed(
    lambda: "Selected run: none" if selected_run.value is None else f"Selected run: {selected_run.value}"
)


def _on_selection_change(keys: Any) -> None:
    if isinstance(keys, (list, tuple, set, frozenset)):
        key_list = list(keys)
        selected_run.value = key_list[0] if key_list else None
    else:
        selected_run.value = keys
```

The `selected_summary` computed then renders under the table via `ui.text(selected_summary)` inside `RunsTableTab`.

## Charting Signal data with native SVG charts

`ui.line_chart` and `ui.bar_chart` accept Signal (or `Computed`) data directly through `data=`, along with `x` and `y` column keys, a `title`, an `aria_label`, and `legend=False` to hide the legend for single-series plots. Both charts re-render automatically when `filtered_runs` changes, with no data conversion in the tab body.

## Next steps

- Stage edits in a parameter form in [Flow Step 3: Forms & Editing](/documents/guides/flow-forms-and-editing), or revisit the layout from [Flow Step 1: Layout & Metrics](/documents/guides/flow-layout-and-metrics).
- Explore the chart widgets in [Charts & Science](/documents/ui/charts-and-science).
