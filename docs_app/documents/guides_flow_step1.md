---
title: Flow Step 1 — Layout & Metrics
description: Define ExperimentStep1App with @define_flow_component(), hoist family and min_accuracy signals, derive filtered runs and KPIs with use_computed, and lay out select/slider filters and stat cards with columns.
---

# Flow Step 1 — Layout & Metrics

In this first Flow UI step (~10 minutes), you build the Experiment Metrics Dashboard shell: a `@define_flow_component()` builder with signal-bound family and minimum-accuracy filters, derived filtered runs, and headline KPI stats arranged in columns and cards. There are no tabs, tables, or charts yet — the goal is to prove that hoisted signals and derived computeds drive a top-to-bottom imperative layout cleanly.

The live interactive demo and complete source for this step appear at the bottom of the page.

## Defining the Flow component and hoisting signals

A Flow component is an ordinary function decorated with `@define_flow_component()` that receives a `FlowUI` facade as its only argument. Hoist every `use_state` call to the top of the builder, before any layout code, so each signal exists before the controls that bind to it:

```python
from typing import Any

from webcompy.flow import FlowUI, define_flow_component
from webcompy.signal import use_state


@define_flow_component()
def ExperimentStep1App(ui: FlowUI) -> None:
    family = use_state(lambda: "All")
    min_accuracy = use_state(lambda: 80)
```

Each signal is created with a factory callable (`lambda: ...`). The controls below bind to the signals themselves, so changing a control updates the signal and every computed that reads it.

## Deriving filtered runs and KPIs with `use_computed()`

Derive the filtered run list and the KPI values with `use_computed()`. The filter compares each seeded run's family and accuracy against the hoisted signals, coercing numbers defensively through a small `_to_float` helper that returns `0.0` for non-numeric values:

```python
from webcompy.signal import use_computed


def _to_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _filtered_runs() -> list[dict[str, Any]]:
    threshold = _to_float(min_accuracy.value)
    return [
        dict(row)
        for row in _SEED_RUNS
        if (family.value == "All" or row["family"] == family.value) and _to_float(row["accuracy"]) >= threshold
    ]


filtered_runs = use_computed(_filtered_runs)
run_count = use_computed(lambda: str(len(filtered_runs.value)))
avg_accuracy = use_computed(_avg_accuracy)
best_accuracy = use_computed(_best_accuracy)
```

`_avg_accuracy` and `_best_accuracy` read `filtered_runs.value`, return an em dash when no runs match, and otherwise format the mean and maximum accuracy. Because `use_computed` tracks every signal read during execution, the KPIs update automatically when either filter changes.

## Laying out filters with columns and cards

Lay out the heading, filter cards, and KPI stats top-to-bottom. `ui.columns(n)` and `ui.card()` are context managers; `ui.select` and `ui.slider` take the hoisted signal directly as `value=`:

```python
ui.heading("Experiment Metrics Dashboard", level=1)
ui.text("Filter experiment runs by model family and accuracy, then compare the headline metrics.")

with ui.columns(2):
    with ui.card():
        ui.text("Model family")
        ui.select(value=family, options=["All", "Vision", "NLP"], aria_label="Model family")
    with ui.card():
        ui.text(min_accuracy_label)
        ui.slider(value=min_accuracy, min=70, max=95, aria_label="Minimum accuracy")

with ui.columns(3):
    ui.stat("Matching runs", run_count)
    ui.stat("Mean accuracy", avg_accuracy)
    ui.stat("Top accuracy", best_accuracy)
```

`ui.stat(label, value)` accepts a `Computed` directly, so the three KPIs re-render in place whenever the filtered runs change — no builder rerun and no reload.

## Next steps

- Add the tabbed table and charts in [Flow Step 2: Tables & Charts](/documents/guides/flow-tables-and-charts).
- Review the builder model in [Flow UI](/documents/basic/flow-ui) and the exact signatures in the [Flow UI API](/documents/api/flow).
