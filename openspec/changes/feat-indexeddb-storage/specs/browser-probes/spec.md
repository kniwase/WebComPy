# Spec Delta

## ADDED Requirements

### Requirement: Probe battery shall verify BrowserIndexedDBPort across main thread and PyWorker

`tests/browser/probes/` SHALL include a probe test verifying inside a real PyScript Chromium runtime that `BrowserIndexedDBPort` writes binary bytes on the main thread and reads/updates those exact bytes inside a spawned `PyWorker` resolving `inject(INDEXED_DB_PORT_KEY)` from `run_worker()`'s `WorkerServer.di_scope` without COOP/COEP headers.

#### Scenario: Cross-thread main-to-worker IndexedDB binary persistence passes in Chromium
- **WHEN** the browser probe suite runs via `scripts/run-browser-tests.sh --probes`
- **THEN** binary bytes written to `BrowserIndexedDBPort` on the main thread SHALL be readable byte-for-byte via `inject(INDEXED_DB_PORT_KEY)` inside a `PyWorker` procedure with zero console errors
