# Delta Specification: browser-test-harness

## REMOVED Requirements

### Requirement: Harness server shall support opt-in micropython-worker hybrid runtime execution
**Reason**: The `micropython-worker` hybrid runtime mode and dual-run harness paths are retired in favor of single-runtime main-thread Pyodide testing.
**Migration**: Remove `runtime_mode` overrides and `WEBCOMPY_BROWSER_RUNTIME_MODE=micropython-worker` invocations from tests and CI.
