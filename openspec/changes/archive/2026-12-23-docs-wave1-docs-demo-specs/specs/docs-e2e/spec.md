# Spec Delta

## ADDED Requirements

### Requirement: Docs E2E tests shall run in a separate test directory with dedicated fixtures [REQ-DOCSE2E-001]
- **Boundary**: `contract`

The docs E2E suite SHALL run in a separate test directory from the framework suite, behind the shared opt-in environment guard, with dedicated fixtures for the production server, the generated static site, stable page reuse, per-path navigation, and console capture and error assertion.

#### Scenario: [Contract] Running docs E2E tests
- **WHEN** a developer runs the canonical E2E runner with the docs-home group, or runs the docs suite with the opt-in guard set
- **THEN** the docs production server SHALL start (port 8081 unless the runner assigns a free port)
- **AND** the static site SHALL be generated and served on a random port
- **AND** without a serving-mode filter, tests SHALL run in both prod and static modes

#### Scenario: [Contract] Using docs_app_page for navigation tests
- **WHEN** a test uses the `docs_app_page` fixture
- **THEN** the fixture SHALL navigate to the root URL and wait for Direct Pyodide initialization to complete
- **AND** the same browser page SHALL be reused for subsequent in-app navigation without repeated initialization

#### Scenario: [Contract] Using docs_page_on for per-page navigation
- **WHEN** a test calls `docs_page_on("/documents/examples/hello-world")`
- **THEN** the fixture SHALL navigate to the path and wait for Direct Pyodide initialization to complete
- **AND** each call SHALL wait for `#webcompy-loading` to become hidden and `#webcompy-app` to become visible

### Requirement: Docs E2E tests shall support extended timeout for heavy dependencies [REQ-DOCSE2E-002]
- **Boundary**: `contract`

Direct Pyodide downloads heavy WASM packages such as NumPy and Matplotlib before first paint, so docs page initialization SHALL allow 300 seconds on every page. A test file for a heavy-dependency page MAY declare a longer timeout.

#### Scenario: [Contract] Loading the matplotlib demo page
- **WHEN** a test navigates to `/documents/examples/matplotlib`
- **THEN** the page SHALL wait up to 300 seconds for Direct Pyodide initialization to complete
- **AND** `#webcompy-loading` SHALL become hidden
- **AND** `#webcompy-app` SHALL become visible

#### Scenario: [Contract] Loading a lightweight page
- **WHEN** a test navigates to `/documents/examples/hello-world`
- **THEN** the page SHALL wait up to 300 seconds for Direct Pyodide initialization (the same timeout applies to all pages)

### Requirement: Docs E2E tests shall verify page loads without console errors [REQ-DOCSE2E-003]
- **Boundary**: `contract`

Every docs page SHALL load with no Python traceback in the browser console. The console-error assertion SHALL fail when an error message contains the traceback header, a vendored packaging-internal prefix, or the `pyodide.` prefix.

#### Scenario: [Contract] Loading the home page without errors
- **WHEN** a test navigates to `/` and waits for Direct Pyodide initialization
- **THEN** no Python traceback SHALL appear in the browser console
- **AND** the home hero heading SHALL be visible

#### Scenario: [Contract] Loading the ToDo demo without errors
- **WHEN** a test navigates to `/documents/examples/todo` and waits for Direct Pyodide initialization
- **THEN** no Python traceback SHALL appear in the browser console

### Requirement: Content-based element location in docs E2E tests [REQ-DOCSE2E-004]
- **Boundary**: `contract`

The production docs site exposes no `data-testid` hooks, so docs E2E tests SHALL locate elements with role-based and text-based selectors such as heading roles and element locators. Tests SHALL NOT require changes to production component code.

#### Scenario: [Contract] Verifying the home page heading
- **WHEN** a test navigates to `/`
- **THEN** the test locates the hero via `page.get_by_role("heading", name="Build Frontend in Python", level=1)`

#### Scenario: [Contract] Verifying a button exists on the Forms example
- **WHEN** a test navigates to `/documents/examples/forms`
- **THEN** the test locates the demo submit button by role

### Requirement: Each docs page shall have a dedicated test file [REQ-DOCSE2E-005]
- **Boundary**: `contract`

Each docs route SHALL have a dedicated test file in the docs E2E suite, named from the route path so the file for a route is identifiable without opening it.

#### Scenario: [Contract] Test file organization
- **WHEN** the docs routes include `/`, `/documents`, `/documents/examples/hello-world`, `/documents/examples/todo`, `/documents/examples/matplotlib`, and `/documents/examples/http-fetch`
- **THEN** each route SHALL have a correspondingly named test file in the docs E2E suite

### Requirement: Example pages shall be tested for demo interactivity [REQ-DOCSE2E-006]
- **Boundary**: `contract`

Example pages with interactive demos SHALL be tested for user interactions inside the demo iframe, asserting the visible result of each interaction.

#### Scenario: [Contract] ToDo list Add ToDo button adds an item
- **WHEN** a test navigates to `/documents/examples/todo`, types text in the input, and clicks "Add ToDo"
- **THEN** a new list item SHALL appear

#### Scenario: [Contract] Matplotlib plus button increments the value
- **WHEN** a test navigates to `/documents/examples/matplotlib` and clicks the "+" button
- **THEN** the value display SHALL increment

#### Scenario: [Contract] RPC middleware mock responds without a server
- **WHEN** a test on `/documents/examples/rpc-middleware` clicks the demo call button
- **THEN** the typed result SHALL render and no failed network request SHALL appear in the console

### Requirement: Docs E2E tests shall verify SPA navigation [REQ-DOCSE2E-007]
- **Boundary**: `contract`

Docs E2E tests SHALL verify SPA navigation by clicking in-app links and asserting the resulting URL and page content. In-app navigation SHALL reuse the loaded page fixture; direct path loads SHALL use the per-path navigation fixture.

#### Scenario: [Contract] Navigating from Home to HelloWorld demo
- **WHEN** a test on the home page clicks the "Documents" dropdown toggle and then the "Hello World" example link
- **THEN** the URL SHALL change to `/documents/examples/hello-world`
- **AND** the example heading SHALL be visible
- **AND** no Python traceback SHALL appear in the browser console

#### Scenario: [Contract] Navigating back to Home
- **WHEN** a test navigates to `/documents/examples/hello-world` and then clicks the "Home" link
- **THEN** the URL SHALL change to `/`
- **AND** the "Build Frontend in Python" hero heading SHALL be visible

#### Scenario: [Contract] Navigating from the Home hero to Getting Started
- **WHEN** a test on the home page clicks the "Get Started" link
- **THEN** the URL SHALL change to `/documents/getting-started/what-is-webcompy`
- **AND** the page heading SHALL be visible

### Requirement: Docs E2E tests shall cover the documentation section pages [REQ-DOCSE2E-008]
- **Boundary**: `contract`

The docs section pages under `/documents` SHALL be covered in prod and static modes for page titles, sidebar presence and active state, TOC anchor jumps, Markdown heading ids and highlighted code blocks, and Prev/Next navigation, with zero console errors.

#### Scenario: [Contract] Sidebar and active state
- **WHEN** the test visits `/documents/getting-started/installation`
- **THEN** the sidebar SHALL be visible and the Installation entry SHALL have the active class

#### Scenario: [Contract] TOC anchor jump
- **WHEN** the test clicks a TOC link on a Markdown docs page
- **THEN** the URL hash SHALL update and the target heading SHALL scroll into view without a full page reload

#### Scenario: [Contract] Prev/Next navigation
- **WHEN** the test clicks the Next link on a docs page
- **THEN** the browser SHALL navigate to the manifest-successor page and the sidebar active state SHALL follow

#### Scenario: [Contract] Trailing-slash TOC anchors
- **WHEN** the test visits a docs page URL with a trailing slash and clicks a TOC link
- **THEN** the TOC href SHALL retain the trailing-slash path and the browser SHALL scroll to the heading without a full page reload

#### Scenario: [Contract] Mobile sidebar toggle
- **WHEN** the test narrows the viewport, opens the sidebar via the toggle, and clicks a sidebar link
- **THEN** the sidebar SHALL close after the navigation

#### Scenario: [Contract] Static mode parity
- **WHEN** the same docs section tests run against the statically generated site
- **THEN** titles, sidebar, TOC, and Prev/Next SHALL match the prod-mode results

### Requirement: Docs E2E suite shall cover the Web Workers guide and interactive demo [REQ-DOCSE2E-009]
- **Boundary**: `contract`

The Web Workers guide test SHALL run in the docs-documents group (prod and static) and SHALL verify `/documents/advanced/web-workers` rendering, group headers, TOC, Prev/Next, and zero console errors. The demo test SHALL run in the docs-fetch group (static) and SHALL verify unary worker RPC, streaming + cancellation, zero-copy transferable transfer, and UI responsiveness in the demo iframe.

#### Scenario: [Contract] Web Workers conceptual guide verified in prod and static modes
- **WHEN** the Web Workers guide test runs via the docs-documents group
- **THEN** `/documents/advanced/web-workers` SHALL render in both prod and static modes with Prev `Progressive Web App`, Next `Dependency Injection Deep Dive`, an active sidebar link, a populated TOC, and zero console errors

#### Scenario: [Contract] Web Workers live showcase demo verified in a real Chromium browser
- **WHEN** the live demo test runs via the docs-fetch group
- **THEN** navigating to `/documents/examples/web-workers` SHALL load the isolated `web_workers` iframe, complete a unary worker RPC computation, exercise streaming updates with cancellation, execute a zero-copy binary transferable round-trip, and produce zero console errors and zero failed worker requests

### Requirement: Docs E2E suite shall verify Matplotlib in Worker demo under the docs-matplotlib group [REQ-DOCSE2E-010]
- **Boundary**: `contract`

The worker-Matplotlib demo test SHALL run in the docs-matplotlib group and SHALL verify `/documents/examples/worker-matplotlib` with zero `micropip` on the main thread, lazy worker PNG rendering and updates, 4.5:1 light/dark contrast, a shell worker manifest listing only `__webcompy_executor__`, and zero console errors.

#### Scenario: [Contract] Live worker-matplotlib demo passes in the docs-matplotlib group
- **WHEN** the canonical E2E runner runs the docs-matplotlib group against the static docs site
- **THEN** the demo test SHALL confirm the iframe boots with `micropip` absent on the main thread, renders a non-empty PNG chart after worker invocation, updates the chart on parameter change, meets 4.5:1 contrast in light and dark modes, and produces zero console errors
- **AND** the shell worker manifest SHALL list only `"__webcompy_executor__"` with no user-registered workers
- **AND** the docs-fetch group SHALL remain unchanged with no Matplotlib CDN wheel dependency

### Requirement: Docs E2E suite SHALL cover data-layer guides, API reference, and the live Local SQLite Analytics showcase [REQ-DOCSE2E-011]
- **Boundary**: `contract`

The data guides test SHALL run in the docs-documents group (prod and static) over `/documents/advanced/data-contracts-and-cache`, `/documents/advanced/local-sqlite-and-sync`, `/documents/server/database-connections`, `/documents/server/deployment-templates`, and `/documents/api/data-packages`. The Local SQLite Analytics demo test SHALL run in the dedicated docs-data group (static).

#### Scenario: [Contract] Data guides and API reference pass in prod and static serving modes
- **WHEN** the data guides test runs via the docs-documents group across prod and static modes
- **THEN** all five routes SHALL render with "Data & Databases" sidebar grouping, active sidebar links, working TOC anchors, Prev/Next navigation, and zero console errors

#### Scenario: [Contract] Live Local SQLite & Parallel Analytics demo passes in the dedicated docs-data group
- **WHEN** the canonical E2E runner runs the docs-data group in static mode
- **THEN** the demo test SHALL verify SQLite worker row creation and filtering, sync-spec delta upsert, parallel worker aggregation with persistence across reload, `.db` export and import, WCAG AA contrast, zero user workers on the parent shell, and zero console errors, while the docs-fetch group remains unchanged

### Requirement: Docs E2E CI matrix shall cover active test groups [REQ-DOCSE2E-012]
- **Boundary**: `contract`

The CI matrix SHALL include docs E2E groups docs-home, docs-documents, docs-demos, docs-matplotlib, docs-fetch, and docs-data. The docs-documents group SHALL run in prod and static modes; the other five groups SHALL run in static mode.

#### Scenario: [Contract] CI matrix configuration for docs E2E
- **WHEN** the CI workflow runs
- **THEN** the matrix SHALL contain entries for docs-home, docs-documents, docs-demos, docs-matplotlib, docs-fetch, and docs-data
- **AND** docs-documents SHALL run with prod and static serving modes while docs-home, docs-demos, docs-matplotlib, docs-fetch, and docs-data run in static mode

## REMOVED Requirements

### Requirement: Docs E2E tests shall run in a separate test directory with dedicated fixtures

**Reason**: Superseded by the refreshed same-title requirement with Direct Pyodide terminology, verified current routes and groups, and a body within the length limit.

**Migration**: See added requirement `[REQ-DOCSE2E-001]` with the same title.

### Requirement: Docs E2E tests shall support extended timeout for heavy dependencies

**Reason**: Superseded by the refreshed same-title requirement with Direct Pyodide terminology, verified current routes and groups, and a body within the length limit.

**Migration**: See added requirement `[REQ-DOCSE2E-002]` with the same title.

### Requirement: Docs E2E tests shall verify page loads without console errors

**Reason**: Superseded by the refreshed same-title requirement with Direct Pyodide terminology, verified current routes and groups, and a body within the length limit.

**Migration**: See added requirement `[REQ-DOCSE2E-003]` with the same title.

### Requirement: Content-based element location in docs E2E tests

**Reason**: Superseded by the refreshed same-title requirement with Direct Pyodide terminology, verified current routes and groups, and a body within the length limit.

**Migration**: See added requirement `[REQ-DOCSE2E-004]` with the same title.

### Requirement: Each docs page shall have a dedicated test file

**Reason**: Superseded by the refreshed same-title requirement with Direct Pyodide terminology, verified current routes and groups, and a body within the length limit.

**Migration**: See added requirement `[REQ-DOCSE2E-005]` with the same title.

### Requirement: Example pages shall be tested for demo interactivity

**Reason**: Superseded by the refreshed same-title requirement with Direct Pyodide terminology, verified current routes and groups, and a body within the length limit.

**Migration**: See added requirement `[REQ-DOCSE2E-006]` with the same title.

### Requirement: Docs E2E tests shall verify SPA navigation

**Reason**: Superseded by the refreshed same-title requirement with Direct Pyodide terminology, verified current routes and groups, and a body within the length limit.

**Migration**: See added requirement `[REQ-DOCSE2E-007]` with the same title.

### Requirement: Docs E2E tests shall cover the documentation section pages

**Reason**: Superseded by the refreshed same-title requirement with Direct Pyodide terminology, verified current routes and groups, and a body within the length limit.

**Migration**: See added requirement `[REQ-DOCSE2E-008]` with the same title.

### Requirement: Docs E2E suite shall cover the Web Workers guide and interactive demo

**Reason**: Superseded by the refreshed same-title requirement with Direct Pyodide terminology, verified current routes and groups, and a body within the length limit.

**Migration**: See added requirement `[REQ-DOCSE2E-009]` with the same title.

### Requirement: Docs E2E suite shall verify Matplotlib in Worker demo under the docs-matplotlib group

**Reason**: Superseded by the refreshed same-title requirement with Direct Pyodide terminology, verified current routes and groups, and a body within the length limit.

**Migration**: See added requirement `[REQ-DOCSE2E-010]` with the same title.

### Requirement: Docs E2E suite SHALL cover data-layer guides, API reference, and the live Local SQLite Analytics showcase

**Reason**: Superseded by the refreshed same-title requirement with Direct Pyodide terminology, verified current routes and groups, and a body within the length limit.

**Migration**: See added requirement `[REQ-DOCSE2E-011]` with the same title.

### Requirement: Docs E2E CI matrix shall cover active test groups

**Reason**: Superseded by the refreshed same-title requirement with Direct Pyodide terminology, verified current routes and groups, and a body within the length limit.

**Migration**: See added requirement `[REQ-DOCSE2E-012]` with the same title.
