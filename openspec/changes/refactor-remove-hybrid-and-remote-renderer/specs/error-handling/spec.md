# Delta Specification: error-handling

## REMOVED Requirements

### Requirement: Main-thread MicroPython DOM and security gate errors shall survive without VM corruption and report dom_err
**Reason**: `webcompy._mpy_renderer`, the Approach 1A JS gate, and the `dom_err` control envelope are removed with the MicroPython renderer.
**Migration**: Standard browser and Python exception propagation via `ErrorBoundary` applies.
