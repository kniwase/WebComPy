---
title: Flow Step 3 — Forms & Editing
description: Wrap filters and a DataEditor in ui.parameter_form(apply_label="Apply Parameters") so edits stage until applied, coerce edited numbers defensively, warn with ui.when(form.dirty, ...) while dirty, and list passing runs with a keyed ui.each(...).
---

# Flow Step 3 — Forms & Editing

In this step (~15 minutes), you turn the dashboard filters and runs table into staged, editable inputs wrapped in `ui.parameter_form(...)`. Edits to the family select, the minimum-accuracy slider, and the inline `DataEditor` now stage inside the form — nothing downstream updates until you click **Apply Parameters** — and a warning banner tracks unapplied edits.

The live interactive demo and complete source for this step appear at the bottom of the page.

## Hoisting editable runs

Hoist every `use_state` call to the top of `ExperimentStep3App`, including the editable `runs` list copied from the seed data so staged edits never mutate the module-level seed:

```python
from typing import Any

from webcompy.signal import use_computed, use_state

family = use_state(lambda: "All")
runs = use_state(lambda: [dict(row) for row in _SEED_RUNS])
min_accuracy = use_state(lambda: 80)
applied_note = use_state(lambda: "No edits applied yet")
filtered_runs = use_computed(lambda: _filter_runs(runs.value, family.value, min_accuracy.value))
```

## Staging edits with `ui.parameter_form(...)`

Wrap the controls and the `ui.data_editor(...)` in `with ui.parameter_form(on_apply=..., apply_label="Apply Parameters") as form:`. Controls inside the form take a `name=` so their staged values arrive together in the `on_apply` callback; the run id column is read-only (`"editable": False`) while family, accuracy, and latency are editable:

```python
with ui.parameter_form(on_apply=_apply, apply_label="Apply Parameters") as form:
    ui.text("Model family")
    ui.select(name="family", value=family, options=["All", "Vision", "NLP"], aria_label="Model family")
    ui.text("Minimum accuracy (%)")
    ui.slider(name="min_accuracy", value=min_accuracy, min=70, max=95, aria_label="Minimum accuracy")
    ui.data_editor(
        value=runs,
        name="runs",
        columns=[
            {"key": "run", "label": "Run", "editable": False},
            {"key": "family", "label": "Family", "editor_type": "select", "options": ["Vision", "NLP"]},
            {"key": "accuracy", "label": "Accuracy", "editor_type": "number"},
            {"key": "latency_ms", "label": "Latency (ms)", "editor_type": "number"},
        ],
        row_key="run",
    )
```

## Applying staged values defensively

`_apply` receives the staged values as a dict. Coerce edited numbers defensively — the `_format_number` helper converts through `float()` (via `_to_float`, which returns `0.0` on `TypeError`/`ValueError`) before formatting, so text typed into a numeric editor cell cannot break the metrics:

```python
from typing import Any


def _to_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _format_number(value: Any) -> str:
    number = _to_float(value)
    return str(int(number)) if number.is_integer() else str(number)


def _apply(values: dict[str, Any]) -> None:
    applied_family = values.get("family", family.value)
    applied_min = _format_number(values.get("min_accuracy", min_accuracy.value))
    applied_note.value = f"Applied: family={applied_family}, minimum accuracy {applied_min}%"
```

## Warning about unapplied edits with `ui.when(...)`

The form handle exposes a `dirty` signal that is true while staged edits differ from the applied values. Branch on it with `ui.when(form.dirty, ...)` to show a warning alert while dirty and the applied note otherwise:

```python
def _dirty_banner(branch: FlowUI) -> None:
    branch.alert("Unapplied parameter edits — click Apply Parameters to commit.", variant="warning")


def _clean_note(branch: FlowUI) -> None:
    branch.text(applied_note)


ui.when(form.dirty, _dirty_banner, _clean_note)
```

## Listing passing runs with `ui.each(...)`

Render the passing runs as a keyed readout below the tabs. `ui.each(items, render_fn, key=...)` reconciles rows by the `key` callable, so edited runs update in place:

```python
ui.heading("Passing runs", level=2)
ui.each(
    passing_runs,
    lambda branch, row: branch.text(f"{row['run']} ({row['family']}): {_format_number(row['accuracy'])}%"),
    key=lambda row: row["run"],
)
```

## Next steps

- Mount a declarative badge, add routing, and deploy in [Flow Step 4: Custom Components & Deploy](/documents/guides/flow-custom-components-and-deploy), or revisit the tabbed views in [Flow Step 2: Tables & Charts](/documents/guides/flow-tables-and-charts).
- Explore the editor widget in [Data Display & Editor](/documents/ui/data).
