# Spec Delta: docs-site-documents

## ADDED Requirements

### Requirement: The Rendering & Performance block shall include a Web Workers guide

The `Advanced Usage` category SHALL include `web-workers` at `/documents/advanced/web-workers` under `group: "Rendering & Performance"` immediately after `pwa`. The guide SHALL explain `WebWorker` (`entrypoint` and `script`), `use_worker()`, typed RPC contracts (`Procedure`, `StreamingProcedure`, `batch`, `notify`), zero-copy `Transferable` payloads, `IS_WORKER` rules, SSR/SSG/Prebuild/PWA integration, and `TestRenderer.worker_port` testing.

#### Scenario: Web Workers conceptual guide registered in Rendering & Performance order

- **WHEN** `docs_app.docs_manifest` is validated and sidebar navigation renders
- **THEN** `/documents/advanced/web-workers` SHALL appear in `Advanced Usage` under `Rendering & Performance` immediately after `/documents/advanced/pwa`
- **AND** `prev_next` SHALL walk `pwa` -> `web-workers` -> `dependency-injection-deep-dive` cleanly

#### Scenario: Conceptual guide covers core, CLI, and testing workflows

- **WHEN** `docs_app/documents/web_workers.md` is read
- **THEN** it SHALL carry flat `title`/`description` frontmatter, H2 TOC sections matching the Advanced structure, `WebWorker` + `entrypoint=` registration and `use_worker()` recipes, `IS_WORKER` environment rules, SSR/SSG/prebuild notes, and `TestRenderer.worker_port` testing guidance

### Requirement: Server & Tooling guides shall document Web Worker testing and build artifacts

`Server & Tooling` guides SHALL cover Web Worker testing and artifacts: `server_testing.md` SHALL document `InProcessWorkerPort` (`WORKER_PORT_KEY`) and `TestRendererResult.worker_port`, while `server_cli_reference.md` and `server_serving_modes.md` SHALL document `/_webcompy-worker/` script delivery and `PrebuildManifest.worker_scripts` without breaking CLI parser flag parity.

#### Scenario: CLI Reference remains synchronized with parser flags after worker notes

- **WHEN** `tests/test_docs_cli_reference.py` runs after updating `server_cli_reference.md`
- **THEN** all subcommand tables and documented long flags SHALL continue to match `webcompy_cli._argparser` and `webcompy_cli._inspect` cleanly

#### Scenario: Testing guide covers InProcessWorkerPort and worker_port

- **WHEN** `/documents/server/testing` is read
- **THEN** `TestRendererResult.worker_port` and `InProcessWorkerPort` (`WORKER_PORT_KEY`) SHALL appear in the testing helpers reference with a browserless worker testing snippet

## MODIFIED Requirements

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
