## MODIFIED Requirements

### Requirement: The docs manifest shall follow the category section model [REQ-DOCSSITE-002]

- **Boundary**: `api`

Sections SHALL appear in the order Getting Started, Guides, Basic Usage, UI Components, Advanced Usage, Server & Tooling, then standalone Examples, Migration, and API Reference when present. Each page path SHALL start with its category prefix. Empty categories SHALL be omitted; validation SHALL reject a section missing its title or with an empty page list.

#### Scenario: [API] Page paths carry the category prefix

- **WHEN** the manifest is validated
- **THEN** every path SHALL start with its category prefix (`/documents/getting-started/`, `/documents/guides/`, `/documents/basic/`, `/documents/ui/`, `/documents/advanced/`, `/documents/server/`, `/documents/examples/`, `/documents/migration/`, `/documents/api/`) and sections SHALL appear in the defined order

#### Scenario: [API] Empty section rejected

- **WHEN** validation finds a section with an empty page list
- **THEN** an error SHALL identify the offending section

#### Scenario: [API] Missing section title rejected

- **WHEN** validation finds a section without a title
- **THEN** an error SHALL identify the offending section

### Requirement: The Basic Usage category shall cover first-day concerns [REQ-DOCSSITE-013]

- **Boundary**: `end-user`

Basic Usage SHALL cover, in manifest order: components, HTML templates, reactive state, elements and events, reactive view, Markdown documents, routing, forms, HTTP and async, styling and themes, storage, files and blobs, and error handling. Each page SHALL use only concepts from earlier pages or Getting Started; UI component showcase pages reside in the dedicated UI Components category.

#### Scenario: [EndUser] Required page set

- **WHEN** the manifest is validated
- **THEN** each listed concern SHALL have a `/documents/basic/` entry ordered by concept dependency

#### Scenario: [EndUser] Split topics link to their Advanced half

- **WHEN** a Basic page topic has an Advanced continuation in the manifest
- **THEN** its Next steps SHALL link to that Advanced page and the Advanced page SHALL link back

### Requirement: The Examples category shall present explanation plus live demo plus source [REQ-DOCSSITE-022]

- **Boundary**: `end-user`

Examples SHALL present each page as narrative plus live demo iframe plus full demo source, in manifest order. Backend-dependent demos SHALL use in-app middleware mocks so the dev server and static export behave identically, and production wiring sections SHALL link to matching Advanced pages. Legacy sample routes and the Demos dropdown SHALL NOT exist.

#### Scenario: [EndUser] Mocked networking works on static export

- **WHEN** the fetch-middleware or rpc-middleware example runs from the static site
- **THEN** demo interactions SHALL complete with no failed network requests in the console

#### Scenario: [EndUser] Web Workers example runs live and documents wiring

- **WHEN** `/documents/examples/web-workers` is opened
- **THEN** it SHALL render narrative, a live worker demo iframe, complete app and worker listings, and a CLI entrypoint wiring section linking the Advanced page

#### Scenario: [EndUser] Sample routes removed

- **WHEN** a legacy sample path is requested
- **THEN** the 404 page SHALL render and the navbar SHALL expose no Demos dropdown

#### Scenario: [EndUser] Example page trio present in order

- **WHEN** any Examples page is opened
- **THEN** it SHALL show narrative, live demo, and complete source, with pages ordered hello-world through streaming-chat

#### Scenario: [EndUser] Example demos synchronize theme and size

- **WHEN** an Examples page is viewed in light or dark mode, including live toggling
- **THEN** the iframe SHALL adopt the active theme, render nested views with WCAG AA contrast, and size without vertical clipping

### Requirement: Inline UI documentation demos SHALL render with visible dimensions and contrast [REQ-DOCSSITE-026]

- **Boundary**: `end-user`

Inline UI previews on the `/documents/ui/primitives` page, specifically HeadlessSpinner, SHALL have explicit dimensions and theme-aware stroke and border contrast so no preview collapses to zero size or blends into its background.

#### Scenario: [EndUser] HeadlessSpinner preview is visible

- **WHEN** a user visits `/documents/ui/primitives` in light or dark mode
- **THEN** the HeadlessSpinner preview SHALL have non-zero width and height with visible contrast against its card

### Requirement: Docs site SHALL ship static hosting cache headers for immutable runtime and wheel assets [REQ-DOCSSITE-030]

- **Boundary**: `contract`

Static hosting SHALL declare immutable one-year cache headers for versioned runtime assets, application packages, resource fetches, and worker bootstrap scripts. Revalidation SHALL stay in force for HTML pages, LLM text files, mirrored Markdown endpoints, and unhashed static files, with `/_webcompy-ui/index.css` capped at `max-age=300, must-revalidate`, and `/_demos/*.py` SHALL declare `Content-Type: text/x-python; charset=utf-8`.

#### Scenario: [Contract] Generated output carries immutable cache rules

- **WHEN** static generation runs for the docs app
- **THEN** the generated headers file SHALL configure immutable one-year caching for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, `/_webcompy-resource/*`, and `/_webcompy-worker/*`
- **AND** `/_webcompy-ui/index.css` SHALL declare `Cache-Control: public, max-age=300, must-revalidate`
- **AND** `/_demos/*.py` SHALL declare `Content-Type: text/x-python; charset=utf-8`

## ADDED Requirements

### Requirement: The UI Components category shall showcase all 84 themed UI components across nine pages [REQ-DOCSSITE-054]

- **Boundary**: `end-user`

UI Components SHALL sit between Basic Usage and Advanced Usage with nine ordered pages under `/documents/ui/`: primitives, layout, overlay, disclosure, inputs, navigation, data, charts-and-science, and media-and-chat. Together they SHALL render live inline demos for all 84 themed UI components (including EmptyState and ChatMessage) without external API or CDN media dependencies, placed before Notes & caveats and Next steps.

#### Scenario: [EndUser] All nine UI showcase pages render with full component coverage

- **WHEN** a user visits any of the nine `/documents/ui/*` pages in light or dark mode
- **THEN** each page SHALL render its live showcase ahead of Next steps with zero console errors, zero hydration mismatches, and non-zero visible dimensions

#### Scenario: [EndUser] Legacy UI URLs redirect permanently

- **WHEN** static hosting receives requests for `/documents/basic/ui-primitives`, `/documents/basic/overlay`, or `/documents/basic/disclosure` (with or without trailing slash)
- **THEN** the generated redirects file SHALL map each path with HTTP 301 to the matching `/documents/ui/*` path

### Requirement: Automated coverage guard shall enforce complete themed UI component documentation [REQ-DOCSSITE-055]

- **Boundary**: `api`

An automated unit test SHALL dynamically extract every themed component export from `webcompy.ui.components` and verify that each component is referenced and rendered in the UI showcase pages, while also checking manifest validity, absence of legacy URL links in documentation bodies, redirect rules, and cache headers.

#### Scenario: [API] Coverage guard detects undocumented UI components

- **WHEN** the UI docs coverage guard test runs
- **THEN** all 84 themed UI components SHALL match live showcase page references and no legacy `/documents/basic/{ui-primitives,overlay,disclosure}` links SHALL remain in Markdown bodies
