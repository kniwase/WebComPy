---
title: Flow UI
description: Build interactive apps top-to-bottom with webcompy.flow (FlowUI and @define_flow_component()), reactive inputs, layouts, staged parameter forms, control flow, and component interop.
---

# Flow UI

`webcompy.flow` is an imperative, top-to-bottom authoring style: a builder receives a `FlowUI` facade (`ui`) and emits content in call order. It is not a separate runtime — Flow compiles onto the same reactive core (`Signal`, `ComponentGenerator`, `Router`, `webcompy.ui`) as declarative `webcompy.elements` trees with `reactive_view`. Pick Flow for ordered widgets/inputs/branches; pick declarative elements plus `reactive_view` for precise element trees. Both styles compose freely in one app.

## Defining a Flow component

`@define_flow_component()` is a decorator factory and must be called with parentheses. The builder receives a `FlowUI` facade and emits into it in order:

```python
from webcompy.flow import FlowUI, define_flow_component


@define_flow_component()
def ProjectPanel(ui: FlowUI) -> None:
    ui.heading("Project panel", level=1)
```

When no tag is given, the element name derives from the builder name by converting PascalCase to kebab-case, so `ProjectPanel` becomes `<project-panel>`. A one-word name has no hyphen to derive, so spell it out: `@define_flow_component(custom_element_name="counter-widget")`.

Use the two-argument form when the builder needs props from its parent; the second parameter is a `ComponentContext` typed with the props type:

```python
from typing import TypedDict

from webcompy.components import ComponentContext


class ProjectHeaderProps(TypedDict):
    title: str


@define_flow_component()
def ProjectHeader(ui: FlowUI, context: ComponentContext[ProjectHeaderProps]) -> None:
    ui.heading(context.props["title"], level=1)
```

Optional host options style the wrapper element: `display="block"` for block layout and `cls="project-panel"` for host classes, as in `@define_flow_component(display="block", cls="project-panel")`.

## Reactive inputs and layout

Input wrappers render a themed widget and return the bound `Signal[T]`. Pass hoisted `value=use_state(...)` to share state, or omit `value=` to auto-create a signal and keep the return:

```python
from webcompy.signal import use_state

name = use_state(lambda: "Ada")
mode = use_state(lambda: "Design")
show_details = use_state(lambda: True)

with ui.columns(2):
    with ui.card():
        ui.text_input(value=name, placeholder="Project name", aria_label="Project name")
        priority = ui.slider(min=0, max=5, aria_label="Priority")  # auto-created Signal[int], starts at 0
        ui.select(value=mode, options=["Design", "Build", "Ship"], aria_label="Mode")
    with ui.card():
        ui.toggle(value=show_details, label="Show details")
```

- `ui.text_input(...)`, `ui.slider(...)`, and `ui.select(...)` return the bound signal, so `name.value`/`priority.value` hold the current input.
- `ui.toggle(...)` is the boolean switch widget; `ui.switch(...)` is reserved for control flow below.
- `ui.write(...)` renders scientific tabular objects (`DataFrame`, PyArrow `Table`/`RecordBatch`, `ArrowTableBytes`, and 1D/2D `ndarray`) with `DataTable` and Matplotlib `Figure`/`Axes` or PIL `Image` objects with `Figure` (while keeping mappings routed to `JsonViewer`). Pass `dpi` or `close_figure` to `ui.figure(...)` and `max_rows` to `ui.data_table(...)`, `ui.data_editor(...)`, or chart wrappers when needed.
- `ui.data_table(...)` accepts `filter_query` and controlled/manual options (`manual`, `manual_pagination`, `manual_sorting`, `manual_filtering`, `total_rows`, `on_page_change`, `sort_by`, `sort_direction`, `on_sort_change`, `on_filter_change`, `filter_debounce_ms`, `on_export`, `loading`, and `fetching`) across all `selection` modes (`None`, `"single"`, and `"multi"`).

Layout containers are context managers collecting the block's content: `with ui.columns(2):` is a grid, `with ui.card():` a card, and `with ui.expander("Details"):` a collapsible region. Tabs differ: `ui.tabs([...])` is a regular method call taking `key`/`label`/`content` definitions — not a context manager:

```python
from webcompy.elements import p

with ui.expander("Details"):
    ui.text("Optional details live here.")

ui.tabs([
    {"key": "overview", "label": "Overview", "content": lambda: p["Overview"]},
    {"key": "settings", "label": "Settings", "content": lambda: p["Settings"]},
])
```

## Staged submissions with parameter_form

Plain inputs update on every edit. To commit only on demand, wrap them in `ui.parameter_form(on_apply=..., apply_label="Apply")`: entering yields a controller as `form`, wrappers inside register staged drafts, and committed signals plus `on_apply` only change on **Apply** (drafts revert on **Reset**). `on_apply` receives values keyed by each wrapper's `name=`:

```python
from typing import Any

from webcompy.forms import required
from webcompy.signal import use_computed, use_state

project = use_state(lambda: "Ada")
threshold = use_state(lambda: 3)
applied = use_state(lambda: "Not applied yet")


def _apply(values: dict[str, Any]) -> None:
    applied.value = f"Applied: {values['project']} (P{values['threshold']})"


with ui.parameter_form(on_apply=_apply, apply_label="Apply") as form:
    ui.text_input(value=project, name="project", validators=[required()], placeholder="Project name")
    ui.slider(value=threshold, name="threshold", min=1, max=5, aria_label="Priority")

ui.text(use_computed(lambda: f"Dirty: {form.dirty.value}"))
ui.text(applied)
```

Validators belong to staged fields: pass `validators=[...]` *inside* `ui.parameter_form` (outside raises), and read the `form.dirty` signal via `form.dirty.value` in a computed to detect uncommitted drafts.

## Explicit control flow

Flow control is explicit method calls rather than Python `if` statements, so branches subscribe to signals without rerunning the builder:

- `with ui.show(cond):` keeps children mounted, toggling only `hidden` — inner state survives visibility changes.
- `ui.when(cond, then, otherwise=None)` mounts one branch by truthiness; omit `otherwise` to render nothing when falsy.
- `ui.switch(value, cases, default=None)` mounts the branch whose key equals `value`, or `default` if none matches.
- `ui.each(items, render_fn, key=...)` renders one scoped branch per item; `render_fn` receives `(branch_ui, item)` and `key=` derives a stable key.

```python
status = use_state(lambda: "active")
items = use_state(lambda: ["Design", "Build", "Ship"])


def _visible(branch: FlowUI) -> None:
    branch.text("Details are visible.")


with ui.show(show_details):
    ui.text("Always mounted; only visibility toggles.")

ui.when(show_details, _visible, lambda branch: branch.text("Details are hidden."))
ui.switch(
    status,
    {
        "active": lambda branch: branch.text("Active"),
        "paused": lambda branch: branch.text("Paused"),
    },
    default=lambda branch: branch.text("Unknown"),
)
ui.each(items, lambda branch, item: branch.text(item), key=lambda item: item)
```

Hoist state to the top: create every `use_state` signal before any branch and pass it into callbacks with `value=...`. Branch callbacks run on mount or per item, so wrappers inside them need explicit signals, not auto-created state.

## Mixing declarative and Flow components

Because `@define_flow_component()` returns a normal `ComponentGenerator`, the styles interoperate both ways. Mount a declarative `@define_component()` inside a builder with `ui.mount(...)` — without layout keywords it appends directly; keywords such as `cls=` wrap it in a styled `div`:

```python
from typing import Any

from webcompy.components import ComponentContext, define_component
from webcompy.elements import span


@define_component()
def MyBadge(context: ComponentContext[dict[str, Any]]) -> Any:
    return span(cls="badge")[context.props["label"]]


@define_flow_component()
def ProjectPanel(ui: FlowUI) -> None:
    ui.mount(MyBadge(label="Ready"))
```

Project parent-supplied slot content with `ui.slot()` (default) or `ui.slot("header")` (named). A declarative parent supplies it as element children:

```python
from webcompy.elements import slot, span


@define_flow_component()
def SlotPanel(ui: FlowUI) -> None:
    ui.slot("header")
    ui.slot()


@define_component()
def PanelHost(context: ComponentContext[None]) -> Any:
    return SlotPanel()[slot("header")[span["Header"]], span["Body text"]]
```

Conversely, mount a Flow component directly inside a declarative `webcompy.elements` tree — it is an ordinary component generator. Routing: stack `@router.page("/path")` **outside** `@define_flow_component(display="block")`, so the outer decorator registers the route and the inner one owns `display`/`cls`:

```python
from webcompy.router import Router

router = Router()


@router.page("/dashboard")
@define_flow_component(display="block")
def DashboardPage(ui: FlowUI) -> None:
    ui.heading("Dashboard", level=1)
```

## Live demo

Try the embedded demo below: type a project name, drag the priority slider, and flip the **Show details** toggle to watch the summary, the declarative `StatusChip` mounted with `ui.mount(...)`, and the `ui.when(...)` branch update in place — no builder rerun, no reload. It also renders a keyed `ui.each(...)` checklist.

## Run a single Flow UI script

For quick tools and dashboards, a file defining a single `@define_flow_component()` component can run directly without `webcompy_config.py`:

```bash
uv run webcompy run dashboard.py
uv run webcompy generate dashboard.py --single-file  # emits ./dashboard.html
```

## Next steps

- Exact signatures in the [Flow UI API](/documents/api/flow).
- Port script-style apps with [Migrating from Streamlit](/documents/migration/from-streamlit).
- Themed widgets behind the wrappers in [UI Primitives](/documents/ui/primitives).
- The component model in [Components](/documents/basic/components).
