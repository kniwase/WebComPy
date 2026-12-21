# Delta Specification: micropython-renderer

## REMOVED Requirements

### Requirement: MicroPython main-thread renderer shall conform to the MicroPython v1.28 language and FFI subset
**Reason**: The hybrid runtime architecture and MicroPython main-thread renderer (`webcompy._mpy_renderer`) are retired in favor of direct main-thread Pyodide execution with a minimal TypeScript host runtime.
**Migration**: Remove `runtime_mode="micropython-worker"` from `webcompy_config.py` and use the default Pyodide main-thread runtime.

### Requirement: Approach 1A JS-boundary gate shall trap JavaScript exceptions without corrupting the MicroPython VM
**Reason**: The MicroPython VM JS-boundary gate (`_WCP_JS_GATE_SCRIPT`) is retired along with the MicroPython main-thread renderer.
**Migration**: Execute browser FFI directly from main-thread Pyodide.

### Requirement: DOM security gatekeeper shall block dangerous tags, inline handlers, and script URIs
**Reason**: The MicroPython Remote DOM security gatekeeper is retired because UI rendering executes directly on the main thread via `BrowserDOMPort`.
**Migration**: Rely on existing WebComPy template escaping and Strict CSP introduced in Change 3.

### Requirement: Phase 1 runtime shall snapshot SSR DOM, run declarative local UI, and replay early events into Phase 2
**Reason**: Hybrid MicroPython Phase 1 snapshot/replay coordination is retired.
**Migration**: Rely on standard main-thread SSR hydration and the TypeScript pre-paint runner introduced in Change 2.

### Requirement: MicroPython main-thread broker shall establish P2P MessageChannels for wc_peer requests
**Reason**: Main-thread MicroPython P2P brokering is retired; `BrowserWorkerPort` already provides generic `controlPort` / `wc_peer_*` relaying for background compute and data workers.
**Migration**: Use `BrowserWorkerPort` directly on the main thread.

### Requirement: MicroPython renderer shall execute advanced browser port hooks, non-eval custom elements, and zero-copy File/Download bridges
**Reason**: Hybrid-specific MicroPython port hooks and bridges are retired.
**Migration**: Use native main-thread browser ports (`ports/_browser/`), including the eval-free host `defineCustomElement` bridge introduced in Changes 2 and 3.

### Requirement: MicroPython snapshot initialization and subtree cleanup shall stay O(1) across large SSR DOMs
**Reason**: The MicroPython DOM snapshot map is retired along with `_mpy_renderer/`.
**Migration**: Use direct main-thread `BrowserDOMPort` hydration.

### Requirement: Pre-hydration worker startup failure shall surface an accessible reload UI immediately
**Reason**: The MicroPython loading controller (`_mpy_renderer/_loading.py`) is retired and superseded by the TypeScript `LoadingController` in Change 2.
**Migration**: Preserve `[data-wc-substatus]` `aria-hidden` removal and `[data-wc-reload]` behavior in the TypeScript `LoadingController` (Change 2).
