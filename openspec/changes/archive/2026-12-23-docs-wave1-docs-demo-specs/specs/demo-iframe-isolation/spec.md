# Spec Delta

## ADDED Requirements

### Requirement: Demos SHALL run in isolated iframe contexts [REQ-DEMOISO-001]

- **Boundary**: `end-user`

Each demo SHALL run in its own iframe with an independent Direct Pyodide context. The parent docs shell SHALL load only the framework archive, never `numpy` or `matplotlib`; each iframe SHALL declare only the extra packages its demo needs.

#### Scenario: [EndUser] Nav shell loads without heavy dependencies

- **WHEN** a user visits the documentation home page
- **THEN** the parent configuration SHALL NOT list `numpy` or `matplotlib` as packages
- **AND** the nav shell SHALL render without waiting for either package to download

#### Scenario: [EndUser] Lightweight demo iframe loads framework only

- **WHEN** a user opens the `helloworld` demo page
- **THEN** the page SHALL render an iframe with `src` set to `/_demos/standard.html?app=helloworld`
- **AND** the iframe SHALL load only the framework archive as its package

#### Scenario: [EndUser] Heavy demo iframe loads extra packages

- **WHEN** a user opens the `matplotlib_sample` demo page
- **THEN** the iframe packages SHALL include `numpy` and `matplotlib`
- **AND** the framework archive SHALL load from the local origin while the extra packages resolve from the CDN

### Requirement: Demo app code SHALL be loaded via src attribute [REQ-DEMOISO-002]

- **Boundary**: `contract`

Demo entry code SHALL enter the iframe through the manifest `files` mapping from `/_demos/{app}/app.py` to the entry module executed at boot. Demo source SHALL NOT be inlined as page strings.

#### Scenario: [Contract] Entry module boots the demo app

- **WHEN** the iframe runtime initializes for `helloworld`
- **THEN** the manifest `files` SHALL map `/_demos/helloworld/app.py` to the entry module
- **AND** the entry module SHALL construct `WebComPyApp` and call `app.run()` at module level
- **AND** the component SHALL render inside `#webcompy-app`

### Requirement: No files config in iframe [REQ-DEMOISO-003]

- **Boundary**: `contract`

The manifest `files` mapping SHALL contain only the demo entry file, the inherited framework archive, and declared shared modules. Demo data files SHALL NOT be mapped; data access SHALL use absolute HTTP URLs.

#### Scenario: [Contract] Data files are accessed over HTTP

- **WHEN** the `fetch_sample` demo runs
- **THEN** it SHALL request `/_demos/fetch_sample/sample.json` with `HttpClient.get`
- **AND** it SHALL NOT rely on a `files` mapping for demo data files

#### Scenario: [Contract] SQLite analytics maps archive and shared modules

- **WHEN** `standard.html?app=local_sqlite_analytics` initializes
- **THEN** `files` SHALL include `/_demos/local_sqlite_analytics/webcompy_data.zip` mapped to `./`
- **AND** `files` SHALL include the shared modules `contracts.py` and `compute_tasks.py`

### Requirement: Demo source code SHALL be fetched for display [REQ-DEMOISO-004]

- **Boundary**: `end-user`

The demo page SHALL fetch display source from the demo `app.py` URL at runtime and render it in a syntax-highlighted code block. Page components SHALL NOT embed demo source literals.

#### Scenario: [EndUser] Source is displayed beside the iframe

- **WHEN** a user visits the `helloworld` example page
- **THEN** the page SHALL contain an iframe with `src="/_demos/standard.html?app=helloworld"`
- **AND** the code block SHALL show source fetched from `/_demos/helloworld/app.py`
- **AND** the page component SHALL NOT contain any demo source string literal

### Requirement: IFrame assets SHALL be shared via browser cache [REQ-DEMOISO-005]

- **Boundary**: `contract`

Iframe assets SHALL use identical versioned URLs as the parent page so the browser cache serves repeat iframe requests without network fetches.

#### Scenario: [Contract] Framework archive is served from cache

- **WHEN** the parent page loads the framework archive
- **AND** an iframe requests the identical archive URL
- **THEN** the browser SHALL serve the archive from cache without a network request

#### Scenario: [Contract] Runtime module script is served from cache

- **WHEN** the parent page loads the versioned runtime module script
- **AND** an iframe requests the identical inherited URL
- **THEN** the browser SHALL serve the script from cache without a network request

### Requirement: Lightweight demos SHALL use local Pyodide; heavy demos SHALL use CDN Pyodide [REQ-DEMOISO-006]

- **Boundary**: `contract`

Lightweight demos with no extra packages SHALL inherit the parent `index_url` and `lockfile_url` for locally served versioned Pyodide assets. Demos with extra packages SHALL use the CDN Pyodide index so bare package names resolve.

#### Scenario: [Contract] Lightweight demo inherits local index

- **WHEN** `helloworld` loads under a parent page with local runtime serving
- **THEN** `index_url` SHALL point to the local `/_webcompy-assets/{version}/` Pyodide directory
- **AND** `lockfile_url` SHALL point to the local lockfile under the same versioned prefix
- **AND** Pyodide SHALL initialize from the same origin

#### Scenario: [Contract] Heavy demo uses CDN index

- **WHEN** `matplotlib_sample` loads
- **THEN** `index_url` SHALL point to the CDN Pyodide index
- **AND** the bare package names `numpy` and `matplotlib` SHALL resolve from the CDN

### Requirement: Demo iframes SHALL display a loading screen during Pyodide initialization [REQ-DEMOISO-007]

- **Boundary**: `end-user`

Each demo iframe SHALL show a loading overlay in static HTML before Pyodide starts, using a spinner on a translucent backdrop. The host runtime SHALL remove `#webcompy-loading` after the first demo render completes.

#### Scenario: [EndUser] Loading screen appears before Pyodide starts

- **WHEN** an iframe loads the demo shell
- **THEN** a `div` with id `webcompy-loading` SHALL be present in the static HTML
- **AND** the overlay SHALL be visible immediately without waiting for JavaScript

#### Scenario: [EndUser] Loading screen is removed after the demo renders

- **WHEN** the demo app completes `app.run()` and its first render
- **THEN** the host runtime SHALL remove `#webcompy-loading` from the DOM
- **AND** the demo app content SHALL become visible

### Requirement: Demo pages SHALL render inside the shared documents layout column [REQ-DEMOISO-008]

- **Boundary**: `end-user`

Each demo or example page SHALL render as a child of the documents route inside the shared documents layout content column. The standalone home page SHALL use its own narrower page column. Demo and home content widths SHALL NOT be required to match.

#### Scenario: [EndUser] Demo content sits in the documents layout column

- **WHEN** a user views a demo or example page
- **THEN** the demo content SHALL be inside the shared documents layout main column
- **AND** the home page content SHALL be inside its separate narrower home column

### Requirement: Demo iframes SHALL load framework design tokens and synchronize with parent theme changes [REQ-DEMOISO-009]

- **Boundary**: `end-user`

The demo shell SHALL load `/_webcompy-ui/index.css` and mirror the parent theme from `style[data-webcompy-dynamic]` at startup and on parent style changes. Without a parent frame it SHALL fall back to the `webcompy-theme` cookie and OS preference.

#### Scenario: [EndUser] Live parent theme toggle updates the mounted demo

- **WHEN** a user toggles the site theme between light and dark on a page with an embedded demo iframe
- **THEN** the iframe dynamic style SHALL update to match the parent without reloading the iframe
- **AND** background, text, border, and form-control colors SHALL switch to the selected theme

#### Scenario: [EndUser] Standalone shell uses cookie fallback

- **WHEN** the shell is opened without a same-origin parent frame
- **THEN** it SHALL initialize with `/_webcompy-ui/index.css` plus the `webcompy-theme` cookie or OS preference
- **AND** initialization SHALL complete without script errors

### Requirement: Demo apps SHALL honor design tokens and fix cross-component scoped styling boundaries [REQ-DEMOISO-010]

- **Boundary**: `end-user`

Demo apps SHALL take surface, text, border, and accent colors from theme variables or explicit tokens meeting 4.5:1 contrast. Scoped styles SHALL target the owning component so child routes, slots, and lists receive them.

#### Scenario: [EndUser] Interactive demos stay legible in both themes

- **WHEN** interactive demos render inside an iframe under light mode and dark mode across OS preferences
- **THEN** readable text, badges, buttons, inputs, modals, and dropdowns SHALL maintain at least 4.5:1 foreground-to-background contrast

#### Scenario: [EndUser] Child routes and slots carry owning styles

- **WHEN** `routing` child views, `migration_users` slotted cards, and tutorial task lists render
- **THEN** the rendered elements SHALL carry styles from their owning component or the shared demo stylesheet

### Requirement: Demo iframes SHALL size responsively without vertical clipping [REQ-DEMOISO-011]

- **Boundary**: `end-user`

The demo shell SHALL size each auto-resize iframe to the measured demo content height, clamped between 360px and 1600px, so interactive demos taller than 400px are not clipped on initial render.

#### Scenario: [EndUser] Tall demo iframes expand to fit content

- **WHEN** a user opens the `forms` or `http-fetch` example
- **THEN** the embedded iframe height SHALL exceed 400px
- **AND** primary controls SHALL remain visible without vertical clipping

### Requirement: Web Worker showcase demo SHALL execute in an isolated standard.html iframe without registering workers on the docs shell [REQ-DEMOISO-012]

- **Boundary**: `contract`

The shell SHALL whitelist `web_workers` with no extra packages and run its app in an isolated iframe spawning `/_demos/web_workers/worker.py`. The worker script SHALL guard entry under `IS_WORKER`; the docs shell SHALL register zero user workers.

#### Scenario: [Contract] Shell registers zero user workers

- **WHEN** a user visits a web-workers documentation page
- **THEN** the parent document SHALL NOT contain `/_webcompy-worker/` script tags
- **AND** the `webcompy-workers` meta SHALL list only `__webcompy_executor__`
- **AND** the iframe SHALL spawn `/_demos/web_workers/worker.py` and execute its RPC contracts

#### Scenario: [Contract] CPython rendering skips the worker loop

- **WHEN** the worker demo renders under CPython test rendering
- **THEN** `IS_WORKER` SHALL be false and the worker loop SHALL NOT start
- **AND** the in-process transport SHALL execute the unary, streaming, and binary contracts

### Requirement: Matplotlib in Worker demo shall boot zero-micropip in an isolated iframe and load Matplotlib in PyWorker [REQ-DEMOISO-013]

- **Boundary**: `contract`

The shell SHALL whitelist `worker_matplotlib` with no main-thread packages while `matplotlib_sample` keeps `numpy` and `matplotlib`. The app SHALL spawn its worker lazily with config `{"packages": ["numpy", "matplotlib"], "interpreter": None, "lockFileURL": None}`.

#### Scenario: [Contract] Main thread stays package-free while worker renders

- **WHEN** a user opens the worker-matplotlib example and renders the chart
- **THEN** the parent page SHALL register zero user workers, listing only `__webcompy_executor__`
- **AND** `"micropip" in sys.modules` SHALL be `False` at mount and after worker rendering
- **AND** the worker SHALL return PNG `bytes` rendered visibly in the iframe

#### Scenario: [Contract] CPython rendering preserves existing demos

- **WHEN** the demo renders under CPython test rendering
- **THEN** the contracts SHALL run in-process without starting a worker loop
- **AND** `matplotlib_sample` SHALL keep `["numpy", "matplotlib"]` and `web_workers` SHALL keep `[]` in the whitelist

### Requirement: Local SQLite & Parallel Analytics demo SHALL execute in an isolated standard.html iframe with webcompy_data.zip and __webcompy_executor__ [REQ-DEMOISO-014]

- **Boundary**: `contract`

The shell SHALL whitelist `local_sqlite_analytics` with no CDN packages, map `webcompy_data.zip` and shared modules, and register only the `__webcompy_executor__` worker entry. The docs shell SHALL NOT depend on the data package.

#### Scenario: [Contract] Isolated iframe runs SQLite worker analytics

- **WHEN** a user opens the local-SQLite analytics example page
- **THEN** the parent document SHALL register zero user workers, listing only `__webcompy_executor__`
- **AND** the iframe SHALL initialize `SqliteWorkerConnection`, persist snapshots to IndexedDB, run `TableSyncSpec` replace and upsert, and run parallel aggregations

### Requirement: Demo shell SHALL be a single static HTML with dynamic Direct Pyodide injection [REQ-DEMOISO-015]

- **Boundary**: `contract`

One static shell SHALL serve all demos: it SHALL validate the app name, resolve the parent `#wc-manifest`, validate runtime URLs, build `files` and `packages`, then inject a manifest script and the runtime module script.

#### Scenario: [Contract] App name is validated against a whitelist

- **WHEN** `standard.html?app=evil` loads
- **THEN** the shell SHALL display `Invalid app name.`
- **AND** Pyodide SHALL NOT be initialized

#### Scenario: [Contract] Parent manifest supplies runtime configuration

- **WHEN** the shell loads under a documentation page
- **THEN** it SHALL read the parent `#wc-manifest` entry
- **AND** it SHALL extract the framework archive URL containing `webcompy-` plus `index_url` and `lockfile_url`
- **AND** a missing archive SHALL show a guidance card linking to the examples index without initializing Pyodide

#### Scenario: [Contract] Runtime URLs are validated before injection

- **WHEN** the app name is valid but no valid runtime module URL is found
- **THEN** the shell SHALL display `Runtime URL not found.`
- **AND** it SHALL NOT load the runtime module script

#### Scenario: [Contract] Extra packages come from a hardcoded whitelist

- **WHEN** `?app=helloworld` loads under a wheel parent configuration
- **THEN** packages SHALL be `[wheel_url]`
- **WHEN** `?app=matplotlib_sample` loads under a wheel parent configuration
- **THEN** packages SHALL be `[wheel_url, "numpy", "matplotlib"]`

#### Scenario: [Contract] Zip archive uses files mode without packages

- **WHEN** `?app=helloworld` loads under a parent delivering a `webcompy-*.zip` archive
- **THEN** `files` SHALL map the archive to `./` alongside the demo entry file
- **AND** `packages` SHALL be omitted

#### Scenario: [Contract] Manifest precedes the module script

- **WHEN** the shell HTML is parsed and the app is valid
- **THEN** the `#wc-manifest` script SHALL be inserted before the runtime module script
- **AND** the module script SHALL load only after the manifest is present in the DOM

## REMOVED Requirements

### Requirement: Demos SHALL run in isolated iframe contexts
**Reason**: Refreshed in place with ID and boundary; legacy runtime wording replaced with Direct Pyodide.
**Migration**: See the ADDED requirement with the same title (`REQ-DEMOISO-001`).

### Requirement: Demo app code SHALL be loaded via src attribute
**Reason**: Refreshed in place with ID and boundary; entry loading now described as the manifest files mapping verified in the current shell.
**Migration**: See the ADDED requirement with the same title (`REQ-DEMOISO-002`).

### Requirement: No files config in iframe
**Reason**: Refreshed in place with ID and boundary; rule narrowed to entry, archive, and shared modules with data over HTTP.
**Migration**: See the ADDED requirement with the same title (`REQ-DEMOISO-003`).

### Requirement: Demo source code SHALL be fetched for display
**Reason**: Refreshed in place with ID and boundary.
**Migration**: See the ADDED requirement with the same title (`REQ-DEMOISO-004`).

### Requirement: IFrame assets SHALL be shared via browser cache
**Reason**: Refreshed in place with ID and boundary; runtime script replaces the obsolete script asset name.
**Migration**: See the ADDED requirement with the same title (`REQ-DEMOISO-005`).

### Requirement: Lightweight demos SHALL use local Pyodide; heavy demos SHALL use CDN Pyodide
**Reason**: Refreshed in place with ID and boundary; index and lockfile inheritance replaces obsolete configuration keys.
**Migration**: See the ADDED requirement with the same title (`REQ-DEMOISO-006`).

### Requirement: Demo iframes SHALL display a loading screen during Pyodide initialization
**Reason**: Refreshed in place with ID and boundary; private method reference removed.
**Migration**: See the ADDED requirement with the same title (`REQ-DEMOISO-007`).

### Requirement: Demo pages SHALL use same content width as home page
**Reason**: Claim corrected to verified current behavior with requirement ID and boundary; equal-width assertion removed because home and documents layouts use different columns. Bootstrap container wording dropped.
**Migration**: See the ADDED requirement `Demo pages SHALL render inside the shared documents layout column` (`REQ-DEMOISO-008`).

### Requirement: Demo iframes SHALL load framework design tokens and synchronize with parent theme changes
**Reason**: Refreshed in place with ID and boundary; vague wording removed.
**Migration**: See the ADDED requirement with the same title (`REQ-DEMOISO-009`).

### Requirement: Demo apps SHALL honor design tokens and fix cross-component scoped styling boundaries
**Reason**: Refreshed in place with ID and boundary; vague wording removed.
**Migration**: See the ADDED requirement with the same title (`REQ-DEMOISO-010`).

### Requirement: Demo iframes SHALL size responsively without vertical clipping
**Reason**: Refreshed in place with ID and boundary; concrete clamp bounds replace vague wording.
**Migration**: See the ADDED requirement with the same title (`REQ-DEMOISO-011`).

### Requirement: Web Worker showcase demo SHALL execute in an isolated standard.html iframe without registering workers on the docs shell
**Reason**: Refreshed in place with ID and boundary; source paths removed.
**Migration**: See the ADDED requirement with the same title (`REQ-DEMOISO-012`).

### Requirement: Matplotlib in Worker demo shall boot zero-micropip in an isolated iframe and load Matplotlib in PyWorker
**Reason**: Refreshed in place with ID and boundary; source paths removed.
**Migration**: See the ADDED requirement with the same title (`REQ-DEMOISO-013`).

### Requirement: Local SQLite & Parallel Analytics demo SHALL execute in an isolated standard.html iframe with webcompy_data.zip and __webcompy_executor__
**Reason**: Refreshed in place with ID and boundary; registration mechanism updated to the current manifest entry.
**Migration**: See the ADDED requirement with the same title (`REQ-DEMOISO-014`).

### Requirement: Demo shell SHALL be a single static HTML with dynamic PyScript injection
**Reason**: Title refreshed with ID and boundary; legacy runtime term replaced with Direct Pyodide and injection steps updated to the current manifest flow.
**Migration**: See the ADDED requirement `Demo shell SHALL be a single static HTML with dynamic Direct Pyodide injection` (`REQ-DEMOISO-015`).
