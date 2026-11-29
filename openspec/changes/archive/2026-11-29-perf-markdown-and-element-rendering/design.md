# Design

## Context

See `proposal.md` (`Why`) for motivation. Detailed baseline profiling captures exact phase breakdowns on `docs_app`:

### Baseline Profiling Data

1. **CPython phase breakdown (`api_server_cli.md` — 124,188 B source, 174,495 B HTML, 1,783 top-level elements, 162 TOC entries, 320 `CodeBlock`s, ~15,234 DOM nodes)**:
   - `frontmatter`: `0.45 ms` (0.1%)
   - `CommonMark -> HTML`: `83.45 ms` (10.1%)
   - `HTML -> Template AST`: `69.21 ms` (8.4%, cached by `get_or_compile` on 2nd visit)
   - `bind_children -> Element`: `148.45 ms` (18.0%)
   - `heading_ids`: `5.05 ms` (0.6%)
   - `CodeBlock(copyable=True)` setup: `101.33 ms` (12.3%; `copyable=False`: `82.86 ms`)
   - `wrap_tables + collect_headings + apply_heading_anchors`: `41.28 ms` (5.0%)
   - `_render()` DOM creation: `372.95 ms` (45.3%)
   - **Total CPython**: `822.63 ms` (translates to ~2,716 ms in Pyodide WASM).
   - **In-memory experiment**: Fixing `_append_child` $O(K^2)$ reduced warm-AST `render()` alone from `371.4 ms` to `204.5 ms` (~45% faster DOM mount pass on 1,783+ sibling elements).

2. **Code hotspots identified by inspection**:
   - `packages/webcompy/src/webcompy/elements/types/_base.py:278-280` (`_append_child`): Checks `if self._children_length == 0`, forcing full `sum(child._node_count for child in self._children)` ($O(K)$) on every single child appended to `FragmentElement` / `Element` ($O(K^2)$ for 1,783 Markdown root blocks).
   - `packages/webcompy/src/webcompy/elements/types/_element.py:215` (`_init_children`): Pops existing children via `range(self._children_length - 1, -1, -1)` instead of `len(self._children)`, which mismatches child-list indices when a child has `_node_count != 1`.
   - `packages/webcompy/src/webcompy/elements/types/_abstract.py:89-99` & `_base.py:221-222`: `_get_processed_attrs()` calls `self._get_belonging_component()` twice per `Element`, and every call traverses parent links recursively to the root `Component`.
   - `packages/webcompy/src/webcompy/template/__init__.py:121-123`: Re-runs `DefaultMarkdownParser().render(seg.text)` + `_strip_directive_paragraphs()` on every route visit even for revisited documents.
   - `packages/webcompy/src/webcompy/ui/code_block/_highlight.py:38-48` & `lexers/_registry.py`: Re-lexes static code blocks (`PythonLexer` tokenizing 320 snippets) on every visit, with no registry generation invalidation if `register_lexer(..., override=True)` or `reset_lexer_registry()` runs.
   - `packages/webcompy/src/webcompy/template/__init__.py:131-143`, `_markdown_document.py:95-107`, and `docs_app/components/docs_page.py:53-54`: Walks the full element tree up to **6 separate times** (`heading_ids` -> `replace_code_blocks` -> `apply_class_map` -> `wrap_tables` -> `collect_headings` -> `apply_heading_anchors` + `_normalize_heading_anchors`).

## Goals / Non-Goals

**Goals:**
- Deliver reliable, regression-safe Level-1 algorithmic and caching improvements across elements, templates, Markdown document transforms, and `CodeBlock` lexing in both CPython (SSR/SSG) and Pyodide (browser).
- Maintain 100% behavioral parity with `markdown-conformance`, SSR hydration adoption, custom `MarkdownPort` overrides, `register_lexer(..., override=True)` / `reset_lexer_registry()`, and all public signatures.
- Re-benchmark heavy docs pages in CPython and Playwright (with Changes 1 & 2 context) to decide objectively whether a separate Level-2 static subtree materialization change is warranted.

**Non-Goals:**
- Implementing `<template>.innerHTML` + `cloneNode(true)` static DOM materialization in this change (explicitly deferred to a post-measurement decision gate).
- Caching `CodeBlock` with dynamic `Signal` `code` values differently from reactive `repeat()` recomputation (only static string inputs / inner lexer tokenization calls benefit directly from the token LRU).

## Decisions

### 1. Fix `_append_child` $O(K^2)$ and `_init_children` Length Indexing
- **Decision**:
  - In `ElementWithChildren._append_child()` (`webcompy/elements/types/_base.py`):
    ```python
    node_idx = 0 if not self._children else self._children[-1]._node_idx + self._children[-1]._node_count
    ```
    Note correctness even when `self._children[-1]` is an empty `DynamicElement` with `_node_count == 0`: `_node_idx + _node_count` equals the exact cumulative sum of all preceding elements.
  - In `ElementBase._init_children()` (`webcompy/elements/types/_element.py`):
    Iterate `for idx in range(len(self._children) - 1, -1, -1):` so removal indexes `self._children`, never `DOMNode` count.

### 2. Memoize `_get_belonging_component()` Safely Across Parent Assignments
- **Decision**:
  - On `ElementAbstract` (`_abstract.py`), track `_belonging_component_cache: str | None = None` initialized lazily on first `_get_belonging_component()` resolution (note: because `ElementAbstract` defines `__setattr__ = object.__setattr__` and component `Component` subclasses override `_get_belonging_component()` directly, only `ElementAbstract._get_belonging_component()` caches on non-`Component` nodes).
  - In `ElementAbstract._parent` setter (`_parent.setter`): clear `_invalidate_belonging_component_cache()` on `self` AND recursively on `self._children` **only if `self._belonging_component_cache is not None`** (or whenever `_parent` changes and descendants had cached values). Wait: trace bottom-up construction carefully — during `html.DIV({}, html.SPAN(...))`, neither `DIV` nor `SPAN` has `_belonging_component_cache` set (`None`), so checking `if self._belonging_component_cache is not None:` returns in $O(1)$ without walking children! Later, during top-down `_render()` / `_hydrate_node()`, parent computes/caches first so each child resolves parent's cache in $O(1)$, AND if a subtree is ever re-parented after caching (e.g. `RouterView` off-DOM staging move), invalidation clears cached entries cleanly! Note also `ElementWithChildren` / `DynamicElement` must inherit this invalidation (remember `DynamicElement` overrides `@_parent.setter`, so `DynamicElement._parent` setter should either call `super()`'s invalidator or assign via a shared helper; check `SwitchElement`/`FragmentElement`/`RouterView`!).
  - In `ElementWithChildren._get_processed_attrs()` (`_base.py:221-222`), store `belonging = self._get_belonging_component()` in a local variable before constructing `"webcompy-cid-" + belonging`.

### 3. Bounded LRU Cache for `DefaultMarkdownParser` Segment Rendering
- **Decision**:
  - Add a bounded `OrderedDict` LRU cache (`_MARKDOWN_HTML_CACHE_MAX_SIZE = 128`) in `webcompy/template/_cache.py` (alongside existing `_template_cache`, and cleared together by `clear_cache()`), plus a helper `render_markdown_cached(source: str, parser: MarkdownPort) -> str` (or handled cleanly in `render_markdown` in `webcompy/template/__init__.py`).
  - **Guardrail**: Cache hit/store MUST apply ONLY when `type(parser) is DefaultMarkdownParser`. Any subclass or custom `MarkdownPort` (for example user extensions or stateful test spies counting `.render()` calls) bypasses the cache completely.
  - Also guard maximum cached input string length (e.g. `len(source) <= 512_000`) and cache the stripped HTML **after** `_strip_directive_paragraphs()` so revisited static sections also avoid re-running the directive paragraph regex.

### 4. Registry-Generation-Aware LRU Cache for Static `CodeBlock` Tokenization
- **Decision**:
  - In `packages/webcompy/src/webcompy/ui/code_block/lexers/_registry.py`, add `_REGISTRY_GENERATION: int = 0` and `get_registry_generation() -> int`, incrementing `_REGISTRY_GENERATION += 1` inside both `register_lexer()` and `reset_lexer_registry()`.
  - In `webcompy/ui/code_block/_highlight.py`, memoize `_tokenize_with_fallback(code: str, lang: str) -> tuple[Token, ...]` using a bounded `OrderedDict` LRU cache (`_TOKEN_CACHE_MAX_SIZE = 512`, skipping entries when `len(code) > 65_536` characters) keyed by `(get_registry_generation(), lang, code)`.
  - Returning/storing `tuple[Token, ...]` is safe because `Token` (`webcompy/ui/code_block/_tokens.py`) is `@dataclass(frozen=True)`, preventing accidental external mutation of cached lists, while callers (`highlight()` and `CodeBlock`) iterate cleanly without copying.
  - Also pre-compute `"language-{lang}"` or reuse `_token_span_classes(token.type)` cleanly. Note `_token_span` creation still builds `<span>` elements per token (`CodeBlock` spec requires direct `<span class="tok-*">` child elements, which remains unchanged at Level 1).

### 5. Single-Pass Post-Render Document Transform Fusion
- **Decision**:
  - Keep ALL existing public/semi-public transform functions (`apply_heading_ids`, `collect_headings`, `replace_code_blocks`, `apply_heading_anchors`, `apply_class_map`, `wrap_tables`, and `*-_to_roots` variants in `_markdown_transforms.py`) intact and working identically for direct callers and unit tests.
  - Introduce an internal consolidated single-pass helper `_apply_document_transforms(roots: list[Any], *, heading_ids: bool, heading_anchors: bool, code_blocks: bool, copyable_code_blocks: bool, classes: Mapping[str, str] | None, wrap_tables: bool, anchor_base_path: str | None = None) -> tuple[ElementAbstract, tuple[HeadingInfo, ...]]` (or two clear internal entry points for `render_markdown` vs `load_markdown_document`).
  - Trace exact ordering equivalence across a single recursive walk over `roots`:
    1. **CodeBlock replacement (`<pre><code class="language-*">`)**: Performed before wrapping/heading checks; once replaced with a `CodeBlock` component (`replacement`), the walk does NOT recurse into `CodeBlock`'s internals (`continue`), matching `_walk_elements` today (`_markdown_transforms.py:45-46`). Note: `apply_heading_ids`, `apply_class_map`, `wrap_tables`, and `collect_headings` never match `<pre>`, so doing replacement cleanly preserves exact behavior! Check one edge case: what if `classes` includes `"pre"` or `"code"`? Wait — look at `webcompy/template/__init__.py:138-143`! Previously, order was:
       `(1) apply_heading_ids_to_roots` -> `(2) replace_code_blocks_in_roots` -> `(3) apply_class_map_to_roots` -> `(4) wrap_tables` -> `(5) collect_headings` -> `(6) apply_heading_anchors`!
       If `classes` maps `"h2": "heading"` or `"table": "tbl"`:
       - Applying `classes` on `<h*>` and `<table>` BEFORE checking `<table -> wrapper>` (and NOT applying `"pre"`/`"code"` class on `<pre>` when `code_blocks=True` already replaced it with `CodeBlock`) matches `(1)-(4)` identically!
       - Checking `<h1..h6>` in single pass:
         1) If `heading_ids` and no `"id"` attr: compute `slugify(_resolve_text(child))` and assign via `_SlugDeduplicator`; if `"id"` attr already exists: `dedupe.reserve(existing)`.
         2) Resolve heading text (excluding any pre-existing `.heading-anchor` children) and append `HeadingInfo(level, text, heading_id)` to `toc_list`.
         3) If `heading_anchors` and tag in `h2..h6` and non-empty `heading_id` and no existing `.heading-anchor`: append `<a class="heading-anchor" href="{prefix}#{heading_id}" aria-label="...">` (where `prefix = anchor_base_path` if supplied, e.g., `docs_page.py`, or `""` by default)!
       - Wait: what about wrapping `<table>` when `classes` has `"div"`? Today `apply_class_map` runs BEFORE `wrap_tables`, so the synthetic `<div class="prose-table-wrapper">` created by `wrap_tables` MUST NOT receive `classes["div"]`, whereas existing `<table>` children inside it DO receive `classes["table"]` and recursively walk their inner `<td>` / `<th>` / nested headings BEFORE returning `Element("div", {"class": "prose-table-wrapper"}, ..., [child])`! Carefully walking `child`'s child lists BEFORE wrapping `child` into `prose-table-wrapper` preserves 100% parity (even if a custom element or table cell contained code blocks or anchors)!
  - Verify `docs_app/components/docs_page.py`: can pass normalized `current_path` or transform only TOC/article anchors in one pass instead of doing an extra full-article recursive `_normalize_heading_anchors` traversal! Keep `load_markdown_document()` public signature strictly compatible (any `anchor_base_path` parameter can remain internal or keyword-optional without breaking spec, or `docs_page.py` can rewrite only heading anchors / use the option cleanly — keep `load_markdown_document` spec-compliant!). Wait: `docs_page.py` only needs heading anchors normalized when loaded by `docs_app`; if we pass or use a small heading-list or avoid changing `load_markdown_document` public signature unnecessarily, let's check: does adding an optional kwarg affect `api-docstrings` and `api_core_template_markdown.md`? Yes — even better: either keep `load_markdown_document` public signature UNCHANGED (let `collect_headings` or an internal attribute/helper track heading elements, OR let `_normalize_heading_anchors` stay internal/lightweight, wait: if `docs_page.py` inspects only root children that are `h2..h6` or uses `_toc_headings` vs rewriting top-level headings, in Markdown headings are almost always top-level blocks — iterating `children` of `FragmentElement` for `h2..h6` or checking `children` is much cheaper than descending into all `<p>`/`<pre>`/`<table>` nodes! Wait — let's keep `load_markdown_document` signature 100% unchanged unless needed, AND make `_normalize_heading_anchors` in `docs_page.py` skip descending into `CodeBlock` / `<pre>` / `<code>` / `<p>` / `<ul>` etc. or accept a fast path!). Zero public signature changes in `load_markdown_document` means zero unneeded doc churn!

### 6. Level-2 Evaluation Gate (Post-Change-3 Decision)
- **Decision**: Do NOT implement `<template>.innerHTML` + `cloneNode(true)` bulk DOM materialization inside this change. After completing Level-1 tasks (`1.1`–`3.2`), run both the CPython profiler and Playwright SPA navigation benchmarks (combined with Change 1 & Change 2):
  - If heavy pages (`api/app-and-components`, `api/server-and-cli`) feel sufficiently responsive (zero blank frames from Change 1 + zero fetch delay from Change 2 + ~40–60% faster Python render from Change 3), stop at Level 1.
  - Only if heavy pages still exhibit noticeable main-thread freeze in Pyodide (>500 ms input delay during click swap) open a dedicated future OpenSpec change for Level-2 static subtree batching.

## Risks / Trade-offs

- **[Invalidating `_belonging_component_cache` on dynamically re-parented subtrees]** → Invalidation inside `_parent.setter` checks `if self._belonging_component_cache is not None:` and recursively clears children whose cache was already populated, keeping bottom-up element construction $O(1)$ per node while guaranteeing correctness whenever an already-rendered subtree is re-parented (including `RouterView` off-DOM staging and `FragmentElement`).
- **[Stale token cache if a custom lexer is registered with `override=True` or registry resets in tests]** → Increment `_REGISTRY_GENERATION` in both `register_lexer()` and `reset_lexer_registry()`, include `_REGISTRY_GENERATION` in the cache tuple key, and add a dedicated unit test in `tests/test_code_block_component.py` verifying `register_lexer(new_lexer, override=True)` immediately changes `CodeBlock` output.
- **[Caching breaks stateful or spy `MarkdownPort` implementations]** → Explicitly gate HTML segment caching on `type(parser) is DefaultMarkdownParser`; all custom `MarkdownPort` instances and subclasses bypass the cache cleanly.
- **[Single-pass document transform subtly diverges on edge-case interactions (`classes` + `wrap_tables` + nested headings + `CodeBlock`)]** → Write side-by-side equivalence tests in `tests/test_markdown_transforms.py` comparing fused document output against sequential reference passes across headings, duplicate slugs, interpolated `{{ }}` headings, fenced `CodeBlock`s (static & dynamic/unknown lang), `classes` map, and nested GFM tables.

## Post-Implementation Benchmarks & Level-2 Decision

### CPython Phase Profiler Results (Median of 3 GC-Clean Runs)

| Document | Metric | Baseline | After (Cold) | After (Warm Cache) |
|---|---|---:|---:|---:|
| `api_core_reactivity.md` (19,191 B, 283 elems) | Total (`setup` + `_render()`) | `78.31 ms` | `60.31 ms` (-23.0%) | `34.28 ms` (-56.2%) |
| `api_core_reactivity.md` | `CommonMark -> HTML` | `14.14 ms` | `13.03 ms` | `0.01 ms` (hit) |
| `api_core_reactivity.md` | `HTML -> AST` | `11.50 ms` | `9.97 ms` | `0.14 ms` (hit) |
| `api_core_reactivity.md` | Transforms + `CodeBlock` setup | `21.25 ms` | `10.94 ms` | `7.49 ms` (hit) |
| `api_server_cli.md` (124,573 B, 1,785 elems) | Total (`setup` + `_render()`) | `822.63 ms` | `504.77 ms` (-38.6%) | `365.48 ms` (-55.6%) |
| `api_server_cli.md` | `CommonMark -> HTML` | `83.45 ms` | `81.45 ms` | `0.07 ms` (hit) |
| `api_server_cli.md` | `HTML -> AST` | `69.21 ms` | `70.31 ms` | `1.07 ms` (hit) |
| `api_server_cli.md` | Transforms + `CodeBlock` setup | `147.66 ms` | `135.86 ms` | `66.36 ms` (hit) |
| `api_server_cli.md` | `_render()` DOM creation | `372.95 ms` | `194.01 ms` (-48.0%) | `269.36 ms` (`184.0 ms` no-GC) |

### Playwright Chromium (Static SSG + Pyodide) SPA Navigation Results

Measured from static `docs_app` build served locally (combining Change 1 async view swap, Change 2 hover/focus prefetch + HTTP cache, and Change 3 Level-1 optimizations; baseline is pre-series measurement from live preview):

| Route | Baseline 1st (client) | After 1st Click (`sawBlank`) | Hover-Prefetched 1st | Baseline 2nd (warm) | After 2nd Visit (`sawBlank`) | DOM Nodes |
|---|---:|---:|---:|---:|---:|---:|
| `/documents/basic/components/` | `213.1 ms` (blank `True`) | `159.2 ms` (`False`) | `157.4 ms` (`False`) | `158.7 ms` | `134.9 ms` (`False`) | 852 |
| `/documents/api/reactivity/` | `395.9 ms` (blank `True`) | `308.5 ms` (`False`) | `321.1 ms` (`False`) | `337.0 ms` | `238.0 ms` (`False`) | 1,999 |
| `/documents/api/app-and-components/` | `990.9 ms` (blank `True`) | `743.2 ms` (`False`) | `747.0 ms` (`False`) | `905.8 ms` | `571.0 ms` (`False`) | 5,573 |
| `/documents/api/server-and-cli/` | `2,715.8 ms` (blank `True`) | `1,895.8 ms` (`False`) | `1,934.8 ms` (`False`) | `2,373.0 ms` | `1,529.5 ms` (`False`) | 15,263 |

- Zero blank `<h1>` frames (`sawBlank == False`) and `0` console/page errors across all cold, hover-prefetched, and warm navigations.

### Level-2 Decision Gate Evaluation

- Standard and medium-sized documentation pages (`/documents/basic/components/` at `159 ms` / `135 ms` and `/documents/api/reactivity/` at `309 ms` / `238 ms` with ~2,000 DOM nodes) are well below the 500 ms threshold with zero blank frames.
- However, the two largest generated API reference pages still exceed the >500 ms main-thread swap criterion in Decision 6 inside Pyodide WASM: `/documents/api/app-and-components/` (`743.2 ms` cold / `571.0 ms` warm across 5,573 DOM nodes) and `/documents/api/server-and-cli/` (`1,895.8 ms` cold / `1,529.5 ms` warm across 15,263 DOM nodes), where remaining cost is dominated by instantiating thousands of Python `Element`/`TextElement` nodes and individual JS-FFI `createElement`/`appendChild` DOM calls.
- **Decision**: Stop the present change cleanly at Level 1 as scoped, and open a dedicated follow-up OpenSpec change for Level-2 static subtree DOM batching (`<template>.innerHTML` + `cloneNode(true)` for non-reactive Markdown subtrees and/or static `CodeBlock` token sequences) targeting those multi-thousand-node pages.
