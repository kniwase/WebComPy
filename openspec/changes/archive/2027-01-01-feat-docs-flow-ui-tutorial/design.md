# Design: feat-docs-flow-ui-tutorial

## 1. Prerequisite & Sequencing

This change builds directly on **`feat-docs-flow-ui-guide`** (which adds `/documents/basic/flow-ui`, updates Home/Getting Started/READMEs, and sets baseline counts to `102` pages / `26` demos). It MUST be implemented and archived after `feat-docs-flow-ui-guide`.

## 2. Two-Track `Guides` Manifest & Sidebar Grouping

`docs_app/docs_manifest.py` already supports an optional `group: str | None` field on `DocEntry`, which renders `<li class="docs-sidebar-group">` sub-headers whenever consecutive entries change group while keeping route generation and Prev/Next traversal flat in manifest order (`REQ-DOCSSITE-017`).

### Manifest Order in `Guides`

| # | Slug | Title | Group | Demo App |
|---|---|---|---|---|
| 0 | `guides/overview` | `Overview` | `None` | — |
| 1 | `guides/todo-app-shell` | `Step 1: App Shell` | `Web App Tutorial (Declarative)` | `todo_tutorial/step1` |
| 2 | `guides/todo-components` | `Step 2: Components` | `Web App Tutorial (Declarative)` | `todo_tutorial/step2` |
| 3 | `guides/todo-navigation` | `Step 3: Navigation` | `Web App Tutorial (Declarative)` | `todo_tutorial/step3` |
| 4 | `guides/todo-forms` | `Step 4: Forms` | `Web App Tutorial (Declarative)` | `todo_tutorial/step4` |
| 5 | `guides/todo-remote-data` | `Step 5: Remote Data` | `Web App Tutorial (Declarative)` | `todo_tutorial/step5` |
| 6 | `guides/todo-deploy` | `Step 6: Deploy` | `Web App Tutorial (Declarative)` | `todo_tutorial/step6` |
| 7 | `guides/flow-layout-and-metrics` | `Flow Step 1: Layout & Metrics` | `Data App Tutorial (Flow UI)` | `flow_tutorial/step1` |
| 8 | `guides/flow-tables-and-charts` | `Flow Step 2: Tables & Charts` | `Data App Tutorial (Flow UI)` | `flow_tutorial/step2` |
| 9 | `guides/flow-forms-and-editing` | `Flow Step 3: Forms & Editing` | `Data App Tutorial (Flow UI)` | `flow_tutorial/step3` |
| 10 | `guides/flow-custom-components-and-deploy` | `Flow Step 4: Custom Components & Deploy` | `Data App Tutorial (Flow UI)` | `flow_tutorial/step4` |

**Design decisions**:
- **Zero breaking URLs**: Every existing `/documents/guides/todo-*` URL and page title remains untouched.
- **Zero label collisions**: Prefixing the new track titles with `Flow Step 1:`..`Flow Step 4:` avoids duplicate sidebar/Prev-Next labels with `Step 1:`..`Step 6:`.
- **Unbroken Prev/Next**: Prev/Next continues to walk manifest order (`Step 6: Deploy` -> `Flow Step 1: Layout & Metrics` -> ... -> `Flow Step 4: Custom Components & Deploy` -> `Components`).

## 3. Progressive Curriculum: 4-Step Experiment Metrics Dashboard

All four steps progressively build the same cohesive domain app—an offline **Experiment Metrics Dashboard**—using synthetic in-memory data and zero external packages:

1. **Flow Step 1: Layout & Metrics (`/documents/guides/flow-layout-and-metrics`)**:
   - Introduces `@define_flow_component()`, `with ui.columns()`, `with ui.card()`, `ui.select` (experiment filter), `ui.slider` (threshold), and `ui.stat` / `ui.metric` KPI cards driven by `Computed` signals.
   - Demo: `docs_app/static/_demos/flow_tutorial/step1/app.py`.
2. **Flow Step 2: Tables & Charts (`/documents/guides/flow-tables-and-charts`)**:
   - Extends Step 1 with `ui.tabs([...])` (`TabItem` dicts), `ui.data_table(..., selection="single")` showing filtered runs, and zero-dependency native SVG `ui.line_chart` + `ui.bar_chart` reflecting the active filters and selected run.
   - Demo: `docs_app/static/_demos/flow_tutorial/step2/app.py`.
3. **Flow Step 3: Forms & Editing (`/documents/guides/flow-forms-and-editing`)**:
   - Extends Step 2 with `with ui.parameter_form(apply_label="Apply Parameters"):` (staged commit signals that only recompute metrics on Apply/Reset), `ui.data_editor` for inline run/target editing, and `ui.when` / `ui.each` reactive status feedback.
   - Demo: `docs_app/static/_demos/flow_tutorial/step3/app.py`.
4. **Flow Step 4: Custom Components & Deploy (`/documents/guides/flow-custom-components-and-deploy`)**:
   - Extends Step 3 by embedding a reusable declarative `@define_component()` status/summary widget via `ui.mount(...)`, explains double-decorator routing (`@router.page` over `@define_flow_component`), and provides a concise static build & deployment checklist (`uv run python -m webcompy generate`).
   - Demo: `docs_app/static/_demos/flow_tutorial/step4/app.py`.

Each page follows `guides_step1_state.py`'s exact structure: Markdown prose (`docs_app/documents/guides_flow_step{1..4}.md`) + embedded `DemoFrame` (`/_demos/standard.html?app=flow_tutorial/step{1..4}`) + runtime-fetched source block (`/_demos/flow_tutorial/step{1..4}/app.py`, zero inlined source strings per `REQ-DEMOISO-004`).

## 4. `standard.html` Whitelist & `llms.txt` Impact

- Add `"flow_tutorial/step1": []`, `"flow_tutorial/step2": []`, `"flow_tutorial/step3": []`, `"flow_tutorial/step4": []` to `APP_PACKAGES` in `docs_app/static/_demos/standard.html`.
- `Guides` is **not** in `SMALL_SECTIONS`, so `llms-small.txt` size is unaffected (~0 B delta). `llms.txt` adds 4 index lines (~600–800 B), staying comfortably under the `50,000` B limit.

## 5. Protected Tests & E2E Updates

- `tests/invariants/test_docs_manifest.py`: Update expected `li.docs-sidebar-group` list to include `"Web App Tutorial (Declarative)"` and `"Data App Tutorial (Flow UI)"` before the four `Advanced Usage` groups.
- `tests/invariants/test_docs_llms.py`: Update counts `102 -> 106` pages and `26 -> 30` demos.
- Modifying `tests/invariants/test_docs_*.py` requires the `approved-protected-test-edit` PR label per `INV-TESTPATH-013`.
- `e2e/docs/test_guides_tutorial.py`: Update the assertion on `Step 6: Deploy`'s Next link (`"Components"` -> `"Flow Step 1: Layout & Metrics"`).
- Add `e2e/docs/test_guides_flow_tutorial.py` verifying `Guides Overview` track links, sidebar group headers, all four Flow tutorial demos (interactive updates, WCAG AA contrast in light/dark mode, zero console errors, zero failed network requests), and `Flow Step 4`'s Next link to `"Components"`, and register it in `DOCS_GROUPS["docs-documents"]` in `scripts/run-e2e-tests.sh`.
