# Design: Document HTML Expression DSL and `with reactive_view:` Across Guides, Demos, API Reference, and LLM Docs

## Context

WebComPy enforces automated documentation parity checks in CI: `scripts/generate_api_reference.py --check`, `scripts/check-docstrings.py`, `scripts/check-doc-spec-refs.py`, `scripts/check_llms_docs.py` (with strict character budgets on `llms-small.txt` and `llms.txt`), and Playwright docs E2E suites (`e2e/docs/`).

## Key Decisions

1. **Progressive Disclosure in Guides**: Introduce `webcompy.html` (`div(cls="...")[...]`, `on_click=`, `bind=`, `slot()`) first in Quickstart, Elements & Events, and Components so newcomers learn the pure expression model immediately, then present `with reactive_view:` as the opt-in ergonomic block for conditionals, list comprehensions, and reactive f-strings while documenting explicit `switch()` / `repeat()` / `use_computed()` as the underlying primitives.
2. **Compact `webcompy.html` API Reference Table**: Rather than emitting 100+ repetitive per-tag sections that would bloat `api_core_elements_routing.md` and `llms-full.txt`, document `ElementFactory`, `slot()`, `reactive_view`, `ReactiveViewSlot`, and a grouped tag/attribute mapping table in the API reference generator while verifying every exported symbol in `webcompy.html.__all__` and `webcompy.reactive_view.__all__` is accounted for, and noting the non-`__all__` namespace aliases (`html.input`, `html.map`, `html.object`) alongside `webcompy.html.__all__`.
3. **LLM Preamble Budget Discipline**: Update `docs_app/llms_preamble.md` to replace verbose uppercase `html.DIV({}, ...)` snippets with concise `webcompy.html` + `with reactive_view:` canonical patterns, reducing token count while keeping `llms-small.txt` and `llms.txt` within their enforced byte budgets.
4. **Canonical Imports in Every Example**: Examples import tag factories and `slot` via `from webcompy.html import ...` and `reactive_view` only via `from webcompy.reactive_view import reactive_view`, because `reactive_view` is not re-exported from `webcompy` or `webcompy.html`. Guides describe the decoration-time grammar (allowed statements, every-path `return` / `h.set(...)` completeness, missing-source error) using the same terms as the `reactive-view` spec.
5. **Reviewable Task Granularity**: Guide, demo, and LLM updates are split per page group so each task stays within the two-hour limit and can be verified with `webcompy generate` independently.
