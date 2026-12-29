## ADDED Requirements

### Requirement: Migration documentation SHALL include a Streamlit migration guide and interactive webcompy.flow demo [REQ-DOCSSITE-053]

- **Boundary**: `api`

The `Migration` documentation category SHALL include a Streamlit migration guide covering side-by-side `st.*` to `webcompy.flow` mappings, fine-grained signal semantics vs script reruns, double-decorator routing, `ParameterForm` staging, and an interactive iframe-isolated `webcompy.flow` demo.

#### Scenario: [API] Streamlit migration guide and interactive demo are registered in docs manifest

- **WHEN** the documentation site builds and renders the `Migration` category
- **THEN** the Streamlit migration guide and its isolated interactive `webcompy.flow` demo SHALL be reachable via the manifest without broken cross-links

## MODIFIED Requirements

### Requirement: The Migration category shall register the migration guides [REQ-DOCSSITE-023]

- **Boundary**: `end-user`

The manifest SHALL contain a standalone Migration category with `from-jinja2-fastapi`, `from-streamlit`, and `compatibility-notes` pages in that order under the migration prefix. Among standalone categories the order SHALL be Examples, Migration, API Reference, following Server & Tooling.

#### Scenario: [EndUser] Migration pages registered

- **WHEN** the manifest is validated
- **THEN** all three Migration pages SHALL exist in order (`from-jinja2-fastapi`, `from-streamlit`, `compatibility-notes`) at their prefixed paths and Prev/Next SHALL walk them before `/documents/api/app-and-components`

### Requirement: All interactive demos and reference deployment blueprints shall use the standard HTML DSL and reactive_view [REQ-DOCSSITE-051]

- **Boundary**: `end-user`

Every `/_demos/` application and reference deployment blueprint SHALL build Python element views with `webcompy.elements` lowercase tag factories and zero `webcompy.elements.raw` uppercase calls while preserving rendered DOM behavior, using `slot()` where slot content is projected and `with reactive_view:` where conditionals, lists, or derived expressions are rendered. Views demonstrating `render_template` or `webcompy.flow` migration are exempt.

#### Scenario: [EndUser] Loading migrated interactive demos across the documentation site

- **WHEN** a user loads the interactive demo pages (including Hello World, ToDo, step-by-step tutorial demos, Forms, Routing, Overlay, Data/SQLite, and Web Workers)
- **THEN** each demo SHALL render and respond to user interactions with zero uncaught errors and zero `webcompy.elements.raw` uppercase factory usage in its Python view source

#### Scenario: [EndUser] Static demos are not forced into slot or reactive_view

- **WHEN** a demo view has no slot content and no conditionals, lists, or derived expressions
- **THEN** it SHALL satisfy this requirement using only `webcompy.elements` tag factories without `slot()` or `with reactive_view:`

### Requirement: Documentation code examples, home showcase, and READMEs shall use the new notation as the framework standard [REQ-DOCSSITE-052]

- **Boundary**: `end-user`

Python element examples in docs, the home showcase, core API docstring excerpts, and READMEs SHALL use `webcompy.elements` lowercase factories, confining `webcompy.elements.raw` to `/documents/advanced/programmatic-elements`, `render_template` to template/Jinja2-migration pages, and `webcompy.flow` to Streamlit-migration/Flow API pages. Where applicable, examples SHALL use `slot()`, zero-arg/keyword calls, `RouterLink[...]`, and `with reactive_view:`.

#### Scenario: [EndUser] Auditing documentation pages and home showcase for standard notation

- **WHEN** a reader inspects the home-page code preview and Python element examples across Basic, Guide, Example, Advanced, UI, Data, Server, and API Reference documentation pages
- **THEN** every Python element example outside `/documents/advanced/programmatic-elements` (excluding dedicated `render_template` and `webcompy.flow` migration/API examples) SHALL use `webcompy.elements` lowercase tag syntax
