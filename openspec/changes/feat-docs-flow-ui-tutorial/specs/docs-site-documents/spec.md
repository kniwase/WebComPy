# Docs Site Documents Delta

## ADDED Requirements

### Requirement: Guides shall include a four-step Flow UI Data App tutorial track with standalone live demos [REQ-DOCSSITE-058]

- **Boundary**: `end-user`

Guides SHALL include a four-step Data App Tutorial track after the six-step ToDo track under `/documents/guides/` (`flow-layout-and-metrics`, `flow-tables-and-charts`, `flow-forms-and-editing`, and `flow-custom-components-and-deploy`). Each step SHALL embed an isolated offline live demo iframe and full source, progressing from layout and metrics through tables and charts, staged forms and `DataEditor`, to `ui.mount()` interop and static deployment.

#### Scenario: [EndUser] Four Flow UI tutorial steps render in order with live demos

- **WHEN** a user navigates through all four `/documents/guides/flow-*` pages in light or dark mode
- **THEN** each page SHALL render its isolated demo iframe and fetched source with zero uncaught errors, zero failed network requests, and WCAG AA contrast
- **AND** `Flow Step 4: Custom Components & Deploy` SHALL link Next to `Components`

#### Scenario: [EndUser] Guides Overview lets readers choose between both tracks

- **WHEN** a user opens `/documents/guides/overview`
- **THEN** the page SHALL present both the Declarative Web App track and the Flow UI Data App track with links to each track's first step

## MODIFIED Requirements

### Requirement: The Guides category shall be a linear build-to-completion tutorial [REQ-DOCSSITE-015]

- **Boundary**: `end-user`

Guides SHALL sit between Getting Started and Basic Usage with a two-track overview followed by two grouped tracks: the six-step Declarative Web App (ToDo) track preserving `/documents/guides/todo-*` routes and the four-step Data App (Flow UI) track. Each step SHALL render a live demo iframe and full source, introduce only concepts from Getting Started or earlier steps in its track, and preserve styles with WCAG AA contrast in both themes.

#### Scenario: [EndUser] Step ordering and progression

- **WHEN** the manifest is validated
- **THEN** Guides SHALL appear overview-first followed by the Declarative ToDo track and the Flow UI Data App track in step order, and Prev/Next SHALL walk the manifest sequence

#### Scenario: [EndUser] Step 5 works without a server

- **WHEN** the remote-data step demo runs on the static site
- **THEN** the task list SHALL load and submits SHALL succeed through the in-app middleware mock with no console network errors

#### Scenario: [EndUser] Curriculum containment

- **WHEN** a step page is reviewed
- **THEN** it SHALL use only Basic-level APIs with no guards, registries beyond the provided mock recipe, or hydration internals

#### Scenario: [EndUser] Tutorial step demos preserve styles and contrast

- **WHEN** steps 3 through 6 demos render in light or dark mode
- **THEN** list styles SHALL apply to child elements and buttons and inputs SHALL keep accessible theme contrast

### Requirement: Advanced pages may be visually grouped inside a category [REQ-DOCSSITE-017]

- **Boundary**: `end-user`

Category pages in Guides and Advanced Usage MAY carry a group label. The sidebar SHALL render a sub-header when consecutive entries change group, while route generation and Prev/Next ordering SHALL ignore groups.

#### Scenario: [EndUser] Group header renders, ordering unaffected

- **WHEN** entries change group from Realtime & RPC to Rendering & Performance
- **THEN** the sidebar SHALL show two sub-headers and Prev/Next SHALL walk manifest order ignoring groups

#### Scenario: [EndUser] Guides renders two track sub-headers

- **WHEN** the Guides sidebar renders the Declarative and Flow UI tracks
- **THEN** the sidebar SHALL show sub-headers for `Web App Tutorial (Declarative)` and `Data App Tutorial (Flow UI)` while Prev/Next walks manifest order ignoring groups

### Requirement: All interactive demos and reference deployment blueprints shall use the standard HTML DSL and reactive_view [REQ-DOCSSITE-051]

- **Boundary**: `end-user`

Every `/_demos/` app and deployment blueprint SHALL build Python views with `webcompy.elements` lowercase factories and zero `webcompy.elements.raw` calls, using `slot()` for projected slots and `with reactive_view:` for conditionals, lists, or derived views. Demos for `render_template`, Flow UI guide/tutorial, or `webcompy.flow` migration are exempt.

#### Scenario: [EndUser] Loading migrated interactive demos across the documentation site

- **WHEN** a user loads the interactive demo pages (including Hello World, ToDo, step-by-step tutorial demos, Forms, Routing, Overlay, Data/SQLite, and Web Workers)
- **THEN** each demo SHALL render and respond to user interactions with zero uncaught errors and zero `webcompy.elements.raw` uppercase factory usage in its Python view source

#### Scenario: [EndUser] Static demos are not forced into slot or reactive_view

- **WHEN** a demo view has no slot content and no conditionals, lists, or derived expressions
- **THEN** it SHALL satisfy this requirement using only `webcompy.elements` tag factories without `slot()` or `with reactive_view:`

### Requirement: Documentation code examples, home showcase, and READMEs shall use the new notation as the framework standard [REQ-DOCSSITE-052]

- **Boundary**: `end-user`

Python element examples in docs, Home, docstrings, and READMEs SHALL use `webcompy.elements` lowercase factories (`slot()`, `RouterLink[...]`, `with reactive_view:`). `webcompy.elements.raw` SHALL stay in `/documents/advanced/programmatic-elements`, `render_template` in template/Jinja2 pages, and `webcompy.flow` in Home, Getting Started, Flow UI guide/tutorial, Streamlit-migration, Flow API, and READMEs.

#### Scenario: [EndUser] Auditing documentation pages and home showcase for standard notation

- **WHEN** a reader inspects the home-page code preview and Python element examples across Basic, Guide, Example, Advanced, UI, Data, Server, and API Reference documentation pages
- **THEN** every Python element example outside `/documents/advanced/programmatic-elements` (excluding dedicated `render_template` and `webcompy.flow` examples on designated pages) SHALL use `webcompy.elements` lowercase tag syntax
