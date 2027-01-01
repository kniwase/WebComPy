# Tasks: feat-docs-flow-ui-guide

## 1. Slim Live Demo & Demo Shell Whitelist

- [x] 1.1 Create `docs_app/static/_demos/basic_flow_ui/app.py` (~60–80 lines, <= 3 KB) demonstrating `@define_flow_component()`, `Signal`-returning inputs (`text_input`, `slider`, `toggle`), `columns`/`card` layout, `ui.when`/`ui.each`, and `ui.mount()` with a small declarative `@define_component()` badge; verify zero external network requests and zero `webcompy.elements.raw` calls.
- [x] 1.2 Add `basic_flow_ui: []` to `APP_PACKAGES` in `docs_app/static/_demos/standard.html`.
- [x] 1.3 Verify demo imports and static typing with `uv run ty check docs_app/static/_demos/basic_flow_ui/app.py`.

## 2. Basic Usage > Flow UI Page & Manifest Registration

- [x] 2.1 Author `docs_app/documents/basic_flow_ui.md` (<= 12 KB) following `REQ-DOCSSITE-014` conventions (flat `title`/`description` frontmatter, lead paragraph, H2 sections covering `@define_flow_component()`, inputs & layout, `parameter_form`, control flow `show`/`when`/`switch`/`each`, `ui.mount()`/`ui.slot()` & double-decorator routing, live demo intro, and `Next steps` linking to `/documents/api/flow`, `/documents/migration/from-streamlit`, `/documents/ui/primitives`, `/documents/basic/components`).
- [x] 2.2 Create `docs_app/pages/document/basic_flow_ui.py` embedding `/_demos/standard.html?app=basic_flow_ui` via `DemoFrame` and fetching display source from `/_demos/basic_flow_ui/app.py` (no inlined source literals).
- [x] 2.3 Register `basic-flow-ui` (`/documents/basic/flow-ui`) in `docs_app/docs_manifest.py` immediately after `basic-reactive-view` inside `Basic Usage`, and wire its route/page export.

## 3. Home, Getting Started, Migration, READMEs & LLM Preamble

- [x] 3.1 Update `docs_app/templates/home.py`: merge Jinja2/Streamlit migration into one feature card and add a dedicated `"Flow UI"` feature card (preserving exactly 6 cards / zero orphan slots), and add a 6–7 line `@define_flow_component()` snippet under `Try it in a minute` with symmetric code-block vertical spacing (`REQ-DOCSSITE-046`).
- [x] 3.2 Update `docs_app/documents/what_is_webcompy.md`, `why_webcompy.md`, `quickstart.md`, and `basic_components.md` to present declarative `webcompy.elements` and imperative `webcompy.flow` as peer authoring styles on the same reactive core with links to `/documents/basic/flow-ui`.
- [x] 3.3 Refine `docs_app/documents/migration_from_streamlit.md` to focus on `st.*` mapping and signal-vs-rerun semantics while cross-linking `/documents/basic/flow-ui` and `/documents/api/flow`; add a reciprocal link from `docs_app/documents/api_flow.md` to `/documents/basic/flow-ui` if not already present.
- [x] 3.4 Update `README.md`, `README.ja.md`, and `docs_app/llms_preamble.md` (<= 400 B addition for declarative vs `FlowUI` selection guidance).

## 4. LLM Docs Regeneration & Protected/Unit Test Updates

- [x] 4.1 Validate dynamically served `llms.txt`, `llms-small.txt`, and `llms-full.txt` routes (`docs_app/_llms.py`) by running `uv run python scripts/check_llms_docs.py` to confirm `llms.txt < 50,000` B and `llms-small.txt < 300,000` B with zero drift.
- [x] 4.2 Update `tests/invariants/test_docs_llms.py` (page count `101 -> 102`, demo count `25 -> 26`) and `tests/invariants/test_docs_links.py` (add reciprocal link assertions for `basic_flow_ui.md` <-> `api_flow.md` and `migration_from_streamlit.md`); note `approved-protected-test-edit` PR label per `INV-TESTPATH-013`.
- [x] 4.3 Add Playwright E2E test coverage for `/documents/basic/flow-ui` (verifying iframe load, interactive input/toggle updates, `ui.mount()` badge rendering, fetched source display, light/dark contrast, and zero console errors) and register the test file in `DOCS_GROUPS["docs-documents"]` in `scripts/run-e2e-tests.sh`.

## 5. Verification, Spec Index & Review Skill Sync

- [x] 5.1 Run full static and unit/invariant checks: `uv run ty check`, `uv run pytest tests/invariants/test_docs_manifest.py tests/invariants/test_docs_links.py tests/invariants/test_docs_llms.py`, and `uv run python scripts/check_llms_docs.py`.
- [x] 5.2 Run docs E2E verification via `scripts/run-e2e-tests.sh` for the `docs-documents` group covering `/documents/basic/flow-ui` and Home page.
- [x] 5.3 Update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` with `REQ-DOCSSITE-056`, `REQ-DOCSSITE-057`, and `REQ-DEMOISO-018`, then verify with `openspec validate --specs --strict` and `uv run python scripts/audit_specs.py --strict --check-legacy`.
