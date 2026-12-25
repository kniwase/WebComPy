# Tasks

## 1. API Reference Surface and Export Gate

- [x] 1.1 Update `scripts/generate_api_reference.py` metadata and enforce `__all__` completeness checks for `webcompy.html` and `webcompy.reactive_view` in `--check` mode, update `docs_app/documents/api_core_elements_routing.md` frontmatter and author regions (noting non-`__all__` namespace aliases `html.input`, `html.map`, `html.object`), regenerate API docs, and add `tests/unit/test_api_reference_html_dsl.py`; verify `python3 scripts/generate_api_reference.py --check`, `python3 scripts/check-docstrings.py`, and `uv run python -m pytest tests/unit/test_api_reference_html_dsl.py tests/invariants/test_docs_api_reference.py --tb=short` pass (`REQ-DOCSAPI-004`).

## 2. Primary Guides and Low-Level Split

- [x] 2.1 Update `docs_app/documents/quickstart.md` and `basic_elements_events.md` to use `from webcompy.html import ...` exclusively (`tag(**attrs)[children]`, `tag[children]`, rich `cls`/`style`, `on_*`, `bind=`, `ref=`, `key=`, void tags, collision aliases) and add the view-style comparison table linking `/documents/advanced/programmatic-elements` (`REQ-DOCSSITE-049`); verify `uv run python -m webcompy generate --config docs_app.webcompy_config` succeeds.
- [x] 2.2 Update `docs_app/documents/basic_components.md` and `basic_routing.md` for `webcompy.html`, `slot()` projection, zero-arg/keyword/positional component calls, and `RouterLink[...]` subscript children without legacy `html.DIV`, `slots={...}`, or `text=[...]` examples (`REQ-DOCSSITE-049`); verify `uv run python -m webcompy generate --config docs_app.webcompy_config` succeeds.
- [x] 2.3 Add `/documents/basic/reactive-view` (`basic_reactive_view.md` / `basic_reactive_view.py`) and `/documents/advanced/programmatic-elements` (`programmatic_elements.md` / `programmatic_elements.py`), register both in `docs_app/docs_manifest.py`, regenerate `docs_app/docs_search_index.py`, and update manifest page count assertions (`89` -> `91`) in `tests/invariants/test_docs_llms.py` (`REQ-DOCSSITE-013`, `REQ-DOCSSITE-049`, `REQ-DOCSSITE-050`); verify `uv run python -m webcompy generate --config docs_app.webcompy_config`, `python3 scripts/generate_docs_search_index.py --check`, and `uv run python -m pytest tests/invariants/test_docs_manifest.py tests/invariants/test_docs_links.py tests/invariants/test_docs_page.py tests/invariants/test_docs_llms.py --tb=short` pass.

## 3. Tutorial Guides and Synchronized Demos

- [x] 3.1 Update `docs_app/documents/guides_overview.md`, `guides_step1_state.md`, `guides_step2_components.md`, `guides_step3_navigation.md`, and `docs_app/static/_demos/todo_tutorial/step1..3/app.py` to use `webcompy.html`, `slot()`/subscript slots, keyword/positional component calls, `RouterLink[...]`, and `with reactive_view:` (`REQ-DOCSSITE-049`, `REQ-DOCSSITE-050`); verify `uv run python -m pytest tests/unit/test_docs_demos.py --tb=short` and `uv run python -m webcompy generate --config docs_app.webcompy_config` pass.
- [x] 3.2 Update `docs_app/documents/guides_step4_forms.md`, `guides_step5_remote_data.md`, `guides_step6_deploy.md`, and `docs_app/static/_demos/todo_tutorial/step4..6/app.py` with `webcompy.html`, `bind=`, and `with reactive_view:` conditionals/lists (`REQ-DOCSSITE-049`, `REQ-DOCSSITE-050`); verify `uv run python -m pytest tests/unit/test_docs_demos.py --tb=short` and `uv run python -m webcompy generate --config docs_app.webcompy_config` pass.

## 4. Interactive Demos

- [x] 4.1 Refresh `docs_app/static/_demos/helloworld/app.py` and `docs_app/documents/example_hello_world.md` with `webcompy.html` (`REQ-DOCSSITE-049`); verify `uv run python -m pytest tests/unit/test_docs_demos.py --tb=short` and `uv run python -m webcompy generate --config docs_app.webcompy_config` pass.
- [x] 4.2 Refresh `docs_app/static/_demos/todo/app.py` and `docs_app/documents/example_todo.md` with `webcompy.html`, `TodoPanel` (`slot()`), rich `cls`/`style` dicts, filter buttons, `with reactive_view() as list_view:`, keyed list comprehension, and conditional empty state, and add filter/empty-state assertions in `tests/unit/test_docs_demos.py` (`REQ-DOCSSITE-050`); verify `uv run python -m pytest tests/unit/test_docs_demos.py --tb=short` and `uv run python -m webcompy generate --config docs_app.webcompy_config` pass.

## 5. LLM Documentation

- [ ] 5.1 Update `docs_app/llms_preamble.md` with a canonical `webcompy.html` + `slot()` + `with reactive_view:` example (imported from `webcompy.reactive_view`, covering decoration-time grammar rules and linking `/documents/advanced/programmatic-elements` for low-level primitives), regenerate `docs_app/docs_search_index.py`, and verify `python3 scripts/check_llms_docs.py`, `python3 scripts/check-doc-spec-refs.py`, and `python3 scripts/generate_docs_search_index.py --check` pass (`REQ-DOCSLLMS-008`).

## 6. Docs E2E and End-to-End Verification

- [ ] 6.1 Update `e2e/docs/test_quickstart.py`, `test_basic_elements_events.py`, `test_basic_components.py`, `test_basic_routing.py`, `test_api_reference.py`, `test_advanced_integration.py`, and `test_llms_txt.py`, add `e2e/docs/test_basic_reactive_view.py` (registered in `scripts/run-e2e-tests.sh` under `docs-documents`), and verify `scripts/run-e2e-tests.sh --file <path> --serving-mode=static` passes for each changed file.
- [ ] 6.2 Update `e2e/docs/test_guides_tutorial.py`, `test_examples_hello_world.py`, and `test_examples_todo.py` (adding filter and empty-state assertions), and verify `docs-documents` (`prod` and `static`), `docs-home`, `docs-demos`, `python3 scripts/audit_specs.py --strict --check-legacy`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, and `uv run python -m pytest tests/ --tb=short` all pass.
