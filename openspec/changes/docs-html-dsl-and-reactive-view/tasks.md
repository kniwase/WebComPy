# Tasks

## 1. API Reference Surface and Search Index Updates

- [ ] 1.1 Register `webcompy.html` and `webcompy.reactive_view` in `scripts/_api_surface.py` and `scripts/generate_api_reference.py` (grouping tag factories compactly while covering all public exports), regenerate `docs_app/documents/api_*.md`, and verify `python3 scripts/generate_api_reference.py --check` and `python3 scripts/check-docstrings.py` pass (`REQ-DOCSAPI-004`).

## 2. Primary Guides

- [ ] 2.1 Update `docs_app/documents/quickstart.md` and `basic_elements_events.md` to lead with `from webcompy.html import ...` (`tag(**attrs)[children]`, `tag[children]`, rich `cls` / `style`, `on_*`, `bind=`), add the three-style comparison table, and explain coexistence with uppercase `html.DIV` and `render_template` (`REQ-DOCSSITE-049`); verify `uv run python -m webcompy generate` succeeds.
- [ ] 2.2 Update `docs_app/documents/basic_components.md` and `basic_routing.md` for `slot()` projection, zero-argument/keyword/subscript component calls, and `RouterLink[...]` children (`REQ-DOCSSITE-049`); verify `uv run python -m webcompy generate` succeeds.
- [ ] 2.3 Add a dedicated `with reactive_view:` guide section (return blocks, `with reactive_view() as handle:`, keyed list and `ReactiveDict` comprehensions, decoration-time grammar, the `webcompy.reactive_view` import) and register the page in `docs_app/docs_manifest.py` and `scripts/generate_docs_search_index.py` (`REQ-DOCSSITE-050`); verify `uv run python -m webcompy generate` succeeds.

## 3. Tutorial Guides

- [ ] 3.1 Update `docs_app/documents/guides_step1_state.md`, `guides_step2_components.md`, and `guides_step3_navigation.md` to use `webcompy.html`, `slot()`, keyword component calls, and `RouterLink[...]` (`REQ-DOCSSITE-049`); verify `uv run python -m webcompy generate` succeeds.
- [ ] 3.2 Update `docs_app/documents/guides_step4_forms.md`, `guides_step5_remote_data.md`, and `guides_step6_deploy.md`, introducing `with reactive_view:` where tutorial steps use conditionals or lists (`REQ-DOCSSITE-049`, `REQ-DOCSSITE-050`); verify `uv run python -m webcompy generate` succeeds.

## 4. Interactive Demos

- [ ] 4.1 Refresh the `helloworld` demo under `docs_app/static/_demos/` with `webcompy.html` and its `example_hello_world.md` page (`REQ-DOCSSITE-049`); verify `uv run python -m webcompy generate` succeeds.
- [ ] 4.2 Refresh the `todo` demo (or add a dedicated reactive_view showcase demo) exercising rich `cls` dictionaries, `slot()`, reactive conditionals, and keyed list comprehensions inside `with reactive_view:`, and update `example_todo.md` (`REQ-DOCSSITE-050`); verify `uv run python -m webcompy generate` succeeds.

## 5. LLM Documentation

- [ ] 5.1 Update `docs_app/llms_preamble.md` and `docs_app/_llms.py` to feature canonical `webcompy.html` and `with reactive_view:` patterns imported from their submodules while noting legacy `html.DIV` and `render_template` compatibility (`REQ-DOCSLLMS-008`), and verify `python3 scripts/check_llms_docs.py` and `python3 scripts/check-doc-spec-refs.py` pass.

## 6. Docs E2E and End-to-End Verification

- [ ] 6.1 Update content-based Playwright assertions in `e2e/docs/test_quickstart.py`, `test_basic_elements_events.py`, `test_basic_components.py`, `test_basic_routing.py`, and `test_api_reference.py` for the updated pages; verify `scripts/run-e2e-tests.sh --file <path> --serving-mode=static` passes for each changed file.
- [ ] 6.2 Update `e2e/docs/test_guides_tutorial.py`, `test_examples_hello_world.py`, and `test_examples_todo.py` (plus a new test for any added reactive_view demo), and verify `scripts/run-e2e-tests.sh --parallel`, `python3 scripts/audit_specs.py --strict --check-legacy`, `uv run ruff check .`, and `uv run pyright` all pass.
