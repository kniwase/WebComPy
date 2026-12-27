import uuid
from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar
from typing import TypedDict

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import (
    DOMEvent,
    DomNodeRef,
    button,
    div,
    h2,
    header,
    input_,
    label,
    li,
    p,
    section,
    slot,
    small,
    span,
    ul,
)
from webcompy.reactive_view import reactive_view
from webcompy.signal import Signal, use_computed, use_reactive_list, use_state


class TaskItem(TypedDict):
    id: str
    title: str
    done: Signal[bool]


class TodoPanelStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".todo-panel": {
            "max-width": "34rem",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-md)",
            "background": "var(--color-bg-card)",
            "color": "var(--color-fg)",
            "overflow": "hidden",
        },
        ".panel-header": {
            "display": "flex",
            "justify-content": "space-between",
            "align-items": "baseline",
            "gap": "var(--space-2)",
            "padding": "var(--space-3)",
            "border-bottom": "1px solid var(--color-border)",
            "background": "var(--color-bg-elevated)",
        },
        ".panel-header h2": {"margin": "0", "font-size": "1.05rem"},
        ".panel-header small": {"color": "var(--color-fg-muted)", "font-size": "var(--font-size-sm)"},
        ".panel-body": {"padding": "var(--space-3)"},
        ".panel-body p": {
            "display": "flex",
            "flex-wrap": "wrap",
            "align-items": "center",
            "gap": "var(--space-2)",
            "margin": "0 0 var(--space-3) 0",
        },
        ".filter-bar": {"display": "flex", "gap": "var(--space-2)", "margin": "0 0 var(--space-3) 0"},
        ".panel-body ul": {"padding": "0", "margin": "0"},
        ".empty-state": {
            "color": "var(--color-fg-muted)",
            "font-size": "var(--font-size-sm)",
            "margin": "var(--space-2) 0 0 0",
        },
        ".filter-btn.active": {
            "background": "var(--color-accent)",
            "color": "var(--color-on-accent)",
            "font-weight": "600",
        },
        "button": {
            "display": "inline-block",
            "text-decoration": "none",
            "padding": "0.35rem 0.75rem",
            "border": "1px solid var(--color-accent)",
            "border-radius": "var(--radius-sm)",
            "transition": "background-color 0.15s ease, color 0.15s ease",
            "background": "var(--color-bg-elevated)",
            "color": "var(--color-fg)",
            "cursor": "pointer",
        },
        "button:hover": {"background": "var(--color-accent)", "color": "var(--color-on-accent)"},
    }

    input: _WCClassVar[_WCAny] = {
        "padding": "0.35rem 0.5rem",
        "border": "1px solid var(--color-border)",
        "border-radius": "var(--radius-sm)",
        "background": "var(--color-bg)",
        "color": "var(--color-fg)",
    }


@define_component(cls=TodoPanelStyles.root)
def TodoPanel(context: ComponentContext[None]):
    return section(cls="todo-panel")[
        header(cls="panel-header")[context.slots("header", fallback=lambda: h2["ToDo List"]),],
        div(cls="panel-body")[context.slots("default"),],
    ]


class ToDoItemStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        "li": {
            "color": "var(--color-fg)",
            "border": "1px solid var(--color-border)",
            "border-left": "6px solid var(--color-accent)",
            "background": "var(--color-bg)",
            "border-radius": "var(--radius-sm)",
            "line-height": "1.5",
            "margin": "var(--space-2) 0",
            "padding": "var(--space-2) var(--space-3)",
            "vertical-align": "middle",
            "list-style-type": "none",
        }
    }


@define_component(cls=ToDoItemStyles.root)
def ToDoItem(context: ComponentContext[TaskItem]):
    item = context.props
    input_ref = DomNodeRef()

    def on_change_state(_: DOMEvent) -> None:
        item["done"].value = input_ref.checked

    with reactive_view:
        return li[
            label[
                input_(
                    type="checkbox",
                    checked=item["done"],
                    on_change=on_change_state,
                    ref=input_ref,
                ),
            ],
            " ",
            span(style={"text_decoration": "line-through" if item["done"].value else None})[item["title"]],
        ]


class TodoAppStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {".todo-demo": {"padding": "var(--space-3)", "color": "var(--color-fg)"}}


@define_component(cls=TodoAppStyles.root)
def TodoApp(_: ComponentContext[None]):
    input_ref = DomNodeRef()
    items = use_reactive_list(
        lambda: [
            TaskItem(id=str(uuid.uuid4()), title="Try WebComPy", done=Signal(False)),
            TaskItem(id=str(uuid.uuid4()), title="Create WebComPy project", done=Signal(False)),
        ]
    )
    filter_mode = use_state(lambda: "all")

    remaining = use_computed(lambda: sum(1 for item in items.value if not item["done"].value))
    filtered = use_computed(
        lambda: [
            item
            for item in items.value
            if filter_mode.value == "all"
            or (filter_mode.value == "active" and not item["done"].value)
            or (filter_mode.value == "done" and item["done"].value)
        ]
    )

    def append_item(_: DOMEvent) -> None:
        title = input_ref.value.strip()
        if title:
            items.append(TaskItem(id=str(uuid.uuid4()), title=title, done=Signal(False)))
        input_ref.value = ""

    def remove_done_items(_: DOMEvent) -> None:
        items.value = [item for item in items.value if not item["done"].value]

    with reactive_view() as filters_view:
        filters_view.set(
            div(cls="filter-bar")[
                button(
                    type="button",
                    cls={"filter-btn": True, "active": filter_mode.value == "all"},
                    on_click=lambda _ev: setattr(filter_mode, "value", "all"),
                )["All"],
                button(
                    type="button",
                    cls={"filter-btn": True, "active": filter_mode.value == "active"},
                    on_click=lambda _ev: setattr(filter_mode, "value", "active"),
                )["Active"],
                button(
                    type="button",
                    cls={"filter-btn": True, "active": filter_mode.value == "done"},
                    on_click=lambda _ev: setattr(filter_mode, "value", "done"),
                )["Done"],
            ]
        )

    with reactive_view() as list_view:
        if not filtered.value:
            list_view.set(p(cls="empty-state")["No matching tasks."])
        else:
            list_view.set(ul[[ToDoItem(item, key=item["id"]) for item in filtered.value]])

    return div(cls="todo-demo")[
        TodoPanel[
            slot("header")[
                h2["ToDo List"],
                small[remaining, " remaining"],
            ],
            p[
                "Title: ",
                input_(ref=input_ref, cls=TodoPanelStyles.input),
                button(type="button", on_click=append_item)["Add ToDo"],
                button(type="button", on_click=remove_done_items)["Remove Done Items"],
            ],
            filters_view,
            list_view,
        ]
    ]


app = WebComPyApp(root_component=TodoApp)
app.run()
