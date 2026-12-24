# Proposal: Standardize All Project Templates, Deployment Blueprints, Live Demos, and Documentation Samples on `webcompy.html` and `with reactive_view:`

## Why

Adopting `webcompy.html` (`tag(**attrs)[children]`, `slot()`) and `with reactive_view:` as the official standard WebComPy notation requires more than adding new guides: every code artifact that developers copy or AI agents learn from — `webcompy init` starter templates, reference deployment blueprints (`templates/*`), all 22 interactive live demo apps (16 standalone demos plus the 6 `todo_tutorial` steps under `docs_app/static/_demos/*`), all 89 documentation markdown pages, the `docs_app` home-page hero preview and components, repository `README` files, and `.agents/skills/` authoring instructions — must consistently use the new standard syntax so legacy `html.DIV({}, ...)` boilerplate never leaks into new projects.

## What Changes

- **`webcompy init` project scaffolding migration (`packages/webcompy-cli/src/webcompy_cli/template_data/`)**
  - Rewrite all scaffolded starter components (`root.py`, `navigation.py`, `home.py`, `input.py`, `fizzbuzz.py`, `not_found.py`) to use `from webcompy.html import ...`, zero-arg/keyword component invocation, `RouterLink[...]` subscript children, `bind=`, `on_click=`, and `with reactive_view:` conditionals and list comprehensions, eliminating uppercase `html.DIV` / `switch` / `repeat` boilerplate from newly initialized apps.
- **Reference deployment blueprints migration (`templates/`)**
  - Rewrite UI components in `templates/fastapi-aurora-pg/sales_app/app.py`, `templates/cloudflare-d1-edge/edge_app/app.py`, and `templates/closed-network-spcs/warehouse_app/app.py` (plus their `README.md` snippets) to use `webcompy.html` and `with reactive_view:`.
- **Complete interactive demo suite migration (`docs_app/static/_demos/`)**
  - Migrate all Python element trees across all 22 interactive demo applications (16 standalone demos plus `todo_tutorial/step1..step6` across 17 directories: `helloworld`, `todo`, `todo_tutorial/step1..step6`, `fetch_sample`, `fetch_middleware_mock`, `rpc_middleware_mock`, `routing`, `i18n_playground`, `local_sqlite_analytics`, `matplotlib_sample`, `migration_users` Python views, `storage_sync`, `teleport`, `transition`, `ui_form_controls`, `web_workers`, `worker_matplotlib`) to `webcompy.html`, using `slot()` where slot content is projected and `with reactive_view:` where conditionals, lists, or derived expressions appear, preserving rendered DOM structure and E2E selectors.
- **Repository-wide documentation snippets, `docs_app` views, READMEs, and Agent Skills migration**
  - Migrate code examples across all 89 documentation pages under `docs_app/documents/*.md` (Basic, Guides, Examples, Advanced Rendering/Integration/Realtime/RPC, UI Primitives/Controls/Overlay/Disclosure, Data Layer, Server & Testing), confining uppercase `html.DIV` strictly to a dedicated backward-compatibility note in `basic_elements_events.md` and retaining `render_template` only on HTML-template, template/markdown API reference, and Jinja2-migration pages (`basic_template_html.md`, `api_core_template_markdown.md`, `migration_from_jinja2_fastapi.md`, `migration_compatibility_notes.md`).
  - Migrate `docs_app/templates/home.py` (hero code showcase) and `docs_app/components/*.py` / `docs_app/layout/*.py` to the new standard syntax.
  - Update `README.md`, `README.ja.md`, `packages/webcompy/README.md`, and `.agents/skills/webcompy-component-development/SKILL.md` (plus companion skills) to prescribe `webcompy.html` + `with reactive_view:` (imported from `webcompy.reactive_view`) as the default standard.

## Behavior Boundaries Affected

- `end-user`: All 22 live demo apps on `webcompy.net`, the `docs_app` shell and home-page showcase, and apps scaffolded via `webcompy init` or deployment blueprints render identical accessible DOM trees and interactive behaviors using the new standard syntax.
- `api`: `python -m webcompy init` generates starter components authored exclusively with `webcompy.html`, `RouterLink[...]`, and `with reactive_view:`; repository READMEs, documentation pages, and AI agent skills standardize on the new notation.

## Known Issues Addressed

- Eliminates split-brain examples where some guides, `webcompy init` templates, or deployment blueprints still emit legacy uppercase `html.DIV({}, ...)` syntax after the new DSL becomes the framework standard.

## Non-goals

- Removing or deprecating runtime support for uppercase `html.DIV({...}, ...)` or `render_template(...)` (existing user applications and backward-compatibility acceptance/unit tests continue to run unmodified).
- Rewriting historical unit tests whose explicit purpose is testing legacy `html.DIV`, `switch()`, `repeat()`, or `render_template()` contracts.

## Capabilities

### Modified Capabilities

- `cli` (`REQ-CLI-052`) and `cli-testing` (`TEST-CLI-052`)
- `docs-site-documents` (`REQ-DOCSSITE-051`, `REQ-DOCSSITE-052`)
