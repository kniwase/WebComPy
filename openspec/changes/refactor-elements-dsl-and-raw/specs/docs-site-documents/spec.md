## MODIFIED Requirements

### Requirement: Guides shall present the call-and-subscript HTML DSL and slot helper as primary Python element syntax [REQ-DOCSSITE-049]

- **Boundary**: `end-user`

The Quickstart, Elements & Events, Components, Routing, and tutorial pages SHALL present `webcompy.elements` (`tag(**attrs)[children]`, `tag[children]`), rich `cls`/`style`, `slot()`, zero-argument/keyword/positional component calls, and `RouterLink[...]` as the sole standard Python view syntax alongside a view-style comparison table. Low-level `webcompy.elements.raw` dict-based primitives SHALL be documented in an Advanced guide and API Reference.

#### Scenario: [EndUser] Visiting Elements & Events, Components, and Programmatic Elements pages

- **WHEN** a user navigates to `/documents/basic/elements-and-events`, `/documents/basic/components`, and `/documents/advanced/programmatic-elements`
- **THEN** the Basic pages SHALL render standard `webcompy.elements` and `slot()` examples with zero `webcompy.elements.raw` uppercase examples and link to the Advanced page
- **AND** `/documents/advanced/programmatic-elements` SHALL document `webcompy.elements.raw` primitives, dynamic attribute dictionaries, and custom DOM events directly with zero backward-compatibility rewrite tables and zero console errors

### Requirement: All interactive demos and reference deployment blueprints shall use the standard HTML DSL and reactive_view [REQ-DOCSSITE-051]

- **Boundary**: `end-user`

Every `/_demos/` application and reference deployment blueprint SHALL build Python element views with `webcompy.elements` lowercase tag factories and zero `webcompy.elements.raw` uppercase calls while preserving rendered DOM behavior, using `slot()` where slot content is projected and `with reactive_view:` where conditionals, lists, or derived expressions are rendered. Views demonstrating `render_template` migration are exempt.

#### Scenario: [EndUser] Loading migrated interactive demos across the documentation site

- **WHEN** a user loads the interactive demo pages (including Hello World, ToDo, step-by-step tutorial demos, Forms, Routing, Overlay, Data/SQLite, and Web Workers)
- **THEN** each demo SHALL render and respond to user interactions with zero uncaught errors and zero `webcompy.elements.raw` uppercase factory usage in its Python view source

#### Scenario: [EndUser] Static demos are not forced into slot or reactive_view

- **WHEN** a demo view has no slot content and no conditionals, lists, or derived expressions
- **THEN** it SHALL satisfy this requirement using only `webcompy.elements` tag factories without `slot()` or `with reactive_view:`

### Requirement: Documentation code examples, home showcase, and READMEs shall use the new notation as the framework standard [REQ-DOCSSITE-052]

- **Boundary**: `end-user`

Python element examples in docs, the home showcase, core API docstring excerpts, and READMEs SHALL use `webcompy.elements` lowercase factories, confining `webcompy.elements.raw` reference to `/documents/advanced/programmatic-elements` and `render_template` to template and Jinja2-migration pages. Where applicable, examples SHALL use `slot()`, zero-arg/keyword component calls, `RouterLink[...]`, and `with reactive_view:`.

#### Scenario: [EndUser] Auditing documentation pages and home showcase for standard notation

- **WHEN** a reader inspects the home-page code preview and Python element examples across Basic, Guide, Example, Advanced, UI, Data, Server, and API Reference documentation pages
- **THEN** every Python element example outside `/documents/advanced/programmatic-elements` SHALL use `webcompy.elements` lowercase tag syntax
