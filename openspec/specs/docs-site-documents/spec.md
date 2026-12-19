# Docs Site Documents

## Purpose

The documentation section of the docs_app (`/documents`) presents framework documentation as static-looking pages: a manifest-driven route table, a nested-route shared layout with a sectioned sidebar and Prev/Next paging, thin async Markdown page wrappers over a shared template with a right-hand TOC, and a prose typography preset. A single manifest (`DOCS_SECTIONS` plus a `DOCS_INDEX` entry) is the single source of truth from which the routes, sidebar, Navbar "Documents" dropdown, and Prev/Next ordering all derive.

## Requirements

### Requirement: A manifest shall be the single source of truth for the docs structure

docs_app SHALL define a `DOCS_SECTIONS` manifest in `docs_app/docs_manifest.py`: an ordered list of sections, each with a `title` and an ordered list of page entries. Each page entry SHALL have `label` (nav label) and `path` (absolute route path), MAY have a `group` label, and exactly one of `source` (Markdown resource path, relative to the app package) or `component` (`"module:Attr"` lazy reference). docs_app SHALL also define a `DOCS_INDEX` entry representing the `/documents` index route. The route children under `/documents` SHALL be generated from the manifest (the `DOCS_INDEX` entry first, then the section page entries in order). The docs sidebar, the Navbar "Documents" dropdown, and Prev/Next ordering SHALL be generated from the section page entries only — the index SHALL NOT appear in navigation or paging. Paths SHALL be unique across the manifest. Every page path SHALL equal the docs root (`DOCS_ROOT`) or be a path under it, so the manifest-owned routes always live inside the `/documents` subtree. Page paths SHALL additionally follow the category section model prefixes defined by that requirement.

#### Scenario: Routes generated from manifest

- **WHEN** the router is constructed
- **THEN** the `/documents` parent route's children correspond one-to-one with manifest entries (the `DOCS_INDEX` entry followed by the section page entries), in manifest order, each using `lazy()` loading

#### Scenario: Invalid entry rejected

- **WHEN** a manifest entry sets both `source` and `component`, or neither
- **THEN** a `WebComPyException` (or assertion error at import/validation time) identifies the offending entry

#### Scenario: Path outside docs root rejected

- **WHEN** a manifest entry's `path` is not equal to `DOCS_ROOT` and does not start with `DOCS_ROOT + "/"`
- **THEN** a `WebComPyException` at import/validation time identifies the offending entry

#### Scenario: Manifest consistency test

- **WHEN** the docs manifest unit test runs
- **THEN** it verifies paths are unique, every `source` file exists in `docs_app/documents/`, and generated routes match the manifest

### Requirement: The docs manifest shall follow the category section model

The `DOCS_SECTIONS` manifest SHALL consist of top-level category sections in the order `Getting Started`, `Guides`, `Basic Usage`, `Advanced Usage`, `Server & Tooling`, with the standalone categories (`Examples`, `Migration`, `API Reference`) following when present. Each page's manifest `path` SHALL start with the category's URL prefix: `/documents/getting-started/`, `/documents/guides/`, `/documents/basic/`, `/documents/advanced/`, `/documents/server/`, or a standalone category's prefix once it exists (`/documents/examples/`, `/documents/migration/`, `/documents/api/`). Section titles other than these category names SHALL NOT be introduced by structural changes. A category without pages SHALL be omitted from the manifest rather than carried as an empty section, and manifest validation SHALL reject a section that omits its `title` or contains an empty `pages` list.

#### Scenario: Page paths carry the category prefix

- **WHEN** the manifest is validated
- **THEN** every page entry's `path` starts with its category's prefix, and the category sections appear in the defined order

#### Scenario: Empty section rejected

- **WHEN** the manifest is validated and a category section has an empty `pages` list
- **THEN** a `WebComPyException` at import/validation time identifies the offending section

#### Scenario: Missing section title rejected

- **WHEN** the manifest is validated and a section omits its `title`
- **THEN** a `WebComPyException` at import/validation time identifies the offending section

### Requirement: The docs section shall use a nested-route shared layout

The `/documents` route SHALL be a parent route whose component (`DocsLayout`) renders a sectioned sidebar and a nested `RouterView`. Sibling navigation between docs pages SHALL preserve the layout instance (per RouterView level reuse), so the section-open sidebar state survives page transitions. The transient mobile sidebar overlay SHALL close when a navigation completes, so the destination page is unobstructed on narrow viewports. On desktop viewports, sticky `.docs-sidebar` and `.docs-toc` panels SHALL have viewport-bounded `max-height` and independent vertical scrolling (`overflow-y: auto`) so long navigation lists or multi-screen TOCs remain reachable without trapping items below the fold. Shared docs-page layout styling SHALL NOT be duplicated as separate identical `<style data-webcompy-cid>` elements across every lazy page module.

#### Scenario: Layout persists across sibling navigation

- **WHEN** a user navigates from one docs page to another docs page
- **THEN** the sidebar is not remounted and its section-open state is preserved
- **AND** the mobile sidebar overlay is closed after the navigation completes

#### Scenario: Sidebar shows current page as active

- **WHEN** the user is on `/documents/getting-started/installation`
- **THEN** the corresponding sidebar `RouterLink` carries its `active_class` and `aria-current="page"`

#### Scenario: Long sidebar and TOC scroll independently without duplicating page styles

- **WHEN** a user opens `/documents/api/server-and-cli/` on desktop
- **THEN** `.docs-sidebar` and `.docs-toc` are height-bounded within the viewport with independent vertical scrollbars
- **AND** `<head>` contains at most one shared rule set for docs page layout rather than one duplicate copy per route module

### Requirement: Markdown docs pages shall be thin async wrappers over a shared template

Each Markdown-backed docs page component SHALL be an `async def` component that awaits `load_markdown_document(source)`, calls `context.set_title(...)` with the frontmatter title, and returns `docs_page_template(doc, context.path)`. The shared template SHALL render `doc.content` inside `<article class="prose">` with opt-in copyable code blocks and clickable `#` heading anchor links, and a right-hand TOC aside listing `doc.toc` entries as plain `<a>` links with absolute-path fragment hrefs (`{current_path}#{id}`, where `current_path` is the page's `RouterContext.path`). The href SHALL preserve the trailing-slash form of `current_path` so the anchor stays a same-document fragment navigation. The TOC aside SHALL be omitted when `doc.toc` is empty.

#### Scenario: Page renders Markdown with TOC

- **WHEN** a Markdown docs page with headings is visited
- **THEN** the article shows the rendered content with heading ids, and the TOC aside lists the headings in document order

#### Scenario: TOC anchor navigation

- **WHEN** a user clicks a TOC entry `<a href="/documents/getting-started/installation/#some-heading">`
- **THEN** the browser scrolls to the heading natively without any router navigation occurring

#### Scenario: SSR title

- **WHEN** any `/documents*` page is statically generated
- **THEN** the emitted HTML `<title>` contains the page's frontmatter title (all docs paths are non-root)

### Requirement: Docs body cross-links shall use rendered-site URLs

Cross-document links inside `docs_app/documents/*.md` bodies SHALL use absolute rendered-site URLs (category-prefixed paths, optionally with a `#heading-id` fragment) and SHALL NOT link to `.md` source files. A unit test SHALL scan all docs Markdown bodies for link targets ending in `.md` and fail when any is found. The same scan SHALL fail when any absolute `/documents`-rooted link target, after stripping a `#heading-id` fragment and a trailing slash, matches neither the docs root nor a manifest page path.

#### Scenario: Relative source-file link rejected

- **WHEN** a docs body contains `[Text](./other.md)`
- **THEN** the docs link scan test fails naming the file and line

#### Scenario: Cross-page anchor link is valid

- **WHEN** a docs body links to `/documents/advanced/websocket#the-gaprefetch-recipe`
- **THEN** the scan test passes and the browser performs a same-path anchor navigation

#### Scenario: Unknown target rejected

- **WHEN** a docs body links to an absolute `/documents/...` path that is not a manifest page path (ignoring any `#heading-id` fragment)
- **THEN** the docs link scan test fails naming the file and line

### Requirement: The docs layout shall provide Prev/Next navigation

`DocsLayout` SHALL render Prev/Next footer links computed reactively from the current route path and the flattened manifest page order. On the first page the Prev link SHALL be omitted; on the last page the Next link SHALL be omitted. Both Markdown and component-backed pages SHALL receive Prev/Next. Paging crosses category boundaries in manifest order.

#### Scenario: Middle page shows both links

- **WHEN** the user is on any docs page that is neither first nor last in flattened manifest order
- **THEN** the footer links to its predecessor (Prev) and successor (Next), even across category boundaries

#### Scenario: Reactive update on navigation

- **WHEN** the user navigates between docs pages
- **THEN** the Prev/Next links update without the layout remounting

### Requirement: The Navbar "Documents" dropdown shall be generated from the manifest

The root layout's Navbar "Documents" entry SHALL populate its dropdown children from `DOCS_SECTIONS` grouped by category section inside a viewport-bounded scrollable panel instead of a flat unbounded list of links.

#### Scenario: Dropdown reflects manifest

- **WHEN** a page entry is added to the manifest
- **THEN** it appears in the Navbar "Documents" dropdown under its category section without any other code change
- **AND** the dropdown menu height fits comfortably within typical desktop viewports with vertical scroll

### Requirement: The Navbar dropdown state shall be read-only snapshot state driven by state-event composables

The docs_app Navbar SHALL manage measured dropdown positions as a single read-only snapshot signal created with `use_readonly_signal({})`, holding a dict of dropdown index to `(top, right)` position tuples, with the composable's update function as the sole write path. Scroll (document) and resize (window) state events SHALL be bridged via `use_document_event` / `use_window_event`, whose `transform` re-measures the open dropdowns, writes the fresh snapshot through the update function, and returns it; an unchanged snapshot SHALL NOT notify consumers. Toggling a dropdown SHALL measure immediately after opening and write through the same update function. The outside-click listener SHALL remain a manually registered document listener with `on_before_destroy` cleanup, since every outside click must close the menus (occurrence semantics, not state-event semantics).

#### Scenario: Dropdown follows its toggle on scroll or resize

- **WHEN** a dropdown is open and a scroll or resize event fires
- **THEN** the dropdown position re-measures from its toggle element
- **AND** the snapshot updates only when a measured position actually changed

#### Scenario: Toggle measures immediately

- **WHEN** the user clicks a dropdown toggle
- **THEN** the dropdown opens at the toggle's current position without waiting for a scroll or resize event

#### Scenario: Outside click closes all dropdowns on every occurrence

- **WHEN** the user clicks anywhere outside the dropdowns
- **THEN** every open dropdown closes, and the closing is driven by the manual listener rather than by a state-event composable

### Requirement: The docs section shall load the prose typography preset

docs_app SHALL add `/_webcompy-ui/prose.css` to the app head links. Only docs Markdown content SHALL opt into styling via the `.prose` wrapper class; other pages SHALL be unaffected.

#### Scenario: Stylesheet present in head

- **WHEN** any docs page HTML is inspected
- **THEN** a `<link rel="stylesheet" href="/_webcompy-ui/prose.css">` is present

### Requirement: The docs section shall be responsive

On wide viewports the layout SHALL show sidebar, content, and TOC. Below the wide breakpoint the TOC aside SHALL be hidden. Below the mobile breakpoint the sidebar SHALL collapse behind a toggle (following the Navbar mobile precedent), and content SHALL remain fully readable without either aside. Grid track definitions (`minmax(0, 1fr)`) and flex/grid container constraints (`min-width: 0`) SHALL prevent wide content (including tables and long inline code) from expanding the center column, colliding with the sticky TOC aside at desktop/tablet widths (`1100px`–`1440px`), or causing document-level horizontal overflow (`scrollWidth > clientWidth`) on mobile (`390px`), tablet (`1024px`), or desktop viewports.

#### Scenario: Mobile layout

- **WHEN** a docs page is viewed on a narrow viewport (such as `390px`)
- **THEN** the sidebar is hidden until toggled and the TOC is not rendered visibly
- **AND** wide tables scroll inside their wrapper and `document.documentElement.scrollWidth <= document.documentElement.clientWidth`

#### Scenario: Desktop and tablet layout without TOC overlap

- **WHEN** a docs page containing wide tables or code spans is viewed at `1100px`, `1280px`, or `1440px`
- **THEN** the `.docs-content` column SHALL NOT overflow into `.docs-toc`
- **AND** `document.documentElement.scrollWidth <= document.documentElement.clientWidth`

### Requirement: The Getting Started category shall include orientation pages

The `Getting Started` section SHALL include, in order: `what-is-webcompy` (framework positioning and the dual-environment model), `why-webcompy` (a truthful Why / Why NOT WebComPy discussion that names real trade-offs such as the PyScript payload and cold start), `installation`, `quickstart`, and `project-structure` (app package layout, build vs server configuration, static files, resources, and lockfile), each at a `/documents/getting-started/` path with flat frontmatter carrying `title` and `description`.

#### Scenario: Orientation pages reachable

- **WHEN** `/documents/getting-started/what-is-webcompy`, `/documents/getting-started/why-webcompy`, or `/documents/getting-started/project-structure` is requested
- **THEN** each renders as a Markdown docs page with its frontmatter title in the `<title>` and a populated TOC

#### Scenario: Why page names trade-offs

- **WHEN** the `why-webcompy` page is inspected
- **THEN** it contains a "Why not" section that states concrete drawbacks, not only marketing points

### Requirement: Docs examples shall reflect the current component-definition form

Markdown docs examples that define components SHALL use the current `@define_component` form: the bare factory call with parentheses when the custom-element tag derives from the function name, and an explicit `custom_element_name=` only where the tag intentionally differs from the derivation. Examples and prose SHALL NOT present the removed round-trip name-matching rule as current.

#### Scenario: Derived-name example

- **WHEN** a docs example defines a `HomePage` component for the current API
- **THEN** it shows `@define_component()` (no positional name) with the tag explained as derived

#### Scenario: Stale rule text removed

- **WHEN** `custom_elements.md` is read
- **THEN** it documents optional name derivation and no longer claims the function name must round-trip with the tag

### Requirement: The Basic Usage category shall cover first-day concerns

The `Basic Usage` section SHALL include, in manifest order, pages covering: components (definition forms and name derivation, props, slots, lifecycle, static scoped styles), HTML template syntax (interpolation, safe expressions, filters, conditionals, loops with `loop` metadata, comments, raw blocks, event/`ref`/bind attributes, component tags), reactive state (`Signal`/`Computed`/`ReactiveList`/`ReactiveDict` and the transfer-capable `use_*` family), elements and events, Markdown documents (both rendering APIs, frontmatter, prose preset), routing (flat routes, parameters, link active state, history vs hash), forms (field/form/validators plus the UI form controls), HTTP and async results (basics), styling and themes (basics), storage (basics), files and blobs (Object URLs, local file reading, downloads), and error boundaries (basics) — in addition to the existing UI primitives, overlay, and disclosure pages.

#### Scenario: Required page set

- **WHEN** the manifest is validated
- **THEN** each listed concern has a `/documents/basic/<slug>` entry, ordered so that every page's examples use only concepts from earlier pages or Getting Started

#### Scenario: Split topics link to their Advanced half

- **WHEN** a Basic page covers a topic that has an Advanced continuation (routing, forms, styling, storage, HTTP and async, error handling, components, reactive state)
- **THEN** the page's "Next steps" links to the corresponding Advanced page wherever that Advanced page exists in the manifest, and the Advanced page links back (upcoming Advanced topics whose pages are not yet in the manifest are described in plain text so no link fails manifest validation)

### Requirement: Docs pages shall follow the shared content conventions

Every Basic/Advanced Markdown page SHALL carry flat frontmatter with `title` and `description`, open with a lead paragraph stating what the feature is and when it is used, structure primary topics as H2 sections (the TOC source), and close with a "Next steps" section linking related pages by rendered-site URL.

#### Scenario: Page structure check

- **WHEN** any Basic Usage page is read
- **THEN** it has frontmatter, an H1, H2 topic sections, and a final "Next steps" section whose links are `/documents/...` URLs

### Requirement: The Guides category shall be a linear build-to-completion tutorial

The `DOCS_SECTIONS` manifest SHALL contain a `Guides` section between `Getting Started` and `Basic Usage`, holding an overview page plus six sequential ToDo-application step pages at `/documents/guides/` paths: app shell with reactive state, component extraction, navigation, forms, remote data (served by an in-app `FetchMiddleware` mock so it works in static hosting), and deployment. Each step page SHALL render a live demo iframe of that step's complete standalone app (registered under `docs_app/static/_demos/todo_tutorial/`) and the step's full source, SHALL add only concepts defined in Getting Started or earlier steps, and every step demo SHALL apply list/button/surface styles across component boundaries (`TodoList` / app shell) with WCAG AA contrast in both light and dark themes.

#### Scenario: Step ordering and progression

- **WHEN** the manifest is validated
- **THEN** the Guides pages appear overview-first in step order, and Prev/Next walks the sequence naturally

#### Scenario: Step 5 works without a server

- **WHEN** the remote-data step demo runs on the statically generated site
- **THEN** the task list loads and submits succeed through the in-app middleware mock with no network errors in the console

#### Scenario: Curriculum containment

- **WHEN** a step page is reviewed
- **THEN** it uses only Basic-level APIs (no guards, middleware registries beyond the provided mock recipe, hydration internals, or other Advanced topics)

#### Scenario: Tutorial step demos preserve list styles and theme contrast

- **WHEN** `todo_tutorial/step3` through `todo_tutorial/step6` render inside `DemoDisplay` in light or dark mode
- **THEN** `.task-list` styles apply to the rendered task list child elements and all buttons/inputs maintain accessible theme contrast

### Requirement: The Rendering & Performance block shall cover the dual-environment pipeline

The Advanced Usage category SHALL contain, within the `Rendering & Performance` group and in this order: `ssr-and-ssg` (render pipeline, dev/prod/generate modes, blocked paths, context isolation), `hydration-and-transfer` (payload lifecycle incl. initial-window gating, signal-value transfer, codec, compression, flicker-free resource transfer), `async-rendering-and-boundaries` (async setup, Suspense, ClientOnly, scheduler reveal), `transition`, `teleport`, `loading-screen`, and `styling-deep-dive` (`css_text`/`css_text_template`, reactive scoped styles, unlayered app styles, full cascade model). Numeric behavior contracts quoted in prose SHALL match the owning behavior at authoring time.

#### Scenario: Pipeline pages present and ordered

- **WHEN** the manifest is validated
- **THEN** the seven pages exist at `/documents/advanced/...` in reading order with populated TOCs and cross-links between them

#### Scenario: Hydration page states the gating contract

- **WHEN** `hydration-and-transfer` is read
- **THEN** it documents that the payload applies to the initial window only and tells readers how per-instance transfer ids avoid cross-page collisions

### Requirement: Advanced pages may be visually grouped inside a category

`DocsPageEntry` SHALL accept an optional `group` label; the sidebar SHALL render a sub-header when consecutive entries change group, while route generation and Prev/Next ordering SHALL treat groups as invisible.

#### Scenario: Group header renders, ordering unaffected

- **WHEN** the Advanced category has entries with groups `Realtime & RPC`, then `Rendering & Performance`
- **THEN** the sidebar shows two sub-headers and Prev/Next walks all pages in manifest order ignoring groups

### Requirement: The Advanced realtime and RPC pages shall be contract-first and uniformly structured

The Advanced Usage realtime block SHALL present pages in this order: `readonly-signal`, `signal-stream`, `event-source`, `websocket`, `typed-realtime`, `rpc-contracts`, `rpc`, `rpc-websocket`, `rpc-streaming`. `rpc-contracts` SHALL be the primary RPC entry point teaching the declarative contract API (`Procedure`/`StreamingProcedure`/`Subscription`, `batch`/`notify`, `bind`), with the lower-level `ProcedureRegistry`/string-method transport confined to a clearly labeled appendix on the `rpc` page. Every RPC recipe SHALL show both the server-side registration and the client-side call. Each page SHALL follow the Advanced structure (lead, when-to-use, setup, recipes, behavior notes, pitfalls, next steps) and include a routing-table section (cell vs occurrence semantics on `signal-stream`; HTTP vs SSE vs WebSocket vs RPC on `rpc-contracts`).

#### Scenario: Contract-first lead

- **WHEN** a reader opens `rpc-contracts`
- **THEN** the first examples define a `Procedure` and call it through a transport, and `register`/string-name `call` appears only in the labeled appendix on the `rpc` page

#### Scenario: Server side present in RPC recipes

- **WHEN** any RPC recipe page is read
- **THEN** each recipe includes a server-side registration snippet alongside the client snippet

### Requirement: The Architecture & Integration block shall exist

The Advanced Usage category SHALL contain a `group` "Architecture & Integration" holding, in order: `dependency-injection-deep-dive`, `middleware`, `routing-deep-dive`, `plugins`, `typed-api-deep-dive`, `ui-headless-contract`, `custom-elements`, `persistence-patterns`. Each page SHALL follow the Advanced structure and every Basic page whose topic splits into it SHALL back-link (target existence is validated by the existing body cross-link scan).

#### Scenario: Split-policy links complete

- **WHEN** a Basic routing/forms/DI/storage page is read
- **THEN** its Next steps links to the corresponding Architecture & Integration page, and that page links back

### Requirement: The i18n and PWA pages shall teach their hard parts

`/documents/advanced/i18n` SHALL include, beyond the standard Advanced structure, a deterministic-locale walkthrough covering the cookie-only persistence path from request to hydration and a failure recipe showing how client-side locale mutation breaks parity. `/documents/advanced/pwa` SHALL explain the build-time generated service worker (and why user JavaScript is not accepted) and present the runtime caching rules as a decision table by resource kind.

#### Scenario: Parity walkthrough present

- **WHEN** the i18n page is read
- **THEN** it contains a section tracing cookie → server locale selection → baked state → browser restore, and a "pitfall" recipe for late client-side locale changes

#### Scenario: Caching decision table

- **WHEN** the PWA page is read
- **THEN** a table maps resource kinds to cache strategies with the configuration snippets that produce each

### Requirement: The Server & Tooling category shall cover the build and operations surface

The `Server & Tooling` category SHALL contain pages: `cli-reference` (all `python -m webcompy` subcommands and flags, cross-checked against the parser by a unit test), `project-configuration` (two-file config model, config field guide, resources, lockfile), `asgi-integration` (embedding WebComPy in a host ASGI app and mounting ASGI apps under WebComPy, including the canonical host-mount snippet reused by the migration guide), `serving-modes` (runtime/wasm sourcing, standalone, wheel modes, offline operation), and `testing` (`webcompy_testing` utilities and tier guidance).

#### Scenario: CLI docs match the parser

- **WHEN** the CLI-reference test runs
- **THEN** every subcommand and flag name documented on the page appears in the actual argument parser configuration

#### Scenario: Canonical host-mount snippet

- **WHEN** the asgi-integration page is read
- **THEN** it contains the complete FastAPI host-mount example (base_url pairing, `configure_server_context`, mount) and the migration guide links to this page instead of duplicating it

### Requirement: The Examples category shall present explanation plus live demo plus source

The manifest SHALL contain an `Examples` category at `/documents/examples/`, with pages (in order): `hello-world`, `todo`, `forms`, `routing`, `storage-sync`, `transition`, `teleport`, `i18n-playground`, `matplotlib`, `http-fetch`, `fetch-middleware`, `rpc-middleware`, `web-workers`. Each page SHALL combine a Markdown narrative, a live demo iframe of the showcase app, and the demo's full source; any page whose demo needs a backend SHALL satisfy it with an in-app `FetchMiddleware`/`RpcMiddleware` mock (while browser-native examples such as Web Workers execute directly in-browser) so it works identically on the dev server and the static export, and SHALL include a production server or CLI `entrypoint=` wiring section with links to the corresponding Advanced pages. Every showcase demo SHALL follow the parent site's active light/dark theme tokens cleanly without unstyled child routes or vertical iframe clipping. The legacy `/sample/*` routes and the Navbar "Demos" dropdown SHALL be removed without redirects; `fizzbuzz` SHALL be retired entirely.

#### Scenario: Mocked networking works on static export

- **WHEN** the fetch-middleware or rpc-middleware example runs from the generated static site
- **THEN** its demo interactions complete successfully with no failed network requests in the console

#### Scenario: Web Workers example runs live in static export and documents CLI entrypoint wiring

- **WHEN** `/documents/examples/web-workers` is opened on the dev/prod server or static site
- **THEN** the page SHALL render its narrative, embedded live `web_workers` Pyodide worker demo iframe, full `app.py` and `worker.py` code listings, and a production CLI `entrypoint=` wiring section linking to `/documents/advanced/web-workers`

#### Scenario: Sample routes removed

- **WHEN** `/sample/todo` is requested
- **THEN** the 404 page renders and the Navbar no longer exposes a Demos dropdown

#### Scenario: Example page trio present

- **WHEN** any Examples page is opened
- **THEN** it shows narrative, an embedded live demo, and the complete demo source

#### Scenario: Example live demos synchronize theme and size without clipping

- **WHEN** an Examples page is viewed in light or dark mode (including toggling live between them)
- **THEN** the embedded demo iframe adopts the active theme, renders all nested route views and controls cleanly with WCAG AA contrast, and sizes vertically without clipping content

### Requirement: The Migration category shall register the migration guides

The `DOCS_SECTIONS` manifest SHALL contain the standalone `Migration` category with pages `from-jinja2-fastapi` and `compatibility-notes` at `/documents/migration/`. Among the standalone categories the order SHALL be `Examples`, `Migration`, `API Reference` (relative to each other), following `Server & Tooling`.

#### Scenario: Migration pages registered

- **WHEN** the manifest is validated after this change
- **THEN** the two Migration pages exist at their prefixed paths and Prev/Next walks them in order within the standalone block

### Requirement: The API Reference category shall be registered last

The `DOCS_SECTIONS` manifest SHALL contain the standalone `API Reference` category with the reference pages defined by the docs-api-reference capability at `/documents/api/`, positioned after all other categories in the manifest.

#### Scenario: Reference pages registered

- **WHEN** the manifest is validated after this change
- **THEN** the API Reference pages resolve under `/documents/api/` and appear last in flattened Prev/Next order

### Requirement: Statically generated docs theme toggle and 404 fallback SHALL hydrate without mismatches

Reloading a statically generated docs page with a `webcompy-theme` cookie or visiting an unmatched path served via `404.html` SHALL synchronize client state cleanly so `RenderContext.hydration_report` remains empty and no hydration warning or `.py-error` banner appears.

#### Scenario: Visiting an unmatched path via static 404.html

- **WHEN** a browser loads `/this-page-does-not-exist-404` on the statically generated docs site
- **THEN** the `NotFound` page SHALL render without hydration mismatch warnings or DOM `.py-error` elements

#### Scenario: Reloading a docs page with a persisted theme cookie

- **WHEN** a user toggles the docs theme control to `dark` or `light` and reloads any docs route
- **THEN** the persisted theme and `ThemeToggle` label/state SHALL synchronize cleanly with zero hydration mismatches

### Requirement: Inline UI documentation demos SHALL render with visible dimensions and contrast

Interactive inline component previews on `/documents/basic/ui-primitives` (specifically `HeadlessSpinner`) SHALL have explicit visible dimensions and theme-aware stroke/border contrast so no preview collapses to `0×0px` or blends invisibly into its background.

#### Scenario: HeadlessSpinner preview is visibly rendered on ui-primitives page

- **WHEN** a user visits `/documents/basic/ui-primitives` in light or dark mode
- **THEN** the `HeadlessSpinner` preview element SHALL have non-zero width and height (`> 0px`) and visible contrast against its card surface

### Requirement: Docs site SHALL bake only route-used resource payloads in static HTML

`docs_app/webcompy_config.py` SHALL configure `resource_transfer="used"` (rather than `"all-text"`) so statically generated pages embed only the resource(s) actually consumed by that page, while client-side navigation fetches unloaded Markdown documents on demand without blocking initial hydration.

#### Scenario: Static Home page excludes all-page Markdown bundle

- **WHEN** the static `docs/` output is generated via `webcompy generate`
- **THEN** `docs/index.html`'s `__webcompy_data__` payload SHALL NOT embed the text of all 81 documentation Markdown files
- **AND** navigating to `/documents/...` on the client continues to load Markdown pages via `ResourcePort`

### Requirement: Docs site SHALL provide accessible landmarks, language attribute, controls, and heading hierarchy

`docs_app` SHALL emit `<html lang="en">` via `set_html_attr`, render a keyboard-focusable skip-to-content link targeting the main content landmark with its visually-hidden-until-focused styles inlined in `DocsRoot.scoped_style` (never relying solely on an external stylesheet), provide distinct `aria-label` attributes on navigation landmarks (primary navbar, docs sidebar, table of contents, Prev/Next pagination), use a semantic `RouterLink` home link for `.navbar-brand`, implement `ThemeToggle` as a standard cycle `<button>` with accessible SVG icon and live state `aria-label` (never a 2-state `role="switch"`), maintain sequential `H1 -> H2` heading hierarchy across `DemoDisplay` example sections, and render the `404` page with centered layout and direct recovery links to Home and Documentation. Furthermore, `/documents/basic/ui-primitives`, `/documents/basic/overlay`, and `/documents/basic/disclosure` SHALL position their live interactive demo sections ahead of `Next steps`.

#### Scenario: Automated accessibility landmark and control audit passes

- **WHEN** any docs_app page HTML/DOM is inspected
- **THEN** `<html lang="en">`, a skip link hidden off-screen until focused via inline `DocsRoot` scoped styles, uniquely labeled `<nav>` landmarks, a clickable home brand link, a non-`switch` `ThemeToggle` button, and monotonic heading levels are present

#### Scenario: Not Found page offers recovery navigation

- **WHEN** a user lands on an unmatched URL rendering `NotFound`
- **THEN** the page displays a structured card with links back to Home (`/`) and Getting Started (`/documents/getting-started/what-is-webcompy`)

### Requirement: Docs site SHALL provide client-side documentation search

`docs_app` SHALL provide a client-side documentation search UI (accessible from the Navbar and keyboard shortcut) that filters `DOCS_SECTIONS` page entries by title, category, description/keywords, and path, and navigates directly to the selected route using the router.

#### Scenario: Filtering and navigating to a docs page via search

- **WHEN** a user opens the documentation search UI and enters `"hydration"`
- **THEN** matching pages (such as `Hydration and Transfer`) are listed with category context and selecting one navigates to its route

### Requirement: Docs site SHALL ship static hosting cache headers for immutable runtime and wheel assets

`docs_app/static/_headers` SHALL declare `Cache-Control: public, max-age=31536000, immutable` for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, `/_webcompy-resource/*`, and `/_webcompy-worker/*` so static deployments copy `_headers` to the output root and cache versioned Pyodide and MicroPython runtime bundles, content-hashed application and `webcompy_mpy-*.zip` archives, content-hashed worker bootstrap scripts (`_wc_app_worker-*.py` and generated worker entrypoints), and build-versioned `_webcompy-resource/*` fetches without overriding revalidation on HTML pages, `/llms*.txt`, mirrored `/documents/**/*.md` endpoints, or unhashed static files.

#### Scenario: Generated docs output includes static cache header rules for runtime, packages, resources, and workers

- **WHEN** `webcompy generate` runs for `docs_app`
- **THEN** `dist/_headers` SHALL exist and configure `public, max-age=31536000, immutable` for `/_webcompy-assets/*`, `/_webcompy-app-package/*`, `/_webcompy-resource/*`, and `/_webcompy-worker/*`

### Requirement: Docs manifest routes SHALL declare Markdown resource paths for link prefetching

`docs_app/docs_manifest.py` SHALL declare `resources` on every documentation page `RouterPage` emitted by `route_children()` (mapping each `source`-backed entry's `source` and declaring matching Markdown resource paths on component-backed documentation entries `ui-primitives`, `overlay`, and `disclosure`) so hovering or focusing any documentation `RouterLink` prefetches the destination Markdown document into `BrowserResourcePort`.

#### Scenario: All docs routes carry prefetchable Markdown resources
- **WHEN** `route_children()` builds the router children for `docs_app`
- **THEN** every documentation page entry under `DOCS_SECTIONS` (both `source`-backed pages and component-backed pages backed by `docs_app/documents/*.md`) SHALL carry its package-relative Markdown path in `page["resources"]`
- **AND** `DOCS_INDEX` (`/documents`) SHALL preserve valid route structure without extraneous Markdown resources

### Requirement: Docs site SHALL expose llms.txt via shared footer, head alternate link, and /documents index

`DocsRoot` SHALL render a shared site `<footer>` (`Source Code`, `Discussions`, `<a href="/llms.txt">llms.txt</a>`) across Home and `/documents/*`, `docs_app/app.py` SHALL emit `<link rel="alternate" type="text/markdown" href="/llms.txt" title="LLM Documentation Index">` without query-hash rewriting, and `/documents` SHALL display a `For LLMs & AI Coding Agents` card respecting sequential `H1 -> H2` heading hierarchy.

#### Scenario: Docs routes render shared footer and unhashed alternate head link

- **WHEN** any `/documents/*` page renders in SSR or SSG HTML
- **THEN** `<head>` SHALL include `<link rel="alternate" type="text/markdown" href="/llms.txt" title="LLM Documentation Index">` without `?v=` query parameters
- **AND** the shared site `<footer>` SHALL remain visible with the `llms.txt` link

#### Scenario: /documents index displays LLM discovery card

- **WHEN** a user visits `/documents`
- **THEN** a "For LLMs & AI Coding Agents" card SHALL appear linking `/llms.txt`, `/llms-small.txt`, and `/llms-full.txt` and explaining the `<page-url>.md` convention without breaking `H1 -> H2` heading order

### Requirement: Docs app configuration SHALL wire LLM static routes and exclude preamble from resources

`docs_app/webcompy_config.py` SHALL register the LLM documentation routes via `static_routes` and configure `resource_exclude` to exclude `llms_preamble.md` (alongside `static/**` and `dist/**`) so authoring sources are not served under `/_webcompy-resource/`.

#### Scenario: Preamble excluded from resource allow-list

- **WHEN** `resolve_build_artifacts()` inspects `docs_app`
- **THEN** `llms_preamble.md` SHALL NOT appear in `resource_allow_list` or `dist/_webcompy-resource/`

### Requirement: The Rendering & Performance block shall include a Web Workers guide

The `Advanced Usage` category SHALL include `web-workers` at `/documents/advanced/web-workers` under `group: "Rendering & Performance"` immediately after `pwa` and preceding `hybrid-runtime`. The guide SHALL explain `WebWorker` (`entrypoint` and `script`), `use_worker()`, typed RPC contracts (`Procedure`, `StreamingProcedure`, `batch`, `notify`), multi-channel `WorkerServer.di_scope` and per-call `DIScope` lifecycle teardown, `inject_worker_peer(target, *, shared=True)` P2P `MessageChannel` worker-to-worker RPC, zero-copy transferable payloads, `IS_WORKER` and `is_live_client()` rules, SSR/SSG/Prebuild/PWA integration, and `TestRenderer.worker_port` (`InProcessWorkerPort` `parent_scope` and Single-Writer `shared=True`) testing.

#### Scenario: Web Workers conceptual guide registered in Rendering & Performance order

- **WHEN** `docs_app.docs_manifest` is validated and sidebar navigation renders
- **THEN** `/documents/advanced/web-workers` SHALL appear in `Advanced Usage` under `Rendering & Performance` immediately after `/documents/advanced/pwa`
- **AND** `prev_next` SHALL walk `pwa` -> `web-workers` -> `hybrid-runtime` -> `dependency-injection-deep-dive` cleanly

#### Scenario: Conceptual guide covers core, P2P worker DI, CLI, and testing workflows

- **WHEN** `docs_app/documents/web_workers.md` is read
- **THEN** it SHALL carry flat `title`/`description` frontmatter, H2 TOC sections matching the Advanced structure, `WebWorker` + `entrypoint=` registration, `use_worker()` and `inject_worker_peer()` recipes, `WorkerServer.di_scope` lifecycle guidance, `IS_WORKER` rules, SSR/SSG/prebuild notes, and `TestRenderer.worker_port` testing guidance

### Requirement: Server & Tooling guides shall document Web Worker testing and build artifacts

`Server & Tooling` guides SHALL cover both Web Worker and Hybrid Runtime (`runtime_mode="micropython-worker"`) build artifacts, CLI flags, and testing helpers:
- `server_cli_reference.md` SHALL document `--runtime-mode` across `start`, `generate`, `prebuild`, and `inspect serve` while preserving exact parser flag parity.
- `server_project_configuration.md` and `server_serving_modes.md` SHALL document `WebComPyBuildConfig.runtime_mode` (`"pyodide"` default vs `"micropython-worker"` opt-in), `webcompy_mpy-*.zip`, `/_webcompy-worker/_wc_app_worker-*.py`, `/_webcompy-worker/` script delivery, local `micropython/{micropython.mjs,micropython.wasm}` bundling, Phase 1 `<head>` preloads, and `PrebuildManifest` fields (`worker_scripts`, `runtime_mode`, `mpy_wheel_filename`, `app_worker_script`).
- `server_testing.md` SHALL document `InProcessWorkerPort` (`WORKER_PORT_KEY`, `parent_scope`, `shared=True`), `TestRendererResult.worker_port`, `FakeStoragePort` (`STORAGE_PORT_KEY`), `InMemoryRemoteTransport` / `WorkerAppRenderContext` loopback testing, and `--runtime-mode micropython-worker` Playwright E2E runs.

#### Scenario: CLI Reference remains synchronized with parser flags after runtime-mode additions

- **WHEN** `tests/test_docs_cli_reference.py` runs after updating `server_cli_reference.md`
- **THEN** all subcommand tables and per-section documented long flags (including `--runtime-mode`) SHALL match `webcompy_cli._argparser` and `webcompy_cli._inspect` exactly

#### Scenario: Testing guide covers worker, storage, and hybrid loopback helpers

- **WHEN** `/documents/server/testing` is read
- **THEN** `TestRendererResult.worker_port`, `InProcessWorkerPort` (`WORKER_PORT_KEY`), `FakeStoragePort` (`STORAGE_PORT_KEY`), and hybrid `micropython-worker` verification guidance SHALL appear with browserless testing snippets

### Requirement: Guides shall document worker dependency isolation, module splitting, and external packages

`docs_app/documents/web_workers.md` SHALL document split contract/implementation modules, layered `WebWorker` config merging (`config`, `inherit_config`), `WorkerBuildConfig`, external `package_path` (`uv` workspaces), static AST checks, `start --dev` reload, split `InProcessWorkerPort` testing, and PWA deferral while keeping its seven H2 headings. Server & Tooling and PWA guides SHALL sync without breaking CLI flag parity.

#### Scenario: Web Workers guide covers isolation patterns while preserving H2 TOC structure
- **WHEN** `docs_app/documents/web_workers.md` is rendered at `/documents/advanced/web-workers`
- **THEN** all seven H2 headings (`When to use`, `Setup`, `Recipes`, `Behavior notes`, `Testing`, `Pitfalls`, `Next steps`) SHALL remain present
- **AND** the guide SHALL explain contract/implementation splitting, `inherit_config=True|False`, `WorkerBuildConfig` (`dependencies`, `dependencies_from`, `package_path`), and split-module `InProcessWorkerPort` testing

#### Scenario: Server, Tooling, and PWA guides reflect worker isolation and CLI flag parity
- **WHEN** `server_project_configuration.md`, `server_serving_modes.md`, `server_cli_reference.md`, `server_testing.md`, and `pwa.md` are inspected and `tests/test_docs_cli_reference.py` runs
- **THEN** `WorkerBuildConfig`, `worker_{slug}_deps-*.zip`, `<meta name="webcompy-worker-configs">`, `PrebuildManifest.worker_packages` / `worker_dep_archives`, external `pyproject.toml` `--sync`, split-module `InProcessWorkerPort` helpers, and PWA precache deferral SHALL be documented
- **AND** `tests/test_docs_cli_reference.py` SHALL continue to pass with exact CLI parser flag parity

### Requirement: Examples section shall include a Matplotlib in Worker showcase page

`docs_app/docs_manifest.py` SHALL register `/documents/examples/worker-matplotlib` (`example_worker_matplotlib.md` via `example_worker_matplotlib.py`) in `Examples` immediately after `/documents/examples/web-workers` and immediately before `/documents/examples/hybrid-runtime` (85 manifest pages, 22 demo-backed pages total across `DOCS_SECTIONS`). The page SHALL embed `worker.py` source, cover in-app split and external `package_path` CLI wiring, and cross-link `web_workers.md`, `example_matplotlib.md`, `example_web_workers.md`, and `example_hybrid_runtime.md`.

#### Scenario: Manifest order, Prev/Next paging, and LLM counts reflect worker-matplotlib and hybrid-runtime
- **WHEN** `tests/test_docs_manifest.py`, `tests/test_docs_links.py`, `tests/test_docs_llms.py`, and `scripts/check_llms_docs.py` run
- **THEN** `/documents/examples/worker-matplotlib` SHALL follow `/documents/examples/web-workers` and precede `/documents/examples/hybrid-runtime`, which in turn precedes `/documents/migration/from-jinja2-fastapi`
- **AND** `collect_llms_pages()` SHALL report 85 manifest pages and 22 demo-backed pages with valid reciprocal links and zero broken `.md` targets

### Requirement: Documentation SHALL cover WorkerPoolExecutor usage, constraints, and differentiation from contract-based WebWorker

`docs_app/documents/web_workers.md`, the generated API reference, and `docs_app/llms_preamble.md` SHALL document `WorkerPoolExecutor`, `WorkerFuture`, `as_completed`, and `use_worker_executor()`, covering: (1) same-code/same-deps vs contract `WebWorker` + `WorkerBuildConfig`, (2) top-level/`functools.partial` rules (no `lambda`/`<locals>`), (3) `"codec"` vs `"pickle"` Transferables, (4) `cancel(force=True)` and `idle_timeout`, and (5) `TestRenderer` testing.

#### Scenario: Web Workers guide documents WorkerPoolExecutor alongside contract-based WebWorker

- **WHEN** the documentation site builds and `scripts/check_llms_docs.py` runs
- **THEN** `web_workers.md`, the generated API reference, and `llms_preamble.md` SHALL document `WorkerPoolExecutor` and `use_worker_executor()` and pass all doc and link validation checks

### Requirement: Official docs_app shall use default pyodide runtime while keeping micropython-worker as an experimental opt-in

`docs_app/webcompy_config.py` SHALL use the framework default `runtime_mode="pyodide"` across dev, prod SSR, and SSG static deployments (while preserving the isolated `/_demos/hybrid_runtime/` static routes so the `/documents/examples/hybrid-runtime` showcase iframe continues to run). Overriding `docs_app` via `--runtime-mode micropython-worker` SHALL continue to produce a valid experimental Hybrid Runtime build.

#### Scenario: docs_app production configuration builds in default pyodide mode
- **WHEN** `webcompy generate` or `webcompy start` runs for `docs_app` without `--runtime-mode`
- **THEN** `docs_app` SHALL emit `<script type="py" config="...">` on the outer shell (without `<script type="mpy">` or `<script id="wc-manifest">`) while `docs_app`'s `/_demos/hybrid_runtime/` static routes remain available for the embedded showcase iframe

### Requirement: The Rendering & Performance block shall include a Hybrid Runtime Mode guide

The `Advanced Usage` category SHALL include `hybrid-runtime` at `/documents/advanced/hybrid-runtime` (`docs_app/documents/hybrid_runtime.md` via `docs_app/pages/document/hybrid_runtime.py`) under `group: "Rendering & Performance"` immediately after `/documents/advanced/web-workers` and preceding `/documents/advanced/dependency-injection-deep-dive`. The guide SHALL document:
1. The experimental status, architectural trade-offs (including Worker-to-main-thread IPC latency during SPA navigation), and selection criteria between `WebComPyBuildConfig.runtime_mode = "pyodide"` (default, recommended single-thread main-thread Pyodide) and `"micropython-worker"` (experimental opt-in MicroPython `v1.28+` main-thread renderer + Dedicated Pyodide App Worker).
2. Opt-in activation in `webcompy_config.py` and CLI `--runtime-mode` overrides across `start`, `generate`, `prebuild`, and `inspect serve`.
3. Two-Phase Boot (`<script type="mpy">`, `#webcompy-loading` Python takeover, `wc-manifest` declarative `data-wc-state`, `data-wc-bind-*`, `data-wc-local`, and lossless `data-wc-replay` Event Replay into Phase 2 hydration).
4. UI IR / JSONL v1 DOM Security Gatekeeper invariants, strict-CSP compatibility via `window.__wcp_js_gate` without `'unsafe-eval'`, and `COOP`/`COEP`-free static hosting compatibility.
5. Hybrid-compatible coding patterns (`is_live_client()`, `StoragePort` / `STORAGE_PORT_KEY`, `await DomNodeRef.get_bounding_client_rect()`, and zero-main-thread-relay P2P `MessageChannel` worker RPC via `use_worker()` and `inject_worker_peer()`), plus loopback (`InMemoryRemoteTransport`) and Playwright (`--runtime-mode micropython-worker`) testing.

#### Scenario: Hybrid Runtime Mode guide registered in Rendering & Performance order
- **WHEN** `docs_app.docs_manifest` is validated and sidebar navigation renders
- **THEN** `/documents/advanced/hybrid-runtime` SHALL appear in `Advanced Usage` under `Rendering & Performance` immediately after `/documents/advanced/web-workers`
- **AND** `prev_next("/documents/advanced/hybrid-runtime")` SHALL return `/documents/advanced/web-workers` as Prev and `/documents/advanced/dependency-injection-deep-dive` as Next

#### Scenario: Hybrid Runtime Mode guide maintains reciprocal cross-links
- **WHEN** `tests/test_docs_links.py` validates documentation cross-links
- **THEN** `hybrid_runtime.md` SHALL carry valid reciprocal links with `web_workers.md`, `loading_screen.md`, `hydration_and_transfer.md`, `server_project_configuration.md`, `server_serving_modes.md`, `server_testing.md`, and `example_hybrid_runtime.md`

### Requirement: Examples section shall include a Hybrid Runtime Mode showcase page

`docs_app/docs_manifest.py` SHALL register `/documents/examples/hybrid-runtime` (`docs_app/documents/example_hybrid_runtime.md` via `docs_app/pages/document/example_hybrid_runtime.py` backed by `docs_app/static/_demos/hybrid_runtime/{app.py,worker.py}`) in `Examples` immediately after `/documents/examples/worker-matplotlib` and preceding `/documents/migration/from-jinja2-fastapi` (bringing the manifest to 85 pages and 22 demo-backed pages). `docs_app/static/_demos/standard.html` SHALL resolve parent Pyodide configuration from either `script[type="py"][config]` or `script#wc-manifest` (`app_worker.config`) and SHALL boot `app=hybrid_runtime` using `<script type="mpy">` (`webcompy._mpy_renderer`) on the iframe main thread paired with a live Pyodide App Worker and P2P Compute Worker served entirely from local runtime assets without external CDN fetches.

#### Scenario: Live Hybrid Runtime showcase page renders narrative, live hybrid iframe, and sources
- **WHEN** `/documents/examples/hybrid-runtime` is opened on the dev/prod server or statically generated site
- **THEN** the page SHALL render its Markdown narrative, embedded live `hybrid_runtime` iframe executing MicroPython on the iframe main thread alongside a Pyodide App Worker and P2P Compute Worker, and complete `app.py` / `worker.py` code listings

### Requirement: Documentation and worker_matplotlib demo shall showcase zero-Base64 use_blob_url and download_bytes

`docs_app/static/_demos/worker_matplotlib/app.py` SHALL render the worker-produced PNG `bytes` via `use_blob_url` without Base64 encoding and SHALL expose a PNG download button using `download_bytes`. `docs_app/` SHALL document `webcompy.files` (`LocalFile`, `use_blob_url`, `extract_files`, `matches_accept`, `download_bytes`, `download_text`) with valid absolute internal cross-links and synchronized API reference / `llms.txt` entries.

#### Scenario: worker_matplotlib renders a blob: image URL and triggers PNG download
- **WHEN** the `/documents/examples/worker-matplotlib` demo renders a chart in the browser
- **THEN** the chart `<img>` `src` attribute SHALL start with `"blob:"` rather than `"data:image/png;base64,"` and clicking the download action SHALL invoke `download_bytes` with a `.png` filename

### Requirement: Documentation site shall cover IndexedDBPort and use_indexed_db

`docs_app/` SHALL document `use_indexed_db`, `IndexedDBState`, `get_indexed_db_port`, `IndexedDBPort`, and `StorageQuotaError`—including main-thread reactive usage, worker-side `inject(INDEXED_DB_PORT_KEY)` binary persistence, and when to choose `use_indexed_db` vs `use_local_storage`—with synchronized API reference and `llms.txt` entries.

#### Scenario: Storage documentation builds and passes link/llms checks
- **WHEN** `webcompy generate` and `python3 scripts/check_llms_docs.py` run on `docs_app`
- **THEN** all storage cross-links, API reference entries, and `llms*.txt` budgets SHALL validate without error

### Requirement: Documentation site shall document FileInput and FileDropzone with dual-mode E2E coverage

`docs_app/` SHALL document `FileInput` and `FileDropzone` (props, `Field` validation, `accept` / `on_reject` handling, and `LocalFile` consumption) with synchronized API reference and `llms.txt` entries, verified by Playwright E2E tests across both `pyodide` and `micropython-worker` runtime modes.

#### Scenario: File control documentation and E2E verification succeed
- **WHEN** `docs_app` is built and Playwright E2E tests exercise `FileInput` and `FileDropzone`
- **THEN** file selection, drag-and-drop without browser navigation, and clear/re-selection SHALL succeed with zero console errors

### Requirement: Advanced Usage SHALL include a Data & Databases guide group covering contracts, SWR cache, local SQLite, and sync

`docs_app/docs_manifest.py` SHALL register `group: "Data & Databases"` in `Advanced Usage` immediately after `"Architecture & Integration"`, holding `/documents/advanced/data-contracts-and-cache` (`data_contracts_and_cache.md`) and `/documents/advanced/local-sqlite-and-sync` (`local_sqlite_and_sync.md`) structured with standard Advanced H2 sections and reciprocal links to RPC, Web Workers, and Persistence guides.

#### Scenario: Data & Databases guides render in Advanced Usage order with valid cross-links

- **WHEN** `docs_app.docs_manifest` is validated and `/documents/advanced/data-contracts-and-cache` and `/documents/advanced/local-sqlite-and-sync` render
- **THEN** the sidebar SHALL display a `"Data & Databases"` group sub-header after `"Architecture & Integration"`, Prev/Next SHALL walk the pages in manifest order, and both pages SHALL document `QueryContract`, `DataSource` DI, root `shared=True` Pinning with `WorkerPoolExecutor`, 2-tier durability + `flush()` + sync `COMMIT`-turn `serialize()`, `TableSyncSpec` (`replace`/`upsert`), and Layer 3/4 testing

### Requirement: Server & Tooling SHALL document database connections, driver recipes, and secret-guard-verified deployment templates

`Server & Tooling` SHALL register `/documents/server/database-connections` (`server_database_connections.md`) and `/documents/server/deployment-templates` (`server_deployment_templates.md`), backed by three reference starter projects under `templates/` (`fastapi-aurora-pg`, `cloudflare-d1-edge`, `closed-network-spcs`) verified by CI to pass `resolve_build_artifacts()` and CLI fail-closed secret guards across both `pyodide` and `micropython-worker` modes.

#### Scenario: Server database and deployment template guides match CLI secret-guard-verified blueprints

- **WHEN** `/documents/server/database-connections`, `/documents/server/deployment-templates`, and `tests/test_deployment_templates.py` are evaluated
- **THEN** the guides SHALL cover optional `connections.toml` (3-tier precedence), `WEBCOMPY_CONN_*` `__` overrides, `SecretValue`/`*_file`, `DataServerPlugin`, fail-closed `ServerCacheStore`, `ConnectorRegistry` `entry_points`, `DBAPIConnection` (PEP 249) + `SQLiteConnection`, `AsyncClientConnection`, and copy-pasteable connection recipes (SQLite, DuckDB, PostgreSQL/`psycopg`/SQLAlchemy, Cloudflare D1/`httpx`, Snowflake)
- **AND** all three `templates/` blueprints SHALL pass `resolve_build_artifacts()` and fail closed when a test `connections.toml` or `.p8` key is placed inside their browser app package directory

### Requirement: Examples category SHALL include a static-hostable Local SQLite & Parallel Analytics live showcase

`docs_app/docs_manifest.py` SHALL register `/documents/examples/local-sqlite-analytics` (`example_local_sqlite_analytics.md` via `example_local_sqlite_analytics.py`) in `Examples` immediately after `hybrid-runtime` (91 manifest pages, 23 demo-backed pages total across `DOCS_SECTIONS`), embedding an isolated demo iframe (`docs_app/static/_demos/local_sqlite_analytics/`) plus full `app.py` and `db_worker.py` listings without adding user workers to the parent `docs_app` shell.

#### Scenario: Local SQLite & Parallel Analytics showcase runs live on static hosting with theme parity

- **WHEN** `/documents/examples/local-sqlite-analytics` is opened on `webcompy start` or the generated static site in light or dark mode
- **THEN** the isolated demo iframe SHALL execute live `SqliteWorkerConnection` queries/mutations persisted via `IndexedDBPort`, run simulated `TableSyncSpec` (`replace` and watermark `upsert`), execute parallel `WorkerPoolExecutor` P2P aggregations via `inject_worker_peer` + `flush()`, and export/import `.db` bytes with WCAG AA contrast and zero console errors

