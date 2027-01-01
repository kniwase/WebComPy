# Design: feat-docs-flow-ui-guide

## 1. Information Architecture & Positioning

WebComPy serves two overlapping audiences on the same reactive, Direct Pyodide core:

1. **Frontend-experienced Python developers** who want component composition, explicit DOM control, CSS modules, and template/DSL precision via `webcompy.elements` + `reactive_view`.
2. **Non-frontend Python developers** (data scientists, backend engineers, internal-tool authors) who want to build interactive apps top-down with `webcompy.flow` (`FlowUI`) without authoring HTML tags or CSS layouts.

Because `@define_flow_component()` returns a standard `ComponentGenerator` and `ui.mount()` embeds any standard component or element, the two styles are **not separate frameworks or modes**—they compose freely inside the same app and router.

### Page Placement in `docs_app/docs_manifest.py`

Insert `basic-flow-ui` inside `Basic Usage` right after `basic-reactive-view`:

1. `Components` (`/documents/basic/components`)
2. `HTML Templates` (`/documents/basic/html-templates`)
3. `Reactive State` (`/documents/basic/reactive-state`)
4. `Elements & Events` (`/documents/basic/elements-and-events`)
5. `Reactive View` (`/documents/basic/reactive-view`)
6. **`Flow UI`** (`/documents/basic/flow-ui`)  <-- **NEW**
7. `Markdown Documents` (`/documents/basic/markdown-documents`)
...

**Concept-dependency check (`REQ-DOCSSITE-013`)**: By placing `Flow UI` after `Reactive State`, `Elements & Events`, and `Reactive View`, readers already understand `Signal`, `@define_component()`, and reactive updates before seeing how `FlowUI` wraps signals and mounts declarative components.

## 2. `Basic Usage > Flow UI` Page & Slim Live Demo

### Markdown Content (`docs_app/documents/basic_flow_ui.md`)

Follows `REQ-DOCSSITE-014` conventions (flat `title`/`description` frontmatter, lead paragraph, H2 sections, closing `Next steps` with rendered `/documents/...` URLs):

- **Lead**: What `webcompy.flow` is, when to pick it vs `webcompy.elements`, and how both share the same `Signal` and component core.
- **H2: Defining a Flow Component**: `@define_flow_component()` 1-arg and 2-arg forms, automatic tag derivation (`SalesPanel` -> `sales-panel`), and explicit tag names for single-word functions.
- **H2: Reactive Inputs and Layout**: Calling `ui.text_input`, `ui.slider`, `ui.select` to obtain bound `Signal[T]` values; structuring views with `with ui.columns()`, `with ui.card()`, `with ui.expander()`, and `ui.tabs([...])`.
- **H2: Staged Submissions with `parameter_form`**: Using `with ui.parameter_form(apply_label="Apply"):` so returned signals update only on valid submit.
- **H2: Explicit Control Flow**: Comparing `with ui.show(cond):`, `ui.when(cond, then=..., otherwise=...)`, `ui.switch(...)`, and `ui.each(items, render_fn, key=...)`.
- **H2: Mixing Declarative and Flow Components**: Embedding a declarative `@define_component()` inside Flow via `ui.mount(MyBadge(label=...))`, projecting slots via `ui.slot()`, mounting a Flow component inside declarative `webcompy.elements`, and double-decorator routing (`@router.page` outside `@define_flow_component`, host options on inner decorator).
- **H2: Live Demo**: Anchor section paired with the embedded iframe and fetched source code.
- **H2: Next steps**: Links to `/documents/api/flow`, `/documents/migration/from-streamlit`, `/documents/ui/primitives`, and `/documents/basic/components`.

### Slim Live Demo (`docs_app/static/_demos/basic_flow_ui/app.py`)

- Target size: **~60–80 lines** (keeps `llms-small.txt` growth well under budget; see Section 4).
- Demonstrates in one compact, self-contained interactive widget (no external network requests, no extra Pyodide packages):
  - A small declarative `@define_component()` badge (`StatusChip`) built with `webcompy.elements`.
  - A `@define_flow_component()` panel (`FlowQuickDemo`) combining:
    - `ui.text_input` + `ui.slider` + `ui.toggle` returning live `Signal`s,
    - `with ui.columns(2):` and `with ui.card():` layout,
    - `ui.when(...)` conditional status block and `ui.each(...)` keyed list preview,
    - `ui.mount(StatusChip(...))` demonstrating seamless declarative-inside-Flow interop.
- Page wrapper `docs_app/pages/document/basic_flow_ui.py` follows the same `DemoFrame` + `fetch_demo_source` pattern as `migration_from_streamlit.py` (no inlined source strings, per `REQ-DEMOISO-004`).
- `docs_app/static/_demos/standard.html`: Add `basic_flow_ui: []` to `APP_PACKAGES`.

## 3. Entry Page & Cross-Doc Alignment

### Home Page (`docs_app/templates/home.py`)

- **Feature cards (keep exactly 6 cards — 3x2 desktop / 2x3 tablet / 1x6 mobile, zero orphan slots)**:
  1. Reactive Signals
  2. Component Architecture
  3. **Flow UI** (NEW: imperative top-down UI builder with `webcompy.flow`, auto-wired signals, and full interop with declarative components)
  4. Zero-Dependency UI Suite (84 themed components)
  5. Direct Pyodide & Workers
  6. Smooth Migration (merged card covering both Jinja2 + FastAPI and Streamlit migration paths)
- **Quick-start teaser (`Try it in a minute`)**:
  - Retain the single `uv` command block and the declarative `@define_component()` counter snippet.
  - Add a compact 6–7 line `@define_flow_component()` snippet right below ("Or build top-down with Flow UI:") with symmetric code-block vertical spacing (`REQ-DOCSSITE-046`) and zero duplicated installation instructions (`REQ-DOCSSITE-045`).

### Getting Started, Basic Components, Migration & READMEs

- `what_is_webcompy.md`: Add a concise "Two authoring styles, one reactive core" comparison (Declarative DSL vs Flow UI) with links to `/documents/basic/components` and `/documents/basic/flow-ui`.
- `why_webcompy.md`: Highlight how `webcompy.flow` lowers the barrier for Python developers without HTML/CSS experience while preserving the full escape hatch to declarative components (keeping the concrete "Why not" trade-offs intact).
- `quickstart.md`: Keep the primary declarative quickstart flow and add a short "Prefer top-down Python? Try Flow UI" callout section with a runnable snippet linking to `/documents/basic/flow-ui`.
- `basic_components.md`: Add a short note in the overview / Next steps pointing readers who prefer imperative top-down authoring to `/documents/basic/flow-ui`.
- `migration_from_streamlit.md`: Trim generic `FlowUI` tutorial prose that now lives in `/documents/basic/flow-ui`, keeping the page laser-focused on `st.*` side-by-side mapping, fine-grained signals vs script reruns, double-decorator routing, `ParameterForm` staging, and the interactive Streamlit-migration demo; link prominently to `/documents/basic/flow-ui` and `/documents/api/flow`.
- `README.md` & `README.ja.md`: Mention `webcompy.flow` in the feature summary and include a compact Flow UI snippet beside or below the declarative example.

## 4. `llms.txt` / `llms-small.txt` Byte-Budget Management

Measured baseline on `main`:
- `llms.txt`: `43,939` / `50,000` bytes (`6,061` B headroom).
- `llms-small.txt`: `255,432` / `300,000` bytes (`44,568` B headroom).

Because `Basic Usage` is in `SMALL_SECTIONS`, both `docs_app/documents/basic_flow_ui.md` and `docs_app/static/_demos/basic_flow_ui/app.py` are inlined into `llms-small.txt`.

- **Budget targets for this change**:
  - `docs_app/documents/basic_flow_ui.md`: `<= 12 KB`
  - `docs_app/static/_demos/basic_flow_ui/app.py`: `<= 3 KB` (~60–80 lines)
  - `docs_app/llms_preamble.md` addition: `<= 400 B` (brief rule explaining when LLMs should pick declarative `webcompy.elements` vs imperative `webcompy.flow`)
  - Net edits to Getting Started / Basic Components / Migration: `<= 3 KB`
  - Total projected `llms-small.txt` increase: `<= 18 KB` (leaving `> 26 KB` headroom under `300,000` B); `llms.txt` increase: `<= 600 B` (leaving `> 5 KB` headroom under `50,000` B).

## 5. Protected Tests, CI Gates & Governance

- Modifying `tests/invariants/test_docs_llms.py` (updating hardcoded counts `101 -> 102` and `25 -> 26`) and `tests/invariants/test_docs_links.py` (adding reciprocal link checks for `basic_flow_ui.md`) requires the `approved-protected-test-edit` PR label per `INV-TESTPATH-013`.
- Any new Playwright E2E test file under `e2e/docs/` MUST be added to `DOCS_GROUPS["docs-documents"]` in `scripts/run-e2e-tests.sh`.
- Verify dynamically served `llms.txt`, `llms-small.txt`, and `llms-full.txt` routes (`docs_app/_llms.py`) with `uv run python scripts/check_llms_docs.py`.
- Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` with the new `REQ-DOCSSITE-056`, `REQ-DOCSSITE-057`, and `REQ-DEMOISO-018` IDs during implementation/archive.
