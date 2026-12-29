## ADDED Requirements

### Requirement: SVG and MathML XML namespace propagation verification [TEST-ELEM-049]

- **Traces**: `REQ-ELEM-049`
- **Tier**: `tier-1`
- **Boundary-Classes**: `contract`; HTML-origin `<svg>`/`<math>`, direct `<svg><math>`/`<math><svg>`, `<foreignObject>`, canonical tags, XML case/cross-ns `<a>`, `Component`/`Teleport`
- **Pass-Criteria**: SHALL hold: HTML-origin XML & direct nesting; canonical entry/mismatch; standalone `<foreignObject>` HTML; XML case & cross-ns `<a>` reject; `Component`/remote `Teleport` HTML; `DIV`↔`div`.

#### Scenario: Traced requirement 049 holds

- **WHEN** `<svg>` (mixed-case, `linearGradient` vs `lineargradient` patch, `<a>` (hydrated and patched against HTML `<a>`), static, dynamic, `<foreignObject><div><svg><path>`, uppercase `Element("SVG")` / `Element("FOREIGNOBJECT")` / `Element("MATH")`, standalone `<foreignObject>`, HTML `Element("DIV")` patched to `Element("div")`, `Transition` SVG child, `Component` rendering a `<circle>` child, remote/inline `Teleport`) direct `<svg><math>`, and `<math><mrow><svg>` mount, hydrate (incl. mismatch and SVG `<a>` vs HTML `<a>`), patch (incl. SVG `<a>` vs HTML `<a>`), and render SSR
- **THEN** every node's `namespaceURI`, canonical entry/reset/mismatch tag case, standalone `<foreignObject>` HTML, exact non-HTML case and cross-case patch rejection, nested re-entry, dynamic boundary stop (incl. HTML `<circle>` inside `Component`), adoption/patch check (`DIV`↔`div`, `Transition` SVG child, refusing cross-namespace hydration adoption and patching between SVG `<a>` and HTML `<a>`), direct `<svg><math>` staying SVG (raw case), direct `<math><svg>` staying MathML (raw case), and SSR markup SHALL match pass criteria exactly

### Requirement: Non-HtmlTags XML tag name static typing verification [TEST-ELEM-050]

- **Traces**: `REQ-ELEM-050`
- **Tier**: `tier-1`
- **Boundary-Classes**: `api`; `Element` and `webcompy.elements.raw.create_element` called with `"svg"`, `"linearGradient"`, `"mrow"`
- **Pass-Criteria**: SHALL hold: static type checking exits `0` with zero diagnostics on non-`HtmlTags` XML tag names.

#### Scenario: Traced requirement 050 holds

- **WHEN** static type checking inspects `Element` and `create_element` calls with `"svg"`, `"linearGradient"`, and `"mrow"`
- **THEN** zero static type diagnostics SHALL be reported
