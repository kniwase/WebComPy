# Docs E2E Testing

## Purpose

End-to-end browser testing for the docs_app (WebComPy documentation site) validates that all documentation pages load correctly, interactive demos function properly, and no Python exceptions appear in the browser console. This test suite runs independently from the framework-level E2E tests, with dedicated fixtures and extended timeouts to accommodate heavy browser dependencies like matplotlib.

## Requirements

### Requirement: Docs E2E tests shall run in a separate test directory with dedicated fixtures
Docs_app E2E tests SHALL reside in `e2e/docs/`, separate from the framework-level E2E tests in `e2e/core/`. Both suites SHALL share a root conftest at `e2e/conftest.py` that enforces the `WEBCOMPY_RUN_E2E=1` opt-in guard (as defined in the `test-execution-paths` spec Requirement "E2E test collection shall require opt-in via environment variable"). The `e2e/docs/conftest.py` SHALL provide the following fixtures: `docs_prod_server` (starts the production server on port 8081), `docs_static_site` (generates and serves the static site), `docs_static_server` (serves the generated static site on a random port), `docs_server_url` (yields the base URL for the current serving mode), `docs_app_page` (navigates to the root URL and waits for PyScript initialization, keeping the page loaded for subsequent navigation), `docs_page_on` (returns a callable that navigates to a given path and waits for initialization, creating a fresh page each time), `docs_console_messages` (records all browser console messages produced during the test), `docs_console_errors` (collects browser console error messages), and `assert_no_console_errors` (asserts no Python tracebacks appear in console errors after test execution).

#### Scenario: Running docs E2E tests
- **WHEN** a developer runs `scripts/run-e2e-tests.sh docs-home` (or `WEBCOMPY_RUN_E2E=1 pytest e2e/docs/`)
- **THEN** the docs_app production server SHALL start on port 8081
- **AND** the static site SHALL be generated and served on a random port
- **AND** tests SHALL run against both serving modes by default

#### Scenario: Using docs_app_page for navigation tests
- **WHEN** a test uses the `docs_app_page` fixture
- **THEN** the fixture SHALL navigate to the root URL and wait for PyScript initialization to complete
- **AND** the same browser page SHALL be reused for subsequent navigation within the test (no repeated PyScript initialization)

#### Scenario: Using docs_page_on for per-page navigation
- **WHEN** a test calls `docs_page_on("/sample/helloworld")`
- **THEN** the fixture SHALL navigate to the specified path and wait for PyScript initialization to complete
- **AND** each call SHALL wait for `#webcompy-loading` to become hidden and `#webcompy-app` to become visible

### Requirement: Docs E2E tests shall support extended timeout for heavy dependencies
Docs_app uses `dependencies_from="browser"` which requires micropip to download numpy and matplotlib at runtime. The PyScript initialization timeout SHALL be 300 seconds to accommodate this. Individual test files for pages with heavy dependencies (matplotlib) MAY use additional timeouts.

#### Scenario: Loading the matplotlib demo page
- **WHEN** a test navigates to `/sample/matplotlib`
- **THEN** the page SHALL wait up to 300 seconds for PyScript initialization to complete
- **AND** `#webcompy-loading` SHALL become hidden
- **AND** `#webcompy-app` SHALL become visible

#### Scenario: Loading a lightweight page
- **WHEN** a test navigates to `/sample/helloworld`
- **THEN** the page SHALL wait up to 300 seconds for PyScript initialization (same timeout applies to all pages for consistency)

### Requirement: Docs E2E tests shall verify page loads without console errors
Each page in the docs_app SHALL load completely without Python tracebacks or JavaScript errors in the browser console. The `assert_no_console_errors` fixture SHALL detect tracebacks containing "Traceback (most recent call last):", "micropip._vendored.", or "pyodide." patterns. These patterns are intentionally broad to catch Pyodide internal errors that may appear as `pyodide.` prefixed messages, matching the pattern used in the existing `e2e/core/conftest.py`.

#### Scenario: Loading the home page without errors
- **WHEN** a test navigates to `/` and waits for PyScript initialization
- **THEN** no Python tracebacks SHALL appear in the browser console
- **AND** the page SHALL render correctly

#### Scenario: Loading the FizzBuzz demo without errors
- **WHEN** a test navigates to `/sample/fizzbuzz` and waits for PyScript initialization
- **THEN** no Python tracebacks SHALL appear in the browser console

### Requirement: Content-based element location in docs E2E tests
Since docs_app is a production site without `data-testid` attributes, tests SHALL locate elements using Playwright's text-based and role-based selectors (e.g., `page.get_by_role()`, `page.locator("h2")`). Tests SHALL NOT require modifications to production component code.

#### Scenario: Verifying the home page heading
- **WHEN** a test navigates to `/`
- **THEN** the test locates the hero via `page.get_by_role("heading", name="Build Frontend in Python", level=1)`

#### Scenario: Verifying a button exists on the Forms example
- **WHEN** a test navigates to `/documents/examples/forms`
- **THEN** the test locates the demo's submit button by role

### Requirement: Each docs page shall have a dedicated test file
Each route in the docs_app SHALL have a dedicated test file in `e2e/docs/`. Test files SHALL be named `test_<page_name>.py` matching the route path (e.g., `test_home.py` for `/`, `test_examples_todo.py` for `/documents/examples/todo`).

#### Scenario: Test file organization
- **WHEN** the docs_app has routes `/`, `/documents`, `/documents/examples/hello-world`, `/documents/examples/todo`, `/documents/examples/matplotlib`, `/documents/examples/http-fetch`
- **THEN** there SHALL be correspondingly named test files in `e2e/docs/`

### Requirement: Example pages shall be tested for demo interactivity
Examples pages with interactive demos SHALL be tested for basic user interactions inside the demo iframe.

#### Scenario: ToDo list Add ToDo button adds an item
- **WHEN** a test navigates to `/documents/examples/todo`, types text in the input, and clicks "Add ToDo"
- **THEN** a new list item appears

#### Scenario: Matplotlib plus button increments the value
- **WHEN** a test navigates to `/documents/examples/matplotlib` and clicks the "+" button
- **THEN** the value display increments

#### Scenario: RPC middleware mock responds without a server
- **WHEN** a test on `/documents/examples/rpc-middleware` clicks the demo's call button
- **THEN** the typed result renders and no failed network request appears in the console

### Requirement: Docs E2E tests shall verify SPA navigation
Tests SHALL verify that client-side routing works by clicking navigation links and verifying that the URL and page content change correctly. Navigation tests SHALL use the `docs_app_page` fixture (which keeps the page loaded, avoiding repeated PyScript initialization) for forward navigation, and the `docs_page_on` fixture for direct URL navigation.

#### Scenario: Navigating from Home to HelloWorld demo
- **WHEN** a test on the home page clicks the "Documents" dropdown toggle and then the "Hello World" example link
- **THEN** the URL SHALL change to `/documents/examples/hello-world`
- **AND** the example heading SHALL be visible
- **AND** no Python tracebacks SHALL appear in the browser console

#### Scenario: Navigating back to Home
- **WHEN** a test navigates to `/documents/examples/hello-world` and then clicks the "Home" link
- **THEN** the URL SHALL change to `/`
- **AND** the "Build Frontend in Python" hero heading SHALL be visible

#### Scenario: Navigating from the Home hero to Getting Started
- **WHEN** a test on the home page clicks the "Get Started" button
- **THEN** the URL SHALL change to `/documents/getting-started/what-is-webcompy`
- **AND** the page's heading SHALL be visible

### Requirement: Docs E2E CI matrix shall cover all test groups
The CI workflow SHALL include matrix entries for docs E2E tests split into parallel groups: `docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, `docs-fetch`, and `docs-hybrid`. The `docs-documents` group SHALL run against both `prod` and `static` serving modes under `docs_app`'s default `pyodide` runtime mode; `docs-home`, `docs-demos`, `docs-matplotlib`, and `docs-fetch` SHALL run against `static` under `pyodide`; and `docs-hybrid` SHALL run against `static` with `WEBCOMPY_DOCS_RUNTIME_MODE=micropython-worker`.

#### Scenario: CI matrix configuration for docs E2E on default pyodide plus docs-hybrid experimental override
- **WHEN** the CI workflow runs
- **THEN** there SHALL be matrix entries for `docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, `docs-fetch`, and `docs-hybrid`
- **AND** `docs-documents` SHALL run with `serving_mode: [prod, static]` while `docs-home`, `docs-demos`, `docs-matplotlib`, `docs-fetch`, and `docs-hybrid` (`WEBCOMPY_DOCS_RUNTIME_MODE=micropython-worker`) run against `static`

### Requirement: Docs E2E tests shall cover the documentation section pages

The docs E2E suite SHALL include tests for the documentation section (`/documents` and its child pages) exercising: page titles, sidebar presence and active state, TOC anchor navigation, Markdown-rendered content (heading ids, highlighted code blocks), and Prev/Next navigation. These tests SHALL run in both prod and static serving modes via the existing `docs_page_on` fixture, and SHALL assert no console errors per the existing conventions.

#### Scenario: Sidebar and active state

- **WHEN** the E2E test visits `/documents/getting-started/installation`
- **THEN** the sidebar is visible and the Installation entry has the active class

#### Scenario: TOC anchor jump

- **WHEN** the E2E test clicks a TOC link on a Markdown docs page
- **THEN** the URL hash updates and the target heading is scrolled into view, without a full page reload

#### Scenario: Prev/Next navigation

- **WHEN** the E2E test clicks the Next link on a docs page
- **THEN** the browser navigates to the manifest-successor page and the sidebar active state follows

#### Scenario: Trailing-slash TOC anchors

- **WHEN** the E2E test visits a docs page URL with a trailing slash and clicks a TOC link
- **THEN** the TOC href retains the trailing-slash path and the browser scrolls to the heading without a full page reload

#### Scenario: Mobile sidebar toggle

- **WHEN** the E2E test narrows the viewport, opens the sidebar via the toggle, and clicks a sidebar link
- **THEN** the sidebar closes after the navigation

#### Scenario: Static mode parity

- **WHEN** the same docs section tests run against the statically generated site
- **THEN** titles, sidebar, TOC, and Prev/Next behave identically to prod mode

### Requirement: Docs E2E suite shall cover the Web Workers guide and interactive demo

`e2e/docs/test_web_workers.py` (in `docs-documents`, running `prod` and `static`) SHALL verify `/documents/advanced/web-workers` rendering, group headers, TOC, Prev/Next navigation, and zero console errors. `e2e/docs/test_examples_web_workers.py` (in `docs-fetch`, running `static`) SHALL verify live `PyWorker` Unary RPC, Streaming + cancellation, zero-copy transferable transfer, and UI responsiveness in the demo iframe.

#### Scenario: Web Workers conceptual guide verified in prod and static modes

- **WHEN** `e2e/docs/test_web_workers.py` runs via `docs-documents`
- **THEN** `/documents/advanced/web-workers` renders cleanly in both `prod` and `static` modes with Prev `Progressive Web App`, Next `Hybrid Runtime Mode`, active sidebar link, populated TOC, and zero console errors

#### Scenario: Web Workers live showcase demo verified in real Chromium browser

- **WHEN** `e2e/docs/test_examples_web_workers.py` runs via `docs-fetch`
- **THEN** navigating to `/documents/examples/web-workers` loads the isolated `web_workers` iframe, completes a live Unary worker RPC computation, exercises streaming updates + cancellation, executes a zero-copy binary transferable round-trip, and confirms zero console errors or failed worker requests

### Requirement: Docs E2E suite shall verify Matplotlib in Worker demo under the docs-matplotlib group

`e2e/docs/test_examples_worker_matplotlib.py` SHALL run in the `docs-matplotlib` E2E group (`scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml`), leaving `docs-fetch` unchanged. It SHALL verify `/documents/examples/worker-matplotlib`, zero-`micropip` main startup, lazy Matplotlib Worker PNG render and updates, WCAG 2.1 AA contrast, zero user-registered workers on the docs shell (`"__webcompy_executor__"` only), and zero console errors.

#### Scenario: Live worker-matplotlib demo passes in docs-matplotlib E2E group

- **WHEN** `scripts/run-e2e-tests.sh docs-matplotlib` runs against the static docs site
- **THEN** `e2e/docs/test_examples_worker_matplotlib.py` SHALL confirm the iframe boots with `"micropip"` absent on the main thread, renders a non-empty PNG chart after invoking the worker, updates the chart on parameter change, meets 4.5:1 light/dark contrast, and produces zero console errors
- **AND** `<meta name="webcompy-workers">` on the docs shell SHALL contain only `"__webcompy_executor__"` with no user-registered workers
- **AND** `docs-fetch` SHALL remain unchanged with no Matplotlib CDN wheel dependency

### Requirement: Docs E2E suite shall verify default pyodide docs_app, Hybrid Runtime guide and showcase, and docs-hybrid experimental override

All primary `e2e/docs/` test groups (`docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, and `docs-fetch`) SHALL execute against `docs_app`'s default `runtime_mode="pyodide"` configuration. `e2e/docs/test_hybrid_runtime.py` and `e2e/docs/test_docs_app_pyodide_smoke.py` (in `docs-documents`, running against `prod` and `static`) SHALL verify `/documents/advanced/hybrid-runtime` rendering, TOC navigation, Prev/Next links (`Web Workers` and `Dependency Injection Deep Dive`), outer-shell `<script type="py" config="...">` presence without `<script type="mpy">`, Home -> `/documents` SPA navigation, and zero console errors. `e2e/docs/test_examples_hybrid_runtime.py` (in `docs-fetch`, running against `static`) SHALL verify `/documents/examples/hybrid-runtime` live iframe boot on `<script type="mpy">`, Phase 1 `data-wc-local` / `data-wc-replay` handoff, App Worker + P2P Compute Worker execution, `get_bounding_client_rect()` layout measurement, and zero console errors. `e2e/docs/test_docs_app_hybrid_mode.py` (in the `docs-hybrid` CI group, running with `WEBCOMPY_DOCS_RUNTIME_MODE=micropython-worker` against `static`) SHALL verify overriding `docs_app` to `--runtime-mode micropython-worker` renders `<script type="mpy" config="...">` + `<script id="wc-manifest">`, navigates across Home and `/documents`, persists `ThemeToggle` cookies across static reload with zero hydration mismatches, filters `DocsSearch` via mouse and keyboard focus trap, updates `CodeBlock(copyable=True)` copy feedback, restores TOC/scroll positions, and produces zero console errors.

#### Scenario: Primary docs E2E groups pass against default pyodide docs_app
- **WHEN** `docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, and `docs-fetch` run in Playwright against `docs_app` without overriding `WEBCOMPY_DOCS_RUNTIME_MODE`
- **THEN** `docs_app` SHALL boot via `<script type="py" config="...">` on the outer shell, render `/documents/advanced/hybrid-runtime` cleanly in `prod` and `static` modes, execute the live `/documents/examples/hybrid-runtime` showcase iframe and all existing 21 demos, and pass all navigation and console-error assertions

#### Scenario: docs-hybrid group verifies experimental --runtime-mode micropython-worker parity
- **WHEN** `scripts/run-e2e-tests.sh docs-hybrid` runs with `WEBCOMPY_DOCS_RUNTIME_MODE=micropython-worker`
- **THEN** `docs_app` SHALL emit `<script type="mpy" config="...">` and `<script id="wc-manifest">`, pass theme, search, focus-trap, clipboard, scroll-restoration, worker-failure, and large-DOM Long Task assertions cleanly with zero hydration mismatches and zero console errors

### Requirement: Docs E2E regression tests shall isolate direct flows, verify visible state transitions, and enforce performance and zero-404 gates

Experimental hybrid-runtime docs E2E tests in `e2e/docs/test_docs_app_hybrid_mode.py` (`docs-hybrid` group) SHALL:
1. Verify direct push navigation scroll resets (`window.scrollY === 0`) from both bottom pager links and mid-page sidebar links, as well as `popstate` scroll restoration on Back, in isolated flows that do not depend on prior TOC anchor clicks.
2. Assert visible UI state transitions and reversion for interactive controls (e.g. `CodeBlock` copy button transitioning `"Copy"` -> `"Copied"` with `data-copied="true"` and `aria-label="Copied to clipboard"`, then reverting to `"Copy"`), rather than merely asserting click dispatch.
3. Enforce zero HTTP `>= 400` responses (including `/favicon.ico`) and zero console errors on normal navigation flows, plus an explicit worker-failure test asserting visible `[data-wc-timeout]` / `[data-wc-reload]` UI and accessible `[data-wc-substatus]` (`aria-hidden` removed).
4. Enforce a large-DOM main-thread Long Task performance gate (`maxLongTaskMs < 1000`) on `/documents/api/server-and-cli/` via `PerformanceObserver({type: "longtask", buffered: true})`.

#### Scenario: Isolated direct push navigation, large-DOM Long Task budget, and zero-404 checks pass in docs-hybrid static mode
- **WHEN** `e2e/docs/test_docs_app_hybrid_mode.py` executes in the `docs-hybrid` group (`WEBCOMPY_DOCS_RUNTIME_MODE=micropython-worker`, `static` serving mode)
- **THEN** direct pager and sidebar navigations from `/documents/advanced/i18n/` SHALL reset `window.scrollY` to `0`, `go_back()` SHALL restore the prior scroll offset, `/documents/api/server-and-cli/` SHALL stay under the `1000ms` max Long Task gate, and zero HTTP `>= 400` responses (including `/favicon.ico`) SHALL occur

### Requirement: Docs E2E suite SHALL cover data-layer guides, API reference, and the live Local SQLite Analytics showcase

`e2e/docs/test_data_guides.py` (in `docs-documents`, running `prod` and `static`) SHALL verify `/documents/advanced/data-contracts-and-cache`, `/documents/advanced/local-sqlite-and-sync`, `/documents/server/database-connections`, `/documents/server/deployment-templates`, and `/documents/api/data-packages`. `e2e/docs/test_examples_local_sqlite_analytics.py` SHALL run in a dedicated `docs-data` E2E group (`static`), leaving `docs-fetch` unchanged.

#### Scenario: Data guides and API reference pass in prod and static serving modes

- **WHEN** `e2e/docs/test_data_guides.py` runs via `docs-documents` across `prod` and `static` modes
- **THEN** all five routes SHALL render with `"Data & Databases"` sidebar grouping, active sidebar links, working TOC anchors, Prev/Next navigation, client-side search hits, and zero console errors

#### Scenario: Live Local SQLite & Parallel Analytics demo passes in dedicated docs-data E2E group

- **WHEN** `scripts/run-e2e-tests.sh docs-data --serving-mode=static` runs
- **THEN** `e2e/docs/test_examples_local_sqlite_analytics.py` SHALL verify `SqliteWorkerConnection` row creation/filtering, `TableSyncSpec` delta upsert, `WorkerPoolExecutor` parallel P2P aggregation + `IndexedDBPort` reload persistence, `.db` export/import, WCAG AA contrast, zero user workers on the parent `docs_app` shell, and zero console errors while leaving `docs-fetch` untouched

