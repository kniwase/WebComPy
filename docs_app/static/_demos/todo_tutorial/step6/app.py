import json
from dataclasses import dataclass
from typing import Any, TypedDict
from typing import Any as _WCAny
from typing import ClassVar as _WCClassVar

from webcompy.aio import AsyncWrapper
from webcompy.ajax import HttpClient
from webcompy.app import WebComPyApp
from webcompy.components import ComponentContext, define_component, use_async_result
from webcompy.css import StyleSheet as _WCStyleSheet
from webcompy.elements import ErrorBoundary, button, div, form, h1, li, main, nav, p, span, ul
from webcompy.forms import min_length, required, use_field, use_form
from webcompy.ports import (
    ByteFetchStream,
    FetchMiddleware,
    FetchNext,
    FetchRequest,
    FetchStream,
    Response,
    add_fetch_middleware,
)
from webcompy.reactive_view import reactive_view
from webcompy.router import Router, RouterContext, RouterLink, RouterView
from webcompy.signal import ReactiveList, Signal, SignalBase, use_computed, use_state
from webcompy.ui import Checkbox, FormField, Input


@dataclass
class Task:
    id: int
    title: str
    done: bool


class TaskItem(TypedDict):
    id: int
    title: str
    done: Signal[bool]


class ToolbarProps(TypedDict):
    remaining: SignalBase[int]


def _json_response(payload: Any, status_code: int = 200, status_text: str = "OK") -> Response:
    return Response(
        text=json.dumps(payload),
        headers={"Content-Type": "application/json"},
        status_code=status_code,
        status_text=status_text,
        ok=status_code < 400,
    )


def create_tasks_api() -> FetchMiddleware:
    store: list[dict[str, Any]] = [
        {"id": 1, "title": "Read Getting Started", "done": True},
        {"id": 2, "title": "Connect to /api/tasks", "done": False},
        {"id": 3, "title": "Prepare for static deploy", "done": False},
    ]

    async def tasks_api(request: FetchRequest, next: FetchNext) -> Response | FetchStream | ByteFetchStream:
        path = request.url.split("?", 1)[0]
        raw_body = request.body.decode("utf-8") if isinstance(request.body, bytes) else (request.body or "{}")
        if path == "/api/tasks" and request.method == "GET":
            return _json_response(store)
        if path == "/api/tasks" and request.method == "POST":
            payload = json.loads(raw_body)
            title = str(payload.get("title", "")).strip()
            if not title:
                return _json_response({"error": "title required"}, 400, "Bad Request")
            created = {"id": max((t["id"] for t in store), default=0) + 1, "title": title, "done": False}
            store.append(created)
            return _json_response(created, 201, "Created")
        if path.startswith("/api/tasks/") and request.method == "PATCH":
            task_id = int(path.rsplit("/", 1)[-1])
            payload = json.loads(raw_body)
            for item in store:
                if item["id"] == task_id:
                    item["done"] = bool(payload.get("done", False))
                    return _json_response(item)
            return _json_response({"error": "not found"}, 404, "Not Found")
        return await next(request)

    return tasks_api


tasks: ReactiveList[TaskItem] = ReactiveList([])


def _to_item(task: Task) -> TaskItem:
    return TaskItem(id=task.id, title=task.title, done=Signal(task.done))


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

    @AsyncWrapper()
    async def persist_done(checked: bool) -> None:
        await HttpClient.patch(f"/api/tasks/{task['id']}", json={"done": checked}, response_type=Task)

    with reactive_view:
        return li(cls={"todo-item": True, "done": task["done"].value})[
            Checkbox(value=task["done"], on_change=persist_done, aria_label=f"Toggle {task['title']}"),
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
        ".status": {"color": "var(--color-fg-muted)", "font-size": "var(--font-size-sm)"},
        ".status.error": {"color": "var(--color-danger)"},
        ".status.error button": {
            "padding": "var(--space-1) var(--space-3)",
            "border": "1px solid var(--color-border)",
            "border-radius": "var(--radius-sm)",
            "background": "var(--color-bg-elevated)",
            "color": "var(--color-fg)",
            "cursor": "pointer",
        },
    }


@define_component(cls=TodoAppStyles.root)
def TodoApp(_: ComponentContext[None]):
    add_fetch_middleware(create_tasks_api())
    tasks.value = []

    async def load_tasks() -> list[Task]:
        loaded = await HttpClient.get("/api/tasks", response_type=list[Task])
        tasks.value = [_to_item(t) for t in loaded]
        return loaded

    load_result = use_async_result(load_tasks)
    title_field = use_field(
        use_state(lambda: ""),
        validators=[required("Enter a task title"), min_length(3, "At least 3 characters")],
        name="title",
    )
    task_form = use_form(title=title_field)
    remaining = use_computed(lambda: sum(1 for t in tasks.value if not t["done"].value))

    async def on_submit(values: dict[str, Any]) -> None:
        created = await HttpClient.post("/api/tasks", json={"title": str(values["title"]).strip()}, response_type=Task)
        tasks.append(_to_item(created))
        task_form.reset()

    with reactive_view() as content:
        if load_result.is_error.value:
            content.set(
                div(cls="status error")[
                    p[f"Failed to load tasks: {load_result.error.value}"],
                    button(type="button", on_click=lambda _ev: load_result.refetch())["Retry"],
                ]
            )
        elif load_result.is_success.value:
            content.set(
                main[
                    ErrorBoundary(
                        children=lambda: RouterView(),
                        fallback=lambda err, reset: div(cls="status error")[
                            p[f"Something went wrong: {err}"],
                            button(type="button", on_click=lambda _ev: reset())["Try again"],
                        ],
                        catch_events=True,
                    )
                ]
            )
        else:
            content.set(p(cls="status")["Loading tasks..."])

    return div(cls="todo-shell")[
        h1["ToDo Tutorial"],
        form(cls="todo-form", on_submit=task_form.submit(on_submit))[
            FormField(field=title_field, label="New task")[
                Input(field=title_field, placeholder="What needs to be done?"),
            ],
            button(type="submit", disabled=task_form.submitting)["Add Task"],
        ],
        TodoToolbar(remaining=remaining)[
            nav(cls="filters")[
                RouterLink(to="/", active_class="active", exact=True)["All"],
                RouterLink(to="/active", active_class="active", exact=True)["Active"],
                RouterLink(to="/done", active_class="active", exact=True)["Done"],
            ]
        ],
        content,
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
