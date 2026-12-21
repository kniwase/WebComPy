# Delta Specification: browser-probes

## REMOVED Requirements

### Requirement: MicroPython main-thread renderer probe shall verify VM traps, security gate, and hybrid Phase 1-to-2 handoff
**Reason**: The MicroPython main-thread renderer (`webcompy._mpy_renderer`) and hybrid `micropython-worker` runtime mode are removed.
**Migration**: Remove `tests/browser/probes/test_probe_micropython_renderer.py`; keep the remaining Pyodide/worker probes in `tests/browser/probes/`.
