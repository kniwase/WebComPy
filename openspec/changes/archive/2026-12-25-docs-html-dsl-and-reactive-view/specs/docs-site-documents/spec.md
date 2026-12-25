## MODIFIED Requirements

### Requirement: The Basic Usage category shall cover first-day concerns [REQ-DOCSSITE-013]

- **Boundary**: `end-user`

Basic Usage SHALL cover, in manifest order: components, HTML templates, reactive state, elements and events, reactive view, Markdown documents, routing, forms, HTTP and async, styling and themes, storage, files and blobs, and error handling, alongside existing UI primitives, overlay, and disclosure pages. Each page SHALL use only concepts from earlier pages or Getting Started.

#### Scenario: [EndUser] Required page set

- **WHEN** the manifest is validated
- **THEN** each listed concern SHALL have a `/documents/basic/` entry ordered by concept dependency

#### Scenario: [EndUser] Split topics link to their Advanced half

- **WHEN** a Basic page topic has an Advanced continuation in the manifest
- **THEN** its Next steps SHALL link to that Advanced page and the Advanced page SHALL link back

## ADDED Requirements

### Requirement: Guides shall present the call-and-subscript HTML DSL and slot helper as primary Python element syntax [REQ-DOCSSITE-049]

- **Boundary**: `end-user`

The Quickstart, Elements & Events, Components, Routing, and tutorial pages SHALL present `webcompy.html` (`tag(**attrs)[children]`, `tag[children]`), rich `cls`/`style`, `slot()`, zero-argument/keyword/positional component calls, and `RouterLink[...]` as the sole standard Python view syntax alongside a view-style comparison table. Low-level programmatic element primitives and backward-compatibility notes SHALL reside in an Advanced guide and API Reference.

#### Scenario: [EndUser] Visiting Elements & Events, Components, and Programmatic Elements pages

- **WHEN** a user navigates to `/documents/basic/elements-and-events`, `/documents/basic/components`, and `/documents/advanced/programmatic-elements`
- **THEN** the Basic pages SHALL render standard `webcompy.html` and `slot()` examples with zero legacy `html.DIV` code examples and link to the Advanced page
- **AND** `/documents/advanced/programmatic-elements` SHALL document low-level primitives, custom DOM events, and legacy compatibility with zero console errors

### Requirement: Guides and live demos shall document and demonstrate scoped reactive_view blocks [REQ-DOCSSITE-050]

- **Boundary**: `end-user`

The documentation site SHALL provide `/documents/basic/reactive-view` documenting `with reactive_view:` return blocks, `with reactive_view() as handle:` partial subviews, keyed list and `ReactiveDict` comprehensions, and decoration-time grammar rules, importing `reactive_view` only from `webcompy.reactive_view`, accompanied by the refreshed ToDo interactive Direct Pyodide demo exercising reactive conditionals and keyed list comprehensions.

#### Scenario: [EndUser] Interacting with the live reactive_view demo in the documentation site

- **WHEN** a user opens `/documents/examples/todo` and adds, toggles, and filters items
- **THEN** the demo iframe SHALL update the rendered list and conditional empty state in place with zero uncaught errors
