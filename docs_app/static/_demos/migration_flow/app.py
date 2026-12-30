from typing import Any

from webcompy.app import WebComPyApp
from webcompy.flow import FlowUI, define_flow_component
from webcompy.signal import use_computed, use_state

_ROWS: list[dict[str, Any]] = [
    {"id": 1, "name": "Reports", "owner": "Ada"},
    {"id": 2, "name": "Charts", "owner": "Grace"},
    {"id": 3, "name": "Alerts", "owner": "Linus"},
]


@define_flow_component()
def MigrationFlowApp(ui: FlowUI) -> None:
    name = use_state(lambda: "Ada")
    budget = use_state(lambda: 50)
    show_details = use_state(lambda: True)
    threshold = use_state(lambda: 20)
    applied = use_state(lambda: "Not applied yet")
    watchlist = use_state(lambda: ["Reports", "Charts", "Alerts"])

    greeting = use_computed(lambda: f"Hello, {name.value}! Budget: {budget.value}%")

    ui.heading("Flow UI Explorer", level=1)
    ui.text("A Streamlit-style script built with fine-grained signals.")
    ui.text(greeting)

    with ui.columns(2):
        ui.metric("Budget", budget)
        ui.metric("Threshold (applied)", threshold)

    ui.text("Name")
    ui.text_input(value=name, placeholder="Your name", aria_label="Your name")

    ui.text("Budget (%)")
    ui.slider(value=budget, min=0, max=100, aria_label="Budget")

    ui.toggle(value=show_details, label="Show details")

    def _show_details(branch: FlowUI) -> None:
        branch.text("Details are visible.")

    def _hide_details(branch: FlowUI) -> None:
        branch.text("Details are hidden.")

    ui.when(show_details, _show_details, _hide_details)

    ui.heading("Watchlist", level=2)
    ui.each(watchlist, lambda branch, item: branch.text(item), key=lambda item: item)

    def _apply(values: dict[str, Any]) -> None:
        applied.value = f"Applied threshold: {values['threshold']}%"

    with ui.parameter_form(on_apply=_apply) as form:
        ui.text("Threshold (%)")
        ui.slider(name="threshold", value=threshold, min=0, max=100, aria_label="Threshold")

    ui.text(use_computed(lambda: f"Dirty: {form.dirty.value}"))
    ui.text(applied)

    ui.heading("Tasks", level=2)
    selected = ui.data_table(_ROWS, selection="single", row_key="id")
    if selected is not None:
        ui.text(use_computed(lambda: f"Selected task: {selected.value}"))


app = WebComPyApp(root_component=MigrationFlowApp)
app.run()
