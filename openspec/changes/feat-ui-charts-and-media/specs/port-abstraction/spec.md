## ADDED Requirements

### Requirement: DOMPort SHALL support XML-namespaced element creation for SVG and MathML [REQ-PORT-041]

- **Boundary**: `contract`

`DOMPort` SHALL declare `create_element_ns(namespace: str, tag: str) -> DOMNode` (fallback `create_element(tag)`); `DOMNode.namespaceURI: str | None` (`None` on `Text`/`Comment`). `BrowserDOMPort` SHALL call `document.createElementNS`. Virtual/fake ports record `namespaceURI` (default XHTML; `""`→`None`, DOM §4.5), keep non-HTML case (`render_html`), gate void/raw on HTML/XHTML, and keep HTML `nodeName` uppercased (`REQ-PORT-003`).

#### Scenario: [Contract] BrowserDOMPort and ServerDOMPort create namespaced SVG and MathML elements

- **WHEN** `create_element_ns` is called for `"http://www.w3.org/2000/svg"` with `"linearGradient"`, `"http://www.w3.org/1998/Math/MathML"` with `"mrow"`, and `""` with `"customTag"`, `render_html()` serializes non-HTML elements including non-HTML `<br>` and `<style>`, `create_element("div")` runs on virtual/fake ports, and a custom subclass overrides only `create_element`
- **THEN** `BrowserDOMPort` SHALL invoke `document.createElementNS`, virtual/fake nodes SHALL preserve `namespaceURI` (HTML default on `create_element`, `None` when explicit `""` per DOM §4.5, `None` on `Text`/`Comment`), non-HTML tags (incl. `None` from `""`) SHALL keep exact case in `nodeName` and `render_html()` while void/raw-content serialization gating applies strictly to HTML/XHTML nodes, HTML/XHTML `nodeName` stays uppercased (`"DIV"`), and the custom subclass SHALL fall back to `create_element(tag)`
