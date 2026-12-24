# Tasks

## 1. API Reference Surface and Search Index Updates

- [ ] 1.1 Register `webcompy.html` and `webcompy.reactive_view` in `scripts/_api_surface.py` and `scripts/generate_api_reference.py` (grouping tag factories compactly while covering all public exports), regenerate `docs_app/documents/api_*.md`, and verify `python3 scripts/generate_api_reference.py --check` and `python3 scripts/check-docstrings.py` pass.

## 2. Guides, Interactive Demos, and `llms.txt` Refresh

- [ ] 2.1 Update `docs_app/documents/quickstart.md`, `basic_elements_events.md`, `basic_components.md`, `basic_routing.md`, and `guides_step*.md` (plus `docs_app/docs_manifest.py` and `scripts/generate_docs_search_index.py`) to showcase `webcompy.html`, `slot()`, zero-arg/keyword components, `RouterLink[...]`, and `with reactive_view:`, and refresh the corresponding interactive demos under `docs_app/static/_demos/`; verify `uv run python -m webcompy generate` succeeds.
- [ ] 2.2 Update `docs_app/llms_preamble.md` and `docs_app/_llms.py` to feature canonical `webcompy.html` and `with reactive_view:` patterns while noting legacy `html.DIV` and `render_template` compatibility, and verify `python3 scripts/check_llms_docs.py` and `python3 scripts/check-doc-spec-refs.py` pass.

## 3. Docs E2E and End-to-End Verification

- [ ] 3.1 Update or add content-based Playwright assertions in `e2e/docs/` for the updated Elements, Components, Quickstart, and API reference pages and demos, and verify `scripts/run-e2e-tests.sh --parallel`, `python3 scripts/audit_specs.py --strict --check-legacy`, `uv run ruff check .`, and `uv run pyright` all pass.
