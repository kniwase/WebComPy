# flow-ui-testing Specification

## Purpose

Verification specification for `flow-ui`: maps `REQ-FLOW-001` through `REQ-FLOW-012` 1-to-1 to deterministic tier-1 tests covering `@define_flow_component`, double-decorator routing, `ui.mount`/`ui.slot`, four control flows, `Signal[T]` returns, `ParameterForm` committed signals, `DataTable` selection overloads and controlled mode, `write`/`write_stream`, `ty check` typing, and outside-`parameter_form` `ui.data_editor`.

## Requirements

### Requirement: define_flow_component compilation and tag derivation verification [TEST-FLOW-001]

- **Traces**: `REQ-FLOW-001`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; 4 overloads (sync/async x 1-arg/2-arg), `PascalCase` tag, single-word and bare `@define_flow_component` `WebComPyComponentException`
- **Pass-Criteria**: SHALL hold: valid sync/async builders return `ComponentGenerator` with derived tags and host options; single-word missing tag and bare decorator raise `WebComPyComponentException`.

#### Scenario: Traced requirement 001 holds

- **WHEN** sync, async, with/without context, single-word, and bare `@define_flow_component` builders are defined
- **THEN** tags, return types, host attrs, and `WebComPyComponentException` rejections SHALL hold

### Requirement: Double-decorator routing integration verification [TEST-FLOW-002]

- **Traces**: `REQ-FLOW-002`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `@router.page`, `@sub.page`, `@sub.layout`, `@router.not_found` wrapping `@define_flow_component`, inner vs outer host options (`WebComPyRouterException`)
- **Pass-Criteria**: SHALL hold: stacked router decorators render flow components with inner host options; passing host options to the outer router decorator raises `WebComPyRouterException`.

#### Scenario: Traced requirement 002 holds

- **WHEN** `Router` and `SubRouter` decorators wrap `@define_flow_component` with inner vs outer host options
- **THEN** valid routes SHALL render and outer host options SHALL raise `WebComPyRouterException`

### Requirement: Bidirectional interop via ui.mount and ui.slot verification [TEST-FLOW-003]

- **Traces**: `REQ-FLOW-003`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `webcompy.elements`/`reactive_view`, bare `ui.mount(RouterView())`, `grow=0`, invalid `span`/`grow`/`shrink`, bad target, `ui.slot`
- **Pass-Criteria**: SHALL hold: bare `ui.mount` no wrapper; `grow=0`/`shrink=0` CSS; bad `span`/`grow`/`shrink` `ValueError`; bad target `TypeError`; `ui.slot` projects.

#### Scenario: Traced requirement 003 holds

- **WHEN** declarative and flow components compose via bare/styled (`grow=0`) `ui.mount` (`RouterView()`), `span=0`/`True`/`1.5`, `grow=-1`/`True`, `shrink=-1`/`True`/`10**400`, invalid target `123`, and `ui.slot`
- **THEN** wrapper omission, `grow=0` CSS mapping, `span`/`grow`/`shrink` `ValueError`, `TypeError`, and slot projection SHALL hold

### Requirement: Four explicit control-flow primitives verification [TEST-FLOW-004]

- **Traces**: `REQ-FLOW-004`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; static/signals, `show` `hidden`, `when`/`switch` (`Mapping`), `each` `(FlowUI, T)->None`, `key`, builder count `1`
- **Pass-Criteria**: SHALL hold: `show` `hidden`; `None`/unmatched empty; `each` `(ui, item)`, unkeyed rebuild, dup `WebComPyException`; builder runs once.

#### Scenario: Traced requirement 004 holds

- **WHEN** static values and signals drive `ui.show`, `ui.when` (with/without `otherwise`), `ui.switch` (`Mapping` cases: match, unmatched w/ `default=None`, `default`), and `ui.each` (keyed, unkeyed, duplicate key)
- **THEN** `hidden`, empty fallbacks, scoped `FlowUI` branches, keyed updates/unkeyed rebuilds, duplicate-key `WebComPyException`, and builder count `1` SHALL hold

### Requirement: FlowUI input Signal return and cls forwarding verification [TEST-FLOW-005]

- **Traces**: `REQ-FLOW-005`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; auto/caller `Signal[T]`, bridged controls, outside-form `validators=` `WebComPyException`, `cls`, all-method `class_name` `TypeError`
- **Pass-Criteria**: SHALL hold: live `Signal[T]`; bridging; non-`None` `validators=` outside `parameter_form` raises `WebComPyException`; `cls` forwards; legacy kwargs `TypeError`.

#### Scenario: Traced requirement 005 holds

- **WHEN** flow inputs run with auto-created and passed `Signal` values, bridged controls, `validators=` (incl. `()`) outside `parameter_form` (incl. `Combobox`/`data_editor`), `cls` on supported methods, and `class_name` on widget and non-DOM methods (`ui.slot`)
- **THEN** signal sync, bridging, `WebComPyException` for outside-form `validators=`, class forwarding, and all-method `TypeError` rejection SHALL hold

### Requirement: ParameterForm committed-Signal context verification [TEST-FLOW-006]

- **Traces**: `REQ-FLOW-006`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `parameter_form`, `field=`+`validators=`/`value=`, non-writable `SignalBase`, `data_editor`, `name`/`"field_N"`, outer/branch `dispose()`
- **Pass-Criteria**: SHALL hold: `dirty` sync; bad binds raise; `data_editor` `REQ-UIEDIT-009`/bind; blank/dup `name`; outer/branch `dispose()`; nesting raises.

#### Scenario: Traced requirement 006 holds

- **WHEN** `parameter_form` runs edits (explicit `name`, blank `name=""`, auto `"field_N"` collision, `field=`+`validators=` incl. `()`, `field=`+`value=None`/`[...]`, non-writable `SignalBase`+`validators=`, raw-Signal, `ui.data_editor` without validators/`value=None`/bad non-`Signal` `123`/`Signal[list[dict]]`/`field=` `list[dict]` vs `None`/non-`list` (`Field(Signal(({"a": 1},)))`)/non-`dict`/`Signal(None)`/`Signal(({"a": 1},))`/`Signal([User(...)])`/`QueryResult`, dup `name`), Reset/Apply, abort, post-exit outer-builder and child-branch callback failures, and nesting
- **THEN** `dirty`, `WebComPyException` on `field=`+`validators=` (incl. `()`), dual `field=`+`value=` (incl. `value=None`), and non-writable `SignalBase`+`validators=`, `ui.data_editor` `Field`/`[]`/non-`Signal` `TypeError` per `REQ-UIEDIT-009`/direct `Signal` & `field=` `list[dict]` bind/`WebComPyException` on `QueryResult` and `None`/non-`list`/non-`dict` external `Signal`/`field=`, `on_apply` keys and HTML `name` forwarding, blank/dup `WebComPyException`, abort and post-exit outer/branch `form.dispose()` paths, and nesting `WebComPyException` SHALL hold

### Requirement: webcompy.ui wrappers, Streamlit aliases, and DataTable overload verification [TEST-FLOW-007]

- **Traces**: `REQ-FLOW-007`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `ui.toggle`→`Switch`, `ui.switch`, `ui.link_button`, aliases, `ui.data_table` overloads & bad `selection`
- **Pass-Criteria**: SHALL hold: `toggle`→`Switch`; `switch` flow; `link_button` `default` slot; aliases; `data_table` returns/`ValueError`.

#### Scenario: Traced requirement 007 holds

- **WHEN** `ui.toggle`, `ui.switch`, `ui.link_button`, aliases (`ui.metric`, `ui.columns`, `ui.expander`, `ui.file_uploader`), and unselected/`"single"`/`"multi"`/invalid `"bad"` `ui.data_table` calls render
- **THEN** `webcompy-switch`, control flow, `LinkButton` `default` slot, alias elements, selection return types, and `ValueError` SHALL match pass criteria

### Requirement: FlowUI write and write_stream delegation and cancellation verification [TEST-FLOW-008]

- **Traces**: `REQ-FLOW-008`
- **Tier**: `tier-1`
- **Boundary-Classes**: `end-user`; `ui.write` (`ElementAbstract`, `bytes`, lazy `QueryResult`, rows, scalars/`[]`), `ui.write_stream` sync/async errors, `CancelledError`
- **Pass-Criteria**: SHALL hold: `bytes`→`Figure`, rows→`DataTable`; `write_stream` sync-eager, `render=False`, keeps chunks & `REQ-REACT-019` on `Exception` (not `CancelledError`).

#### Scenario: Traced requirement 008 holds

- **WHEN** `ui.write` gets `ElementAbstract`, `bytes`, lazy `QueryResult`, `[{"a": 1}]`, mixed types, `[1, 2, 3]`, `[]`, and `ui.write_stream` runs non-`str` chunks, sync and async mid-stream `Exception`s, unmount raising `asyncio.CancelledError`, and non-live client
- **THEN** delegation (`bytes`->`Figure`, no eager `webcompy.data` import), `ReadonlySignal[str]`, sync-eager, `render=False` / non-live async `""`, sync+async prior-chunk retention via `REQ-REACT-019`, and clean `asyncio.CancelledError` exit without error reporting SHALL hold

### Requirement: webcompy.flow strict ty static typing verification [TEST-FLOW-009]

- **Traces**: `REQ-FLOW-009`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `uv run ty check` on 1-arg `@router.page`, 2-arg overloads, `ui.data_table`, `Signal[T]`, `ReadonlySignal[str]`, zero ignores
- **Pass-Criteria**: SHALL hold: `uv run ty check` exits `0` with zero diagnostics across all typing tests and zero `# type: ignore`/`# ty: ignore`/`# pyright: ignore`.

#### Scenario: Traced requirement 009 holds

- **WHEN** `uv run ty check` runs on the `webcompy.flow` implementation and typing test suite (incl. 1-arg `@router.page`)
- **THEN** type checking SHALL pass with zero errors and zero ignore suppressions

### Requirement: Outside-form ui.data_editor Signal synchronization verification [TEST-FLOW-010]

- **Traces**: `REQ-FLOW-010`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `field=`, `SignalBase`, `None`/rows, `QueryResult[R]` sync, copy isolation, dirty/invalid, ready vs non-ready `reset_token`, unmount
- **Pass-Criteria**: SHALL hold: returns; ready seed; copy isolation; dirty kept; ready `reset_token` reverts; `[]` loading/error/`None`/invalid/bad `row_key`; zero leaked observers.

#### Scenario: Traced requirement 010 holds

- **WHEN** `ui.data_editor` runs outside `parameter_form` with `field=my_field`, `value=sig`, omitted/`None`/row-`Sequence` `value`, and read-only `QueryResult[R]` (initial ready seed, initial `error`/`is_loading=True`+invalid `data`, materialization setup failure such as invalid `num_rows`/`row_key` or `error=None` invalid `data`, clean refetch, valid edit mutating caller `on_change` payload plus dirty refetch incl. invalid-only edits, live invalid `data` while dirty, `reset_token` bump during ready vs `is_loading`/`error`/`None`, unmount, and caller `on_change`/`on_diff`)
- **THEN** returned `Signal` identity, `[]` for `None`/omitted, read-only `QueryResult.data`, immediate ready seed, zero leaked observers on materialization error or unmount, independent `on_change` copy isolation, draft preservation (incl. invalid-only edits) on dirty refetch, ready `reset_token` revert to current normalized `QueryResult.data`, `[]` sync while clean loading/error/`None`, on `reset_token` bump during loading/error/`None`, on live invalid `data` while dirty, and on failed `row_key` re-baseline (initial error/loading defers; `DataEditor` reports `TypeError`/`ValueError` once via `REQ-REACT-019`), and caller callback invocation SHALL hold

### Requirement: FlowUI scientific adapter dispatch and option forwarding verification [TEST-FLOW-011]

- **Traces**: `REQ-FLOW-011`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `write()` dispatch (`DataFrame`/Arrow/1D-2D vs 0D-3D `ndarray`/`dict`/Matplotlib/PIL), `dpi`/`close_figure`, `max_rows`, 0-row schema, zero ignores
- **Pass-Criteria**: SHALL hold: dispatch matches target component; options forward; 0-row `data_editor` keeps schema; `ty check` passes with zero ignores.

#### Scenario: Traced requirement 011 holds

- **WHEN** `FlowUI.write()`, `FlowUI.figure()`, `FlowUI.data_table()`, `FlowUI.data_editor()`, and chart wrappers run with scientific objects and adapter options under unit tests and `ty check`
- **THEN** component dispatch, option forwarding, 0-row schema preservation, and zero-ignore strict typing SHALL hold

### Requirement: FlowUI data_table controlled-mode and typing verification [TEST-FLOW-012]

- **Traces**: `REQ-FLOW-012`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; 3 selection overloads, `filter_query` and 14 controlled args forwarded, page-2 `manual_pagination=True` + `row_key=None` selection, zero ignores under `ty check`
- **Pass-Criteria**: SHALL hold: all options forward across all overloads; page-2 selection returns current-page rows; `ty check` passes with zero diagnostics and zero ignore directives.

#### Scenario: Traced requirement 012 holds

- **WHEN** `FlowUI.data_table()` renders controlled page-2 single/multi selection and `ty check` inspects all three overloads
- **THEN** forwarded props, selected row payloads, and zero-ignore strict typing SHALL match pass criteria
