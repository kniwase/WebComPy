# Design

## Context

See `proposal.md` (`Why`) for motivation. Following PRs `#322`–`#324` (`fix-router-view-async-swap`, `feat-route-resource-prefetch-and-cache`, `perf-markdown-and-element-rendering`) and recent `main` updates `#325`–`#327` (`feat-pre-paint-styles`, `feat-prebuild` introducing `IS_EMSCRIPTEN` vs `ENVIRONMENT` separation and prebuild HTML output, and `fix-deterministic-wheel-hash`), `docs_app/documents/api_server_cli.md` has grown to `141,947` bytes (`5,471` lines).

Even with warm CommonMark HTML, Template AST, and `CodeBlock` token caches in place (`~1 ms` total parse/lex hit cost), navigating to multi-thousand-node pages still spends `~556 ms` warm / `~746 ms` cold (`api/app-and-components`, `5,573` DOM nodes, `128` `CodeBlock`s) and `~1,490 ms` warm / `~1,913 ms` hover-prefetched (`api/server-and-cli`, `15,263+` DOM nodes, `320+` `CodeBlock`s) inside Pyodide WASM due to allocating ~15,000+ Python `Element`/`TextElement` instances, 1,280+ `Signal`/`Computed` nodes on unclicked `CodeBlock(copyable=True)` buttons, and ~45,000+ fine-grained Python-to-JS FFI DOM calls (`createElement`, `createTextNode`, `setAttribute`, `appendChild`).

## Goals / Non-Goals

**Goals:**
- Reduce Chromium Pyodide SPA navigation time on heavy documentation pages (`api/app-and-components` with `6,050` DOM nodes to `< 300 ms` warm, and `api/server-and-cli` grown to `141,947` bytes / `16,879` DOM nodes / `337` `CodeBlock`s to `~500 ms` warm and `>2x` faster cold within the floor imposed by runtime `DefaultMarkdownParser` + `HTMLParser` + Blink layout/paint).
- Accelerate initial client hydration by adopting matched pure static subtrees at root granularity in $O(1)$ and omitting redundant no-op `_hydration_render` task scheduling, preserving zero hydration mismatches alongside pre-paint style resolution (`_post_hydration_callbacks`).
- Maintain full SSR, `webcompy generate`, `webcompy prebuild`, and `TestRenderer` parity—including scoped CSS `webcompy-cid-{id}` attributes, `CodeBlock` direct `<span class="tok-*">` children, HTML entity decoding, and server-side Emscripten execution (`IS_EMSCRIPTEN == True`, `ENVIRONMENT == "other"`).
- Keep the optimization completely transparent to existing templates, Markdown documents, `CodeBlock` callers, custom `DOMPort` doubles, and `. _children`-inspecting code/tests.

**Non-Goals:**
- Merging multiple adjacent sibling root elements into multi-node `DocumentFragment` chunks (`_node_count == 1` per element remains an invariant).
- Adding public methods to `DOMPort` or altering public API signatures across `packages/*/src`.
- Changing reactive `CodeBlock({"code": signal, ...})` (`repeat()` over `Computed` tokens) or `RawHTMLElement` behavior.

## Decisions

### 1. Compile-Time Static-Subtree Descriptor & HTML5 Parity Rules
- **Decision**: During `get_or_compile()` (`webcompy/template/_parser.py` / `_ast.py` / `_holes.py`), walk `TemplateElement` trees bottom-up once in $O(N)$ (skipping `{ { }}` hole scanning on literal text in `split_text()` and skipping directive restructuring when `"{%"` never appears in character data) to compute and attach an optional `_StaticChildrenSpec` dataclass on eligible `TemplateElement` nodes, containing:
  - Monotonic `spec_id: int` allocated from `itertools.count(1)` (never Python `id()`, preventing cache collisions across address reuse after `clear_cache()` or `reset_lexer_registry()`).
  - Pre-serialized inner HTML markup (`plain_inner_html: str`, plus a fast cid-injection representation or cached cid-aware inner HTML helper for scoped CSS where every non-`<br>` element receives `webcompy-cid-{cid}=""`), plain-text concatenation (`plain_text: str`), union of descendant tag names (`subtree_tags: frozenset[str]`), `is_single_text: bool` (`single_text: str | None`), and a callable factory `materialize: Callable[[], list[ElementAbstract]]`.
- **Eligibility & HTML5 Boundary Exclusions**:
  - Must have at least one child (childless void/empty elements have lower overhead via direct `createElement`, so omit `_StaticChildrenSpec`).
  - Must NOT contain `Hole` (`{{ }}`), `IfNode`, `ForNode`, `@event`, `:ref`, `:bind`, or any hyphenated tag name (potential component).
  - Exclude HTML5 parser divergence tags/shapes so `<template>.innerHTML` produces 100% identical DOM nodes to `ServerDOMPort` / `createElement`:
    - Foreign/special tags: `<svg>`, `<math>`, `<template>`, `<noscript>`, `<textarea>`, `<keygen>` (and serialize using the exact 14 standard HTML5 void tags matching `webcompy_server/ports/_dom.py`, treating obsolete `keygen` safely).
    - `<table>` containing bare direct `<tr>` children without an enclosing `<thead>`/`<tbody>`/`<tfoot>` (HTML5 `<template>` inserts an implicit `<tbody>`, whereas `ServerDOMPort` does not); inner `<tr><td>...</td></tr>` elements still qualify individually, and GFM tables (which emit explicit `<thead>`/`<tbody>`) batch cleanly as a whole `<table>`.
    - Bare `<pre>` or `<listing>` whose first literal text child starts with `\n` or `\r` (HTML5 strips one leading newline after opening `<pre>`/`<listing>`, whereas `CodeBlock` wraps `<code><span>...</span></code>` and is unaffected).
- **Single-Text & Fenced Code Metadata**: Elements with exactly one `LiteralText` child (`<p>text</p>`, `<h3>heading</h3>`) set `single_text = text`, avoiding `TextElement` instantiation in Python while instructing `BrowserDOMPort` to use `createElement(tag)` + `node.textContent = text` instead of allocating/parsing a `<template>` element (faster on cold miss). Pure `<pre><code class="language-*">...</code></pre>` subtrees also pre-record `fenced_code = (lang, code_text)` on `<pre>`'s `_StaticChildrenSpec` so `_maybe_replace_code_block()` replaces them with `CodeBlock` without materializing intermediate `<pre>`/`<code>` Python elements.
- **Bind-Time Guard (`_binder.py`)**: In `bind_element()`, after confirming the root tag is HTML and has no `@event` / `:ref` / `:bind` or `SignalBase` attrs (or even when root attrs are dynamic — Wait: a static child subtree inside a dynamically-attributed root such as `<div class="{{ cls }}"><svg-free static children...></div>` still works cleanly because `_StaticChildrenSpec` describes the **children**, while root attributes apply on the cloned/created root element!).Wait — verify ComponentStore non-hyphenated tags: if `node._static_children_spec.subtree_tags.isdisjoint(store.components)` (an $O(1)$ set check against `ComponentStore.components`), construct `Element(..., _static_children=spec)` with zero child recursion; otherwise recursively call `bind_children()`.
- **Scoped CSS Parity**: Static subtrees inside a scoped component inject `webcompy-cid-{belonging_component}=""` onto every descendant element EXCEPT `<br>` (`NewLine`), matching `_base.py` and `_text.py`.
- **Alternatives Considered**: Introducing a distinct `StaticElement` subclass instead of hybrid `Element`. Rejected because `docs_page.py`, `_markdown_transforms.py`, `render_template()`, and hundreds of unit tests expect `Element` instances (`isinstance(el, Element)`) and direct `_children` access.

### 2. Internal `DOMPort._create_static_element` Hook & Dual-Environment Materialization
- **Decision**: Add an internal concrete method on `DOMPort` (`webcompy/ports/_dom.py`):
  ```python
  def _create_static_element(
      self,
      tag: str,
      attrs: dict[str, str | None],
      *,
      static_spec: Any,
      belonging_component: str = "",
  ) -> DOMNode | None:
      return None
  ```
  Returning `None` by default keeps third-party or test-stub `DOMPort` implementations unchanged while allowing `ElementBase` to fall back cleanly to materializing children and building nodes per-element.
- **`BrowserDOMPort` (`webcompy/ports/_browser/_dom.py`)**:
  - Instance-owned `_static_template_cache: OrderedDict[tuple[int, str], Any]` (zero module-level globals per `No New Globals`, strictly bounded at `_STATIC_TEMPLATE_CACHE_MAX_SIZE = 2048`, skipping `<template>` caching when serialized markup exceeds `_STATIC_TEMPLATE_MAX_HTML_CHARS = 65_536`).
  - If `static_spec.single_text is not None`: create root via `self._browser.document.createElement(tag)`, apply processed `attrs` (note `webcompy-cid-{cid}` is already in `attrs` from `_get_processed_attrs()`), and set `node.textContent = static_spec.single_text` when non-empty.
  - Otherwise: look up `(static_spec.spec_id, effective_cid)` in `self._static_template_cache`. On miss, create a `<template>`, bake `webcompy-cid-{effective_cid}=""` directly onto the root `<{tag}>` (whenever `"webcompy-component"` is absent) alongside scoped inner markup, clone via `tpl.content.firstChild.cloneNode(True)`, and set only remaining non-CID root `attrs` onto the clone (saving duplicate scoped-attribute FFI calls while supporting dynamic root attributes).
  - In `BrowserCustomElementPort.bind()` (`webcompy/ports/_browser/_custom_element.py`) and `Component._bind_custom_element()` (`webcompy/components/_component.py`): components with empty `observed_attributes` and no `on_mounted`/`on_unmounted` callbacks (including `CodeBlock`) return a singleton `_NoopBrowserCustomElementBinding` without allocating `create_proxy` or custom-element callback wrappers.
  - Under `IS_EMSCRIPTEN == True` and `ENVIRONMENT == "other"`, `DOM_PORT_KEY` resolves `ServerDOMPort`, so `BrowserDOMPort` is never touched.
- **`ServerDOMPort` / `VirtualDOMNode` (`webcompy_server/ports/_dom.py`, `_virtual_dom.py`)**:
  - Add private `_lazy_inner_html: str | None = None` on `VirtualDOMNode` (strictly distinct from `node.innerHTML` / `_innerHTML` used by `RawHTMLElement`).
  - `_serialize_node()` emits `<{tag}{attrs}>{node._lazy_inner_html}</{tag}>` directly when `_lazy_inner_html is not None` and `_children` is empty, speeding up SSR, `webcompy generate`, and `webcompy prebuild`.
  - `_ensure_children_materialized()` parses `_lazy_inner_html` once using `html.parser.HTMLParser` (`convert_charrefs=True`), creating child instances with `type(self)` so `FakeDOMNode` subclasses inside `TestRenderer` produce `FakeDOMNode` descendants (`__webcompy_node__ = True`, `_parent` links, decoded text, attributes, void tags), and clears `_lazy_inner_html = None`. Invoke `_ensure_children_materialized()` lazily inside `childNodes`, `textContent` getter/setter, `appendChild`, `removeChild`, `insertBefore`, `replaceChild`, and server/fake selector traversals (`node.childNodes` already feeds `_collect_all` and `FakeBrowserDOMPort.query_selector*`).

### 3. Hybrid `ElementBase` / `Element`, Hydration Fast-Path & Patch Guard
- **Decision**:
  - **Hybrid storage (`elements/types/_base.py`, `_element.py`)**: Store `_static_children: _StaticChildrenSpec | None = None` alongside the regular children backing list `_children_list: list[ElementAbstract]`. Wrap `_children` in a property whose getter calls `_materialize_static_children()` if `_static_children is not None` and returns `_children_list`, and whose setter clears `_static_children = None` and sets `_children_list`.
  - **Internal fast-path iteration & fresh-parent `appendChild`**: Update internal framework traversals that must NOT expand static subtrees unnecessarily (`ElementWithChildren._render`, `_hydrate_node`, `_remove_element`, `_clear_node_cache`, `_re_index_children`, `_subtree_has_async_setup`, `has_unmaterialized_static_children()` guards in `_abstract.py` / `_suspense.py` / `_collect.py`, `_markdown_transforms.py`, and `docs_app/components/docs_page.py:_normalize_heading_anchors`) to check unmaterialized `_static_children` first before iterating children. Add synchronous `_render_sync()` for `TextElement`, `NewLine`, and unmaterialized static `Element`s, propagate `_fresh_append_active` across newly created empty element containers (and nested `FragmentElement`s without non-Fragment dynamic/async siblings) to bypass redundant `childNodes.length` checks and post-loop extra-node trimming, and fix `_position_element_nodes()` to use `!=` instead of `is not` for Pyodide `JsProxy` child comparisons. External/user/test reads of `el._children` still trigger lazy expansion automatically.
  - **Bulk render & excess-child trim guard**: In `ElementBase._build_new_or_static_node()`, if `self._static_children is not None`: call `port._create_static_element(self._tag_name, processed_attrs, static_spec=self._static_children, belonging_component=belonging)`; if non-`None`, mark `self._static_dom_populated = True`, mark `__webcompy_node__ = True`, bind reactive root attributes/events/`:ref`, and return. Otherwise materialize `_static_children` into `_children_list` and proceed with normal creation. In `ElementWithChildren._render()` and `_hydrate_node()`, skip descendant loops AND skip `extra = node.childNodes.length - self._children_length` trimming whenever `_static_children` is unmaterialized and populated.
  - **Root-only $O(1)$ hydration adoption**: When `ElementWithChildren._hydrate_node()` sees `self._static_children is not None`, adopt only the root node via `ElementAbstract._hydrate_node()` (tag check + diff-only root attributes + events/ref + root mismatch recording) and skip `_normalize_hydration_text_runs` and descendant loops. If a caller later accesses `._children` on a mounted/adopted hybrid element, `_materialize_static_children()` expands the Python children and adopts the existing DOM `childNodes` in order so post-hydration inspection and cleanup stay consistent.
  - **No-op `_hydration_render` task skip (`elements/types/_dynamic.py`)**: In `DynamicElement._hydrate_node()`, when `child._mounted` is `True` AND `_is_pure_adopted_static_element(child)` holds (unmaterialized static `Element` with no `SignalBase` attributes, no event handlers, and `ref is None`), omit scheduling `_hydration_render(child)`. Since adoption already finished all work for that element, no async task overhead is incurred while reactive/component/unmounted children still schedule identically to spec.
  - **`SwitchElement` / `_is_patchable()` safety (`elements/types/_dynamic.py`)**: Update `_is_patchable(old, new)`: if either `old` or `new` has `old._static_children is not None` or `new._static_children is not None`, return `True` ONLY when both have non-`None` `_static_children`, identical `spec_id`, and identical `_tag_name`; otherwise return `False` so mismatched static/dynamic branches replace via bulk creation cleanly.

### 4. Consolidated Markdown Transforms Preserving Static Subtrees
- **Decision**: Update `_resolve_text()`, `_maybe_replace_code_block()`, and `_apply_document_transforms()` in `webcompy/template/_markdown_transforms.py` (without changing behavior of any standalone transform helper when called on normal or expanded trees):
  - `_resolve_text(element)`: when `element` holds an unmaterialized `_static_children` spec, return `element._static_children.plain_text` directly without triggering `_children` expansion (note headings in Markdown never contain `CodeBlock` or `.heading-anchor` initially when newly compiled, and if an anchor `<a class="heading-anchor">` IS appended onto a heading, `_append_child` either expands headings cleanly or `_apply_heading_anchors` only runs on `h2..h6` headings—even better: for `h2..h6` with `heading_anchors=True`, `<h2>` typically has only 1–2 children anyway; appending anchor materializes that `<h2>`, whereas `<p>`, `<ul>`, `<table>`, `<li>`, `<blockquote>` stay unmaterialized!).
  - `_maybe_replace_code_block(element)`: check `element._tag_name == "pre"` + unmaterialized `_static_children` (`has_element_descendants`): `<pre><code class="language-...">...</code></pre>` produced by CommonMark can inspect static metadata or materialize just `<pre>` lazily ONLY when `_tag_name == "pre"` (and replace the whole `<pre>` with a `CodeBlock` whose own inner `<pre><code>` is static-batched!). Even better: inspect static-spec language/code metadata directly if extracted, avoiding throwing away temporary `<pre>` child elements only to discard them during replacement.
  - `_apply_document_transforms()`: skip descending into child lists of non-heading, non-`pre` elements that carry unmaterialized `_static_children` (`<p>`, `<ul>`, `<ol>`, `<blockquote>`, `<table>` after wrapping in `prose-table-wrapper`), because compile-time static guarantees no `<h1..h6>` or `<pre><code class="language-*">` or unapplied wrapper can exist inside prose inline markup (Wait: Markdown blockquotes `> ## Heading` or `> ```py` produce `<blockquote>` containing `<h2>` or `<pre>`! Checking a boolean `has_block_tags` or excluding block tags `blockquote`/`li`/`div`/`table`/`td`/`th` from skip—or tracking `subtree_tags` via `spec.subtree_tags` to skip descending ONLY when `spec.subtree_tags.isdisjoint(_TRANSFORM_INTERESTING_TAGS)` where `_TRANSFORM_INTERESTING_TAGS = {"h1".."h6", "pre", "table", "div"} | set(classes)`—guarantees 100% exactness in $O(1)$ even for headings/codeblocks inside blockquotes or list items!).

### 5. Static `CodeBlock` Tokens & Zero-Signal `copyable=True` Copy Button
- **Decision**:
  - **`_highlight.py`**: Add `_get_static_token_spec(code: str, lang: str) -> _StaticChildrenSpec | None` backed by a bounded `OrderedDict` LRU (`_STATIC_TOKEN_SPEC_CACHE_MAX_SIZE = 512`, `len(code) <= _TOKEN_CACHE_MAX_CODE_CHARS`) keyed by `(get_registry_generation(), lang, code)`. Generates direct escaped `<span class="tok-...">escaped</span>` markup without wrapper elements and binds a lazy `materialize` factory calling `_tokenize_with_fallback(code, lang)` to construct standard `Element("span", {"class": ...}, ..., [TextElement(token.value)])` instances only if `._children` is ever inspected. Whenever `register_lexer()` or `reset_lexer_registry()` bumps `_REGISTRY_GENERATION`, the cache key misses and allocates a new monotonic `spec_id`, invalidating `BrowserDOMPort`'s `<template>` LRU cleanly.
  - **`_component.py`**:
    - For static `code: str`: construct `<code class="language-{lang}">` with `_static_children = _get_static_token_spec(...)` wrapped in `<pre class="code-block">`. (`code == ""` remains empty `<code class="language-{lang}"></code>` with no static spec).
    - For `copyable=True`: render the copy `<button>` with static `"aria-label": "Copy code"`, `"data-copied": "false"`, `"Copy"` and capture a `DomNodeRef` (`copy_btn_ref = DomNodeRef()`) instead of allocating `Signal(False)` + 3 `use_computed(...)` nodes (saving 4 reactive nodes per `CodeBlock`, 1,280+ nodes on `api_server_cli.md`). Inside `_on_copy()` and `_finalize()`, mutate `btn_node = copy_btn_ref._node` directly (`btn_node.setAttribute("aria-label", ...)`, `btn_node.setAttribute("data-copied", ...)`, `btn_node.textContent = ...`) gated by `not destroyed[0] and reset_gen[0] == gen`, matching `test_code_block_component.py` assertions identically.

## Risks / Trade-offs

- **[Risk: HTML5 `<template>.innerHTML` structural divergence on edge inputs (`<table><tr>`, `<pre>\n`, `<svg>`, `<textarea>`) ]** → Restrict compile-time `_StaticChildrenSpec` strictly to safe HTML subtrees and handle bare-`<tr>` `<table>`, leading-newline `<pre>`/`<listing>`, foreign elements, and form controls via standard per-node element paths. Add unit equivalence tests comparing SSR/browser DOM shapes on each edge case.
- **[Risk: Stale `<template>` reuse when AST or lexer registries reload or Python reuses object addresses]** → Never key `<template>` LRU on Python `id(obj)`. Use monotonically increasing `itertools.count(1)` `spec_id` values combined with `belonging_component`, and include `get_registry_generation()` in static `CodeBlock` cache keys.
- **[Risk: Excess-node deletion trims bulk-created children when `_children_length` reports `0`]** → Explicitly bypass `extra = node.childNodes.length - self._children_length` trimming in `ElementWithChildren._render()` and `_hydrate_node()` while `_static_children` is unmaterialized, and adopt existing DOM child nodes if `_children` is lazily materialized post-mount.
- **[Risk: `Element._children` property lookup adds overhead on normal elements]** → Keep normal `_children_list` storage fast without `__getattribute__` hooks; only run lazy expansion inside `_children` property getter/setter when `_static_children is not None`, while internal framework fast paths read `_children_list` or `_static_children` directly.
- **[Risk: `SwitchElement` patches mismatched static subtree using stale inner DOM]** → Guard `_is_patchable()` to return `False` when either element holds unmaterialized static children unless root tags and `spec_id` match identically.
- **[Risk: `VirtualDOMNode` lazy innerHTML conflicts with `RawHTMLElement` mismatch checks]** → Keep `_lazy_inner_html` strictly separate from `VirtualDOMNode._innerHTML`, preserve `node.innerHTML == None` for static-subtree nodes, and construct materialized children with `type(self)` so `FakeDOMNode` remains compatible with `TestRenderer` and selector queries.

## Benchmark Results

### CPython Server Pipeline (`ServerDOMPort`)

| Document | Metric | Baseline (`08a9c03a`) | After | Speedup |
|---|---|---|---|---|
| `api_core_reactivity.md` (19.2 KB) | Cold total | 68.18 ms | 37.63 ms | 1.81x |
| `api_core_reactivity.md` (19.2 KB) | Warm total | 38.25 ms | 8.95 ms | 4.27x |
| `api_server_cli.md` (141.9 KB) | Cold total | 602.92 ms | 282.85 ms | 2.13x |
| `api_server_cli.md` (141.9 KB) | Warm total | 432.28 ms | 81.82 ms | 5.28x |
| `api_server_cli.md` (141.9 KB) | Warm render (`ServerDOMPort`) | 323.10 ms | 42.86 ms | 7.54x |
| `docs_app` `webcompy generate` (79 pages) | Total build time | 16.84 s | 11.43 s | 1.47x |

### Chromium Pyodide Navigation & Hydration (`docs_app`)

| Route (`dom_nodes`) | Mode | Baseline (SSG) | After (SSG) | After (SSR) | Speedup (SSG) |
|---|---|---|---|---|---|
| `/documents/basic/components/` (`852`) | Cold / Warm | 177.2 / 146.3 ms | 96.6 / 70.0 ms | 95.7 / 71.2 ms | 1.83x / 2.09x |
| `/documents/api/reactivity/` (`1,999`) | Cold / Warm | 338.4 / 262.1 ms | 212.0 / 122.9 ms | 215.1 / 122.0 ms | 1.60x / 2.13x |
| `/documents/api/app-and-components/` (`6,050`) | Cold / Warm | 830.0 / 684.2 ms | 448.7 / 237.5 ms | 455.6 / 239.9 ms | 1.85x / 2.88x |
| `/documents/api/server-and-cli/` (`16,879`) | Cold / Warm | 2,268.9 / 1,707.5 ms | 1,058.2 / 502.1 ms | 1,007.4 / 503.8 ms | 2.14x / 3.40x |
| `/documents/api/server-and-cli/` | Hover prefetch | 2,102.6 ms | 1,071.4 ms | 1,076.2 ms | 1.96x |
| `/documents/api/server-and-cli/` | Initial boot + hydration | 6,811.8 ms | 4,968.1 ms | 5,118.1 ms | 1.37x |

All runs recorded `console_errors = 0`, `page_errors = 0`, `hydration_warnings = 0`, and `blank = False` across every transition.
