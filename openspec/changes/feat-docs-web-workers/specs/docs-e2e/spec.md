# Spec Delta: docs-e2e

## ADDED Requirements

### Requirement: Docs E2E suite shall cover the Web Workers guide and interactive demo

`e2e/docs/test_web_workers.py` (in `docs-documents`, running `prod` and `static`) SHALL verify `/documents/advanced/web-workers` rendering, group headers, TOC, Prev/Next navigation, and zero console errors. `e2e/docs/test_examples_web_workers.py` (in `docs-fetch`, running `static`) SHALL verify live `PyWorker` Unary RPC, Streaming + cancellation, zero-copy `Transferable` transfer, and UI responsiveness in the demo iframe.

#### Scenario: Web Workers conceptual guide verified in prod and static modes

- **WHEN** `e2e/docs/test_web_workers.py` runs via `docs-documents`
- **THEN** `/documents/advanced/web-workers` renders cleanly in both `prod` and `static` modes with Prev `Progressive Web App`, Next `Dependency Injection Deep Dive`, active sidebar link, populated TOC, and zero console errors

#### Scenario: Web Workers live showcase demo verified in real Chromium browser

- **WHEN** `e2e/docs/test_examples_web_workers.py` runs via `docs-fetch`
- **THEN** navigating to `/documents/examples/web-workers` loads the isolated `web_workers` iframe, completes a live Unary worker RPC computation, exercises streaming updates + cancellation, executes a zero-copy binary `Transferable` round-trip, and confirms zero console errors or failed worker requests
