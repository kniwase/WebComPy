# Docs Site Documents

## Purpose

The documentation section of the docs_app (`/documents`) presents framework documentation as static-looking pages: a manifest-driven route table, a nested-route shared layout with a sectioned sidebar and Prev/Next paging, thin async Markdown page wrappers over a shared template with a right-hand TOC, and a prose typography preset. A single manifest (`DOCS_SECTIONS` plus a `DOCS_INDEX` entry) is the single source of truth from which the routes, sidebar, Navbar "Documents" dropdown, and Prev/Next ordering all derive.

## Requirements

### Requirement: A manifest shall be the single source of truth for the docs structure [REQ-DOCSSITE-001]

- **Boundary**: `api`

The docs app SHALL define an ordered section manifest and a documents index entry. Each page entry SHALL have label and path, MAY have group, and exactly one of Markdown source or component reference. Routes, sidebar, navbar dropdown, and Prev/Next order SHALL derive from it; the index SHALL NOT appear in navigation. Paths SHALL be unique and under the documents root.

#### Scenario: [API] Routes generated from manifest

- **WHEN** the router is constructed
- **THEN** documents children SHALL match manifest entries one-to-one (index first, then section pages in order), each lazy-loaded

#### Scenario: [API] Invalid entry rejected

- **WHEN** an entry sets both source and component, or neither
- **THEN** an error SHALL identify the offending entry at import or validation time

#### Scenario: [API] Path outside docs root rejected

- **WHEN** an entry path is neither the documents root nor under it
- **THEN** an error SHALL identify the offending entry at import or validation time

#### Scenario: [API] Manifest consistency test

- **WHEN** the manifest consistency test runs
- **THEN** every entry SHALL have a unique path, valid target, and existing Markdown file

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

### Requirement: The docs section shall use a nested-route shared layout [REQ-DOCSSITE-003]

- **Boundary**: `end-user`

The documents route SHALL be a parent route rendering a sectioned sidebar and nested router view. Sibling navigation SHALL preserve the layout instance and sidebar open state. The mobile sidebar overlay SHALL close on navigation. On desktop, sidebar and TOC panels SHALL be viewport-bounded with independent vertical scrolling, and shared layout styles SHALL NOT be duplicated per page module.

#### Scenario: [EndUser] Layout persists across sibling navigation

- **WHEN** a user navigates from one docs page to another
- **THEN** the sidebar SHALL NOT remount and its section-open state SHALL be preserved
- **AND** the mobile overlay SHALL be closed after navigation completes

#### Scenario: [EndUser] Sidebar shows current page as active

- **WHEN** the user is on `/documents/getting-started/installation`
- **THEN** the matching sidebar link SHALL carry its active class and `aria-current="page"`

#### Scenario: [EndUser] Long sidebar and TOC scroll independently

- **WHEN** a user opens a long documents page on desktop
- **THEN** sidebar and TOC SHALL be height-bounded in the viewport with independent vertical scrollbars
- **AND** the head SHALL contain at most one shared docs layout rule set

### Requirement: Markdown docs pages shall be thin async wrappers over a shared template [REQ-DOCSSITE-004]

- **Boundary**: `api`

Each Markdown-backed page SHALL be an async component awaiting `load_markdown_document(source)`, setting the title from frontmatter, and rendering the shared template. The template SHALL render content in a prose article with copyable code blocks and heading anchor links, plus a right-hand TOC of plain anchors using absolute-path fragments; the TOC SHALL be omitted when empty.

#### Scenario: [API] Page renders Markdown with TOC

- **WHEN** a Markdown docs page with headings is visited
- **THEN** the article SHALL show rendered content with heading ids and the TOC SHALL list headings in document order

#### Scenario: [API] TOC anchor navigation

- **WHEN** a user clicks a TOC entry such as `/documents/getting-started/installation/#some-heading`
- **THEN** the browser SHALL scroll to the heading without router navigation

#### Scenario: [API] SSR title

- **WHEN** any documents page is statically generated
- **THEN** the emitted HTML title SHALL contain the frontmatter title

### Requirement: Docs body cross-links shall use rendered-site URLs [REQ-DOCSSITE-005]

- **Boundary**: `api`

Cross-document links in documentation bodies SHALL use absolute rendered-site paths with optional heading fragments and SHALL NOT target Markdown source files. A scan test SHALL fail on any source-file link target and on any documents-rooted absolute target that, after stripping fragment and trailing slash, matches neither the documents root nor a manifest page path.

#### Scenario: [API] Relative source-file link rejected

- **WHEN** a body contains a link to a `.md` source file
- **THEN** the link scan SHALL fail naming the file and line

#### Scenario: [API] Cross-page anchor link is valid

- **WHEN** a body links to `/documents/advanced/websocket#the-gaprefetch-recipe`
- **THEN** the scan SHALL pass and the browser SHALL perform same-path anchor navigation

#### Scenario: [API] Unknown target rejected

- **WHEN** a body links to a documents path absent from the manifest, ignoring any fragment
- **THEN** the link scan SHALL fail naming the file and line

### Requirement: The docs layout shall provide Prev/Next navigation [REQ-DOCSSITE-006]

- **Boundary**: `end-user`

The documents layout SHALL render Prev/Next footer links computed from the current route and flattened manifest order. Prev SHALL be omitted on the first page and Next on the last page. Markdown and component-backed pages SHALL both receive paging, which crosses category boundaries in manifest order.

#### Scenario: [EndUser] Middle page shows both links

- **WHEN** the user is on a page that is neither first nor last in flattened order
- **THEN** the footer SHALL link to its predecessor and successor, even across category boundaries

#### Scenario: [EndUser] Reactive update on navigation

- **WHEN** the user navigates between docs pages
- **THEN** Prev/Next links SHALL update without the layout remounting

### Requirement: The Navbar "Documents" dropdown shall be generated from the manifest [REQ-DOCSSITE-007]

- **Boundary**: `end-user`

The root navbar Documents entry SHALL populate its dropdown children from the manifest, grouped by category section inside a viewport-bounded scrollable panel instead of a flat unbounded link list.

#### Scenario: [EndUser] Dropdown reflects manifest

- **WHEN** a page entry is added to the manifest
- **THEN** it SHALL appear in the Documents dropdown under its category section with no other code change
- **AND** the menu height SHALL fit the viewport with vertical scrolling

### Requirement: The Navbar dropdown menus shall use first-party Dropdown with exclusive open state [REQ-DOCSSITE-008]

- **Boundary**: `api`

`DocsNavbar` SHALL render manifest-grouped dropdowns using first-party `webcompy.ui.Dropdown` (`render_closed=True`, `align="end"`) backed by per-dropdown open signals so opening one menu closes all others and navigation link clicks close all open menus.

#### Scenario: [API] First-party Dropdown manages navbar menus exclusively

- **WHEN** `DocsNavbar` renders multiple dropdown entries and one opens or a menu link is clicked
- **THEN** `webcompy.ui.Dropdown` SHALL enforce exclusive open state and close all menus on navigation

### Requirement: The docs section shall load the prose typography preset [REQ-DOCSSITE-009]

- **Boundary**: `end-user`

The docs app SHALL enable the prose stylesheet declaratively via `WebComPyAppConfig.use_prose_style` (default `True`) rather than hardcoding an unhashed stylesheet link. Only Markdown content opted in through the prose wrapper class SHALL receive prose styling; other pages SHALL be unaffected.

#### Scenario: [EndUser] Stylesheet present in head

- **WHEN** any docs page HTML is inspected
- **THEN** a stylesheet link to `/_webcompy-ui/prose.<hash>.css` SHALL be present

### Requirement: The docs section shall be responsive [REQ-DOCSSITE-010]

- **Boundary**: `end-user`

Wide viewports SHALL show sidebar, content, and TOC. Below the wide breakpoint the TOC SHALL hide; below the mobile breakpoint the sidebar SHALL collapse behind a toggle. Grid and flex constraints SHALL prevent wide content from expanding the center column, overlapping the TOC, or causing document-level horizontal overflow at mobile, tablet, and desktop widths.

#### Scenario: [EndUser] Mobile layout

- **WHEN** a docs page is viewed at `390px`
- **THEN** the sidebar SHALL stay hidden until toggled and the TOC SHALL NOT be visible
- **AND** wide tables SHALL scroll inside their wrapper with no document-level horizontal overflow

#### Scenario: [EndUser] Desktop and tablet layout without TOC overlap

- **WHEN** a page with wide tables or code spans is viewed at `1100px`, `1280px`, or `1440px`
- **THEN** the content column SHALL NOT overflow into the TOC
- **AND** document scroll width SHALL NOT exceed client width

### Requirement: The Getting Started category shall include orientation pages [REQ-DOCSSITE-011]

- **Boundary**: `end-user`

Getting Started SHALL include, in order: what-is-webcompy, why-webcompy with a Why not section naming concrete trade-offs such as Pyodide payload and cold start, installation, quickstart, and project-structure, each with flat title and description frontmatter. Project-structure SHALL cover app package layout, build versus server configuration, static files, resources, and lockfile.

#### Scenario: [EndUser] Orientation pages reachable

- **WHEN** what-is-webcompy, why-webcompy, or project-structure is requested
- **THEN** each SHALL render as a Markdown page with its frontmatter title in the HTML title and a populated TOC

#### Scenario: [EndUser] Why page names trade-offs

- **WHEN** the why-webcompy page is inspected
- **THEN** its Why not section SHALL state concrete drawbacks, not only benefits

### Requirement: Docs examples shall reflect the current component-definition form [REQ-DOCSSITE-012]

- **Boundary**: `end-user`

Documentation examples defining components SHALL use the current factory form: bare call with parentheses when the tag derives from the function name, and an explicit custom element name only when the tag intentionally differs. Examples and prose SHALL NOT present the removed round-trip name-matching rule as current.

#### Scenario: [EndUser] Derived-name example

- **WHEN** an example defines a component for the current API
- **THEN** it SHALL show `@define_component()` with no positional name and explain the derived tag

#### Scenario: [EndUser] Stale rule text removed

- **WHEN** the custom-elements page is read
- **THEN** it SHALL document optional name derivation and SHALL NOT claim the function name must round-trip with the tag

### Requirement: The Basic Usage category shall cover first-day concerns [REQ-DOCSSITE-013]

- **Boundary**: `end-user`

Basic Usage SHALL cover, in manifest order: components, HTML templates, reactive state, elements and events, reactive view, Flow UI, Markdown documents, routing, forms, HTTP and async, styling and themes, storage, files and blobs, and error handling. Each page SHALL use only concepts from earlier pages or Getting Started; UI component showcase pages reside in the dedicated UI Components category.

#### Scenario: [EndUser] Required page set

- **WHEN** the manifest is validated
- **THEN** each listed concern SHALL have a `/documents/basic/` entry ordered by concept dependency

#### Scenario: [EndUser] Split topics link to their Advanced half

- **WHEN** a Basic page topic has an Advanced continuation in the manifest
- **THEN** its Next steps SHALL link to that Advanced page and the Advanced page SHALL link back

### Requirement: Docs pages shall follow the shared content conventions [REQ-DOCSSITE-014]

- **Boundary**: `end-user`

Every Basic and Advanced Markdown page SHALL carry flat title and description frontmatter, open with a lead paragraph stating what the feature is and when it is used, structure primary topics as H2 sections, and close with a Next steps section linking related pages by rendered-site URL.

#### Scenario: [EndUser] Page structure check

- **WHEN** any Basic Usage page is read
- **THEN** it SHALL have frontmatter, an H1, H2 topic sections, and a final Next steps section with documents URLs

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

### Requirement: The Rendering & Performance block shall cover the dual-environment pipeline [REQ-DOCSSITE-016]

- **Boundary**: `end-user`

Advanced Usage SHALL contain the Rendering & Performance group in order: ssr-and-ssg, hydration-and-transfer, async-rendering-and-boundaries, transition, teleport, loading-screen, and styling-deep-dive. Numeric behavior quoted in prose SHALL match the owning behavior at authoring time.

#### Scenario: [EndUser] Pipeline pages present and ordered

- **WHEN** the manifest is validated
- **THEN** the seven pages SHALL exist under `/documents/advanced/` in reading order with populated TOCs and cross-links

#### Scenario: [EndUser] Hydration page states the gating contract

- **WHEN** hydration-and-transfer is read
- **THEN** it SHALL document initial-window-only payload application and per-instance transfer ids avoiding cross-page collisions

### Requirement: Advanced pages may be visually grouped inside a category [REQ-DOCSSITE-017]

- **Boundary**: `end-user`

Category pages in Guides and Advanced Usage MAY carry a group label. The sidebar SHALL render a sub-header when consecutive entries change group, while route generation and Prev/Next ordering SHALL ignore groups.

#### Scenario: [EndUser] Group header renders, ordering unaffected

- **WHEN** entries change group from Realtime & RPC to Rendering & Performance
- **THEN** the sidebar SHALL show two sub-headers and Prev/Next SHALL walk manifest order ignoring groups

#### Scenario: [EndUser] Guides renders two track sub-headers

- **WHEN** the Guides sidebar renders the Declarative and Flow UI tracks
- **THEN** the sidebar SHALL show sub-headers for `Web App Tutorial (Declarative)` and `Data App Tutorial (Flow UI)` while Prev/Next walks manifest order ignoring groups

### Requirement: The Advanced realtime and RPC pages shall be contract-first and uniformly structured [REQ-DOCSSITE-018]

- **Boundary**: `end-user`

The realtime block SHALL order pages: readonly-signal, signal-stream, event-source, websocket, typed-realtime, rpc-contracts, rpc, rpc-websocket, rpc-streaming. rpc-contracts SHALL be the primary RPC entry teaching the declarative contract API, with lower-level registry transport confined to a labeled appendix on rpc. Every recipe SHALL show server registration and client call.

#### Scenario: [EndUser] Contract-first lead

- **WHEN** a reader opens rpc-contracts
- **THEN** first examples SHALL define a `Procedure` and call it through a transport, with registry string-method transport only in the labeled rpc appendix

#### Scenario: [EndUser] Server side present in RPC recipes

- **WHEN** any RPC recipe page is read
- **THEN** each recipe SHALL include a server registration snippet, uniform Advanced structure, and a routing-table section

### Requirement: The Architecture & Integration block shall exist [REQ-DOCSSITE-019]

- **Boundary**: `end-user`

Advanced Usage SHALL contain an Architecture & Integration group holding, in order: dependency-injection-deep-dive, middleware, routing-deep-dive, plugins, typed-api-deep-dive, ui-headless-contract, custom-elements, and persistence-patterns. Each page SHALL follow the Advanced structure and every splitting Basic page SHALL back-link to it.

#### Scenario: [EndUser] Split-policy links complete

- **WHEN** a splitting Basic page is read
- **THEN** its Next steps SHALL link to the matching Architecture & Integration page and that page SHALL link back

### Requirement: The i18n and PWA pages shall teach their hard parts [REQ-DOCSSITE-020]

- **Boundary**: `end-user`

The i18n page SHALL include a deterministic-locale walkthrough of the cookie-only persistence path from request to hydration and a failure recipe for client-side locale mutation. The PWA page SHALL explain the build-time generated service worker and present runtime caching rules as a decision table by resource kind.

#### Scenario: [EndUser] Parity walkthrough present

- **WHEN** the i18n page is read
- **THEN** it SHALL trace cookie to server locale to baked state to browser restore and show a pitfall recipe for late locale changes

#### Scenario: [EndUser] Caching decision table

- **WHEN** the PWA page is read
- **THEN** a table SHALL map resource kinds to cache strategies with the configuration producing each row

### Requirement: The Server & Tooling category shall cover the build and operations surface [REQ-DOCSSITE-021]

- **Boundary**: `end-user`

Server & Tooling SHALL contain cli-reference, project-configuration, asgi-integration, serving-modes, and testing pages. The CLI page SHALL match the argument parser by unit test, and asgi-integration SHALL hold the canonical host-mount snippet that the migration guide links instead of duplicating.

#### Scenario: [EndUser] CLI docs match the parser

- **WHEN** the CLI-reference test runs
- **THEN** every documented subcommand and flag SHALL appear in the argument parser configuration

#### Scenario: [EndUser] Canonical host-mount snippet

- **WHEN** the asgi-integration page is read
- **THEN** it SHALL contain the complete host-mount example with base_url pairing and mount, linked by the migration guide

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

### Requirement: The Migration category shall register the migration guides [REQ-DOCSSITE-023]

- **Boundary**: `end-user`

The manifest SHALL contain a standalone Migration category with `from-jinja2-fastapi`, `from-streamlit`, and `compatibility-notes` pages in that order under the migration prefix. Among standalone categories the order SHALL be Examples, Migration, API Reference, following Server & Tooling.

#### Scenario: [EndUser] Migration pages registered

- **WHEN** the manifest is validated
- **THEN** all three Migration pages SHALL exist in order (`from-jinja2-fastapi`, `from-streamlit`, `compatibility-notes`) at their prefixed paths and Prev/Next SHALL walk them before `/documents/api/app-and-components`

### Requirement: The API Reference category shall be registered last [REQ-DOCSSITE-024]

- **Boundary**: `end-user`

The manifest SHALL contain a standalone API Reference category at the api prefix, positioned after all other categories as the last block in flattened Prev/Next order.

#### Scenario: [EndUser] Reference pages registered

- **WHEN** the manifest is validated
- **THEN** API Reference pages SHALL resolve under `/documents/api/` and appear last in flattened Prev/Next order

### Requirement: Statically generated docs theme toggle and 404 fallback SHALL hydrate without mismatches [REQ-DOCSSITE-025]

- **Boundary**: `contract`

Reloading a statically generated docs page with a persisted theme cookie, and loading an unmatched path through the static 404 page, SHALL synchronize client state so the hydration report remains empty with no hydration warning or error banner.

#### Scenario: [Contract] Visiting an unmatched path via static 404

- **WHEN** a browser loads an unknown path on the static docs site
- **THEN** the NotFound page SHALL render with no hydration mismatch warnings or error elements

#### Scenario: [Contract] Reloading a docs page with a persisted theme cookie

- **WHEN** the theme is toggled and any docs route is reloaded
- **THEN** persisted theme and toggle state SHALL synchronize with zero hydration mismatches

### Requirement: Inline UI documentation demos SHALL render with visible dimensions and contrast [REQ-DOCSSITE-026]

- **Boundary**: `end-user`

Inline UI previews on the `/documents/ui/primitives` page, specifically HeadlessSpinner, SHALL have explicit dimensions and theme-aware stroke and border contrast so no preview collapses to zero size or blends into its background.

#### Scenario: [EndUser] HeadlessSpinner preview is visible

- **WHEN** a user visits `/documents/ui/primitives` in light or dark mode
- **THEN** the HeadlessSpinner preview SHALL have non-zero width and height with visible contrast against its card

### Requirement: Docs site SHALL bake only route-used resource payloads in static HTML [REQ-DOCSSITE-027]

- **Boundary**: `contract`

Static generation SHALL embed only resources consumed by each generated page. Client-side navigation SHALL fetch unloaded Markdown documents on demand without blocking initial hydration.

#### Scenario: [Contract] Static index excludes all-pages Markdown bundle

- **WHEN** the static site is generated
- **THEN** the generated index payload SHALL NOT embed the text of all documentation Markdown files
- **AND** client navigation to documents pages SHALL load Markdown through the resource port

### Requirement: Docs site SHALL provide accessible landmarks, language attribute, controls, and heading hierarchy [REQ-DOCSSITE-028]

- **Boundary**: `end-user`

The docs app SHALL emit an English lang attribute, a focusable skip-to-content link with inline hidden-until-focused styles, distinctly labeled navigation landmarks, a router-link home brand, a standard cycle theme-toggle button, and sequential heading hierarchy. The Not Found page SHALL be centered with recovery links, and UI primitive, overlay, and disclosure demos SHALL precede Next steps.

#### Scenario: [EndUser] Accessibility audit passes

- **WHEN** any docs page HTML is inspected
- **THEN** lang attribute, inline-styled skip link, uniquely labeled nav landmarks, brand link, non-switch toggle button, and monotonic headings SHALL be present

#### Scenario: [EndUser] Not Found page offers recovery navigation

- **WHEN** an unmatched URL renders NotFound
- **THEN** the page SHALL show a structured card linking Home and Getting Started

### Requirement: Docs site SHALL provide client-side documentation search [REQ-DOCSSITE-029]

- **Boundary**: `end-user`

The docs app SHALL provide client-side documentation search from the navbar and a keyboard shortcut, filtering manifest pages by title, category, description or keywords, and path, and navigating to the selected route through the router.

#### Scenario: [EndUser] Filtering and navigating via search

- **WHEN** a user searches for hydration in the search UI
- **THEN** matching pages SHALL list with category context and selecting one SHALL navigate to its route

### Requirement: Docs site SHALL ship static hosting cache headers for immutable runtime and wheel assets [REQ-DOCSSITE-030]

- **Boundary**: `contract`

Static hosting SHALL declare immutable one-year cache headers for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, `/_webcompy-resource/*`, `/_webcompy-worker/*`, `/_webcompy-runtime/*`, `/_webcompy-ui/*`, and `/_webcompy-static/*`, with no unhashed `/_webcompy-ui/index.css` override or `stale-while-revalidate` rule. Revalidation SHALL stay in force for `/_demos/*`, and `/_demos/*.py` SHALL declare `Content-Type: text/x-python; charset=utf-8`.

#### Scenario: [Contract] Generated output carries immutable cache rules

- **WHEN** static generation runs for the docs app
- **THEN** the generated headers file SHALL configure `Cache-Control: public, max-age=31536000, immutable` for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, `/_webcompy-resource/*`, `/_webcompy-worker/*`, `/_webcompy-runtime/*`, `/_webcompy-ui/*`, and `/_webcompy-static/*`
- **AND** no `/_webcompy-ui/index.css` override or `stale-while-revalidate` directive SHALL appear
- **AND** `/_demos/*.py` SHALL declare `Content-Type: text/x-python; charset=utf-8`

### Requirement: Docs manifest routes SHALL declare Markdown resource paths for link prefetching [REQ-DOCSSITE-031]

- **Boundary**: `api`

Every documentation page route generated from the manifest SHALL declare its Markdown resource path so hovering or focusing a documentation link prefetches the destination document. The documents index route SHALL carry no extraneous Markdown resources.

#### Scenario: [API] All docs routes carry prefetchable resources

- **WHEN** route generation builds documents children
- **THEN** every section entry, source-backed or component-backed, SHALL carry its Markdown resource path
- **AND** the index route SHALL remain valid without extra Markdown resources

### Requirement: Docs site SHALL expose llms.txt via shared footer, head alternate link, and /documents index [REQ-DOCSSITE-032]

- **Boundary**: `end-user`

Home and documents pages SHALL render a shared footer with source, discussions, and llms.txt links. The app head SHALL emit an unhashed alternate Markdown link to llms.txt, and the documents index SHALL show an LLM discovery card preserving sequential heading hierarchy.

#### Scenario: [EndUser] Docs routes render footer and unhashed alternate link

- **WHEN** any documents page renders in SSR or static HTML
- **THEN** the head SHALL include the alternate link to `/llms.txt` with no query version parameter
- **AND** the shared footer with the llms.txt link SHALL remain visible

#### Scenario: [EndUser] Documents index displays LLM discovery card

- **WHEN** a user visits the documents index
- **THEN** an LLM discovery card SHALL link the llms text variants and explain the per-page Markdown convention

### Requirement: Docs app configuration SHALL wire LLM static routes and exclude preamble from resources [REQ-DOCSSITE-033]

- **Boundary**: `contract`

The docs app configuration SHALL register LLM documentation routes as static routes and exclude the LLM preamble source from the served resource allow-list, so authoring sources SHALL NOT be served as resources.

#### Scenario: [Contract] Preamble excluded from resource allow-list

- **WHEN** build artifacts are resolved for the docs app
- **THEN** the preamble SHALL NOT appear in the resource allow-list or generated resource output

### Requirement: The Rendering & Performance block shall include a Web Workers guide [REQ-DOCSSITE-034]

- **Boundary**: `end-user`

Advanced Usage SHALL include web-workers under Rendering & Performance immediately after pwa and before dependency-injection-deep-dive. The guide SHALL cover worker registration, composables, typed contracts, peer channels, transferable payloads, environment rules, SSR/SSG/PWA integration, and testing.

#### Scenario: [EndUser] Web Workers guide registered in order

- **WHEN** the manifest is validated and sidebar navigation renders
- **THEN** web-workers SHALL appear under Rendering & Performance immediately after pwa
- **AND** Prev/Next SHALL walk pwa to web-workers to dependency-injection-deep-dive

#### Scenario: [EndUser] Conceptual guide covers core workflows

- **WHEN** the Web Workers guide is read
- **THEN** it SHALL carry flat frontmatter and H2 sections covering registration, peer dependency injection, lifecycle, environment rules, SSR notes, and testing

### Requirement: Guides shall document worker dependency isolation, module splitting, and external packages [REQ-DOCSSITE-035]

- **Boundary**: `end-user`

The Web Workers guide SHALL document split contract and implementation modules, layered worker configuration merging, build configuration, external package paths, static checks, dev reload, split-module in-process testing, and PWA deferral, keeping its seven H2 headings. Server, tooling, and PWA guides SHALL stay consistent with exact CLI flag parity.

#### Scenario: [EndUser] Web Workers guide covers isolation patterns

- **WHEN** the Web Workers guide renders at its Advanced path
- **THEN** all seven H2 headings SHALL remain present
- **AND** it SHALL explain module splitting, layered configuration, build configuration, external packages, and split-module testing

#### Scenario: [EndUser] Server and PWA guides reflect isolation and parity

- **WHEN** the server and PWA guides are inspected and the CLI reference test runs
- **THEN** worker build artifacts, configuration fields, testing helpers, and PWA deferral SHALL be documented
- **AND** the CLI reference test SHALL pass with exact parser flag parity

### Requirement: Examples section shall include a Matplotlib in Worker showcase page [REQ-DOCSSITE-036]

- **Boundary**: `end-user`

Examples SHALL register worker-matplotlib immediately after web-workers and before local-sqlite-analytics. The page SHALL embed the worker source, cover split and external-package CLI wiring, and cross-link the Web Workers guide and matplotlib examples.

#### Scenario: [EndUser] Manifest order and LLM collection reflect the page

- **WHEN** manifest, link, and LLM checks run
- **THEN** worker-matplotlib SHALL follow web-workers and precede local-sqlite-analytics
- **AND** LLM page collection SHALL include it with valid reciprocal links and zero broken Markdown targets

### Requirement: Documentation SHALL cover WorkerPoolExecutor usage, constraints, and differentiation from contract-based WebWorker [REQ-DOCSSITE-037]

- **Boundary**: `end-user`

The Web Workers guide, generated API reference, and LLM preamble SHALL document WorkerPoolExecutor, WorkerFuture, as_completed, and the executor composable. Coverage SHALL contrast same-code execution with contract-based workers and state callable placement rules, transferable codecs, forced cancellation, idle timeout, and testing.

#### Scenario: [EndUser] Executor documented alongside contract workers

- **WHEN** the documentation site builds and the LLM check runs
- **THEN** the guide, reference, and preamble SHALL document the executor APIs and pass doc and link validation

### Requirement: Documentation and worker_matplotlib demo shall showcase zero-Base64 use_blob_url and download_bytes [REQ-DOCSSITE-038]

- **Boundary**: `end-user`

The worker-matplotlib demo SHALL render worker-produced PNG bytes through a blob URL with no Base64 encoding and SHALL offer a PNG download action. Files documentation SHALL cover the files API with valid absolute cross-links and synchronized reference and LLM entries.

#### Scenario: [EndUser] Demo renders blob image and downloads PNG

- **WHEN** the worker-matplotlib demo renders a chart
- **THEN** the image source SHALL start with `blob:` rather than a Base64 data URL and the download action SHALL invoke `download_bytes` with a `.png` filename

### Requirement: Documentation site shall cover IndexedDBPort and use_indexed_db [REQ-DOCSSITE-039]

- **Boundary**: `end-user`

Documentation SHALL cover `use_indexed_db`, `IndexedDBState`, `get_indexed_db_port`, `IndexedDBPort`, and `StorageQuotaError`: main-thread reactive use, worker-side binary persistence through dependency injection, and selection guidance versus local storage, with synchronized reference and LLM entries.

#### Scenario: [EndUser] Storage documentation passes checks

- **WHEN** static generation and the LLM check run on the docs app
- **THEN** storage cross-links, reference entries, and llms.txt budgets SHALL validate without error

### Requirement: Documentation site shall document FileInput and FileDropzone with E2E coverage [REQ-DOCSSITE-040]

- **Boundary**: `end-user`

Documentation SHALL cover FileInput and FileDropzone props, field validation, accept and reject handling, and LocalFile consumption, with synchronized reference and LLM entries, verified by browser E2E tests.

#### Scenario: [EndUser] File control documentation and E2E verification succeed

- **WHEN** E2E tests exercise FileInput and FileDropzone
- **THEN** selection, drag-and-drop without browser navigation, and clear and re-selection SHALL succeed with zero console errors

### Requirement: Advanced Usage SHALL include a Data & Databases guide group covering contracts, SWR cache, local SQLite, and sync [REQ-DOCSSITE-041]

- **Boundary**: `end-user`

Advanced Usage SHALL register a Data & Databases group immediately after Architecture & Integration, holding data-contracts-and-cache and local-sqlite-and-sync pages with standard Advanced H2 structure and reciprocal links to RPC, Web Workers, and persistence guides.

#### Scenario: [EndUser] Data guides render in order with valid cross-links

- **WHEN** the manifest is validated and both data pages render
- **THEN** the sidebar SHALL show the Data & Databases sub-header after Architecture & Integration and Prev/Next SHALL walk manifest order
- **AND** both pages SHALL document contracts, caching, local SQLite, sync, and layered testing

### Requirement: Server & Tooling SHALL document database connections, driver recipes, and secret-guard-verified deployment templates [REQ-DOCSSITE-042]

- **Boundary**: `end-user`

Server & Tooling SHALL register database-connections and deployment-templates pages. The three reference starter projects SHALL pass build artifact resolution and fail-closed secret guards in CI. Guides SHALL cover layered connection configuration, environment overrides, secret values, the data server plugin, cache store, connector registry, and driver recipes.

#### Scenario: [EndUser] Guides match secret-guard-verified blueprints

- **WHEN** both server pages and the deployment template tests are evaluated
- **THEN** guides SHALL cover layered configuration, secret values, plugin, cache store, registry, and SQLite, DuckDB, PostgreSQL, D1, and Snowflake recipes
- **AND** all three blueprints SHALL fail closed when test secrets sit inside their browser app package

### Requirement: Examples category SHALL include a static-hostable Local SQLite & Parallel Analytics live showcase [REQ-DOCSSITE-043]

- **Boundary**: `end-user`

Examples SHALL register local-sqlite-analytics immediately after worker-matplotlib, embedding an isolated demo iframe plus complete app and database-worker source listings, without adding user workers to the parent docs shell.

#### Scenario: [EndUser] Showcase runs live on static hosting

- **WHEN** the showcase is opened on the dev server or static site in light or dark mode
- **THEN** the isolated iframe SHALL run live SQLite queries persisted through IndexedDB, simulated sync, parallel aggregations, and database export and import with WCAG AA contrast and zero console errors

### Requirement: Server & Tooling guides shall document Web Worker build artifacts and testing helpers [REQ-DOCSSITE-044]

- **Boundary**: `end-user`

Server & Tooling guides SHALL document Web Worker build artifacts, CLI flags, and testing helpers: worker script delivery and prebuild manifest fields, the in-process worker port with parent scope and sharing, the test renderer worker result, and the fake storage port.

#### Scenario: [EndUser] CLI Reference stays synchronized with parser flags

- **WHEN** the CLI reference test runs
- **THEN** documented subcommands and long flags SHALL match the CLI parser configuration exactly

#### Scenario: [EndUser] Testing guide covers worker and storage helpers

- **WHEN** the testing page is read
- **THEN** the worker result, in-process worker port, and fake storage port SHALL appear with browserless testing snippets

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

### Requirement: Home code blocks shall have symmetric vertical spacing [REQ-DOCSSITE-046]

- **Boundary**: `end-user`

Home teaser code blocks SHALL use symmetric vertical spacing matching the prose preset rhythm, applied through the docs app stylesheet without adopting the prose wrapper or changing framework stylesheets.

#### Scenario: [EndUser] Code block rhythm matches prose

- **WHEN** a teaser code block renders on Home
- **THEN** its computed vertical margins SHALL equal the prose preset pre margins

### Requirement: A migration guide shall cover Jinja2 + FastAPI teams [REQ-DOCSSITE-047]

- **Boundary**: `api`

The Migration category SHALL provide from-jinja2-fastapi and compatibility-notes pages. The main guide SHALL present the architecture-shift table, three integration strategies with host-mount recommended and linked to the canonical ASGI snippet, a directive conversion table, per-concern mapping, and a phase checklist with exit criteria, plus a construct-by-construct compatibility matrix.

#### Scenario: [API] Strategy guidance present

- **WHEN** a FastAPI team opens the main guide
- **THEN** it SHALL choose between standalone, mounts-under-WebComPy, and host-mounts-WebComPy with code each and a base_url pairing warning

#### Scenario: [API] Rejected directives are mapped, not discovered

- **WHEN** a reader searches for `{% extends %}` in the docs
- **THEN** compatibility-notes SHALL show it rejected with the component replacement and the exact error raised

#### Scenario: [API] Before/after demo runs on the static export

- **WHEN** the migration live example loads from the static site
- **THEN** the WebComPy column SHALL demonstrate search and filtering through its mock layer with no failed requests
- **AND** slotted items and filter inputs SHALL render styled and legible in both themes without clipping

### Requirement: Migration claims shall link, not duplicate [REQ-DOCSSITE-048]

- **Boundary**: `api`

Technical mechanisms the migration guide relies on SHALL link to their owning Basic, Advanced, or Server pages instead of restating full contracts. The guide SHALL state which server-rendered HTML jobs remain outside WebComPy scope.

#### Scenario: [API] Canonical snippet referenced

- **WHEN** the host-mount phase is described
- **THEN** the shown code SHALL be a minimal excerpt linking the Server & Tooling ASGI page for the canonical version

### Requirement: Guides shall present the call-and-subscript HTML DSL and slot helper as primary Python element syntax [REQ-DOCSSITE-049]

- **Boundary**: `end-user`

The Quickstart, Elements & Events, Components, Routing, and tutorial pages SHALL present `webcompy.elements` (`tag(**attrs)[children]`, `tag[children]`), rich `cls`/`style`, `slot()`, zero-argument/keyword/positional component calls, and `RouterLink[...]` as the sole standard Python view syntax alongside a view-style comparison table. Low-level `webcompy.elements.raw` dict-based primitives SHALL be documented in an Advanced guide and API Reference.

#### Scenario: [EndUser] Visiting Elements & Events, Components, and Programmatic Elements pages

- **WHEN** a user navigates to `/documents/basic/elements-and-events`, `/documents/basic/components`, and `/documents/advanced/programmatic-elements`
- **THEN** the Basic pages SHALL render standard `webcompy.elements` and `slot()` examples with zero `webcompy.elements.raw` uppercase examples and link to the Advanced page
- **AND** `/documents/advanced/programmatic-elements` SHALL document `webcompy.elements.raw` primitives, dynamic attribute dictionaries, and custom DOM events directly with zero backward-compatibility rewrite tables and zero console errors

### Requirement: Guides and live demos shall document and demonstrate scoped reactive_view blocks [REQ-DOCSSITE-050]

- **Boundary**: `end-user`

The documentation site SHALL provide `/documents/basic/reactive-view` documenting `with reactive_view:` return blocks, `with reactive_view() as handle:` partial subviews, keyed list and `ReactiveDict` comprehensions, and decoration-time grammar rules, importing `reactive_view` only from `webcompy.reactive_view`, accompanied by the refreshed ToDo interactive Pyodide demo exercising reactive conditionals and keyed list comprehensions.

#### Scenario: [EndUser] Interacting with the live reactive_view demo in the documentation site

- **WHEN** a user opens `/documents/examples/todo` and adds, toggles, and filters items
- **THEN** the demo iframe SHALL update the rendered list and conditional empty state in place with zero uncaught errors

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

### Requirement: Migration documentation SHALL include a Streamlit migration guide and interactive webcompy.flow demo [REQ-DOCSSITE-053]

- **Boundary**: `api`

The `Migration` documentation category SHALL include a Streamlit migration guide covering side-by-side `st.*` to `webcompy.flow` mappings, fine-grained signal semantics vs script reruns, double-decorator routing, `ParameterForm` staging, and an interactive iframe-isolated `webcompy.flow` demo.

#### Scenario: [API] Streamlit migration guide and interactive demo are registered in docs manifest

- **WHEN** the documentation site builds and renders the `Migration` category
- **THEN** the Streamlit migration guide and its isolated interactive `webcompy.flow` demo SHALL be reachable via the manifest without broken cross-links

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
