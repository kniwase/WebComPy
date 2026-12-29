# Proposal: Core-Built-In Imperative UI Builder (`webcompy.flow`)

## Why

Python data scientists and backend engineers migrating from Streamlit want top-to-bottom imperative authoring (`x = ui.slider(...)`, `with ui.sidebar(): ...`) without sacrificing WebComPy's fine-grained reactivity, typed `Router`/`SubRouter`, `webcompy.data` engine, or four-package topology (`INV-PKGTOP-001`). Introducing `webcompy.flow` as a PEP 562 lazy submodule inside core `webcompy`—strictly delegating all widgets to `webcompy.ui` with zero custom DOM/CSS widgets and zero meta-framework wrapper—delivers Streamlit-level ergonomics as a first-class WebComPy component authoring style.

## What Changes

- **PEP 562 lazy core submodule `webcompy.flow`** (preserving the four-package topology; no fifth package and no `KitApp` meta-framework):
  - `@define_flow_component(custom_element_name=..., *, display=..., cls=...)`: compiles a top-to-bottom builder function into a standard `ComponentGenerator`, supporting four `@overload` signatures (sync/async x 1-arg returning `ComponentGenerator[Any]` for `REQ-ROUTER-031` compatibility / 2-arg returning `ComponentGenerator[P]`): `(ui: FlowUI, context: ComponentContext[P]) -> None` and `(ui: FlowUI) -> None`. Tag derivation matches `@define_component`, raising `WebComPyComponentException` for single-word names lacking an explicit hyphenated tag or bare `@define_flow_component` without parentheses.
  - **Double-decorator routing**: composes cleanly with `@router.page(...)`, `@sub.page(...)`, `@sub.layout`, and `@router.not_found` stacked outside `@define_flow_component(...)`; host options (`custom_element_name`, `display`, `cls`) belong on the inner `@define_flow_component` per fail-closed router rules.
  - **Bidirectional interop**: flow components render inside `webcompy.elements` / `reactive_view` like any component; inside `FlowUI`, `ui.mount(target, *, span=..., grow=..., shrink=..., width=..., height=..., align=..., justify=..., padding=..., cls=...)` embeds external `ComponentGenerator[Any]` or `ElementAbstract` instances (omitting any wrapper when all layout/`cls` kwargs are omitted to preserve `REQ-ROUTER-012` for `RouterView()`, mapping layout kwargs to CSS otherwise, and rejecting invalid targets with `TypeError`), and `ui.slot(name="default")` projects parent slots.
  - **Four explicit control-flow primitives** (rejecting implicit `@ui.dynamic` re-execution): `with ui.show(cond):` (boolean `hidden` toggle), `ui.when(cond, then, otherwise=None)` (`then`/`otherwise`: `(ui: FlowUI) -> None`), `ui.switch(value, cases, default=None)` (`cases: Mapping[T, Callable[[FlowUI], None]]`, standard Python `==`/hash lookup), and `ui.each(items, render_fn, key=None)` (`render_fn: (ui: FlowUI, item: T) -> None`, `key: Callable[[T], str | int] | None = None`; all accepting static values or `SignalBase[T]`).
  - **Widget wrappers, return conventions, and Streamlit aliases**: thin delegation wrappers for `webcompy.ui` components (including `feat-ui-charts-and-media` and `feat-ui-data-editor-and-selection`, mapping `webcompy.ui.Switch` to `ui.toggle(...)` so `ui.switch(...)` remains reserved for control flow, and `ui.link_button(label, href, ...)` passing `label` into `LinkButton`'s `default` slot) with transparent `cls: ClassValue` on widget/layout/`parameter_form`/`write_stream`/`mount` methods (all `FlowUI` methods rejecting legacy `class_name`/`class_*` with `TypeError`), raw `Signal[T]` returns on inputs (auto-creating `use_state` or binding a passed `Signal`, auto-bridging `value`+`on_change` for raw-Signal controls, rejecting non-`None` `validators=` outside `with ui.parameter_form():` with `WebComPyException`), committed-only `Signal[T]` inside `with ui.parameter_form(on_apply=...) as form:` (rejecting dual `field=` + `value=` including `value=None` via sentinel with `WebComPyException`, non-empty `name` forwarding + blank/duplicate `WebComPyException` or collision-free auto `"field_N"` keys without HTML `name`, `ui.data_editor` always wrapped in `Field` rejecting `QueryResult[R]` with `WebComPyException` and seeding non-`Signal` `None`/omitted value as `[]` while rejecting `Signal(None)`, `field.value=None`, and non-`dict` external rows with `WebComPyException`, exception-safe `form.dispose()` on aborted exits and post-exit outer-builder or child-branch failures, and nested-block `WebComPyException`), outside-`parameter_form` `ui.data_editor` returning a synchronized `Signal` (including read-only `QueryResult[R]` updated directly from `DataEditor`'s state transitions via a package-internal sync bridge, with zero duplicate or leaked observers on materialization error), `@overload`-typed `ui.data_table(...)` returning `None` or a selection `Signal` (invalid `selection` raising `ValueError`), common Streamlit aliases (`metric`, `columns`, `expander`, `file_uploader`), and pure-delegation `ui.write(*args)` (unconditional `bytes -> Figure`) / `ui.write_stream(stream) -> ReadonlySignal[str]` (delegating to `ui.Markdown`, `AsyncSchedulerPort.schedule(..., render=False)`, and `is_live_client()`, containing mid-stream `Exception`s — never `asyncio.CancelledError` — on both sync and async iterables via `REQ-REACT-019` while retaining prior chunks).
- **Worker `.zip` pruning**: extends `webcompy_cli` AST import inspection and worker archive building (`make_worker_webcompy_zip` and `make_worker_deps_zip`) to omit `webcompy/flow/` alongside `webcompy/ui/` for workers that do not import either (UI-only workers retain the full archive).
- **Documentation & static typing**: adds `docs_app/documents/migration_from_streamlit.md` (ordered `from-jinja2-fastapi`, `from-streamlit`, `compatibility-notes` per `REQ-DOCSSITE-023`) with an interactive demo (`docs_app/static/_demos/migration_flow/app.py`, registered in `docs_app/static/_demos/standard.html` `APP_PACKAGES`), API reference coverage, `llms.txt` coverage, and `ty check` typing tests with zero ignore directives (`# type: ignore`, `# ty: ignore`, `# pyright: ignore`).

## Capabilities

### New Capabilities

- `flow-ui`: Core-built-in PEP 562 lazy `webcompy.flow` imperative UI builder (`FlowUI`, `@define_flow_component`, control flows, `ui.mount`/`ui.slot`, `webcompy.ui` wrappers, `ParameterForm` committed signals, `DataTable` selection overloads, `write`/`write_stream`).
- `flow-ui-testing`: Deterministic verification specification mapping every `REQ-FLOW-*` requirement 1-to-1 to test tiers, boundary classes, and pass criteria.
- `flow-ui-invariants`: Permanent structural invariants enforcing zero custom DOM/CSS widget ownership in `webcompy.flow`, strict delegation to `webcompy.ui`, and no fifth package or meta-framework wrapper.

### Modified Capabilities

- `architecture-invariants`: Adds `flow` to the PEP 562 lazy top-level exports list (`INV-ARCH-012`).
- `dependency-resolver`: Extends worker archive pruning (`REQ-DEPRES-013`) and its verification (`TEST-DEPRES-013`) so non-UI/non-flow workers exclude both `webcompy/ui/` and `webcompy/flow/`.
- `ui-parameter-controls`: Adds optional pre-constructed `controller: ParameterFormController` injection and `register()` support (`REQ-UIPARAM-011`, `TEST-UIPARAM-011`) on `ParameterFormController(fields=None, on_apply=None)` so `with ui.parameter_form() as form:` delegates directly to `webcompy.ui.ParameterForm`.
- `docs-site-documents`: Adds `migration_from_streamlit.md` and interactive `webcompy.flow` demo (`REQ-DOCSSITE-053`), updates Migration page ordering (`REQ-DOCSSITE-023`), and narrows `REQ-DOCSSITE-051` and `REQ-DOCSSITE-052` to permit `webcompy.flow` migration demos and Streamlit-migration / Flow UI API docs examples.
- `docs-api-reference`: Extends API reference generator coverage to `webcompy.flow` exports.
- `docs-llms-txt`: Extends LLM documentation bundles and preamble coverage to `webcompy.flow` idioms within byte budgets.

## Behavior Boundaries Affected

- `api`: Adds `webcompy.flow` (`FlowUI`, `@define_flow_component`, typed overloads, widget wrappers, `ui.toggle`, aliases, control flows), optional `ParameterForm` `controller` injection (`REQ-UIPARAM-011`), and `docs_app` migration/API/LLM documentation.
- `end-user`: Renders fine-grained reactive UI trees authored imperatively, with committed `ParameterForm` staging, streaming `write_stream` via `ui.Markdown`, ordered Migration docs, and interactive Streamlit migration demo.
- `contract`: Extends PEP 562 lazy top-level loading (`INV-ARCH-012`) and worker `.zip` AST pruning (`REQ-DEPRES-013`) to exclude `webcompy/flow/` when unused.

## Impact

- Affected packages: `packages/webcompy` (`webcompy/flow/`, `webcompy/__init__.py`, `webcompy/ui/headless/_parameter_form.py`, `webcompy/ui/components/_parameter_form.py`, `webcompy/ui/headless/_data_editor.py`, `webcompy/ui/components/_data_editor.py`), `packages/webcompy-cli` (`_dependency_resolver.py`, `_wheel_builder.py`, `_build.py`), `tests/acceptance/`, `tests/unit/`, `tests/invariants/`, `e2e/docs/`, `docs_app/`, `scripts/`, `tests/.dualrun/`, `openspec/SPEC_INDEX.md`, and `.agents/skills/webcompy-review/SKILL.md`.
- Prerequisites: `refactor-component-styling`, `feat-ui-design-system-and-layout`, `feat-ui-parameter-controls`, and `feat-ui-workbench-and-data` are already merged/archived on `main`. Pending prerequisites: `feat-ui-science-and-rich-views`, `feat-ui-advanced-and-chat`, `feat-ui-charts-and-media`, and `feat-ui-data-editor-and-selection`.

## Non-goals

- Creating a fifth workspace distribution (e.g., `webcompy-kit`) or a `KitApp` meta-framework replacing `WebComPyApp` / `Router`.
- Implementing Streamlit's top-to-bottom full-script rerun model (`st.rerun()` / `@ui.dynamic` implicit reruns) or `st.session_state` global dict emulation.
- Owning private DOM elements or stylesheets inside `webcompy.flow` (all widgets MUST live in `webcompy.ui`).
- Modifying pre-existing active proposal `feat-ui-advanced-and-chat`; Task 3.1 verifies its landed `Combobox`, `RangeSlider`, and `CodeInput` prop signatures once merged.
