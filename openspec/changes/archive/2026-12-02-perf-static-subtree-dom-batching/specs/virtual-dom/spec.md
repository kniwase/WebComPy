# Spec Delta

## ADDED Requirements

### Requirement: ServerDOMPort and VirtualDOMNode shall serialize static inner HTML lazily without interfering with RawHTMLElement

When `ServerDOMPort` constructs a static-subtree `VirtualDOMNode` via `_create_static_element()`, it SHALL store the static descendant markup internally in `_lazy_inner_html` (distinct from `RawHTMLElement`'s `node.innerHTML` property) and omit eager child `VirtualDOMNode` instantiation. `ServerDOMPort.render_html()` SHALL emit `_lazy_inner_html` directly in $O(1)$ without constructing descendant virtual nodes (both in SSR, `webcompy generate`, and `webcompy prebuild`). Whenever code reads `.childNodes` or `.textContent`, invokes `query_selector` / `query_selector_all` over that subtree, or performs tree mutations (`appendChild`, `insertBefore`, `replaceChild`, `removeChild`), `VirtualDOMNode` SHALL lazily parse `_lazy_inner_html` once into child instances of `type(self)` (preserving `FakeDOMNode` subclasses) before completing the operation.

#### Scenario: SSR and static generation emit lazy static inner HTML without child node allocation
- **WHEN** `ServerDOMPort._create_static_element()` builds a static `<pre><code class="language-python">...</code></pre>` or nested HTML subtree and `ServerDOMPort.render_html()` serializes it
- **THEN** the emitted HTML SHALL include the root attributes and exact inner markup without instantiating child `VirtualDOMNode` objects
- **AND** `node.innerHTML` SHALL remain untouched (`None`) so `RawHTMLElement` mismatch logic is unaffected

#### Scenario: Reading childNodes or running CSS queries triggers one-time lazy materialization preserving node class
- **WHEN** `TestRenderer` (`FakeDOMNode`) or `ServerDOMPort.query_selector_all()` accesses `.childNodes`, `.textContent`, or descendant selectors on a `VirtualDOMNode` (or `FakeDOMNode`) holding `_lazy_inner_html`
- **THEN** `_lazy_inner_html` SHALL be parsed once into child instances of `type(self)` (preserving `FakeDOMNode` when started on `FakeDOMNode`), with `_parent` links, attributes, text nodes, and decoded HTML entities intact
- **AND** `_lazy_inner_html` SHALL be cleared so repeated queries do not re-parse
