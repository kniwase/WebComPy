# Tasks: feat-docs-flow-ui-tutorial

## 1. Standalone Flow UI Tutorial Demos & Shell Whitelist

- [ ] 1.1 Create `docs_app/static/_demos/flow_tutorial/step1/app.py` (Experiment Metrics Dashboard Step 1: `@define_flow_component()`, `columns`, `card`, `select`/`slider` signals, `stat` KPIs) and verify zero external requests and zero `webcompy.elements.raw` usage.
- [ ] 1.2 Create `docs_app/static/_demos/flow_tutorial/step2/app.py` (Step 2: adds `tabs`, `data_table` with filtering/selection, and native SVG `line_chart`/`bar_chart`).
- [ ] 1.3 Create `docs_app/static/_demos/flow_tutorial/step3/app.py` (Step 3: adds `with ui.parameter_form():` staged commits, `data_editor` inline editing, and `ui.when`/`ui.each` reactive feedback).
- [ ] 1.4 Create `docs_app/static/_demos/flow_tutorial/step4/app.py` (Step 4: adds `ui.mount()` embedding a custom declarative `@define_component()` summary badge alongside the complete dashboard).
- [ ] 1.5 Add `"flow_tutorial/step1": []`, `"flow_tutorial/step2": []`, `"flow_tutorial/step3": []`, and `"flow_tutorial/step4": []` to `APP_PACKAGES` in `docs_app/static/_demos/standard.html`, and run `uv run ty check docs_app/static/_demos/flow_tutorial/`.

## 2. Guides Overview, Four Tutorial Pages & Manifest Grouping

- [ ] 2.1 Update `docs_app/documents/guides_overview.md` into a two-track chooser comparing **Web App Tutorial (Declarative)** (6-step ToDo app) and **Data App Tutorial (Flow UI)** (4-step Experiment Metrics Dashboard) with direct links to both tracks and `/documents/basic/flow-ui`.
- [ ] 2.2 Author `docs_app/documents/guides_flow_step1.md` through `docs_app/documents/guides_flow_step4.md` (progressive curriculum following `REQ-DOCSSITE-014` conventions, introducing only concepts from Getting Started or earlier steps in the track, and covering double-decorator routing + static deployment in Step 4).
- [ ] 2.3 Create `docs_app/pages/document/guides_flow_step1.py` through `docs_app/pages/document/guides_flow_step4.py` embedding `/_demos/standard.html?app=flow_tutorial/step{1..4}` via `DemoFrame` and fetching display source from `/_demos/flow_tutorial/step{1..4}/app.py`.
- [ ] 2.4 Update `docs_app/docs_manifest.py`: set `group="Web App Tutorial (Declarative)"` on the six existing ToDo entries (preserving `/documents/guides/todo-*` URLs unchanged) and register the four new `Flow Step 1`–`Flow Step 4` entries under `group="Data App Tutorial (Flow UI)"` (`flow-layout-and-metrics`, `flow-tables-and-charts`, `flow-forms-and-editing`, `flow-custom-components-and-deploy`), wiring their routes/exports.

## 3. LLM Docs Regeneration & Protected/E2E Test Updates

- [ ] 3.1 Validate dynamically served `llms.txt`, `llms-small.txt`, and `llms-full.txt` routes (`docs_app/_llms.py`) with `uv run python scripts/check_llms_docs.py` (`llms.txt < 50,000` B, `llms-small.txt < 300,000` B, zero drift).
- [ ] 3.2 Update `tests/invariants/test_docs_manifest.py` (add `"Web App Tutorial (Declarative)"` and `"Data App Tutorial (Flow UI)"` to expected `li.docs-sidebar-group` list) and `tests/invariants/test_docs_llms.py` (page count `102 -> 106`, demo count `26 -> 30`); note `approved-protected-test-edit` PR label per `INV-TESTPATH-013`.
- [ ] 3.3 Update `e2e/docs/test_guides_tutorial.py` so `Step 6: Deploy` asserts Next link `"Flow Step 1: Layout & Metrics"`, add `e2e/docs/test_guides_flow_tutorial.py` covering `Guides Overview`, both sidebar group headers, all four Flow tutorial demos in light/dark mode, and `Flow Step 4` Next link `"Components"`, and register the new E2E file in `DOCS_GROUPS["docs-documents"]` in `scripts/run-e2e-tests.sh`.

## 4. Verification, Spec Index & Review Skill Sync

- [ ] 4.1 Run static and invariant suites: `uv run ty check`, `uv run pytest tests/invariants/test_docs_manifest.py tests/invariants/test_docs_links.py tests/invariants/test_docs_llms.py`, and `uv run python scripts/check_llms_docs.py`.
- [ ] 4.2 Run docs E2E verification via `scripts/run-e2e-tests.sh` for `docs-documents` covering both `test_guides_tutorial.py` and `test_guides_flow_tutorial.py`.
- [ ] 4.3 Update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` with `REQ-DOCSSITE-058` and `REQ-DEMOISO-019`, then verify with `openspec validate --specs --strict` and `uv run python scripts/audit_specs.py --strict --check-legacy`.
