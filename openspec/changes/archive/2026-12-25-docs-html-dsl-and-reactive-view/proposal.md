# Proposal: Document HTML Expression DSL and `with reactive_view:` Across Guides, Demos, API Reference, and LLM Docs

## Why

Once `feat-html-expression-dsl` and `feat-reactive-view-block` land, WebComPy's documentation site (`docs_app/`), interactive demos, generated API reference pages, and LLM context files (`llms_preamble.md`, `llms.txt`, `llms-small.txt`, `llms-full.txt`) must standardize on `webcompy.html` (`tag(**attrs)[children]`), `slot()`, `RouterLink[...]`, and `with reactive_view:` as the sole primary Python view authoring workflow. Low-level programmatic element primitives and backward-compatibility syntax notes belong in a dedicated Advanced guide and the API Reference instead of cluttering onboarding guides.

## What Changes

- **Standard-only primary guides (`docs_app/documents/`)**
  - Update Quickstart, Elements & Events, Components, Routing (`RouterLink[...]`), and the six-step tutorial guides (plus `todo_tutorial/step1..6/app.py`) to teach `from webcompy.html import ...` (`div(cls=...)[...]`, `slot(...)`, zero-arg/keyword/positional component props) and `with reactive_view:` / `with reactive_view() as handle:` exclusively, without legacy uppercase `html.DIV(...)`, `event()`, `noderef`, `slots={...}`, or `RouterLink(text=[...])` boilerplate.
  - Add a dedicated Basic Usage page `/documents/basic/reactive-view` (`basic_reactive_view.md`) immediately after Elements & Events, updating `REQ-DOCSSITE-013`.
  - Add a view-style comparison table contrasting `webcompy.html` + `with reactive_view:`, `render_template()` HTML strings, and programmatic primitives.
- **Advanced programmatic & low-level elements guide (`docs_app/documents/programmatic_elements.md`)**
  - Add `/documents/advanced/programmatic-elements` under `Architecture & Integration` (after `Persistence Patterns` and before `Internationalization`) documenting `ElementFactory(tag_name)`, `Element`, `create_element()`, `switch()` / `repeat()` for dynamic/non-`.py` environments, programmatic `slots={...}` forwarding, custom hyphenated/colon DOM events, and a concise backward-compatibility table for legacy syntax.
- **Interactive live demos (`docs_app/static/_demos/`)**
  - Refresh `helloworld`, `todo`, and `todo_tutorial/step1..6` demos to exercise `webcompy.html`, rich `cls`/`style` dictionaries, `slot()`, `RouterLink[...]`, and `with reactive_view:` conditionals and keyed list comprehensions in Direct Pyodide.
- **Generated API reference, search index, and `llms.txt` synchronization**
  - Enforce `__all__` export completeness checks for `webcompy.html` and `webcompy.reactive_view` in `scripts/generate_api_reference.py`, update `docs_app/documents/api_core_elements_routing.md` metadata/author regions (noting non-`__all__` namespace aliases `html.input`, `html.map`, `html.object`), regenerate `docs_app/docs_search_index.py`, and update `docs_app/llms_preamble.md` within configured byte budgets.

## Behavior Boundaries Affected

- `end-user`: Documentation readers and interactive demo visitors on `webcompy.net` learn and interact with live Direct Pyodide examples using `webcompy.html`, `slot()`, `RouterLink[...]`, and `with reactive_view:`, while advanced/plugin/framework developers consult `/documents/advanced/programmatic-elements`.
- `api`: Generated API reference documents, `--check` export verification, and `/llms.txt` (`llms-small.txt`, `llms-full.txt`) document the `webcompy.html` and `webcompy.reactive_view` public surfaces.

## Non-goals

- Changing framework runtime behavior in `packages/webcompy` (all runtime semantics belong to `feat-html-expression-dsl` and `feat-reactive-view-block`).
- Removing runtime support for uppercase `html.DIV()`, `render_template()`, or `render_markdown()`.
- Migrating `webcompy init` templates, `templates/*` blueprints, the other 14 non-target demos, `docs_app` shell/home UI, READMEs, or agent skills (covered by `refactor-adopt-standard-view-dsl-across-samples`).

## Capabilities

### Modified Capabilities

- `docs-site-documents` (`REQ-DOCSSITE-013`, `REQ-DOCSSITE-049`, `REQ-DOCSSITE-050`)
- `docs-api-reference` (`REQ-DOCSAPI-004`)
- `docs-llms-txt` (`REQ-DOCSLLMS-008`)
