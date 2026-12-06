# Spec Delta

## MODIFIED Requirements

### Requirement: Initial probe set shall cover the core environment contracts

The initial probe set SHALL cover: `asyncio.sleep(0)` WebLoop ordering, `create_proxy`/`destroy` lifecycle, `js` `to_js`/`is_none`/`undefined` interop, lazy `_PyScriptBrowserModule` global resolution, `Text.splitText` UTF-16 splitting, and non-COI `PyWorker` startup with `MessageChannel` messaging, `ArrayBuffer` transfer, `terminate()`, and worker `IS_WORKER`/`logging` parity. Each probe SHALL document its contract in its module docstring.

#### Scenario: Initial probes are present
- **WHEN** the `tests/browser/probes/` directory is listed
- **THEN** at least one file matching each of the six contract areas above SHALL exist

#### Scenario: Non-COI PyWorker messaging probe verifies worker contract
- **WHEN** `scripts/run-browser-tests.sh --probes` runs in headless Chromium without `COOP`/`COEP` headers
- **THEN** `tests/browser/probes/test_probe_worker_messaging.py` SHALL verify booting a Pyodide `PyWorker` with `sync_main_only=True`, transferring a `MessageChannel` port for bidirectional messaging, transferring `ArrayBuffer` ownership in both directions (`byteLength == 0` on sender), importing `webcompy` with `IS_WORKER is True` and `ENVIRONMENT == "other"`, logging via `webcompy.logging`, and calling `worker.terminate()` with zero console errors
