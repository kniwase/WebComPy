from typing import Any

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext
from webcompy.flow import FlowUI, define_flow_component
from webcompy.signal import Signal, use_computed, use_state

_SEED_RUNS: list[dict[str, Any]] = [
    {"run": "run-01", "family": "Vision", "accuracy": 82, "latency_ms": 48},
    {"run": "run-02", "family": "Vision", "accuracy": 91, "latency_ms": 62},
    {"run": "run-03", "family": "Vision", "accuracy": 76, "latency_ms": 35},
    {"run": "run-04", "family": "NLP", "accuracy": 88, "latency_ms": 54},
    {"run": "run-05", "family": "NLP", "accuracy": 94, "latency_ms": 71},
    {"run": "run-06", "family": "NLP", "accuracy": 79, "latency_ms": 41},
]


def _to_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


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


@define_flow_component()
def ExperimentStep2App(ui: FlowUI) -> None:
    family = use_state(lambda: "All")
    min_accuracy = use_state(lambda: 80)
    selected_run: Signal[Any] = use_state(lambda: None)

    def _filtered_runs() -> list[dict[str, Any]]:
        threshold = _to_float(min_accuracy.value)
        return [
            dict(row)
            for row in _SEED_RUNS
            if (family.value == "All" or row["family"] == family.value) and _to_float(row["accuracy"]) >= threshold
        ]

    filtered_runs = use_computed(_filtered_runs)
    run_count = use_computed(lambda: str(len(filtered_runs.value)))

    def _avg_accuracy() -> str:
        rows = filtered_runs.value
        if not rows:
            return "—"
        return f"{sum(_to_float(row['accuracy']) for row in rows) / len(rows):.1f}%"

    def _best_accuracy() -> str:
        rows = filtered_runs.value
        if not rows:
            return "—"
        return f"{max(_to_float(row['accuracy']) for row in rows):.0f}%"

    avg_accuracy = use_computed(_avg_accuracy)
    best_accuracy = use_computed(_best_accuracy)
    min_accuracy_label = use_computed(lambda: f"Minimum accuracy: {min_accuracy.value}%")
    selected_summary = use_computed(
        lambda: "Selected run: none" if selected_run.value is None else f"Selected run: {selected_run.value}"
    )

    def _on_selection_change(keys: Any) -> None:
        if isinstance(keys, (list, tuple, set, frozenset)):
            key_list = list(keys)
            selected_run.value = key_list[0] if key_list else None
        else:
            selected_run.value = keys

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


app = WebComPyApp(root_component=ExperimentStep2App)
app.run()
