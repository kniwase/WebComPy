# Docs Site Documents Delta

## ADDED Requirements

### Requirement: Basic Usage shall include a Flow UI guide with an interactive live demo [REQ-DOCSSITE-056]

- **Boundary**: `end-user`

Basic Usage SHALL include `/documents/basic/flow-ui` covering `@define_flow_component()`, `FlowUI` reactive inputs, layout containers, `with ui.parameter_form():`, control flow (`show`, `when`, `switch`, `each`), `ui.mount()`/`ui.slot()` interoperability, and double-decorator routing, paired with an isolated live demo and reciprocal links to the Flow API Reference and Streamlit migration guide.

#### Scenario: [EndUser] Visiting Basic Usage Flow UI renders live demo and source

- **WHEN** a user opens `/documents/basic/flow-ui` in light or dark mode
- **THEN** the page SHALL embed `/_demos/standard.html?app=basic_flow_ui` alongside source fetched from `/_demos/basic_flow_ui/app.py`
- **AND** interactive inputs, control-flow blocks, and the mounted declarative component SHALL update in place with zero uncaught errors and WCAG AA contrast

#### Scenario: [EndUser] Basic Usage Flow UI cross-links with Flow API and Streamlit migration

- **WHEN** documentation cross-links are audited
- **THEN** `/documents/basic/flow-ui` SHALL link to `/documents/api/flow` and `/documents/migration/from-streamlit`
- **AND** both `/documents/api/flow` and `/documents/migration/from-streamlit` SHALL link back to `/documents/basic/flow-ui`

### Requirement: Getting Started, Home, and READMEs shall present declarative and Flow UI authoring styles as peer paths on the same core [REQ-DOCSSITE-057]

- **Boundary**: `end-user`

The Home feature grid, Home quick-start teaser, Getting Started orientation and quickstart pages, Components overview, and English/Japanese READMEs SHALL introduce both the declarative `webcompy.elements` DSL and imperative `webcompy.flow` on the same reactive core, while keeping the Streamlit migration page focused on `st.*` mapping and no-rerun differences.

#### Scenario: [EndUser] Home and Getting Started present both authoring styles

- **WHEN** a reader inspects the Home page, `what-is-webcompy`, `why-webcompy`, `quickstart`, and READMEs
- **THEN** each SHALL present both declarative `webcompy.elements` and imperative `webcompy.flow` with links to `/documents/basic/flow-ui`
- **AND** the Home feature grid SHALL display a Flow UI card while preserving six even cards with zero orphan slots

#### Scenario: [EndUser] Streamlit migration page delegates Flow UI fundamentals to Basic Usage

- **WHEN** a reader inspects `/documents/migration/from-streamlit`
- **THEN** the page SHALL focus on `st.*` mapping, signal-versus-rerun semantics, routing, and staged forms while linking `/documents/basic/flow-ui` for core Flow UI onboarding

## MODIFIED Requirements

### Requirement: The Basic Usage category shall cover first-day concerns [REQ-DOCSSITE-013]

- **Boundary**: `end-user`

Basic Usage SHALL cover, in manifest order: components, HTML templates, reactive state, elements and events, reactive view, Flow UI, Markdown documents, routing, forms, HTTP and async, styling and themes, storage, files and blobs, and error handling. Each page SHALL use only concepts from earlier pages or Getting Started; UI component showcase pages reside in the dedicated UI Components category.

#### Scenario: [EndUser] Required page set

- **WHEN** the manifest is validated
- **THEN** each listed concern SHALL have a `/documents/basic/` entry ordered by concept dependency

#### Scenario: [EndUser] Split topics link to their Advanced half

- **WHEN** a Basic page topic has an Advanced continuation in the manifest
- **THEN** its Next steps SHALL link to that Advanced page and the Advanced page SHALL link back

### Requirement: The Home page shall present a landing layout with four bands [REQ-DOCSSITE-045]

- **Boundary**: `end-user`

Home SHALL consist of a hero with the `Build Frontend in Python` headline, a `Pyodide` subtitle, and `Get Started` plus repository links; a six-card feature band including Flow UI; a quick-start teaser with one `uv` command block, first-component snippets for both the declarative DSL and Flow UI, and an `Installation` link; and the shared site footer. Home SHALL NOT restate detailed installation steps owned by the documents installation page.

#### Scenario: [EndUser] Hero headline and links

- **WHEN** the Home page renders
- **THEN** it SHALL show the headline, a Get Started link to `/documents/getting-started/what-is-webcompy`, and a repository link

#### Scenario: [EndUser] Feature cards align without orphan slots

- **WHEN** the feature-cards grid renders at desktop, tablet, and mobile widths
- **THEN** rows SHALL fill evenly with no lone orphan card and uniform grid-gap spacing

#### Scenario: [EndUser] No duplicated installation instructions

- **WHEN** the Home page content is inspected
- **THEN** no package-manager instructions block and no lockfile command table SHALL be present

#### Scenario: [EndUser] Footer band renders once

- **WHEN** the Home page renders
- **THEN** a single footer SHALL contain the source link, Discussions link, and a direct llms.txt link

### Requirement: All interactive demos and reference deployment blueprints shall use the standard HTML DSL and reactive_view [REQ-DOCSSITE-051]

- **Boundary**: `end-user`

Every `/_demos/` app and deployment blueprint SHALL build Python views with `webcompy.elements` lowercase factories and zero `webcompy.elements.raw` calls, using `slot()` for projected slots and `with reactive_view:` for conditionals, lists, or derived views. Demos for `render_template`, Basic Usage Flow UI, or `webcompy.flow` migration are exempt.

#### Scenario: [EndUser] Loading migrated interactive demos across the documentation site

- **WHEN** a user loads the interactive demo pages (including Hello World, ToDo, step-by-step tutorial demos, Forms, Routing, Overlay, Data/SQLite, and Web Workers)
- **THEN** each demo SHALL render and respond to user interactions with zero uncaught errors and zero `webcompy.elements.raw` uppercase factory usage in its Python view source

#### Scenario: [EndUser] Static demos are not forced into slot or reactive_view

- **WHEN** a demo view has no slot content and no conditionals, lists, or derived expressions
- **THEN** it SHALL satisfy this requirement using only `webcompy.elements` tag factories without `slot()` or `with reactive_view:`

### Requirement: Documentation code examples, home showcase, and READMEs shall use the new notation as the framework standard [REQ-DOCSSITE-052]

- **Boundary**: `end-user`

Python element examples in docs, Home, docstrings, and READMEs SHALL use `webcompy.elements` lowercase factories (`slot()`, `RouterLink[...]`, `with reactive_view:`). `webcompy.elements.raw` SHALL stay in `/documents/advanced/programmatic-elements`, `render_template` in template/Jinja2 pages, and `webcompy.flow` in Home, Getting Started, `/documents/basic/flow-ui`, Streamlit-migration, Flow API, and READMEs.

#### Scenario: [EndUser] Auditing documentation pages and home showcase for standard notation

- **WHEN** a reader inspects the home-page code preview and Python element examples across Basic, Guide, Example, Advanced, UI, Data, Server, and API Reference documentation pages
- **THEN** every Python element example outside `/documents/advanced/programmatic-elements` (excluding dedicated `render_template` and `webcompy.flow` examples on designated pages) SHALL use `webcompy.elements` lowercase tag syntax
