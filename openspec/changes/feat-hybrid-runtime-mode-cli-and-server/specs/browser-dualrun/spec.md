# Spec Delta

## MODIFIED Requirements

### Requirement: Dual-run invocation and artifact contract

The canonical dual-run entry point SHALL be `scripts/run-browser-tests.sh --dual` (accepting an optional `--runtime-mode {pyodide,micropython-worker}` flag that sets `WEBCOMPY_BROWSER_RUNTIME_MODE`, defaulting to `"pyodide"`, alongside `WEBCOMPY_RUN_BROWSER=1` and `WEBCOMPY_RUN_DUAL=1` in the pytest subprocess) and the underlying pytest hook SHALL also accept `WEBCOMPY_RUN_DUAL=1` and `WEBCOMPY_BROWSER_RUNTIME_MODE` set directly. The artifact path SHALL be `artifacts/browser-dualrun.json`, gitignored, written on every dual-run invocation whether buckets are all-pass or not, and SHALL include `"runtime_mode"` (`"pyodide"` or `"micropython-worker"`) alongside `eligible_count`, `buckets`, `cpython_map`, `pyscript_map`, and `duration_ms`. The sweep SHALL execute the harness boot exactly once per session (sequential `run_one` calls).

#### Scenario: Canonical dual-run entry in default pyodide mode
- **WHEN** `scripts/run-browser-tests.sh --dual` is invoked without `--runtime-mode`
- **THEN** the pytest subprocess SHALL receive `WEBCOMPY_RUN_DUAL=1` and `WEBCOMPY_RUN_BROWSER=1`
- **AND** the harness SHALL execute the eligible subset in `pyodide` mode and write `artifacts/browser-dualrun.json` with `"runtime_mode": "pyodide"`

#### Scenario: Dual-run sweep executes under micropython-worker hybrid runtime mode
- **WHEN** `scripts/run-browser-tests.sh --dual --runtime-mode micropython-worker` is invoked
- **THEN** the harness SHALL boot `/testharness` in `micropython-worker` mode, execute the eligible subset inside the Pyodide App Worker backed by live MicroPython DOM rendering, and write `artifacts/browser-dualrun.json` with `"runtime_mode": "micropython-worker"`

#### Scenario: Artifact written even when divergences exist
- **WHEN** the dual-run sweep finds `PyScript-only-fail` entries in either runtime mode
- **THEN** `artifacts/browser-dualrun.json` SHALL still be written with `"runtime_mode"` and the full `cpython_map` and `pyscript_map` present
