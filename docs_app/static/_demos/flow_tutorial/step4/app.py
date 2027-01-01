from typing import Any

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.elements import span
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


def _format_number(value: Any) -> str:
    number = _to_float(value)
    return str(int(number)) if number.is_integer() else str(number)


def _filter_runs(rows: Any, family: Any, min_accuracy: Any) -> list[dict[str, Any]]:
    threshold = _to_float(min_accuracy)
    filtered: list[dict[str, Any]] = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        if family != "All" and row.get("family") != family:
            continue
        if _to_float(row.get("accuracy")) >= threshold:
            filtered.append(dict(row))
    return filtered


@define_component()
def RunHealthBadge(context: ComponentContext[dict[str, Any]]) -> Any:
    healthy = context.props["healthy"]
    return span(
        cls={"run-health-badge": True, "is-healthy": healthy},
        style={
            "display": "inline-block",
            "padding": "0.125rem 0.625rem",
            "border-radius": "999px",
            "background": "var(--color-bg-elevated)",
            "color": "var(--color-fg)",
            "border": use_computed(
                lambda: "1px solid var(--color-success)" if healthy.value else "1px solid var(--color-warning)"
            ),
            "box-shadow": "inset 0 0 0 1px var(--color-border)",
        },
    )[context.props["label"]]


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
def ExperimentStep4App(ui: FlowUI) -> None:
    family = use_state(lambda: "All")
    runs = use_state(lambda: [dict(row) for row in _SEED_RUNS])
    min_accuracy = use_state(lambda: 80)
    applied_note = use_state(lambda: "No edits applied yet")
    selected_run: Signal[Any] = use_state(lambda: None)

    filtered_runs = use_computed(lambda: _filter_runs(runs.value, family.value, min_accuracy.value))
    passing_runs = filtered_runs
    run_count = use_computed(lambda: str(len(filtered_runs.value)))

    def _avg_accuracy_value(rows: list[dict[str, Any]]) -> float:
        if not rows:
            return 0.0
        return sum(_to_float(row.get("accuracy")) for row in rows) / len(rows)

    def _avg_accuracy() -> str:
        rows = filtered_runs.value
        if not rows:
            return "—"
        return f"{_avg_accuracy_value(rows):.1f}%"

    def _best_accuracy() -> str:
        rows = filtered_runs.value
        if not rows:
            return "—"
        return f"{max(_to_float(row.get('accuracy')) for row in rows):.0f}%"

    def _is_healthy_value() -> bool:
        rows = filtered_runs.value
        return _avg_accuracy_value(rows) >= _to_float(min_accuracy.value) and len(rows) > 0

    avg_accuracy = use_computed(_avg_accuracy)
    best_accuracy = use_computed(_best_accuracy)
    is_healthy = use_computed(_is_healthy_value)
    health_label = use_computed(lambda: "Target met" if is_healthy.value else "Below target")
    selected_summary = use_computed(
        lambda: "Selected run: none" if selected_run.value is None else f"Selected run: {selected_run.value}"
    )

    def _on_selection_change(keys: Any) -> None:
        if isinstance(keys, (list, tuple, set, frozenset)):
            key_list = list(keys)
            selected_run.value = key_list[0] if key_list else None
        else:
            selected_run.value = keys

    def _apply(values: dict[str, Any]) -> None:
        applied_family = values.get("family", family.value)
        applied_min = _format_number(values.get("min_accuracy", min_accuracy.value))
        applied_note.value = f"Applied: family={applied_family}, minimum accuracy {applied_min}%"

    ui.heading("Experiment Metrics Dashboard", level=1)
    ui.mount(RunHealthBadge(label=health_label, healthy=is_healthy))
    ui.text("Stage filter and run edits, then apply them to update every metric, table, and chart.")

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

    def _dirty_banner(branch: FlowUI) -> None:
        branch.alert("Unapplied parameter edits — click Apply Parameters to commit.", variant="warning")

    def _clean_note(branch: FlowUI) -> None:
        branch.text(applied_note)

    ui.when(form.dirty, _dirty_banner, _clean_note)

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

    ui.heading("Passing runs", level=2)
    ui.each(
        passing_runs,
        lambda branch, row: branch.text(f"{row['run']} ({row['family']}): {_format_number(row['accuracy'])}%"),
        key=lambda row: row["run"],
    )


app = WebComPyApp(root_component=ExperimentStep4App)
app.run()
