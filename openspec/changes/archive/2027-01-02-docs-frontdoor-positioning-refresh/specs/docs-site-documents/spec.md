## ADDED Requirements

### Requirement: Front-door docs and READMEs shall reflect Pyodide positioning, live demos, single-file output, and candid trade-offs [REQ-DOCSSITE-059]

- **Boundary**: `end-user`

Root READMEs SHALL mirror English and Japanese structure with Pyodide positioning, qualitative UI descriptions, live demo links, CLI commands including `generate --single-file`, and a pointer to Installation's standalone no-CLI `<script type="py">` section. Orientation pages and Home SHALL reflect Pyodide, isolated Web Workers, local-first storage, neutral category comparison, and candid `0.0.x` caveats without hardcoded UI counts or production-readiness claims.

#### Scenario: [EndUser] Root READMEs mirror EN/JA positioning and CLI workflow

- **WHEN** a reader inspects `README.md` and `README.ja.md`
- **THEN** both files SHALL match section order, live demo links, `llms*.txt` links, `generate --single-file` commands, and sample code
- **AND** both SHALL link to Installation's standalone `<script type="py">` section without hardcoded UI component counts or competitor brand names

#### Scenario: [EndUser] Why page compares by architecture category and states 0.0.x caveats

- **WHEN** a reader opens `/documents/getting-started/why-webcompy`
- **THEN** the page SHALL include a four-category architecture comparison without competitor brand names and a `Why not WebComPy` section naming cold start and `0.0.x` maturity trade-offs

#### Scenario: [EndUser] Installation page documents standalone no-CLI fallback scope

- **WHEN** a reader opens `/documents/getting-started/installation`
- **THEN** the final section SHALL show a minimal `<script type="py">` HTML example calling `app.run()` with `hydrate=False` and SHALL state that Web Workers, SSR/SSG, hydration, and bundled UI CSS require the CLI

## MODIFIED Requirements

### Requirement: The Getting Started category shall include orientation pages [REQ-DOCSSITE-011]

- **Boundary**: `end-user`

Getting Started SHALL include, in order: what-is-webcompy, why-webcompy with a Why not section naming concrete trade-offs such as Pyodide payload and cold start, installation, quickstart, and project-structure, each with flat title and description frontmatter. Project-structure SHALL cover app package layout, build versus server configuration, static files, resources, and lockfile.

#### Scenario: [EndUser] Orientation pages reachable

- **WHEN** what-is-webcompy, why-webcompy, or project-structure is requested
- **THEN** each SHALL render as a Markdown page with its frontmatter title in the HTML title and a populated TOC

#### Scenario: [EndUser] Why page names trade-offs

- **WHEN** the why-webcompy page is inspected
- **THEN** its Why not section SHALL state concrete drawbacks, not only benefits

### Requirement: Guides and live demos shall document and demonstrate scoped reactive_view blocks [REQ-DOCSSITE-050]

- **Boundary**: `end-user`

The documentation site SHALL provide `/documents/basic/reactive-view` documenting `with reactive_view:` return blocks, `with reactive_view() as handle:` partial subviews, keyed list and `ReactiveDict` comprehensions, and decoration-time grammar rules, importing `reactive_view` only from `webcompy.reactive_view`, accompanied by the refreshed ToDo interactive Pyodide demo exercising reactive conditionals and keyed list comprehensions.

#### Scenario: [EndUser] Interacting with the live reactive_view demo in the documentation site

- **WHEN** a user opens `/documents/examples/todo` and adds, toggles, and filters items
- **THEN** the demo iframe SHALL update the rendered list and conditional empty state in place with zero uncaught errors
