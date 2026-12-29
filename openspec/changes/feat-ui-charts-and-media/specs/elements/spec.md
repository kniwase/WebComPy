## ADDED Requirements

### Requirement: Elements SHALL propagate SVG and MathML XML namespaces across subtrees [REQ-ELEM-049]

- **Boundary**: `contract`

`<svg>`/`<math>` SHALL enter XML namespaces from HTML via `create_element_ns` (no bulk creation; direct `<svg><math>`/`<math><svg>` stay in parent XML), refusing cross-namespace hydration/patching. `<svg>`, `<math>`, and in-SVG `<foreignObject>` canonicalize casing; other XML keeps exact case. Standalone `<foreignObject>`, `<foreignObject>` children, `Component`, and remote `Teleport` use HTML (inline inherits). Mismatches report canonical tags.

#### Scenario: [Contract] SVG and MathML subtrees propagate XML namespaces and reset inside foreignObject

- **WHEN** an `<svg>` tree containing `<linearGradient>` (patched against `<lineargradient>`), `<a>` (hydrated and patched against HTML `<a>`), dynamic `<circle>`, static descendants, `<foreignObject><div><svg><path>`, uppercase `Element("SVG")` / `Element("FOREIGNOBJECT")` / `Element("MATH")`, standalone `<foreignObject>` outside `<svg>`, mixed-case HTML `Element("DIV")` patched to `Element("div")`, a `Transition`-wrapped SVG child, a `Component` host rendering a `<circle>` child, and remote/inline `Teleport`s plus direct `<svg><math>` and `<math><mrow><svg>` (without an intervening `<foreignObject>`) mount, hydrate (incl. tag mismatch), and patch
- **THEN** `<svg>`, `<foreignObject>` inside `<svg>`, and SVG nodes SHALL carry SVG namespace with canonical entry/reset casing (`svg`/`foreignObject`/`math`) and exact tag case for other XML nodes (bypassing bulk creation and refusing cross-case patch `linearGradient`↔`lineargradient`), refusing cross-namespace hydration adoption and patching between shared tags such as SVG `<a>` and HTML `<a>`, standalone `<foreignObject>`, `<foreignObject>` `<div>`, `Component` hosts, and the `<circle>` inside `Component` SHALL use HTML, nested `<svg><path>` SHALL re-enter SVG, remote `Teleport` SHALL use HTML while inline inherits, `Element("DIV")` SHALL patch `Element("div")`, `Transition` SHALL patch SVG children, hydration mismatches SHALL report canonical tags, `<math><mrow>` SHALL carry MathML, and direct `<svg><math>` SHALL stay in SVG (raw case) while direct `<math><svg>` SHALL stay in MathML (raw case)

### Requirement: Element factories SHALL accept non-HtmlTags XML tag names in static typing [REQ-ELEM-050]

- **Boundary**: `api`

`Element` and `webcompy.elements.raw.create_element` SHALL accept arbitrary non-`HtmlTags` XML tag names (e.g., `"linearGradient"`, `"mrow"`) without static type-checker diagnostics.

#### Scenario: [API] Non-HtmlTags XML tag names pass static typing in Element and create_element

- **WHEN** static type checking inspects `Element` and `webcompy.elements.raw.create_element` calls using `"svg"`, `"linearGradient"`, and `"mrow"`
- **THEN** static type checking SHALL report zero diagnostics for non-`HtmlTags` XML tag names
