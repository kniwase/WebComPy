## ADDED Requirements

### Requirement: All interactive demos and reference deployment blueprints shall use the standard HTML DSL and reactive_view [REQ-DOCSSITE-051]

- **Boundary**: `end-user`

Every `/_demos/` application and reference deployment blueprint SHALL build Python element views with `webcompy.html` lowercase tag factories and zero uppercase `html.DIV`-style calls while preserving rendered DOM behavior, using `slot()` where slot content is projected and `with reactive_view:` where conditionals, lists, or derived expressions are rendered. Views demonstrating `render_template` migration are exempt.

#### Scenario: [EndUser] Loading migrated interactive demos across the documentation site

- **WHEN** a user loads the interactive demo pages (including Hello World, ToDo, step-by-step tutorial demos, Forms, Routing, Overlay, Data/SQLite, and Web Workers)
- **THEN** each demo SHALL render and respond to user interactions with zero uncaught errors and zero uppercase `html` factory usage in its Python view source

#### Scenario: [EndUser] Static demos are not forced into slot or reactive_view

- **WHEN** a demo view has no slot content and no conditionals, lists, or derived expressions
- **THEN** it SHALL satisfy this requirement using only `webcompy.html` tag factories without `slot()` or `with reactive_view:`

### Requirement: Documentation code examples, home showcase, and READMEs shall use the new notation as the framework standard [REQ-DOCSSITE-052]

- **Boundary**: `end-user`

Python element examples in documentation pages, the home-page showcase, and repository READMEs SHALL use `webcompy.html` lowercase tag factories, confining uppercase `html.*` examples to one backward-compatibility section and `render_template` to HTML-template, template/markdown API, and Jinja2-migration pages. Where applicable, examples SHALL use `slot()`, zero-argument or keyword component calls, `RouterLink[...]`, and `with reactive_view:`.

#### Scenario: [EndUser] Auditing documentation pages and home showcase for standard notation

- **WHEN** a reader inspects the home-page code preview and Python element examples across Basic, Guide, Example, Advanced, UI, Data, and Server documentation pages
- **THEN** every Python element example outside the dedicated legacy-compatibility section SHALL use `webcompy.html` lowercase tag syntax
