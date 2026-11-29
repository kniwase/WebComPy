# Tasks

## 1. Element Bookkeeping & Belonging-Component Lookup Optimization

- [x] 1.1 Fix `ElementWithChildren._append_child()` in `packages/webcompy/src/webcompy/elements/types/_base.py` (`0 if not self._children else ...`) and fix `ElementBase._init_children()` in `packages/webcompy/src/webcompy/elements/types/_element.py` (`len(self._children)`), plus add memoized `_belonging_component_cache` with parent-reassignment invalidation in `_abstract.py` / `_dynamic.py` and single-call resolution in `_get_processed_attrs()`; verify unit tests in `tests/test_elements.py` (including dynamic `_init_children` replacement and re-parenting invalidation across `FragmentElement`/component moves) and `uv run pyright` pass.

## 2. Markdown Segment & CodeBlock Tokenization Caching

- [ ] 2.1 Add bounded LRU caching for stateless `DefaultMarkdownParser` HTML segment output in `packages/webcompy/src/webcompy/template/_cache.py` and `packages/webcompy/src/webcompy/template/__init__.py` (bypassing custom `MarkdownPort` subclasses and cleared via `clear_cache()`); verify repeated render hit tests, custom `MarkdownPort` uncached spy test, and `tests/conformance/` pass completely.
- [ ] 2.2 Add `_REGISTRY_GENERATION` counter incremented in `register_lexer()` and `reset_lexer_registry()` (`packages/webcompy/src/webcompy/ui/code_block/lexers/_registry.py`) and bounded LRU memoization returning immutable `tuple[Token, ...]` in `_tokenize_with_fallback()` (`packages/webcompy/src/webcompy/ui/code_block/_highlight.py`); verify unit tests in `tests/test_code_block_component.py` (cache hit behavior, `register_lexer(..., override=True)` immediate invalidation, `reset_lexer_registry()` invalidation, dynamic `Signal[str]` `CodeBlock`, and `pydoclint` / `scripts/check-docstrings.py`) pass.

## 3. Consolidated Single-Pass Document Transforms

- [ ] 3.1 Consolidate document transforms (`heading_ids`, `replace_code_blocks`, `apply_class_map`, `wrap_tables`, `collect_headings`, `apply_heading_anchors`) into an internal single-pass walk used by `load_markdown_document()` (`packages/webcompy/src/webcompy/template/_markdown_transforms.py` and `_markdown_document.py`) while keeping all standalone transform helpers unchanged, and streamline `_normalize_heading_anchors` in `docs_app/components/docs_page.py` so non-heading subtrees (`CodeBlock`, `<pre>`, `<p>`) are skipped; verify equivalence and regression tests in `tests/test_markdown_document.py`, `tests/test_markdown_transforms.py`, and `tests/test_docs_page.py` pass.

## 4. Benchmarking, Verification & Level-2 Decision Gate

- [ ] 4.1 Run CPython phase profiler (`api_core_reactivity.md` and `api_server_cli.md`) and Playwright docs SPA navigation benchmark (`basic/components`, `api/reactivity`, `api/app-and-components`, `api/server-and-cli` 1st and 2nd visits) comparing against pre-change baseline (`822.63 ms` CPython / `2,715.8 ms` client Pyodide on `api_server_cli.md`), record before/after timings, and document whether Level-2 static subtree DOM batching (`<template>.innerHTML` + `cloneNode(true)`) is needed as a separate future change.
- [ ] 4.2 Run full verification (`uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `uv run python -m pytest tests/ --tb=short`, `scripts/run-browser-tests.sh --probes`, `scripts/run-e2e-tests.sh --file e2e/docs/test_documents.py --serving-mode=static`), and confirm `scripts/check-docstrings.py`, `pydoclint`, `scripts/generate_api_reference.py --check`, `scripts/check-doc-spec-refs.py`, `scripts/check_llms_docs.py` (reviewing `docs_app/llms_preamble.md`, `openspec/SPEC_INDEX.md`, and `.agents/skills/webcompy-review/SKILL.md`), and `openspec validate` pass before syncing specs and archiving.
