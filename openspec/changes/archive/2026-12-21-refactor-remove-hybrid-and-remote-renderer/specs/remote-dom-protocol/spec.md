# Delta Specification: remote-dom-protocol

## REMOVED Requirements

### Requirement: UI IR and JSONL v1 protocol shall encode DOM mutations without innerHTML
**Reason**: The worker-to-main UI IR / JSONL v1 Remote DOM mutation protocol (`ports/_remote/`) is retired along with `runtime_mode="micropython-worker"`.
**Migration**: Apply DOM mutations directly from main-thread Pyodide via `BrowserDOMPort`.

### Requirement: Plan Beta DOM snapshot loading and UTF-16 splitText shall preserve zero-mismatch hydration
**Reason**: Remote DOM snapshot loading and cross-thread hydration adoption are retired.
**Migration**: Use direct main-thread SSR hydration in `BrowserRenderContext`.

### Requirement: Inbound DOM events, popstate notifications, and dom_err reports shall synchronize shadow state
**Reason**: Forwarding DOM events and `popstate` notifications between MicroPython and a Pyodide App Worker is retired.
**Migration**: Handle DOM events and history state directly in main-thread browser ports.

### Requirement: Extended UI IR and control protocol shall synchronize cookies, storage, media queries, scroll, transitions, custom elements, layout queries, clipboard, and binary transfers
**Reason**: Cross-thread UI IR control synchronization for hybrid worker UI is retired.
**Migration**: Use the main-thread `ports/_browser/` implementations directly.

### Requirement: RemoteDOMNode shall automatically request synchronous host preventDefault on dragover and drop listeners
**Reason**: `RemoteDOMNode` and remote `prevent_keys` forwarding are retired along with `ports/_remote/`.
**Migration**: Call `preventDefault()` directly inside main-thread DOM event listeners.
