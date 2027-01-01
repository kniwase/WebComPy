---
title: Migrating from Streamlit
description: Side-by-side Streamlit to webcompy.flow mapping, fine-grained signal reactivity instead of full-script reruns, double-decorator routing, and staged ParameterForm patterns with a live imperative demo.
---

# Migrating from Streamlit

Streamlit scripts emit UI top-down and rerun on every interaction. WebComPy Flow keeps top-to-bottom authoring but replaces reruns with fine-grained signals, so migrated pages are real multi-page routes with SSR/SSG and Pyodide hydration. This page focuses on the `st.*` mapping and the semantics that differ.

> **New to Flow UI?** Start with [Flow UI](/documents/basic/flow-ui) for core `FlowUI` widgets, signals, and `@define_flow_component()` onboarding, then return here for the Streamlit-specific mapping.

> **Important framing**: there is no `st.rerun()` equivalent and no global `session_state` dict in WebComPy. State lives in typed `Signal`s created with `use_state()` (or passed in explicitly), and only the DOM nodes that read a changed signal update. If your Streamlit script depends on rerunning every line after each widget change, read [Fine-grained reactivity instead of full-script reruns](/documents/migration/from-streamlit#fine-grained-reactivity-instead-of-full-script-reruns) before porting.

## A minimal Streamlit script, ported

```python
# Streamlit
import streamlit as st

name = st.text_input("Name", value="Ada")
budget = st.slider("Budget (%)", 0, 100, 50)
if st.toggle("Show details"):
    st.write(f"Hello, {name}! Budget: {budget}%")
```

```python
# WebComPy Flow
from webcompy.flow import FlowUI, define_flow_component
from webcompy.signal import use_computed, use_state


@define_flow_component()
def DashboardPanel(ui: FlowUI) -> None:
    name = use_state(lambda: "Ada")
    budget = use_state(lambda: 50)
    show_details = use_state(lambda: True)

    ui.text_input(value=name, placeholder="Name", aria_label="Name")
    ui.slider(value=budget, min=0, max=100, aria_label="Budget")
    ui.toggle(value=show_details, label="Show details")
    ui.when(
        show_details,
        lambda branch: branch.text(use_computed(lambda: f"Hello, {name.value}! Budget: {budget.value}%")),
        lambda branch: branch.text("Details are hidden."),
    )
```

The live demo below runs exactly this style of builder (`slider`, `toggle`, `metric`, `columns`, `when`, `each`, `parameter_form`, and `data_table`) entirely in your browser with zero network calls.

## Live demo: imperative dashboard

Try it: type a name, move the budget slider, flip the **Show details** toggle, and press **Apply** inside the staged parameter form. The greeting, the metrics, and the details line update in place — the builder function is not rerun, and no request leaves the page. Notice that `use_state` signals are created once at the top of the builder and then passed explicitly into widgets and into the `ui.when` branch, which is the pattern explained in [Fine-grained reactivity instead of full-script reruns](/documents/migration/from-streamlit#fine-grained-reactivity-instead-of-full-script-reruns).

## Streamlit to webcompy.flow mapping

Use this table as the porting checklist. Widget wrappers take a `Signal` (or a `Field` inside a parameter form), return the bound signal, and accept the same `cls=` styling hook as declarative `webcompy.ui` components; `class_name=` / `class_*` keyword arguments are rejected with `TypeError`.

| Streamlit | WebComPy Flow | Notes |
|---|---|---|
| `st.title(text)` | `ui.heading(text, level=1)` | `level=2` for `st.header`, `level=3` for `st.subheader` |
| `st.write(obj)` | `ui.write(obj)` | Dispatches by type: `ElementAbstract` mounts directly, `bytes` render `Figure`, `str` renders `Markdown`, query results and non-empty row sequences render `DataTable`, `Mapping` renders `JsonViewer`, everything else renders `Text` |
| `st.markdown(text)` / `st.text(text)` / `st.code(code)` | `ui.markdown(text)` / `ui.text(text)` / `ui.code(code)` | `ui.text()` accepts a `Signal` for reactive text |
| `st.caption(text)` / `st.divider()` | `ui.text(text)` / `ui.divider()` | Use `ui.markdown()` / `ui.heading()` for richer captions |
| `st.metric(label, value, delta=...)` | `ui.metric(label, value, delta=...)` | `value` may be a plain value or a `Signal` |
| `st.slider(label, min, max, value)` | `ui.slider(value=signal, min=..., max=...)` | Hoist the signal with `use_state`; omit `value=` to auto-create one |
| `st.selectbox(label, options)` | `ui.select(value=signal, options=[...])` | Returns the bound signal, like the other input wrappers |
| `st.multiselect(label, options)` | `ui.combobox(value=signal, options=[...], multiple=True)` | Or `ui.pills(...)` for chip-style multi-selection |
| `st.radio(label, options)` | `ui.radio_group(value=signal, options=[...])` | |
| `st.toggle(label)` / `st.checkbox(label)` | `ui.toggle(value=signal, label=label)` / `ui.checkbox(value=signal, label=label)` | `ui.toggle` maps to the themed `Switch`; `ui.switch(...)` is reserved for control flow |
| `st.button(label)` | `ui.button(label, on_click=handler)` | Handlers receive the click event, e.g. `lambda _ev: ...` |
| `st.download_button(label, data)` | `ui.download_button(data, filename=...)` | Pair with `ui.file_uploader(...)` signals for upload/download round-trips |
| `st.text_input(label)` | `ui.text_input(value=signal, placeholder=..., aria_label=...)` | Omit `value=` to auto-create and return a signal |
| `st.number_input(label)` | `ui.number_input(value=signal, min=..., max=...)` | |
| `st.text_area(label)` | `ui.textarea(value=signal, ...)` | |
| `st.date_input(label)` / `st.time_input(label)` | `ui.date_input(value=signal, ...)` / `ui.time_input(value=signal, ...)` | |
| `st.columns(2)` + `c1, c2` unpacking | `with ui.columns(2):` | Grid context manager instead of tuple unpacking — see [Columns, sidebar, and layout containers](/documents/migration/from-streamlit#columns-sidebar-and-layout-containers) |
| `with st.expander("..."):` | `with ui.expander("..."):` | Children render inside the disclosure panel |
| `with st.sidebar:` | `with ui.sidebar():` | Settings and navigation chrome for the page |
| `with st.form("..."):` + `st.form_submit_button(...)` | `with ui.parameter_form(on_apply=...) as form:` | Staged edits commit on **Apply** — see [Forms and staged parameters](/documents/migration/from-streamlit#forms-and-staged-parameters) |
| `st.file_uploader(label)` | `ui.file_uploader(value=signal, ...)` | Returns a signal holding the uploaded file(s) |
| `st.dataframe(df)` | `ui.data_table(rows)` (or `ui.write(rows)`) | Rows are mappings, dataclasses, or objects with `to_dict()` |
| `st.data_editor(df)` | `ui.data_editor(value=rows_or_signal, ...)` | Returns the edited rows signal; inside `ui.parameter_form` edits are staged until Apply |
| `st.bar_chart(df)` / `st.line_chart(df)` / `st.area_chart(df)` | `ui.bar_chart(data)` / `ui.line_chart(data)` / `ui.area_chart(data)` | |
| `st.image(...)` | `ui.figure(src, ...)` | Also the target of `ui.write(bytes)` — see the bytes note below |
| `st.progress(value)` | `ui.progress(signal)` | `value` may be a plain value or a `Signal` |
| `with st.spinner("Loading..."):` | `ui.spinner("Loading...")` | A status line, not a context manager; render it while a scheduled task runs |
| `st.json(data)` | `ui.json_viewer(data)` | |
| `st.tabs([...])` | `ui.tabs([...])` | |
| `st.success/info/warning/error(...)`, `st.toast(...)` | `ui.alert(content, variant="success")` etc. | `variant` carries the feedback tone |
| `st.write_stream(iterator)` | `ui.write_stream(stream)` | Returns a read-only signal with the accumulated text; sync iterables render eagerly, async iterables stream in live clients |
| `if widget_value:` | `ui.when(cond, then, otherwise=None)` or `with ui.show(cond):` | `ui.when` mounts one branch; `ui.show` keeps children mounted and toggles `hidden` |
| `for item in items: ...` | `ui.each(items, render_fn, key=...)` | `render_fn` receives `(branch_ui, item)`; `key=` enables keyed reconciliation |
| `match value: case ...` | `ui.switch(value, cases, default=None)` | Mapping lookup with standard Python `==` / hash semantics |
| `st.session_state[...]` | `use_state(...)` signals hoisted in the builder | No global mutable dict; pass signals explicitly into branches |
| `st.rerun()` | *(no equivalent)* | Signal updates refresh only dependent DOM nodes in place |

## Fine-grained reactivity instead of full-script reruns

Streamlit's execution model is "run the whole script again after every interaction". WebComPy Flow compiles the builder once per component setup and then keeps the signal graph alive:

- **Signals are the state.** `use_state(lambda: ...)` creates a component-scoped signal (transferable across SSR hydration). Passing `value=signal` to a widget binds two-way: user edits write the signal, and programmatic writes (`signal.value = ...`) update the widget.
- **Derived values are `Computed`s.** Replace recomputation during a rerun with `use_computed(...)` or `Computed(...)` so downstream nodes update only when their inputs change.
- **Branches react without rerunning the builder.** `ui.when(signal, then, otherwise)`, `ui.switch(signal, cases)`, and `ui.each(signal_items, ...)` build reactive switches/repeats. The branch callbacks run when the branch mounts; changing the condition swaps mounted content without re-executing the outer builder.

> **Hoist stateful inputs out of branches.** Calling `ui.slider(...)` (or any input wrapper that auto-creates state with `use_state`) *inside* a `ui.when` / `ui.switch` / `ui.each` callback is unsafe: the callback does not run during initial component setup, and loop iterations would share auto-generated state keys. Instead, hoist the `use_state`-backed inputs to the top of the builder and pass explicit `Signal`s into branches:
>
> ```python
> @define_flow_component()
> def DetailsPanel(ui: FlowUI) -> None:
>     show = use_state(lambda: True)
>     budget = use_state(lambda: 50)
>
>     ui.toggle(value=show, label="Show details")
>
>     def _details(branch: FlowUI) -> None:
>         # Explicit Signal passed in — safe inside the branch.
>         branch.slider(value=budget, min=0, max=100, aria_label="Budget")
>         branch.text(use_computed(lambda: f"Budget: {budget.value}%"))
>
>     ui.when(show, _details)
> ```

Stateless display calls (`ui.text`, `ui.metric`, `ui.markdown`) are safe inside branches; only state-creating input wrappers need hoisted or explicit signals.

## Routing with the double decorator

Flow components are standard components, so they plug straight into `Router` / `SubRouter`. Stack the route decorator **outside** `@define_flow_component(...)` — the inner decorator owns host-element options (`custom_element_name`, `display`, `cls`), while the outer decorator registers the page, layout, or fallback:

```python
from webcompy.flow import FlowUI, define_flow_component
from webcompy.router import Router, RouterView, SubRouter

router = Router()


@router.page("/dashboard")
@define_flow_component(display="block")
def DashboardPage(ui: FlowUI) -> None:
    ui.heading("Dashboard", level=1)


sub = SubRouter(prefix="/docs")


@sub.page("/guide")
@define_flow_component()
def GuidePage(ui: FlowUI) -> None:
    ui.heading("Guide", level=1)


@sub.layout
@define_flow_component()
def DocsLayout(ui: FlowUI) -> None:
    with ui.sidebar():
        ui.text("Docs navigation")
    ui.mount(RouterView())


@router.not_found
@define_flow_component()
def MissingPage(ui: FlowUI) -> None:
    ui.heading("Page not found", level=1)


router.include_router(sub)
```

Bare `@define_flow_component` without parentheses raises `WebComPyComponentException`, exactly like `@define_component`.

## Forms and staged parameters

Streamlit's `st.form` batches widget edits until the submit button is pressed. The Flow equivalent is `ui.parameter_form(on_apply=...)`: entering the block yields a `ParameterFormController` as `form`, every input wrapper inside the block registers a staged draft against it, and the committed signals only change on **Apply** (or revert on **Reset**). `on_apply` receives the committed values mapping keyed by each wrapper's explicit `name=` (or an auto-assigned `"field_0"`, `"field_1"`, …):

```python
@define_flow_component()
def SettingsPage(ui: FlowUI) -> None:
    threshold = use_state(lambda: 20)
    applied = use_state(lambda: "Not applied yet")

    def _apply(values: dict) -> None:
        applied.value = f"Applied threshold: {values['threshold']}"

    with ui.parameter_form(on_apply=_apply) as form:
        ui.slider(name="threshold", value=threshold, min=0, max=100)

    ui.text(use_computed(lambda: f"Dirty: {form.dirty.value}"))
    ui.text(applied)
```

Notes for Streamlit authors:

- Validators belong to staged fields: pass `validators=[...]` to input wrappers *inside* `ui.parameter_form`, or bind an explicit `field=Field(...)`. Passing `validators=` outside a parameter form raises `WebComPyException`.
- The committed signal returned by each wrapper is the signal you passed as `value=` (or the returned signal from an auto-created input), so readouts outside the form — like the `applied` status line above — update only after Apply.
- Nested `ui.parameter_form` blocks raise `WebComPyException`.

## Columns, sidebar, and layout containers

Streamlit returns one container object per column and unpacks them (`c1, c2 = st.columns(2)`), then calls widget functions with `c1.slider(...)`. WebComPy Flow deliberately differs: **`with ui.columns(2):` uses a Grid context manager rather than Streamlit's `c1, c2 = st.columns(2)` tuple unpacking.** Everything emitted inside the block flows into that grid cell order, and nested containers compose because each block pushes its own child collector:

```python
with ui.columns(2):
    ui.metric("Budget", budget)
    ui.text("Second column")

with ui.sidebar():
    ui.text("Streamlit-style sidebar content")

with ui.expander("Advanced settings"):
    ui.text("Collapsed by default")
```

The same collector-stack model backs `ui.container()`, `ui.card()`, `ui.stack()`, `ui.tabs(...)`, and `ui.show(cond)` (which keeps children mounted and toggles `hidden` instead of swapping branches like `ui.when`). To interleave a declarative component or element, use `ui.mount(target)` — with no layout keywords it appends the node directly; layout keywords such as `span=`, `grow=`, or `cls=` wrap it in a styled `div`.

## Displaying data and files

`ui.write(...)` dispatches on the runtime type of its argument: an `ElementAbstract` mounts directly, `bytes` render `Figure`, `str` renders `Markdown`, a query result or a non-empty sequence of row objects (mappings, dataclasses, `to_dict()` objects) renders `DataTable`, a `Mapping` renders `JsonViewer`, and everything else renders `Text` (scalar lists such as `[1, 2, 3]` stay text, they do not become tables).

> **Bytes always become a figure.** `ui.write(bytes)` routes `bytes` unconditionally to `Figure` (no magic-byte sniffing), so arbitrary non-image bytes should use explicit widgets instead of `ui.write(bytes)` — for example `ui.download_button(data, filename=...)` for downloads, `ui.file_uploader(...)` for uploads, or `ui.data_table(rows)` once payloads are decoded into rows. Reserve `ui.figure(src)` / `ui.write(image_bytes)` for actual images.

Data-centric equivalents:

- `st.dataframe(df)` → `ui.data_table(rows)` for display, filtering, sorting, pagination, and optional single/multi `selection=` with `row_key=`; the returned selection signal holds the selected key(s) or row dicts.
- `st.data_editor(df)` → `ui.data_editor(value=rows)` outside a form (returns a signal holding the edited `list[dict]` rows) or inside `ui.parameter_form` (edits stage until Apply and invalid cells block it).
- `st.write_stream(gen)` → `ui.write_stream(gen)`: sync iterables render eagerly as markdown in every environment; async iterables stream into a live browser client and render empty during SSR until hydration. Mid-stream exceptions keep already-emitted chunks and are reported through the runtime error channel rather than aborting setup.
- `st.image(img)` → `ui.figure(src)`; binary uploads arrive through `ui.file_uploader(...)` signals.

## Next steps

- New to core FlowUI? Start with [Flow UI](/documents/basic/flow-ui), then browse the exact `FlowUI` signatures in the [Flow UI API](/documents/api/flow).
- Coming from server templates instead? Read [Migrating from Jinja2 + FastAPI](/documents/migration/from-jinja2-fastapi) and the [Jinja2 Compatibility Notes](/documents/migration/compatibility-notes) for the `render_template` conversion rules.
- Learn the underlying reactive primitives in [Reactive State](/documents/basic/reactive-state) and the component model in [Components](/documents/basic/components) — Flow builders compile to the same components.
