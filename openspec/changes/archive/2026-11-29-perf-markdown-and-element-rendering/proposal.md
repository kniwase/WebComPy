# Proposal

## Why

Profiling client-side documentation navigation shows that after network fetching, **80% to 99% of transition time** (141 ms on `what-is-webcompy`, 396 ms on `api/reactivity`, and up to 2,716 ms on `api/server-and-cli` inside Pyodide) is spent inside Python element construction, Markdown parsing, repeated element-tree traversals, repeated `CodeBlock` lexing, and quadratic child bookkeeping. Eliminating these internal algorithmic bottlenecks and adding safe bounded caches will dramatically accelerate heavy Markdown and UI rendering across all WebComPy applications in both browser and SSR/SSG runtimes.

## What Changes

- **Element Tree Bookkeeping & Component Lookup (`elements`)**:
  - Fix `ElementWithChildren._append_child()` (`webcompy/elements/types/_base.py`) to check `not self._children` in $O(1)$ instead of evaluating `self._children_length` on every append ($O(K^2)$ across $K$ siblings).
  - Fix `ElementBase._init_children()` (`webcompy/elements/types/_element.py`) to pop existing children up to `len(self._children)` rather than `self._children_length`.
  - Memoize `_get_belonging_component()` on `ElementAbstract` with parent-reassignment invalidation and eliminate duplicate lookups in `ElementWithChildren._get_processed_attrs()`.
- **Stateless `DefaultMarkdownParser` HTML Segment Cache (`template-engine`)**:
  - Add a bounded LRU cache in the template/Markdown pipeline for plain segment rendering when `type(parser) is DefaultMarkdownParser`, bypassing custom/stateful `MarkdownPort` implementations.
- **Generation-Invalidated `CodeBlock` Token Cache (`code-block`)**:
  - Track a monotonic registry generation counter incremented in both `register_lexer()` and `reset_lexer_registry()` (`webcompy/ui/code_block/lexers/_registry.py`), and memoize static `_tokenize_with_fallback(code, lang)` results in a bounded LRU cache keyed by `(generation, lang, code)`.
- **Single-Pass Document Transform Pipeline (`markdown-document`)**:
  - Fuse `apply_heading_ids`, `replace_code_blocks`, `apply_class_map`, `wrap_tables`, `collect_headings`, and `apply_heading_anchors` into a single internal tree traversal inside `load_markdown_document()` (plus single-pass heading anchor path prefixing in `docs_app/components/docs_page.py`) while keeping every standalone transform helper and `render_markdown()` API backward-compatible.

## Capabilities

### New Capabilities

(None)

### Modified Capabilities

- `elements`: Avoid quadratic child-offset summation on append, use child-list length when clearing `_children`, and cache `_get_belonging_component()` safely across parent assignment.
- `template-engine`: Cache stateless `DefaultMarkdownParser` Markdown-to-HTML segment rendering in a bounded LRU cache while executing custom `MarkdownPort` parsers uncached.
- `markdown-document`: Execute `load_markdown_document()` document transforms equivalently in a consolidated pass without altering TOC text, heading ids, anchors, code blocks, or wrapped tables.
- `code-block`: Memoize static syntax highlighting tokenization with bounded LRU storage invalidated automatically when lexer registrations change or reset.

## Known Issues Addressed

- **Tracked issues**: None of the open items under `openspec/config.yaml` Known Issues are resolved by this change (`SwitchElement` / non-`repeat` subtree replacement and general virtual DOM diffing remain out of scope).

## Non-goals

- Replacing client-side `load_markdown_document()` execution with build-time static HTML precompilation in `docs_app`.
- Introducing bulk `<template>.innerHTML` + `cloneNode(true)` DOM materialization (deferred to a separate Level-2 evaluation only after Level-1 gains are benchmarked in Pyodide).
- Changing `DefaultMarkdownParser` CommonMark output (`markdown-conformance`), `CodeBlock` direct `<span>` token DOM structure, or public transform function signatures.

## Impact

- **Elements (`packages/webcompy/src/webcompy/elements/`)**: `types/_abstract.py`, `types/_base.py`, `types/_dynamic.py`, `types/_element.py`, `_head.py`.
- **Template & Markdown (`packages/webcompy/src/webcompy/template/`)**: `__init__.py`, `_cache.py`, `_markdown_document.py`, `_markdown_for.py`, `_markdown_transforms.py`.
- **UI CodeBlock (`packages/webcompy/src/webcompy/ui/code_block/`)**: `_highlight.py`, `_component.py`, `lexers/_registry.py`.
- **Docs App (`docs_app/components/docs_page.py`)**: Consolidated single-pass heading anchor-href normalization without full subtree descent.
- **Tests**: `tests/test_elements.py`, `tests/test_template_cache.py`, `tests/test_markdown_document.py`, `tests/test_markdown_transforms.py`, `tests/test_code_block_component.py`, `tests/conformance/`, `tests/test_docs_page.py`.
