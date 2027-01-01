# Proposal: feat-docs-flow-ui-guide

## Why

`webcompy.flow` (`FlowUI` / `@define_flow_component()`) is now part of core `webcompy`, enabling Python developers without web-framework background to build reactive, interactive apps in pure Python while interoperating seamlessly with declarative `@define_component()` components. However, today `webcompy.flow` is only discoverable inside `/documents/migration/from-streamlit` and `/documents/api/flow`:

- New users landing on the Home page, `README.md`, `README.ja.md`, Getting Started (`what-is-webcompy`, `why-webcompy`, `quickstart`), or Basic Usage never see that WebComPy supports both declarative HTML DSL and imperative `FlowUI` on the same reactive core.
- Non-Streamlit Python developers (data scientists, backend engineers, internal-tool authors) who want an imperative builder have no core learning guide in Basic Usage; they must stumble onto a migration guide framed around `st.*`.
- Existing `docs-site-documents` requirements (`REQ-DOCSSITE-045`, `REQ-DOCSSITE-051`, `REQ-DOCSSITE-052`) currently restrict `webcompy.flow` examples strictly to Streamlit migration and API Reference pages.

This change establishes a balanced dual-entry positioning across entry pages and adds a dedicated **Basic Usage > Flow UI** guide with a slim live interactive demo, while keeping the declarative `webcompy.elements` DSL as the primary foundation for component authoring.

## What Changes

1. **New Basic Usage page (`/documents/basic/flow-ui`) + slim live demo (`/_demos/standard.html?app=basic_flow_ui`)**:
   - Register `basic-flow-ui` in `docs_app/docs_manifest.py` immediately after `basic-reactive-view` in `Basic Usage` (total pages: `101 -> 102`, total demos: `25 -> 26`).
   - Author `docs_app/documents/basic_flow_ui.md` covering when to choose declarative DSL vs `FlowUI`, `@define_flow_component()` (1-arg and 2-arg forms + tag derivation), reactive input widgets returning `Signal[T]`, layout containers (`with ui.columns()`, `with ui.card()`, `with ui.expander()`, `ui.tabs([...])`), `with ui.parameter_form():` staged commits, explicit control flow (`show`, `when`, `switch`, `each`), bidirectional interop (`ui.mount()`, `ui.slot()`, and mounting a Flow component inside declarative JSX/DSL), and double-decorator routing (`@router.page` over `@define_flow_component`).
   - Add a slim (~60–80 line) standalone demo `docs_app/static/_demos/basic_flow_ui/app.py`, whitelisted in `docs_app/static/_demos/standard.html` `APP_PACKAGES` with `[]` extra packages, and embedded via `docs_app/pages/document/basic_flow_ui.py` (`DemoFrame` + fetched source display).
2. **Dual-entry positioning across Home, Getting Started, Basic Components, Migration, READMEs, and `llms_preamble.md`**:
   - `docs_app/templates/home.py`: Keep 6 feature cards (zero orphan slots) by combining Jinja2/Streamlit migration into one card and adding a dedicated `"Flow UI"` card; add a concise 6–7 line `@define_flow_component()` snippet alongside the declarative counter snippet in the `Try it in a minute` teaser.
   - `docs_app/documents/what_is_webcompy.md`, `why_webcompy.md`, `quickstart.md`, `basic_components.md`: Present declarative `webcompy.elements` + `reactive_view` and imperative `webcompy.flow` as two authoring styles on the same reactive/Pyodide core, with clear guidance on when to pick each and how to mix them.
   - `docs_app/documents/migration_from_streamlit.md`: Refocus on Streamlit-specific `st.*` mapping and fine-grained Signal vs script-rerun differences, delegating general `FlowUI` basics to `/documents/basic/flow-ui` with reciprocal links (`basic_flow_ui.md` <-> `api_flow.md` & `migration_from_streamlit.md`).
   - `README.md`, `README.ja.md`, and `docs_app/llms_preamble.md`: Add concise `FlowUI` overview/snippet and authoring-style selection guidance while keeping `llms.txt` (`< 50,000` B) and `llms-small.txt` (`< 300,000` B) comfortably under budget.
3. **Invariant, link, LLM-docs, and E2E test updates**:
   - Update `tests/invariants/test_docs_llms.py` (counts `101 -> 102`, `25 -> 26`), `tests/invariants/test_docs_links.py` (reciprocal link assertions), `tests/unit/test_docs_llms.py` (if count-sensitive), and add Playwright E2E coverage for `/documents/basic/flow-ui` registered in `scripts/run-e2e-tests.sh`.

## Known Issues Addressed

- `webcompy.flow` is invisible from the Home page, READMEs, Getting Started, and Basic Usage, causing non-frontend Python developers to miss the imperative API unless they browse Migration or API Reference.
- `docs_app/documents/migration_from_streamlit.md` currently doubles as the only narrative introduction to `FlowUI`, mixing Streamlit migration concerns with core `FlowUI` onboarding.
- Existing `REQ-DOCSSITE-045`, `REQ-DOCSSITE-051`, and `REQ-DOCSSITE-052` disallow `webcompy.flow` snippets on Home, Getting Started, Basic Usage, and READMEs.

## Non-goals

- Adding a multi-step Flow UI tutorial track under `Guides` (deferred to follow-up proposal `feat-docs-flow-ui-tutorial`).
- Modifying any runtime behavior, public API, or component signatures of `webcompy.flow`, `webcompy.ui`, or `webcompy.elements`.
- Replacing declarative `webcompy.elements` examples across existing Basic, Advanced, UI Components, or Guides pages.
- Changing `llms.txt` or `llms-small.txt` byte-budget thresholds (`50,000` B / `300,000` B).

## Behavior Boundaries

- **End-User (`docs-site-documents`)**: Navigation structure (`Basic Usage > Flow UI`), Home landing bands, Getting Started / Basic / Migration / README prose and examples, and interactive live demo rendering and WCAG AA contrast in both light and dark themes.
- **Contract (`demo-iframe-isolation`)**: Whitelisting `basic_flow_ui: []` in the shared static demo shell (`standard.html`) for offline Direct Pyodide execution with zero CDN packages.
