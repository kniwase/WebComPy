# Browser Probes

## Purpose

Environment probes codify PyScript-only contracts (WebLoop ordering, FFI lifecycle, JS interop, UTF-16 DOM behavior, and non-COI `PyWorker` messaging) as a small authoritative battery, and a version-bump sweep executes the same battery (and optionally the dual-run tier) at two PyScript versions to surface behavioral deltas before the pinned PYSCRIPT_VERSION is changed.

## Requirements

### Requirement: Probe battery shall reside under tests/browser/probes/ and execute via the browser tier harness

Probe tests SHALL reside in `tests/browser/probes/test_probe_*.py` and SHALL be ordinary browser-tier tests collected and executed through the Phase 1 harness (real PyScript main thread, `app`/`dom_root` fixtures, per-test isolation, console-error capture). Each probe SHALL codify a single PyScript-only contract and SHALL use an idiomatic browser-tier test name describing the contract. The driver SHALL group results for `tests/browser/probes/**` under a `probes` suite in the pytest report and in machine-readable artifacts, and SHALL treat any probe failure as a hard failure.

#### Scenario: Probe failure is authoritative
- **WHEN** `tests/browser/probes/test_probe_webloop_ordering.py::test_sleep_zero_ordering` fails in the browser tier
- **THEN** the pytest session SHALL fail (non-zero exit) and the `probes` suite in the report SHALL list the probe as failed

#### Scenario: Probe authoring is a normal browser test
- **WHEN** an author adds `tests/browser/probes/test_probe_utf16_dom.py` using `def test_splittext_surrogate(browser_dom)` against `BrowserDOMPort`
- **THEN** the test SHALL be collected as a browser-tier item without any custom probe DSL

### Requirement: Initial probe set shall cover the core environment contracts

The initial probe set SHALL cover: `asyncio.sleep(0)` WebLoop ordering, `create_proxy`/`destroy` lifecycle, `js` `to_js`/`is_none`/`undefined` interop, lazy `_PyScriptBrowserModule` global resolution, `Text.splitText` UTF-16 splitting, non-COI `PyWorker` startup with `MessageChannel` messaging, `ArrayBuffer` transfer, `terminate()`, and worker `IS_WORKER`/`logging` parity, and non-COI main-brokered worker-to-worker P2P `MessageChannel` handoff with direct peer `ArrayBuffer` zero-copy transfer. Each probe SHALL document its contract in its module docstring.

#### Scenario: Initial probes are present
- **WHEN** the `tests/browser/probes/` directory is listed
- **THEN** at least one file matching each of the seven contract areas above SHALL exist

#### Scenario: Non-COI PyWorker messaging probe verifies worker contract
- **WHEN** `scripts/run-browser-tests.sh --probes` runs in headless Chromium without `COOP`/`COEP` headers
- **THEN** `tests/browser/probes/test_probe_worker_messaging.py` SHALL verify booting a Pyodide `PyWorker` with `sync_main_only=True`, transferring a `MessageChannel` port for bidirectional messaging, transferring `ArrayBuffer` ownership in both directions (`byteLength == 0` on sender), importing `webcompy` with `IS_WORKER is True` and `ENVIRONMENT == "other"`, logging via `webcompy.logging`, and calling `worker.terminate()` with zero console errors

#### Scenario: Non-COI worker-to-worker P2P MessageChannel probe verifies direct peer transfer
- **WHEN** `scripts/run-browser-tests.sh --probes` runs in headless Chromium without `COOP`/`COEP` headers
- **THEN** `tests/browser/probes/test_probe_worker_peer_channel.py` SHALL verify booting two Pyodide `PyWorker` instances (`sync_main_only=True`), brokering a `MessageChannel` (`port1` / `port2`) from the main thread to connect the two workers directly, exchanging bidirectional `ArrayBuffer` transferables directly between the two workers (`byteLength == 0` on sender after `postMessage`) with zero main-thread RPC relay frames after handoff, and terminating both workers cleanly with zero console errors

### Requirement: Version-bump sweep shall execute probes (and optionally dual-run) at two PyScript versions and emit a delta

A manually-triggered version-bump sweep SHALL execute the `tests/browser/probes/**` suite (and, if `WEBCOMPY_RUN_DUAL=1` is set, the eligible dual-run tier as well) twice: once with harness runtime assets from the pinned `PYSCRIPT_VERSION` and once with assets from the candidate version supplied via `WEBCOMPY_PYSCRIPT_CANDIDATE=<version>` (downloaded via the existing `webcompy_cli/_runtime_downloader` local-asset path). Both runs SHALL use the same harness code. The sweep SHALL write `artifacts/browser-version-sweep.json` (`{pinned_version, candidate_version, probes: {only_pinned_pass, only_candidate_pass, both_pass, both_fail}, dualrun?: <same buckets as browser-dualrun>}`) and SHALL fail the CI job if any probe regresses (`regressions` non-empty; equivalently `probes.only_pinned_pass` non-empty). Candidate assets SHALL never be promoted automatically.

#### Scenario: Sweep detects a probe regression at the candidate version
- **WHEN** the sweep runs with `WEBCOMPY_PYSCRIPT_CANDIDATE=2026.9.1` and a UTF-16 probe passes at the pinned version but fails at the candidate
- **THEN** `artifacts/browser-version-sweep.json` SHALL list that probe under `regressions` and in `probes.only_pinned_pass`
- **AND** the CI job SHALL exit non-zero

#### Scenario: Sweep without candidate runs no sweep
- **WHEN** `WEBCOMPY_PYSCRIPT_CANDIDATE` is not set
- **THEN** the sweep workflow SHALL be a no-op (or shall skip its steps with a message) and SHALL not overwrite any existing sweep artifact

### Requirement: Probe and sweep entry points

The canonical entry points SHALL reuse the browser tier: `scripts/run-browser-tests.sh --probes` SHALL run only `tests/browser/probes/**` in the harness, and the sweep workflow SHALL be triggered via `workflow_dispatch` with input `pyscript_candidate_version` (mapped to `WEBCOMPY_PYSCRIPT_CANDIDATE`) or via `WEBCOMPY_PYSCRIPT_CANDIDATE` set in the shell. The `tests/browser/probes/` directory SHALL be discoverable by the harness manifest flow without manual registration; any new `test_probe_*.py` added there SHALL be included automatically in the next harness collection.

#### Scenario: Probes-only run
- **WHEN** `scripts/run-browser-tests.sh --probes` is invoked
- **THEN** only files under `tests/browser/probes/**` SHALL be collected and executed via the harness

#### Scenario: Auto-discovery of new probes
- **WHEN** `tests/browser/probes/test_probe_new_contract.py` is added
- **THEN** the next harness probe run SHALL include it without any code change to the harness or the sweep workflow

### Requirement: MicroPython main-thread renderer probe shall verify VM traps, security gate, and hybrid Phase 1-to-2 handoff

`tests/browser/probes/test_probe_micropython_renderer.py` SHALL execute in headless Chromium without `COOP`/`COEP` headers (`crossOriginIsolated == False`) and codify the MicroPython `type="mpy"` main-thread renderer contract: `is_js_nullish` handling of truthy `js.undefined`, 50 consecutive DOM `JsError` traps via the Approach 1A JS gate with zero WASM NLR corruption, DOM Security Gatekeeper rejections (`<script>`, `on*`, `javascript:`) reported via `dom_err`, Phase 1 local UI interaction and Event Replay handoff into a Pyodide App Worker running `WorkerAppRenderContext`, 500-op JSONL patch batch application, and `wc_peer_*` P2P `MessageChannel` zero-copy `ArrayBuffer` transfer between Pyodide workers brokered by MicroPython with zero console errors.

#### Scenario: Non-COI MicroPython renderer probe passes in headless Chromium
- **WHEN** `scripts/run-browser-tests.sh --probes` runs in headless Chromium without `COOP`/`COEP` headers
- **THEN** `tests/browser/probes/test_probe_micropython_renderer.py` SHALL pass all Approach 1A gate, DOM security gatekeeper, Phase 1-to-Phase 2 hydration/replay, JSONL batch patching, and P2P worker broker assertions with zero uncaught page or console errors

### Requirement: Probe battery shall verify PyScript Blob Object URLs and File.slice chunked reading

`tests/browser/probes/` SHALL include a probe test verifying inside a real PyScript Chromium environment that `BrowserBlobUrlPort` creates a fetchable `blob:` URL from binary `bytes` (and `b""`), that `revoke_object_url` invalidates subsequent fetches of that URL, and that `_BrowserLocalFile.read_chunks()` reads a multi-chunk `js.File.new(...)` instance via `File.slice().arrayBuffer()` with byte-exact fidelity.

#### Scenario: In-browser probe validates Blob URL lifecycle and File.slice streaming
- **WHEN** the browser probe suite runs via `scripts/run-browser-tests.sh --probes`
- **THEN** the Blob URL creation/fetch/revocation and `LocalFile.read_chunks()` probes SHALL pass with zero console errors

### Requirement: Probe battery shall verify BrowserIndexedDBPort across main thread and PyWorker

`tests/browser/probes/` SHALL include a probe test verifying inside a real PyScript Chromium runtime that `BrowserIndexedDBPort` writes binary bytes on the main thread and reads/updates those exact bytes inside a spawned `PyWorker` resolving `inject(INDEXED_DB_PORT_KEY)` from `run_worker()`'s `WorkerServer.di_scope` without COOP/COEP headers.

#### Scenario: Cross-thread main-to-worker IndexedDB binary persistence passes in Chromium
- **WHEN** the browser probe suite runs via `scripts/run-browser-tests.sh --probes`
- **THEN** binary bytes written to `BrowserIndexedDBPort` on the main thread SHALL be readable byte-for-byte via `inject(INDEXED_DB_PORT_KEY)` inside a `PyWorker` procedure with zero console errors
