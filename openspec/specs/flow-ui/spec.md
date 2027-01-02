# flow-ui Specification

## Purpose

Core-built-in PEP 562 lazy imperative UI builder (`webcompy.flow`) providing `FlowUI` and `@define_flow_component()` so developers can author reactive WebComPy components top-to-bottom while strictly delegating all widgets to `webcompy.ui` and composing with core `Router` and `webcompy.elements`.

## Requirements

### Requirement: define_flow_component SHALL compile imperative builders into standard ComponentGenerators [REQ-FLOW-001]

- **Boundary**: `api`

`@define_flow_component(custom_element_name=..., *, display=..., cls=...)` SHALL return a decorator `Protocol` with 4 `@overload` signatures (sync/async x 1-arg `ComponentGenerator[Any]` for `REQ-ROUTER-031` / 2-arg `(ui, context)` `ComponentGenerator[P]`). Tag derivation SHALL match `@define_component`; bare `@define_flow_component` or single-word names lacking a hyphenated tag SHALL raise `WebComPyComponentException`.

#### Scenario: [API] Sync and async flow components derive tags and render as ComponentGenerators

- **WHEN** `@define_flow_component()` decorates a sync `SalesDashboard(ui: FlowUI)`, an async `UserPanel(ui: FlowUI, context: ComponentContext[UserProps])`, a single-word `Counter(ui: FlowUI)` without a tag, and bare `@define_flow_component` decorates a function
- **THEN** the first two SHALL return `ComponentGenerator[Any]` (`sales-dashboard`) and `ComponentGenerator[UserProps]` (`user-panel`), and both invalid forms SHALL raise `WebComPyComponentException`

### Requirement: Flow components SHALL compose with core Router via double-decorator stacking [REQ-FLOW-002]

- **Boundary**: `api`

`@router.page(...)`, `@sub.page(...)`, `@sub.layout`, and `@router.not_found` SHALL stack outside `@define_flow_component(...)` without a separate router wrapper. Host options (`custom_element_name`, `display`, `cls`) MUST be supplied to the inner `@define_flow_component`; passing host options to the outer router decorator on a pre-decorated flow generator SHALL raise `WebComPyRouterException`.

#### Scenario: [API] Double-decorated flow page registers routes and rejects outer host options

- **WHEN** `@router.page("/metrics")` wraps `@define_flow_component(display="block", cls="page")` and `@router.page("/bad", cls="x")` wraps `@define_flow_component()`
- **THEN** `/metrics` SHALL render the flow component with host `display` and `cls`, and `/bad` SHALL raise `WebComPyRouterException`

### Requirement: FlowUI SHALL support bidirectional interop with webcompy.elements via ui.mount and ui.slot [REQ-FLOW-003]

- **Boundary**: `api`

Flow components SHALL mount in `webcompy.elements`/`reactive_view`. `ui.mount(target, *, span, grow, shrink, width, height, align, justify, padding, cls)` SHALL embed zero-arg `ComponentGenerator[Any]`/`ElementAbstract` (else `TypeError`), omit wrappers if all kwargs are `None` (`REQ-ROUTER-012`), else map CSS (`span`: non-`bool` `int>=1`; `grow`/`shrink`: finite non-`bool` `>=0`; else `ValueError`). `ui.slot(name="default")` SHALL project slots.

#### Scenario: [API] Flow component embeds RouterView via ui.mount and projects slots via ui.slot

- **WHEN** a parent passes slot content to a flow component calling `ui.slot()`, `ui.mount(RouterView())` (no kwargs), `ui.mount(RouterView(), grow=0, span=2, align="center", cls="main")`, `ui.mount(RouterView(), span=0)`, `ui.mount(RouterView(), span=True)`, `ui.mount(RouterView(), span=1.5)`, `ui.mount(RouterView(), grow=-1)`, `ui.mount(RouterView(), grow=True)`, `ui.mount(RouterView(), shrink=-1)`, `ui.mount(RouterView(), shrink=True)`, `ui.mount(RouterView(), shrink=10**400)`, and `ui.mount(123)`
- **THEN** the slot SHALL project, bare `RouterView()` SHALL render without a wrapper, `grow=0` `mount` SHALL apply CSS and `cls`, `span=0`/`True`/`1.5`, `grow=-1`/`True`, and `shrink=-1`/`True`/`10**400` SHALL raise `ValueError`, and `123` SHALL raise `TypeError`

### Requirement: FlowUI SHALL provide four explicit fine-grained control-flow primitives [REQ-FLOW-004]

- **Boundary**: `end-user`

`FlowUI` SHALL expose `with ui.show(cond):` (`hidden`, keeps DOM), `ui.when(cond, then, otherwise=None)` and `ui.switch(value, cases, default=None)` (`Mapping` key `==`; `(FlowUI)->None`; `None` empty), and `ui.each(items, render_fn, key=None)` (`(FlowUI, T)->None`; `key: ((T)->str|int)|None`; unkeyed rebuilds; dup raises `WebComPyException`). Inputs accept values or `SignalBase[T]`; updates SHALL NOT re-run outer builder.

#### Scenario: [EndUser] Control-flow primitives reactively update without re-running the builder

- **WHEN** reactive signals driving `ui.show`, `ui.when` (with and without `otherwise`), `ui.switch` (`cases: Mapping[T, Callable[[FlowUI], None]]`; matching, unmatched with `default=None`, and `default` callback), and `ui.each` (keyed with `(ui, item)` and unkeyed, plus a duplicate-key update) mutate after initial mount (plus static `cond=True`)
- **THEN** `ui.show` SHALL toggle `hidden`, `None` or unmatched branches without fallback SHALL render empty, each branch and keyed item SHALL receive a scoped `FlowUI` and update in place (unkeyed rebuilding; duplicate keys raising `WebComPyException`), and the outer builder invocation count SHALL remain `1`

### Requirement: FlowUI input wrappers SHALL return raw Signals and forward cls transparently [REQ-FLOW-005]

- **Boundary**: `api`

`FlowUI` input wrappers SHALL return raw `Signal[T]` (auto-creating `use_state` or binding a caller `Signal[T]`), bridging `value`/`on_change` for raw-Signal-only controls (`Combobox`, `RangeSlider`, `CodeInput`). Non-`None` `validators=` (incl. `()`) outside `parameter_form` SHALL raise `WebComPyException`. Widget/layout/`parameter_form`/`write_stream`/`mount` SHALL accept `cls: ClassValue`; all methods SHALL reject `class_name`/`class_*` (`TypeError`).

#### Scenario: [API] Input wrappers return bound Signal[T], bridge raw controls, and reject class_name

- **WHEN** a flow builder creates `ui.slider(...)`, `ui.combobox(...)` with an external `Signal`, passes `cls` to widget/layout/`parameter_form`/`write_stream`/`mount`, passes `validators=[...]` or `validators=()` to `ui.slider`, `ui.combobox`, and `ui.data_editor` outside `parameter_form`, and calls `ui.text("hi", class_name="x")` or `ui.slot(class_name="x")`
- **THEN** `ui.slider` and `ui.combobox` SHALL return live `Signal[T]` instances synchronized with user edits, non-`None` `validators=` (incl. `()`) outside `parameter_form` SHALL raise `WebComPyException` (on `Field`-capable controls, use `field=Field(...)` for standalone validation; `Combobox`, `RangeSlider`, and `CodeInput` accept raw `Signal`s only), `cls` SHALL forward on supported methods, and `class_name="x"` SHALL raise `TypeError` on all `FlowUI` methods

### Requirement: FlowUI parameter_form context SHALL expose committed-only Signals [REQ-FLOW-006]

- **Boundary**: `end-user`

Inside `with ui.parameter_form(on_apply=...) as form:`, inputs SHALL register `(committed, draft)` (`Field` if `validators`/`field`, rejecting `field=`+`validators=`/`value=` or non-writable `SignalBase`+`validators`; `data_editor`: non-`Signal` per `REQ-UIEDIT-009`, bad ext/`QueryResult` `WebComPyException`; else `Signal`) under `name` or `"field_N"`. Abort/post-exit (outer/branch) SHALL call `form.dispose()`; nesting SHALL raise.

#### Scenario: [EndUser] ParameterForm context holds downstream signals until valid Apply

- **WHEN** a user edits inputs (explicit `name="rate"`, blank `name=""`, auto-key colliding past `"field_0"`, validated `Field`, `field=` plus `validators=()` or non-empty `validators=`, `field=` plus `value=None` or `value=[...]`, non-writable `SignalBase` plus `validators=`, raw-Signal control, `ui.data_editor` without validators, non-`Signal` `value=None`, invalid non-`Signal` `value=123`, external `Signal[list[dict]]`, `field=my_field` holding `list[dict]` vs `None`/non-`list` (`Field(Signal(({"a": 1},)))`)/non-`dict`, external `Signal(None)`/`Signal(({"a": 1},))`/`Signal([User(...)])`, and `QueryResult[R]`) inside `with ui.parameter_form(on_apply=cb) as form:` (Reset, invalid/valid Apply, duplicate `name`), aborts inside the block, fails in the outer builder or inside a `ui.when`/`ui.switch`/`ui.each` branch callback after normal exit, and nests a second `parameter_form`
- **THEN** `form.dirty` SHALL update synchronously, `field=`+`validators=` (incl. `()`), dual `field=`+`value=` (incl. `value=None`), and non-writable `SignalBase`+`validators=` SHALL raise `WebComPyException`, `ui.data_editor` SHALL wrap a `Field` blocking invalid Apply (non-`Signal` `None` seeding `[]`, invalid non-`Signal` raising `TypeError` per `REQ-UIEDIT-009`, `Signal[list[dict]]` and `field=` with `list[dict]` binding directly and updating on Apply, `QueryResult` and `None`/non-`list`/non-`dict` external `Signal`/`field=` raising `WebComPyException`), `on_apply` keys SHALL match explicit (forwarded where supported)/collision-free `"field_N"` (no HTML `name`), blank/duplicate `name` SHALL raise `WebComPyException`, Reset SHALL revert, valid Apply SHALL commit once, aborted and post-exit outer-builder and child-branch failures SHALL call `form.dispose()`, and nesting SHALL raise `WebComPyException`

### Requirement: FlowUI SHALL wrap webcompy.ui components, Streamlit aliases, and typed DataTable selection [REQ-FLOW-007]

- **Boundary**: `api`

`FlowUI` SHALL wrap `webcompy.ui` in `snake_case` (`Switch`→`ui.toggle`, reserving `ui.switch`; `ui.link_button(label, href, ...)`→`default` slot) plus aliases (`metric`→`stat`, `columns`→`grid`, `expander`→`collapse`, `file_uploader`→`file_dropzone`). `ui.data_table(...)` SHALL return `None` unselected, `Signal[Any|None]` `"single"`, `Signal[list[Any]]` `"multi"` (keys if `row_key`, else rows); bad `selection` SHALL raise `ValueError`.

#### Scenario: [API] Streamlit aliases delegate to webcompy.ui and data_table returns selection Signal on demand

- **WHEN** a flow builder invokes `ui.toggle(...)`, `ui.switch(...)`, `ui.link_button("Docs", "https://example.com")`, `ui.metric(...)`, `ui.columns(...)`, `ui.expander(...)`, `ui.file_uploader(...)`, `ui.data_table(rows)`, `ui.data_table(rows, selection="single", row_key="id")`, `ui.data_table(rows, selection="multi")`, and `ui.data_table(rows, selection="bad")`
- **THEN** `ui.toggle` SHALL emit `Switch`, `ui.switch` SHALL execute control flow, `ui.link_button` SHALL render `"Docs"` in `LinkButton`'s `default` slot, aliases SHALL emit target `webcompy.ui` components, unselected `data_table` SHALL return `None`, `"single"` with `row_key="id"` SHALL return `Signal[Any | None]` emitting row keys, `"multi"` SHALL return `Signal[list[Any]]`, and `selection="bad"` SHALL raise `ValueError`

### Requirement: FlowUI write and write_stream SHALL delegate rendering and stream iterables with unmount cancellation [REQ-FLOW-008]

- **Boundary**: `end-user`

`ui.write(*args)` SHALL dispatch: `ElementAbstract`->`ui.mount`, any `bytes`->`Figure`, `str`->`Markdown`, lazy `QueryResult`/non-empty row seq->`DataTable`, `Mapping`->`JsonViewer`, else `Text`. `ui.write_stream` SHALL use `ui.Markdown`, return `ReadonlySignal[str]`, stringify chunks, and cancel on unmount; sync SHALL run eagerly, live async with `render=False` (else `""`); both keep chunks, reporting `Exception` (not `CancelledError`) via `REQ-REACT-019`.

#### Scenario: [EndUser] write dispatches by type and write_stream streams and cancels on unmount

- **WHEN** `ui.write` renders an `ElementAbstract`, lazy `QueryResult` (without importing `webcompy.data`), `[{"a": 1}]`, Markdown `str`, `dict`, `bytes`, `[1, 2, 3]`, `[]`, and fallback, and `ui.write_stream` runs sync/async streams (non-`str` chunks, sync and async mid-stream errors, unmount raising `asyncio.CancelledError`, non-live client)
- **THEN** `ElementAbstract` SHALL delegate to `ui.mount`, any `bytes` unconditionally to `Figure`, lazy `QueryResult`/`[{"a": 1}]` to `DataTable`, `[1, 2, 3]`/`[]` to `Text`; `write_stream` SHALL use `ui.Markdown`, run sync eagerly, use `render=False` for live async (`""` unscheduled non-live), keep prior chunks and report mid-stream `Exception`s via `REQ-REACT-019` on both sync and async streams, and treat `asyncio.CancelledError` on unmount as clean cancellation without reporting it via `REQ-REACT-019`

### Requirement: webcompy.flow public API SHALL satisfy strict ty static typing with zero ignores [REQ-FLOW-009]

- **Boundary**: `api`

All public exports of `webcompy.flow` (including `@define_flow_component` sync/async overloads, `ui.data_table` selection overloads, and `Signal[T]` input returns) SHALL pass `uv run ty check` with zero diagnostics and zero `# type: ignore`, `# ty: ignore`, or `# pyright: ignore` suppressions in both implementation and typing tests.

#### Scenario: [API] Static type checker infers flow component and overload return types

- **WHEN** `uv run ty check` inspects 1-arg and 2-arg `@define_flow_component` (incl. 1-arg `@router.page`), `ui.slider`, `ui.data_table`, and `ui.write_stream`
- **THEN** `ty check` SHALL pass with zero diagnostics and zero ignore directives

### Requirement: FlowUI data_editor outside parameter_form SHALL return a synchronized Signal [REQ-FLOW-010]

- **Boundary**: `api`

Outside `parameter_form`, `ui.data_editor` SHALL return `my_field.value` (`field=`), `sig` (`SignalBase`), or `use_state` `Signal` (`None`/omitted→`[]`). For `QueryResult[R]`, it SHALL keep `data` read-only and return a synced `Signal` (isolated from `on_change`; keeping dirty drafts; ready `reset_token` reverting to `data`; `[]` on clean loading/error/`None`, loading/error/`None` `reset_token`, live invalid, or failed `row_key`; zero leaked observers).

#### Scenario: [API] Outside-form ui.data_editor returns bound or QueryResult-synced Signal

- **WHEN** `ui.data_editor` runs outside `parameter_form` with `field=my_field`, `value=sig`, omitted/`None`/row-`Sequence` `value`, and read-only `QueryResult[R]` (initial ready seed, initial `error` or `is_loading=True` + invalid `data`, materialization setup failure such as invalid `num_rows`/`row_key` or `error=None` invalid `data`, clean refetch, valid edit mutating caller `on_change`'s payload plus dirty refetch incl. invalid-only edits, live invalid `data` while dirty, `reset_token` bump during ready vs `is_loading`/`error`/`None`, unmount, and caller `on_change`/`on_diff` callbacks)
- **THEN** `field=` SHALL return `my_field.value`, `value=sig` SHALL return `sig`, non-`Signal` inputs SHALL return a `use_state` `Signal` (`[]` for `None`/omitted), and `QueryResult[R]` SHALL keep `data` read-only, seed ready rows immediately, leak zero observers on materialization error or unmount, preserve local drafts (including invalid-only edits) on dirty refetches, isolate caller `on_change` copies from the returned `Signal`, revert to current normalized `QueryResult.data` when `reset_token` bumps during `ready` (aligned with `REQ-UIEDIT-011`), sync `[]` while clean `is_loading`/`error`/`None`, on `reset_token` bump during `is_loading`/`error`/`None`, on live invalid `data` even while dirty, and on failed `row_key` re-baseline (deferring initial invalid `data` when `error` is non-`None` or `is_loading` is `True`, reporting `TypeError`/`ValueError` once via `REQ-REACT-019`), and invoke caller `on_change`/`on_diff` alongside returning the synced `Signal`

### Requirement: FlowUI SHALL dispatch scientific objects in write and forward adapter options [REQ-FLOW-011]

- **Boundary**: `api`

`FlowUI.write()` SHALL dispatch duck-typed `DataFrame`, PyArrow `Table`/`RecordBatch`, `ArrowTableBytes`, and 1D/2D `ndarray` objects to `data_table()` (keeping `Mapping` routed to `JsonViewer` and 0D/3D+ `ndarray` to `Text`) and Matplotlib `Figure`/`Axes` and PIL `Image` objects to `figure()`. `FlowUI.figure()` SHALL accept `dpi`/`close_figure`, and tabular/chart wrappers SHALL accept `max_rows` with zero type-ignore suppressions.

#### Scenario: [API] FlowUI write auto-dispatches scientific objects and forwards dpi, close_figure, and max_rows

- **WHEN** `FlowUI.write()` receives a pandas/polars `DataFrame`, PyArrow `Table`, `ArrowTableBytes`, 1D/2D `ndarray`, 0D/3D `ndarray`, columnar `dict`, Matplotlib `Figure`/`Axes`, and PIL `Image`, and `FlowUI.figure()`, `FlowUI.data_table()`, `FlowUI.data_editor()`, and chart methods receive `dpi`, `close_figure`, and `max_rows` (including a 0-row DataFrame in `data_editor(num_rows="dynamic")`)
- **THEN** tabular scientific objects SHALL render `DataTable`, figure objects SHALL render `Figure`, `dict` SHALL stay routed to `JsonViewer`, 0D/3D `ndarray`s SHALL render `Text`, `dpi`/`close_figure`/`max_rows` SHALL forward (with 0-row DataFrame schemas preserved in `data_editor`), and `ty check` SHALL pass with zero diagnostics and zero ignore directives

### Requirement: FlowUI data_table SHALL expose filter_query and controlled-mode options with zero ignores [REQ-FLOW-012]

- **Boundary**: `api`

`FlowUI.data_table()` SHALL forward `filter_query` and all 14 `DataTable` controlled-mode options across all three `selection` overloads (`None`, `"single"`, `"multi"`), resolving page-local rows when `manual_pagination=True` and `row_key=None`, with zero type-ignore suppressions under `ty check`.

#### Scenario: [API] FlowUI data_table forwards controlled options and resolves page-2 selection

- **WHEN** `FlowUI.data_table()` runs on page 2 with `manual=True`, `row_key=None`, `selection="single"` or `"multi"`, `filter_query`, `total_rows`, `sort_by`/`sort_direction`, callbacks, `filter_debounce_ms`, `loading`/`fetching`, and `ty check` inspects all three overloads
- **THEN** all props SHALL forward, `"single"`/`"multi"` selection SHALL resolve rows from the current page by page-local index, and `ty check` SHALL pass with zero diagnostics and zero ignore directives
