# Delta Specification: browser-dualrun

## REMOVED Requirements

### Requirement: Dual-run invocation and artifact contract
**Reason**: Superseded to remove retired `micropython-worker` / Remote DOM runtime requirements and scenarios.
**Migration**: Follow the replacement requirement targeting the single main-thread Pyodide runtime.

## ADDED Requirements

### Requirement: Dual-run invocation and artifact contract for Pyodide

The canonical dual-run entry point SHALL be `scripts/run-browser-tests.sh --dual` (setting `WEBCOMPY_RUN_BROWSER=1` and `WEBCOMPY_RUN_DUAL=1` in the pytest subprocess) and the underlying pytest hook SHALL also accept `WEBCOMPY_RUN_DUAL=1` set directly. The artifact path SHALL be `artifacts/browser-dualrun.json`, gitignored, written on every dual-run invocation whether buckets are all-pass or not, and SHALL include `eligible_count`, `buckets`, `cpython_map`, `pyscript_map`, and `duration_ms`. The sweep SHALL execute the harness boot exactly once per session (sequential `run_one` calls).

#### Scenario: Canonical dual-run entry
- **WHEN** `scripts/run-browser-tests.sh --dual` is invoked
- **THEN** the pytest subprocess SHALL receive `WEBCOMPY_RUN_DUAL=1` and `WEBCOMPY_RUN_BROWSER=1`
- **AND** the harness SHALL execute the eligible subset in the Pyodide runtime and write `artifacts/browser-dualrun.json`

#### Scenario: Artifact written even when divergences exist
- **WHEN** the dual-run sweep finds `PyScript-only-fail` entries
- **THEN** `artifacts/browser-dualrun.json` SHALL still be written with the full `cpython_map` and `pyscript_map` present
