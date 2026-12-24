# Proposal: Document HTML Expression DSL and `with reactive_view:` Across Guides, Demos, API Reference, and LLM Docs

## Why

Once `feat-html-expression-dsl` and `feat-reactive-view-block` land, WebComPy's documentation site (`docs_app/`), interactive demos, generated API reference pages, and LLM context files (`llms_preamble.md`, `llms.txt`, `llms-small.txt`, `llms-full.txt`) must present `webcompy.html` (`tag(**attrs)[children]`), `slot()`, and `with reactive_view:` as the recommended primary Python view authoring workflow while clearly situating legacy `html.DIV(...)` and `render_template(...)` as supported alternatives.

## What Changes

- **Primary authoring guides and tutorial updates (`docs_app/documents/`)**
  - Update Quickstart, Elements & Events, Components, Routing (`RouterLink[...]`), and the multi-step tutorial guides to lead with `from webcompy.html import ...` (`div(cls=...)[...]`, `slot(...)`, zero-arg/keyword component props) and introduce `with reactive_view:` / `with reactive_view() as handle:` in dedicated guide sections.
  - Add a side-by-side comparison table across the three supported view styles (`webcompy.html` + `with reactive_view:`, explicit `switch`/`repeat`/`use_computed`, and `render_template` HTML strings) so developers and AI agents choose the right tool per component.
- **Interactive live demos (`docs_app/static/_demos/`)**
  - Refresh the flagship Hello World and ToDo demos (or add an interactive Reactive View showcase demo) exercising `webcompy.html`, rich `cls` dictionaries, `slot()`, and `with reactive_view:` keyed list comprehensions in Direct Pyodide.
- **Generated API reference, search index, and `llms.txt` synchronization**
  - Register `webcompy.html` and `webcompy.reactive_view` in `scripts/_api_surface.py` / `scripts/generate_api_reference.py`, regenerate `docs_app/documents/api_*.md` and `docs_app/docs_search_index.py`, and update `docs_app/llms_preamble.md` within configured character budgets.

## Behavior Boundaries Affected

- `end-user`: Documentation readers and interactive demo visitors on `webcompy.net` view and interact with live Direct Pyodide examples of `webcompy.html`, `slot()`, and `with reactive_view:`.
- `api`: Generated API reference documents and `/llms.txt` (`llms-small.txt`, `llms-full.txt`) document the `webcompy.html` and `webcompy.reactive_view` public surfaces.

## Non-goals

- Changing framework runtime behavior in `packages/webcompy` (all runtime semantics belong to `feat-html-expression-dsl` and `feat-reactive-view-block`).
- Removing documentation for `render_template()`, `render_markdown()`, or uppercase `html.DIV()` factories.

## Capabilities

### Modified Capabilities

- `docs-site-documents` (`REQ-DOCSSITE-049`, `REQ-DOCSSITE-050`)
- `docs-api-reference` (`REQ-DOCSAPI-004`)
- `docs-llms-txt` (`REQ-DOCSLLMS-008`)
