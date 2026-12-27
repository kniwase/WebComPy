from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar
from typing import TypedDict

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import button, div, h1, li, span, ul
from webcompy.reactive_view import reactive_view
from webcompy.signal import Signal, SignalBase, use_computed, use_reactive_list, use_state


class TaskItem(TypedDict):
    id: int
    title: str
    done: Signal[bool]


class ToolbarProps(TypedDict):
    remaining: SignalBase[int]


class TodoItemStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".todo-item": {
            "padding": "var(--space-2) var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-sm)",
            "background": "var(--color-bg-card)",
            "color": "var(--color-fg)",
            "margin-bottom": "var(--space-2)",
        },
        ".todo-item.done": {"text-decoration": "line-through", "color": "var(--color-fg-muted)"},
    }


@define_component(cls=TodoItemStyles.root)
def TodoItem(context: ComponentContext[TaskItem]):
    task = context.props
    with reactive_view:
        return li(cls={"todo-item": True, "done": task["done"].value})[span[task["title"]]]


class TodoToolbarStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".toolbar": {
            "display": "flex",
            "justify-content": "space-between",
            "align-items": "center",
            "gap": "var(--space-2)",
            "margin": "var(--space-3) 0",
        },
        ".filters": {"display": "flex", "gap": "var(--space-2)"},
        ".filters button": {
            "padding": "var(--space-1) var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-sm)",
            "background": "var(--color-bg-card)",
            "color": "var(--color-fg)",
            "cursor": "pointer",
        },
        ".filters button.active": {
            "background": "var(--color-accent)",
            "border-color": "var(--color-accent)",
            "color": "var(--color-on-accent)",
            "font-weight": "600",
        },
    }


@define_component(cls=TodoToolbarStyles.root)
def TodoToolbar(context: ComponentContext[ToolbarProps]):
    remaining = context.props["remaining"]
    with reactive_view:
        return div(cls="toolbar")[
            span(cls="remaining")[f"{remaining.value} remaining"],
            context.slots("default", fallback=lambda: None),
        ]


class TodoAppStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".todo-shell": {
            "max-width": "32rem",
            "padding": "var(--space-3)",
            "font-family": "var(--font-sans)",
            "color": "var(--color-fg)",
        },
        ".task-list": {"list-style": "none", "padding": "0", "margin": "0"},
    }


@define_component(cls=TodoAppStyles.root)
def TodoApp(_: ComponentContext[None]):
    tasks = use_reactive_list(
        lambda: [
            TaskItem(id=1, title="Read Getting Started", done=Signal(True)),
            TaskItem(id=2, title="Build TodoApp state", done=Signal(False)),
            TaskItem(id=3, title="Split into components", done=Signal(False)),
        ]
    )
    filter_mode = use_state(lambda: "all")

    remaining = use_computed(lambda: sum(1 for t in tasks.value if not t["done"].value))
    visible_tasks = use_computed(
        lambda: [
            t
            for t in tasks.value
            if filter_mode.value == "all"
            or (filter_mode.value == "active" and not t["done"].value)
            or (filter_mode.value == "done" and t["done"].value)
        ]
    )

    with reactive_view:
        return div(cls="todo-shell")[
            h1["ToDo Tutorial"],
            TodoToolbar(remaining=remaining)[
                div(cls="filters")[
                    button(
                        type="button",
                        cls={"active": filter_mode.value == "all"},
                        on_click=lambda _ev: setattr(filter_mode, "value", "all"),
                    )["All"],
                    button(
                        type="button",
                        cls={"active": filter_mode.value == "active"},
                        on_click=lambda _ev: setattr(filter_mode, "value", "active"),
                    )["Active"],
                    button(
                        type="button",
                        cls={"active": filter_mode.value == "done"},
                        on_click=lambda _ev: setattr(filter_mode, "value", "done"),
                    )["Done"],
                ]
            ],
            ul(cls="task-list")[[TodoItem(task, key=task["id"]) for task in visible_tasks.value]],
        ]


app = WebComPyApp(root_component=TodoApp)
app.run()
