from typing import Any

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.elements import span
from webcompy.flow import FlowUI, define_flow_component
from webcompy.signal import use_computed, use_state


@define_component()
def StatusChip(context: ComponentContext[dict[str, Any]]) -> Any:
    active = context.props["active"]
    return span(
        cls={"status-chip": True, "is-active": active},
        style={
            "display": "inline-block",
            "padding": "0.125rem 0.625rem",
            "border-radius": "999px",
            "background": "var(--color-bg-elevated)",
            "color": use_computed(lambda: "var(--color-fg)" if active.value else "var(--color-fg-muted)"),
            "border": use_computed(
                lambda: "1px solid var(--color-success)" if active.value else "1px solid var(--color-border)"
            ),
        },
    )[context.props["label"]]


@define_flow_component()
def FlowQuickDemo(ui: FlowUI) -> None:
    name = use_state(lambda: "Ada")
    priority = use_state(lambda: 3)
    show_details = use_state(lambda: True)
    items = use_state(lambda: ["Design", "Build", "Ship"])

    summary = use_computed(lambda: f"Project: {name.value} (P{priority.value})")
    status_label = use_computed(lambda: "Active" if show_details.value else "Paused")

    def _show_details(branch: FlowUI) -> None:
        branch.text("Details are visible.")

    def _hide_details(branch: FlowUI) -> None:
        branch.text("Details are hidden.")

    ui.heading("Flow UI Quick Demo", level=1)
    ui.mount(StatusChip(label=status_label, active=show_details))
    ui.text(summary)

    with ui.columns(2):
        with ui.card():
            ui.text("Project name")
            ui.text_input(value=name, placeholder="Project name", aria_label="Project name")
            ui.text("Priority (1-5)")
            ui.slider(value=priority, min=1, max=5, aria_label="Priority")
        with ui.card():
            ui.toggle(value=show_details, label="Show details")
            ui.when(show_details, _show_details, _hide_details)
            ui.heading("Checklist", level=2)
            ui.each(items, lambda branch, item: branch.text(item), key=lambda item: item)


app = WebComPyApp(root_component=FlowQuickDemo)
app.run()
