from typing import Any, TypedDict
from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import button, div, form, h1, li, main, nav, p, span, ul
from webcompy.forms import min_length, required, use_field, use_form
from webcompy.reactive_view import reactive_view
from webcompy.router import Router, RouterContext, RouterLink, RouterView
from webcompy.signal import ReactiveList, Signal, SignalBase, use_computed, use_state
from webcompy.ui import Checkbox, FormField, Input


class TaskItem(TypedDict):
    id: int
    title: str
    done: Signal[bool]


class ToolbarProps(TypedDict):
    remaining: SignalBase[int]


def _seed_tasks() -> list[TaskItem]:
    return [
        TaskItem(id=1, title="Read Getting Started", done=Signal(True)),
        TaskItem(id=2, title="Build TodoApp state", done=Signal(False)),
        TaskItem(id=3, title="Validate new tasks", done=Signal(False)),
    ]


tasks: ReactiveList[TaskItem] = ReactiveList(_seed_tasks())


class TodoItemStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".todo-item": {
            "display": "flex",
            "align-items": "center",
            "gap": "var(--space-2)",
            "padding": "var(--space-2) var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-sm)",
            "background": "var(--color-bg-card)",
            "color": "var(--color-fg)",
            "margin-bottom": "var(--space-2)",
        },
        ".todo-item.done .task-title": {"text-decoration": "line-through", "color": "var(--color-fg-muted)"},
    }


@define_component(cls=TodoItemStyles.root)
def TodoItem(context: ComponentContext[TaskItem]):
    task = context.props
    with reactive_view:
        return li(cls={"todo-item": True, "done": task["done"].value})[
            Checkbox(value=task["done"], aria_label=f"Toggle {task['title']}"),
            span(cls="task-title")[task["title"]],
        ]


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
        ".filters a": {
            "padding": "var(--space-1) var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-sm)",
            "background": "var(--color-bg-card)",
            "color": "var(--color-fg)",
            "text-decoration": "none",
        },
        ".filters a.active": {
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


_TASK_LIST_STYLE = {
    ".task-list": {"list-style": "none", "padding": "0", "margin": "0"},
}


@reactive_view
def _render_task_list(mode: str):
    filtered = use_computed(
        lambda: [
            t
            for t in tasks.value
            if mode == "all" or (mode == "active" and not t["done"].value) or (mode == "done" and t["done"].value)
        ]
    )
    with reactive_view:
        return ul(cls="task-list")[[TodoItem(task, key=task["id"]) for task in filtered.value]]


class TodoAllPageStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {".task-list": {"list-style": "none", "padding": "0", "margin": "0"}}


@define_component(cls=TodoAllPageStyles.root)
def TodoAllPage(_: ComponentContext[RouterContext]):
    return _render_task_list("all")


class TodoActivePageStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {".task-list": {"list-style": "none", "padding": "0", "margin": "0"}}


@define_component(cls=TodoActivePageStyles.root)
def TodoActivePage(_: ComponentContext[RouterContext]):
    return _render_task_list("active")


class TodoDonePageStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {".task-list": {"list-style": "none", "padding": "0", "margin": "0"}}


@define_component(cls=TodoDonePageStyles.root)
def TodoDonePage(_: ComponentContext[RouterContext]):
    return _render_task_list("done")


class TodoNotFoundPageStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".not-found": {"color": "var(--color-fg)"},
        ".not-found a": {"color": "var(--color-link)"},
    }


@define_component(cls=TodoNotFoundPageStyles.root)
def TodoNotFoundPage(_: ComponentContext[RouterContext]):
    return div(cls="not-found")[
        p["View not found."],
        RouterLink(to="/")["Back to all tasks"],
    ]


class TodoAppStyles(_WCStyleSheet):
    root: _WCClassVar[_WCAny] = {
        ".todo-shell": {
            "max-width": "32rem",
            "padding": "var(--space-3)",
            "font-family": "var(--font-sans)",
            "color": "var(--color-fg)",
        },
        ".todo-form": {
            "display": "flex",
            "align-items": "flex-end",
            "gap": "var(--space-2)",
            "margin-bottom": "var(--space-3)",
        },
        ".todo-form button": {
            "padding": "var(--space-2) var(--space-3)",
            "border": "1px solid var(--color-accent)",
            "border-radius": "var(--radius-sm)",
            "background": "var(--color-accent)",
            "color": "var(--color-on-accent)",
            "cursor": "pointer",
        },
    }


@define_component(cls=TodoAppStyles.root)
def TodoApp(_: ComponentContext[None]):
    tasks.value = _seed_tasks()
    title_field = use_field(
        use_state(lambda: ""),
        validators=[required("Enter a task title"), min_length(3, "At least 3 characters")],
        name="title",
    )
    task_form = use_form(title=title_field)
    remaining = use_computed(lambda: sum(1 for t in tasks.value if not t["done"].value))

    def on_submit(values: dict[str, Any]) -> None:
        title = str(values["title"]).strip()
        next_id = max((t["id"] for t in tasks.value), default=0) + 1
        tasks.append(TaskItem(id=next_id, title=title, done=Signal(False)))
        task_form.reset()

    return div(cls="todo-shell")[
        h1["ToDo Tutorial"],
        form(cls="todo-form", on_submit=task_form.submit(on_submit))[
            FormField(field=title_field, label="New task")[
                Input(field=title_field, placeholder="What needs to be done?"),
            ],
            button(type="submit")["Add Task"],
        ],
        TodoToolbar(remaining=remaining)[
            nav(cls="filters")[
                RouterLink(to="/", active_class="active", exact=True)["All"],
                RouterLink(to="/active", active_class="active", exact=True)["Active"],
                RouterLink(to="/done", active_class="active", exact=True)["Done"],
            ]
        ],
        main[RouterView()],
    ]


router = Router(
    {"path": "/", "component": TodoAllPage},
    {"path": "/active", "component": TodoActivePage},
    {"path": "/done", "component": TodoDonePage},
    default=TodoNotFoundPage,
    mode="hash",
)

app = WebComPyApp(root_component=TodoApp, router=router)
app.run()
