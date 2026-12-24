## ADDED Requirements

### Requirement: Guides shall present the call-and-subscript HTML DSL and slot helper as primary Python element syntax [REQ-DOCSSITE-049]

- **Boundary**: `end-user`

The Quickstart, Elements & Events, Components, Routing, and step-by-step tutorial pages SHALL demonstrate `webcompy.html` lowercase tag calls (`tag(**attrs)[children]` and `tag[children]`), rich `cls`/`style` bindings, `slot()` projection, zero-argument/keyword component calls, and `RouterLink[...]` children, alongside a comparison table contrasting `webcompy.html`, explicit `switch`/`repeat`, and `render_template`.

#### Scenario: [EndUser] Visiting Elements & Events and Components documentation pages

- **WHEN** a user navigates to `/documents/basic/elements-and-events` and `/documents/basic/components`
- **THEN** both pages SHALL render runnable code examples using `webcompy.html` and `slot()`, explain coexistence with uppercase `html.DIV` and `render_template`, and load zero console errors

### Requirement: Guides and live demos shall document and demonstrate scoped reactive_view blocks [REQ-DOCSSITE-050]

- **Boundary**: `end-user`

The documentation site SHALL document `with reactive_view:` return blocks, `with reactive_view() as handle:` partial subviews, keyed list and `ReactiveDict` comprehensions, and decoration-time grammar rules, importing `reactive_view` only from `webcompy.reactive_view`, accompanied by an interactive Direct Pyodide demo exercising reactive conditionals and keyed list comprehensions.

#### Scenario: [EndUser] Interacting with the live reactive_view demo in the documentation site

- **WHEN** a user opens the interactive demo showcasing `with reactive_view:` and adds, toggles, and filters items
- **THEN** the demo iframe SHALL update the rendered list and conditional empty state in place with zero uncaught errors
