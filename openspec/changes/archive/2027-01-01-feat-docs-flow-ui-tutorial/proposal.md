# Proposal: feat-docs-flow-ui-tutorial

## Why

Once `feat-docs-flow-ui-guide` introduces `Basic Usage > Flow UI` and dual-entry positioning, readers who want a hands-on, step-by-step tutorial still only find the six-step declarative ToDo app under `Guides` (`/documents/guides/todo-*`).

- Non-frontend Python developers (data scientists, analysts, backend engineers) learn best by building a realistic interactive data dashboard/workbench top-down with `webcompy.flow`—covering layout/KPIs, tables/SVG charts, staged `parameter_form` + `DataEditor` editing, and `ui.mount()` interop + static deployment—rather than re-implementing a ToDo list.
- Re-implementing the same ToDo app in `FlowUI` would feel repetitive and under-showcase `FlowUI`'s real strengths (`stat`/`metric`, `data_table`, native SVG `line_chart`/`bar_chart`, `parameter_form`, `data_editor`, and mixing custom `@define_component()` pieces).
- Existing `REQ-DOCSSITE-015` restricts `Guides` to a single six-step ToDo track, and `REQ-DOCSSITE-017` scopes sidebar `group` sub-headers only to `Advanced Usage`.

This change (dependent on `feat-docs-flow-ui-guide`) upgrades `Guides` into a **two-track tutorial hub** preserving all existing `/documents/guides/todo-*` URLs under `"Web App Tutorial (Declarative)"` and adding a four-step `"Data App Tutorial (Flow UI)"` track backed by four standalone offline demos.

## What Changes

1. **Two-track `Guides` hub & sidebar grouping (`docs_app/docs_manifest.py`, `docs_app/documents/guides_overview.md`)**:
   - Update `docs_app/documents/guides_overview.md` into a two-track chooser comparing **Web App Tutorial (Declarative)** (6-step ToDo app) and **Data App Tutorial (Flow UI)** (4-step Experiment/Metrics Dashboard), helping readers pick a track based on their background and app goal.
   - Apply `group="Web App Tutorial (Declarative)"` to the existing six ToDo step entries (preserving all existing `/documents/guides/todo-*` routes unchanged) and `group="Data App Tutorial (Flow UI)"` to the four new Flow UI tutorial entries.
   - Update page/demo counts (`102 -> 106` pages, `26 -> 30` demos).
2. **Four-step Data App Tutorial (Flow UI) + four standalone live demos**:
   - Register four new manifest entries under `/documents/guides/` with distinct step labels (avoiding label collision with `Step 1:`–`Step 6:`):
     1. `Flow Step 1: Layout & Metrics` (`/documents/guides/flow-layout-and-metrics`) — `docs_app/static/_demos/flow_tutorial/step1/app.py` (`@define_flow_component()`, `columns`, `card`, `select`/`slider` signals, `stat`/`metric` KPIs).
     2. `Flow Step 2: Tables & Charts` (`/documents/guides/flow-tables-and-charts`) — `docs_app/static/_demos/flow_tutorial/step2/app.py` (`data_table` with filtering/selection, native SVG `line_chart` / `bar_chart`, `tabs`).
     3. `Flow Step 3: Forms & Editing` (`/documents/guides/flow-forms-and-editing`) — `docs_app/static/_demos/flow_tutorial/step3/app.py` (`with ui.parameter_form():` staged commits, `data_editor` inline row editing, `ui.when`/`ui.each` reactive feedback).
     4. `Flow Step 4: Custom Components & Deploy` (`/documents/guides/flow-custom-components-and-deploy`) — `docs_app/static/_demos/flow_tutorial/step4/app.py` (`ui.mount()` embedding a custom declarative `@define_component()`, double-decorator routing overview, and static build/deploy checklist).
   - Whitelist `"flow_tutorial/step1": []` through `"flow_tutorial/step4": []` in `docs_app/static/_demos/standard.html` `APP_PACKAGES`.
   - Embed each demo via `DemoFrame` + fetched source display in `docs_app/pages/document/guides_flow_step1.py`..`guides_flow_step4.py`.
3. **Invariant, link, LLM-docs, and E2E test updates**:
   - Update `tests/invariants/test_docs_manifest.py` (expected `li.docs-sidebar-group` list adds `"Web App Tutorial (Declarative)"` and `"Data App Tutorial (Flow UI)"`), `tests/invariants/test_docs_llms.py` (`102 -> 106` pages, `26 -> 30` demos), and `e2e/docs/test_guides_tutorial.py` (`Step 6: Deploy` Next link now advances to `Flow Step 1: Layout & Metrics`, and `Flow Step 4: Custom Components & Deploy` Next link advances to `Components`).
   - Add Playwright E2E coverage for all four Flow UI tutorial steps registered in `DOCS_GROUPS["docs-documents"]` in `scripts/run-e2e-tests.sh`.

## Known Issues Addressed

- `Guides` currently offers only a declarative ToDo tutorial, leaving non-frontend Python developers without a progressive, build-to-completion `FlowUI` learning path.
- `REQ-DOCSSITE-015` and `REQ-DOCSSITE-017` currently constrain `Guides` to a single track and sidebar `group` headers exclusively to `Advanced Usage`.

## Non-goals

- Renaming or redirecting any existing `/documents/guides/todo-*` URLs or altering the six ToDo step demos.
- Adding `Guides` to `SMALL_SECTIONS` in `llms-small.txt` (Guides remains link-indexed in `llms.txt` and full-inlined in `llms-full.txt`).
- Introducing server-side database dependencies or external network calls into the four tutorial demos (all four run offline on static hosting with synthetic in-memory datasets).
- Modifying `webcompy.flow` or `webcompy.ui` runtime APIs.

## Behavior Boundaries

- **End-User (`docs-site-documents`)**: Two-track `Guides Overview`, sidebar group sub-headers in `Guides`, four progressive Flow UI tutorial pages with isolated live demos and fetched source, unbroken `/documents/guides/todo-*` routes, and Prev/Next manifest-order traversal.
- **Contract (`demo-iframe-isolation`)**: Whitelisting `flow_tutorial/step1` through `flow_tutorial/step4` in `standard.html` with zero extra CDN packages for offline Direct Pyodide execution.
