# Delta Specification: docs-e2e

## REMOVED Requirements

### Requirement: Docs E2E CI matrix shall cover all test groups
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

### Requirement: Docs E2E suite shall verify default pyodide docs_app, Hybrid Runtime guide and showcase, and docs-hybrid experimental override
**Reason**: The `micropython-worker` runtime mode, `/documents/advanced/hybrid-runtime`, `/documents/examples/hybrid-runtime`, and the `docs-hybrid` CI group are removed.
**Migration**: Rely on the primary `docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, `docs-fetch`, and `docs-data` E2E groups against `docs_app`.

### Requirement: Docs E2E regression tests shall isolate direct flows, verify visible state transitions, and enforce performance and zero-404 gates
**Reason**: `e2e/docs/test_docs_app_hybrid_mode.py` and the `docs-hybrid` CI group are retired with the MicroPython hybrid runtime mode.
**Migration**: Run regression checks via the standard `docs-documents` and `docs-demos` E2E groups.

## MODIFIED Requirements

### Requirement: Docs E2E suite shall cover the Web Workers guide and interactive demo

`e2e/docs/test_web_workers.py` (in `docs-documents`, running `prod` and `static`) SHALL verify `/documents/advanced/web-workers` rendering, group headers, TOC, Prev/Next navigation, and zero console errors. `e2e/docs/test_examples_web_workers.py` (in `docs-fetch`, running `static`) SHALL verify live `PyWorker` Unary RPC, Streaming + cancellation, zero-copy transferable transfer, and UI responsiveness in the demo iframe.

#### Scenario: Web Workers conceptual guide verified in prod and static modes

- **WHEN** `e2e/docs/test_web_workers.py` runs via `docs-documents`
- **THEN** `/documents/advanced/web-workers` renders cleanly in both `prod` and `static` modes with Prev `Progressive Web App`, Next `Dependency Injection Deep Dive`, active sidebar link, populated TOC, and zero console errors

#### Scenario: Web Workers live showcase demo verified in real Chromium browser

- **WHEN** `e2e/docs/test_examples_web_workers.py` runs via `docs-fetch`
- **THEN** navigating to `/documents/examples/web-workers` loads the isolated `web_workers` iframe, completes a live Unary worker RPC computation, exercises streaming updates + cancellation, executes a zero-copy binary transferable round-trip, and confirms zero console errors or failed worker requests

## ADDED Requirements

### Requirement: Docs E2E CI matrix shall cover active test groups
The CI workflow SHALL include matrix entries for docs E2E tests split into parallel groups: `docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, `docs-fetch`, and `docs-data`. The `docs-documents` group SHALL run against both `prod` and `static` serving modes; `docs-home`, `docs-demos`, `docs-matplotlib`, `docs-fetch`, and `docs-data` SHALL run against `static`.

#### Scenario: CI matrix configuration for docs E2E
- **WHEN** the CI workflow runs
- **THEN** there SHALL be matrix entries for `docs-home`, `docs-documents`, `docs-demos`, `docs-matplotlib`, `docs-fetch`, and `docs-data`
- **AND** `docs-documents` SHALL run with `serving_mode: [prod, static]` while `docs-home`, `docs-demos`, `docs-matplotlib`, `docs-fetch`, and `docs-data` run against `static`
