# Proposal

## Why

After completing off-DOM router swaps, route resource prefetching with immutable caching, and Level-1 Python/caching optimizations (`#322`–`#324`), small and medium documentation pages (<2,000 DOM nodes) transition in <300 ms with zero blank frames. However, large generated reference pages—such as `api/app-and-components` (~5,573 DOM nodes, 128 `CodeBlock`s, ~743–746 ms cold / ~556 ms warm) and `api/server-and-cli` (15,263+ DOM nodes and 320 `CodeBlock`s prior to recent additions, now grown to 141.9 KB / 5,471 lines after `#325`–`#326`, ~1,913–2,245 ms cold / ~1,490 ms warm)—still stall the Pyodide main thread because each visit allocates ~15,000+ Python `Element`/`TextElement` instances, 1,280+ `Signal`/`Computed` nodes for unclicked `CodeBlock(copyable=True)` buttons, and ~45,000+ individual Python-to-JS FFI DOM calls. Batching pure static subtrees into cached `<template>.cloneNode(true)` and lazy `VirtualDOMNode` materialization resolves this remaining structural bottleneck at the framework level across both SPA navigation and initial hydration.

## What Changes

- **Compile-Time Static Template Subtree Detection & Binding (`template-engine`)**:
  - Analyze `TemplateElement` subtrees once during template compilation (`get_or_compile`) to attach an immutable static-subtree descriptor when descendants contain no `{{ }}` holes, `{% if %}` / `{% for %}` directives, `@event` handlers, `:ref`, `:bind`, hyphenated component tags, or HTML5 parser edge-case boundaries (`<svg>`, `<math>`, `<template>`, `<noscript>`, `<textarea>`, `<keygen>`, `<table>` with bare `<tr>` children without section wrappers, or `<pre>`/`<listing>` starting with `\n`/`\r`).
  - Check `subtree_tags.isdisjoint(store.components)` in $O(1)$ during `bind_element()` so lowercase registered components still resolve dynamically while pure HTML subtrees instantiate a single root hybrid `Element` (`_node_count == 1`) without creating descendant `Element` or `TextElement` instances.
  - Keep single-text-child elements free of `TextElement` allocation while routing them to lightweight `createElement` + direct `textContent` assignment instead of `<template>` parsing.
  - Preserve static-subtree descriptors through `_apply_document_transforms()` (`heading_ids`, `heading_anchors`, `code_blocks`, `classes`, `wrap_tables`, `collect_toc`) without forcing premature child expansion.
- **Hybrid Static-Subtree `Element` & $O(1)$ Hydration Fast-Path (`elements`)**:
  - Allow `Element` to hold an unmaterialized static-subtree descriptor that materializes DOM children via internal `DOMPort._create_static_element(...)` during `_render()` (skipping `_children_length` excess-node trimming while unmaterialized), falls back seamlessly when the port returns `None`, and lazily expands Python `_children` (pre-mount or post-mount) whenever callers inspect or mutate `_children`.
  - Adopt matching root DOM nodes in $O(1)$ during `ElementBase._hydrate_node()` and `ElementWithChildren._hydrate_node()` without descending into static subtrees or normalizing static text runs, and omit scheduling no-op `_hydration_render` tasks in `DynamicElement._hydrate_node()` for already-adopted pure static `Element`s.
  - Guard `SwitchElement` / `_is_patchable()` branch reuse so elements holding unmaterialized static subtrees reuse DOM nodes only when both carry identical static template identity, replacing mismatched subtrees cleanly via single-clone swap.
- **Dual-Environment `DOMPort._create_static_element` (`port-abstraction`, `virtual-dom`)**:
  - Add concrete internal hook `DOMPort._create_static_element` (returning `None` by default so custom/third-party `DOMPort` implementations keep working unchanged).
  - In `BrowserDOMPort` (`ENVIRONMENT == "pyscript"`), construct single-text static elements via `createElement` + `textContent` and multi-node static subtrees via a per-instance bounded `OrderedDict` LRU (`<= 2,048` entries, skipping strings `> 65,536` chars) of `<template>` elements keyed by `(monotonic_spec_id, belonging_cid)` cloned with `tpl.content.firstChild.cloneNode(True)` while applying non-`<br>` scoped CSS `webcompy-cid-{id}` attributes accurately. Server-side Emscripten runtimes (`IS_EMSCRIPTEN == True`, `ENVIRONMENT == "other"`) remain on `ServerDOMPort`.
  - In `ServerDOMPort` / `VirtualDOMNode`, store static child HTML in internal `_lazy_inner_html` (strictly separate from `RawHTMLElement`'s `innerHTML`) for $O(1)$ serialization in `render_html()`, `generate`, `prebuild`, and SSR, lazily parsing children into `type(self)` (`VirtualDOMNode` or `FakeDOMNode`) only upon inspecting `.childNodes` / `.textContent`, selector queries, or DOM mutations.
- **Static `CodeBlock` Subtree & Zero-Signal Copy Button (`code-block`)**:
  - Cache escaped `<span class="tok-*">...</span>` markup keyed by `(get_registry_generation(), lang, code)` with monotonic `spec_id` assignment on invalidation (`register_lexer(..., override=True)` and `reset_lexer_registry()`), and allow `CodeBlock` with static `code: str` to render `<pre class="code-block"><code class="language-{lang}">...</code></pre>` through the wrapper-free static-subtree mechanism with full lazy `_children` parity.
  - Render `copyable=True` copy buttons with static initial attributes and label, updating the button `DOMNode` directly on click and after clipboard reset without allocating `Signal` or `Computed` instances for unclicked blocks.

## Capabilities

### New Capabilities

(None)

### Modified Capabilities

- `elements`: Support hybrid unmaterialized static-subtree `Element`s (bulk `_render()`, $O(1)$ root-only hydration adoption, optional omission of no-op `_hydration_render` tasks on adopted pure static `Element`s, static-identity-guarded `_is_patchable()`, and lazy `_children` expansion).
- `template-engine`: Detect static HTML subtrees at compile time (`get_or_compile`), check `subtree_tags` against `ComponentStore` in $O(1)$ at bind time, exclude HTML5 parser boundary constructs, and bind pure subtrees without descendant `Element`/`TextElement` allocation.
- `code-block`: Permit wrapper-free, escaped static-subtree materialization of tokenized `<span class="tok-*">` children keyed by lexer registry generation with lazy `_children` parity, and avoid reactive signal allocation on unclicked `copyable=True` buttons.
- `port-abstraction`: Add internal `DOMPort._create_static_element` hook with `None` default fallback, `BrowserDOMPort` per-instance `<template>` LRU cloning / direct text fast-path, and `ServerDOMPort` / Emscripten separation.
- `virtual-dom`: Support `_lazy_inner_html` on `VirtualDOMNode` for $O(1)$ `ServerDOMPort.render_html()` output without colliding with `RawHTMLElement`, plus lazy `type(self)` child parsing on tree/selector/text inspection or mutation.

## Known Issues Addressed

- **Tracked issues**: None of the open items under `openspec/config.yaml` Known Issues are resolved by this change (`SwitchElement` / general virtual DOM diffing, reactive collection element-level granularity, MD5 component IDs, and `BrowserHistoryPort.__del__` remain out of scope).

## Non-goals

- Collapsing multiple adjacent top-level static sibling elements into multi-node `DocumentFragment` chunks (`_node_count != 1` root collapsing).
- Exposing `_create_static_element` as a public `DOMPort` API or updating public API signatures.
- Changing reactive `CodeBlock` (`code: Signal[str]`) `repeat()` rendering or `RawHTMLElement` semantics.
- Rewriting `docs_app` Markdown architecture away from runtime `load_markdown_document()`.

## Impact

- **Core Ports & Custom Elements (`packages/webcompy/src/webcompy/ports/`, `components/`)**: `_dom.py`, `_browser/_dom.py`, `_browser/_custom_element.py`, `components/_component.py`.
- **Elements & Hydration (`packages/webcompy/src/webcompy/elements/`, `hydration/`)**: `types/_static.py`, `types/_abstract.py`, `types/_base.py`, `types/_element.py`, `types/_dynamic.py`, `types/_text.py`, `types/_suspense.py`, `hydration/_collect.py`.
- **Template Engine (`packages/webcompy/src/webcompy/template/`)**: `_ast.py`, `_holes.py`, `_parser.py`, `_binder.py`, `_markdown_transforms.py`.
- **UI CodeBlock (`packages/webcompy/src/webcompy/ui/code_block/`)**: `_highlight.py`, `_component.py`.
- **Server & Testing Ports (`packages/webcompy-server/src/webcompy_server/ports/`, `packages/webcompy-testing/src/webcompy_testing/`)**: `_dom.py`, `_virtual_dom.py`, `_dom.py` (`FakeDOMNode` / `FakeBrowserDOMPort` via inheritance and explicit `_static_children` parity).
- **Documentation App (`docs_app/components/`)**: `docs_page.py` (`_normalize_heading_anchors` skipping unmaterialized static subtrees with no heading descendants).
- **Tests (`tests/`, `tests/browser/`, `tests/.dualrun/`)**: `test_virtual_dom.py`, `test_server_dom_port.py`, `test_elements.py`, `test_hydration_adopt_render.py`, `test_template_static_subtree.py`, `test_markdown_transforms.py`, `test_code_block_component.py`, `tests/browser/test_dom_browser.py`, and `tests/.dualrun/ineligible.json`.
