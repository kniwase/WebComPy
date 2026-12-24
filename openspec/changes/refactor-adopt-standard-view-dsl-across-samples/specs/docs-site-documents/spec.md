## ADDED Requirements

### Requirement: All interactive demos and reference deployment blueprints shall use the standard HTML DSL and reactive_view [REQ-DOCSSITE-051]

- **Boundary**: `end-user`

Every interactive demo application under `/_demos/` and every reference deployment blueprint application SHALL construct Python element views using `webcompy.html` lowercase tag factories, `slot()`, and `with reactive_view:` (except where a demo explicitly demonstrates HTML-string `render_template` migration), containing zero uppercase `html.DIV`-style calls while preserving rendered DOM behavior.

#### Scenario: [EndUser] Loading migrated interactive demos across the documentation site

- **WHEN** a user loads the interactive demo pages (including Hello World, ToDo, step-by-step tutorial demos, Forms, Routing, Overlay, Data/SQLite, and Web Workers)
- **THEN** each demo SHALL render and respond to user interactions with zero uncaught errors and zero uppercase `html` factory usage in its Python view source

### Requirement: Documentation code examples, home showcase, and READMEs shall use the new notation as the framework standard [REQ-DOCSSITE-052]

- **Boundary**: `end-user`

All Python element code examples across documentation pages, the documentation home-page showcase, and repository READMEs SHALL use `webcompy.html`, `slot()`, zero-argument or keyword component calls, `RouterLink[...]`, and `with reactive_view:` as the standard notation, confining uppercase `html.*` examples strictly to a dedicated backward-compatibility section and `render_template` examples strictly to HTML-template and Jinja2-migration documents.

#### Scenario: [EndUser] Auditing documentation pages and home showcase for standard notation

- **WHEN** a reader inspects the home-page code preview and Python element examples across Basic, Guide, Example, Advanced, UI, Data, and Server documentation pages
- **THEN** every Python element example outside the dedicated legacy-compatibility section SHALL use `webcompy.html` lowercase tag syntax
