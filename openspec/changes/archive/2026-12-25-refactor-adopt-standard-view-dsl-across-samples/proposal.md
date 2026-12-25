# Proposal: Standardize All Project Templates, Deployment Blueprints, Live Demos, and Documentation Samples on `webcompy.html` and `with reactive_view:`

## Why

Adopting `webcompy.html` (`tag(**attrs)[children]`, `slot()`) and `with reactive_view:` as the official standard WebComPy notation requires more than adding new guides: every code artifact that developers copy or AI agents learn from — `webcompy init` starter templates, reference deployment blueprints (`templates/*`), all 22 interactive live demo apps (16 standalone demos plus the 6 `todo_tutorial` steps under `docs_app/static/_demos/*`, 8 of which were migrated in PR #385), all 91 documentation markdown pages, the `docs_app` shell, layout, shared components, pages, and home-page hero preview, core docstring examples, repository `README` files, and `.agents/skills/` authoring instructions — must consistently use the new standard syntax so legacy `html.DIV({}, ...)` boilerplate never leaks into new projects.

## What Changes

- **`webcompy init` project scaffolding migration (`packages/webcompy-cli/src/webcompy_cli/template_data/`)**
  - Rewrite all 6 scaffolded starter components (`root.py`, `navigation.py`, `home.py`, `input.py`, `fizzbuzz.py`, `not_found.py`) to use `from webcompy.html import ...`, zero-arg/keyword component invocation, `RouterLink[...]` subscript children, `bind=`, `on_click=`, and `with reactive_view:` conditionals and list comprehensions, eliminating uppercase `html.DIV` / `switch` / `repeat` boilerplate from newly initialized apps.
- **Reference deployment blueprints migration (`templates/`)**
  - Rewrite UI components in `templates/fastapi-aurora-pg/sales_app/app.py`, `templates/cloudflare-d1-edge/edge_app/app.py`, and `templates/closed-network-spcs/warehouse_app/app.py` to use `webcompy.html` and `with reactive_view:` (the template `README.md` files contain no legacy Python snippets).
- **Remaining interactive demo suite migration (`docs_app/static/_demos/`)**
  - Following PR #385 (`helloworld`, `todo`, and `todo_tutorial/step1..step6` already migrated), migrate all Python element trees across the remaining 14 interactive demo applications (`routing`, `teleport`, `transition`, `ui_form_controls`, `fetch_sample`, `fetch_middleware_mock`, `rpc_middleware_mock`, `i18n_playground`, `storage_sync`, `local_sqlite_analytics`, `matplotlib_sample`, `migration_users` Python views, `web_workers`, `worker_matplotlib`) to `webcompy.html`, using `slot()` where slot content is projected and `with reactive_view:` where conditionals, lists, or derived expressions appear, preserving rendered DOM structure and E2E selectors.
- **`docs_app` application UI and metadata extraction updates (22 UI files + `_llms.py`)**
  - Migrate `docs_app/templates/home.py` (including the hero code showcase), `docs_app/layout/__init__.py`, `docs_app/layout/document.py` (hoisting pager `use_computed` bindings into setup scope), all 7 files under `docs_app/components/` (`demo_display.py`, `docs_page.py`, `docs_search.py`, `docs_sidebar.py`, `navigation.py`, `theme_toggle.py`, `ui.py`), and all 12 UI page files under `docs_app/pages/` (`home.py`, `not_found.py`, `document/home.py`, `document/disclosure.py`, `document/overlay.py`, `document/ui_primitives.py`, and `document/guides_step1_state.py` through `document/guides_step6_deploy.py`) to the new standard syntax while preserving DOM parity, lazy slots for reopenable overlays, and scoped styles. `docs_app/_llms.py` also adds keyword `demo_path=` extraction so migrated `DemoDisplay(demo_path=...)` calls continue resolving demo sources.
- **Core docstring examples, documentation pages (91 total), READMEs, and Agent Skills migration**
  - Update legacy docstring examples in `packages/webcompy/src/webcompy/components/_generator.py`, `packages/webcompy/src/webcompy/template/_css_template.py`, and `packages/webcompy/src/webcompy/components/_reactive_scoped_style.py`, and regenerate `docs_app/documents/api_*.md` via `scripts/generate_api_reference.py`.
  - Migrate Python element snippets across the remaining 40 documentation pages under `docs_app/documents/*.md` (Basic, Example including `example_forms.md`, Advanced Rendering/Integration/Realtime/RPC, UI Primitives/Controls/Overlay/Disclosure, Data Layer, Server & Testing), and align ancillary legacy mentions in the 4 exception/template pages (`basic_template_html.md`, `migration_from_jinja2_fastapi.md`, `migration_compatibility_notes.md`, `example_i18n_playground.md`). Per `REQ-DOCSSITE-049`, uppercase `html.*` backward-compatibility reference stays exclusively in `programmatic_elements.md` (`/documents/advanced/programmatic-elements`), while `render_template(...)` examples stay on HTML-template and Jinja2-migration pages.
  - Update `README.md`, `README.ja.md`, `packages/webcompy/README.md`, `.agents/skills/webcompy-component-development/SKILL.md`, and `.agents/skills/webcompy-docs-development/SKILL.md` to prescribe `webcompy.html` + `with reactive_view:` (imported from `webcompy.reactive_view`) as the default standard.

## Behavior Boundaries Affected

- `end-user`: All 22 live demo apps on `webcompy.net`, the `docs_app` shell, layout, components, inline UI pages, and home-page showcase, and apps scaffolded via `webcompy init` or deployment blueprints render identical accessible DOM trees and interactive behaviors using the new standard syntax.
- `api`: `python -m webcompy init` generates starter components authored exclusively with `webcompy.html`, `RouterLink[...]`, and `with reactive_view:`; core docstring examples, repository READMEs, documentation pages, and AI agent skills standardize on the new notation.

## Known Issues Addressed

- Eliminates split-brain examples where remaining guides, `webcompy init` templates, deployment blueprints, `docs_app` UI modules, READMEs, or docstring-generated API Reference excerpts still emit legacy uppercase `html.DIV({}, ...)` / `slots={...}` syntax after the new DSL became the framework standard.

## Non-goals

- Removing or deprecating runtime support for uppercase `html.DIV({...}, ...)` or `render_template(...)` (existing user applications and backward-compatibility acceptance/unit tests continue to run unmodified).
- Migrating internal framework `html.DIV` usages in `packages/webcompy/src/webcompy/app/_root_component.py` and `packages/webcompy-testing/src/webcompy_testing/browser_runner/_runner.py`, low-level `create_element()` internals in `packages/webcompy/src/webcompy/ui/headless/` and `code_block/`, or `e2e/core/` test fixture apps.
- Rewriting historical unit tests whose explicit purpose is testing legacy `html.DIV`, `switch()`, `repeat()`, or `render_template()` contracts.

## Capabilities

### Modified Capabilities

- `cli` (`REQ-CLI-052`) and `cli-testing` (`TEST-CLI-052`)
- `docs-site-documents` (`REQ-DOCSSITE-051`, `REQ-DOCSSITE-052`)
