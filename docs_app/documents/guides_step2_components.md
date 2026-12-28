---
title: Step 2 — Components
description: Extract TodoItem and TodoToolbar into reusable @define_component() components using props, subscript slots, webcompy.elements, and reactive_view.
---

# Step 2 — Components

In Step 2 (~10 minutes), you split the monolithic `TodoApp` from Step 1 into focused UI building blocks: `TodoItem` for a single task row and `TodoToolbar` for the remaining count plus customizable filter controls.

The live interactive demo and complete source for this step appear at the bottom of the page.

## Defining multi-word components with `@define_component()`

Call `@define_component()` with parentheses so WebComPy derives the Light DOM custom element tag from the PascalCase function name (`TodoItem` becomes `<todo-item>`, `TodoToolbar` becomes `<todo-toolbar>`, and `TodoApp` becomes `<todo-app>`):

```python
from webcompy.components import ComponentContext, define_component
from webcompy.elements import li, span
from webcompy.reactive_view import reactive_view


@define_component()
def TodoItem(context: ComponentContext[TaskItem]):
    task = context.props
    with reactive_view:
        return li(cls={"todo-item": True, "done": task["done"].value})[span[task["title"]]]
```

Moving `.todo-item` rules into a `webcompy.css` `StyleSheet` applied via `@define_component(cls=...)` keeps item styling encapsulated alongside its markup.

## Passing props and default slots into `TodoToolbar`

`TodoToolbar` receives a `remaining` signal in `context.props` and renders custom filter controls passed through its `"default"` slot via `context.slots("default", fallback=lambda: None)`:

```python
from typing import TypedDict

from webcompy.elements import div, span
from webcompy.signal import SignalBase


class ToolbarProps(TypedDict):
    remaining: SignalBase[int]


@define_component()
def TodoToolbar(context: ComponentContext[ToolbarProps]):
    remaining = context.props["remaining"]
    with reactive_view:
        return div(cls="toolbar")[
            span(cls="remaining")[f"{remaining.value} remaining"],
            context.slots("default", fallback=lambda: None),
        ]
```

In `TodoApp`, pass props as keyword arguments and place the filter button strip directly inside `[...]` as the default slot, and pass `key=task["id"]` when rendering `TodoItem` in a list comprehension:

```python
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
```

Keeping the navigation region as a slot prepares `TodoToolbar` for Step 3, where those buttons become router links without rewriting `TodoToolbar` itself.

## Next steps

- Replace local filter buttons with client-side routes in [Step 3: Navigation](/documents/guides/todo-navigation).
- Learn more about component tag derivation, props, `slot()` projection, and host `cls` styling in [Components](/documents/basic/components).
