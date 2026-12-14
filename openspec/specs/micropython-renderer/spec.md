# MicroPython Main-Thread Renderer

## Purpose

The MicroPython main-thread renderer (`webcompy._mpy_renderer`) drives the experimental `runtime_mode="micropython-worker"` topology: it manages the browser DOM, Phase 1 pre-hydration interactivity, loading-screen lifecycle, and worker `MessageChannel` brokering on a lightweight `<script type="mpy">` (`MicroPython v1.28+`) main thread while keeping all user components, routing, reactive signals, and application state isolated inside a Pyodide App Worker. Every boundary call executes inside an explicit JavaScript `try/catch` gate so DOM errors raise clean Python exceptions without corrupting the MicroPython WASM stack, and every inbound JSONL patch passes through a pure-Python DOM security gatekeeper.

## Requirements

### Requirement: MicroPython main-thread renderer shall conform to the MicroPython v1.28 language and FFI subset

`webcompy._mpy_renderer` SHALL execute on PyScript MicroPython (`type="mpy"`, MicroPython `v1.28+`) with zero user-application code imported on the main thread. Modules in `webcompy._mpy_renderer` SHALL NOT import `__future__`, `typing`, `dataclasses`, `contextvars`, `contextlib`, `enum`, `uuid`, `urllib`, `importlib`, or `re`, SHALL NOT use `match`/`case`, PEP 695 type parameter syntax, `asyncio.wait_for`, `asyncio.Queue`, `asyncio.get_running_loop`, `len()` on JavaScript proxy collections, keyword arguments on `ffi.to_js()`, or insertion-order-dependent `dict` iteration, and SHALL test JavaScript nullish values exclusively via `v is None or v is js.undefined` rather than Python truthiness.

#### Scenario: Static AST gate enforces MicroPython subset compatibility
- **WHEN** the repository test suite inspects all Python modules under `packages/webcompy/src/webcompy/_mpy_renderer/`
- **THEN** zero forbidden imports, syntax constructs, or unsupported `asyncio` APIs SHALL be present
- **AND** all modules SHALL pass `ruff`, `pyright`, and docstring validation without importing browser globals at CPython module import time

### Requirement: Approach 1A JS-boundary gate shall trap JavaScript exceptions without corrupting the MicroPython VM

All DOM, `History`, `MessagePort`, and `PyWorker` calls inside `webcompy._mpy_renderer` SHALL execute through an explicit JavaScript `try`/`catch` boundary gate (using `window.__wcp_js_gate` when pre-installed for strict-CSP pages without `'unsafe-eval'`, or dynamically constructed `js.Function` wrappers otherwise) that catches JavaScript exceptions before returning across the MicroPython WASM boundary and raises a Python `JsError(name, message)` instance.

#### Scenario: Repeated DOM exceptions are caught as JsError while keeping MicroPython asyncio healthy
- **WHEN** 50 consecutive invalid DOM operations trigger JavaScript exceptions (such as `InvalidCharacterError` or `IndexSizeError`) through the Approach 1A gate in MicroPython
- **THEN** every failure SHALL be caught in Python as `JsError` exposing `.name` and `.message` without `pageerror: Infinity` or WASM NLR corruption
- **AND** subsequent valid DOM patches and `asyncio` tasks SHALL continue executing normally

### Requirement: DOM security gatekeeper shall block dangerous tags, inline handlers, and script URIs

Before applying any UI IR / JSONL v1 instruction to the live DOM, `webcompy._mpy_renderer` SHALL validate the instruction against the DOM Security Gatekeeper:
1. `cr` SHALL reject `<script>`, `<object>`, `<embed>`, `<applet>`, and `<base>` tags (case-insensitive).
2. `at` SHALL reject any attribute name starting with `on` (case-insensitive), `srcdoc`, and `http-equiv`, and SHALL reject `javascript:`, `vbscript:`, and `data:text/html` URI values (case-insensitive after stripping ASCII whitespace and control characters `<= 0x20`) on URI-bearing attributes (`href`, `src`, `xlink:href`, `action`, `formaction`, `poster`, `data`, `background`).
3. `pr` SHALL allow only `value`, `checked`, `disabled`, `selected`, `indeterminate`, and `selectedIndex` (never `innerHTML`, `outerHTML`, or `on*`), `call` SHALL allow only `focus`, `blur`, `click`, and `scrollIntoView`, and `nav` SHALL reject `javascript:`, `vbscript:`, and `data:text/html` URLs.
4. Any rejected instruction SHALL be skipped without crashing the batch and SHALL emit a `{"type": "dom_err", "batch_id": ..., "op_index": ..., "op": ..., "name": "SecurityError", "message": ...}` report to the App Worker.

#### Scenario: Security gate blocks XSS vectors and reports SecurityError via dom_err while applying valid sibling ops
- **WHEN** a JSONL patch batch contains `["cr", "w1", "script"]`, `["at", "s1", "onclick", "alert(1)"]`, `["at", "s1", "href", "  java\tscript:alert(1)"]`, `["pr", "s1", "innerHTML", "<img onerror=alert(1)>"]`, followed by a valid `["tx", "s1", "Safe text"]`
- **THEN** all four unsafe instructions SHALL be blocked without mutating the DOM and SHALL each emit a `SecurityError` `dom_err` message to the App Worker
- **AND** the trailing valid `["tx", "s1", "Safe text"]` instruction SHALL still apply to `s1`

### Requirement: Phase 1 runtime shall snapshot SSR DOM, run declarative local UI, and replay early events into Phase 2

On startup, `webcompy._mpy_renderer` SHALL build the Plan Beta snapshot of the mount container and `<head>` (preserving `data-wc-id` or assigning `"s<int>"` IDs), execute declarative `wc-manifest` `mode="local"` state bindings immediately before the Pyodide App Worker finishes booting, and queue `mode="replay"` user interactions occurring prior to Phase 2 hydration. Once the App Worker completes hydration (`{"type": "hydrated"}`), `webcompy._mpy_renderer` SHALL detach temporary Phase 1 listeners and replay queued interactions in arrival order onto the hydrated Phase 2 listeners without state rollback.

#### Scenario: Pre-boot local toggle and queued clicks hand off seamlessly to Phase 2
- **WHEN** a user triggers a `wc-manifest` `local` toggle and clicks a `replay`-configured button twice while the Pyodide App Worker is still booting
- **THEN** the `local` toggle attribute/state SHALL update immediately in Phase 1
- **AND** `boot_app` SHALL pass the updated `local_states` to the App Worker, and upon receiving `hydrated`, both queued clicks SHALL replay in order onto the App Worker's hydrated click handler

### Requirement: MicroPython main-thread broker shall establish P2P MessageChannels for wc_peer requests

`webcompy._mpy_renderer` SHALL implement the `wc_peer_request` / `wc_peer_attach` / `wc_peer_ready` / `wc_peer_error` / `wc_peer_release` broker protocol for both the Pyodide App Worker (`BrokeredWorkerPort`) and spawned Compute Workers (`inject_worker_peer`). It SHALL resolve omitted script URLs from `<meta name="webcompy-workers">`, merge `v0.0.17` 3-layer worker configurations (`script[type="py"][config]` `{}` fallback, `<meta name="webcompy-worker-configs">`, and request `config` respecting `inherit_config`), share ref-counted `PyWorker` instances for `shared=True`, track and terminate dedicated `lease_id` `PyWorker`s on `wc_peer_release` or caller teardown, and transfer `MessageChannel` endpoints directly between peers so post-handshake RPC frames and `ArrayBuffer` transferables bypass MicroPython completely.

#### Scenario: App Worker and Compute Worker share a Single-Writer PyWorker with zero MicroPython RPC relay
- **WHEN** the Pyodide App Worker and a sibling Compute Worker both send `wc_peer_request` (`shared=True`) targeting `"local-db"`
- **THEN** the MicroPython broker SHALL spawn `"local-db"` once, transfer dedicated `MessageChannel` ports connecting each caller directly to `"local-db"`, and process `0` `wc_rpc` payload frames on the MicroPython main thread after handshake

### Requirement: MicroPython renderer shall execute advanced browser port hooks, non-eval custom elements, and zero-copy File/Download bridges

`webcompy._mpy_renderer` SHALL execute all advanced browser port and UI lifecycle operations through the Approach 1A JavaScript `try`/`catch` boundary gate while remaining strictly within the MicroPython `v1.28+` subset:
1. Capture `cookie`, `local_storage`, `session_storage` (degrading cleanly to `{}` on `SecurityError`), `media` (`prefers-color-scheme: dark`, `prefers-reduced-motion: reduce`), `defined_custom_elements`, `scroll`, `location` (including `origin`, `href`, `pathname`, `search`, and `hash` for worker `blob:` base resolution), and body-level Plan Beta snapshots (marking `<script>` and `<template>` nodes `inert: true` and rejecting any mutation, call, or listener targeting inert nodes) in `boot_app`.
2. Apply `ck`, `st_set`, `st_rm`, `storage_listen` (`storage_ev`), `media_ev`, `scroll_mode`, `scroll_to` (immediate top reset for `y <= 0` with a 0 ms post-layout guard, and bounded 16 ms-spaced macro-task height-clamped retry up to `max_attempts`, superseded by newer `nav_seq`), `raf2` (double `requestAnimationFrame`), `q_style` (`getComputedStyle`), `q_rect` (`getBoundingClientRect`), `clipboard_write` (`navigator.clipboard.writeText`), and optional `svg`/`math` element namespaces on `cr` via `document.createElementNS` while still enforcing `BLOCKED_TAGS`.
3. Treat JavaScript `null`/`undefined` and MicroPython `JsNull`/`jsnull` sentinels uniformly as nullish (`window.__wcp_js_gate.isNullish` / `is_js_nullish`), surface `worker_error` messages to `console.error`, register Light DOM custom elements via `window.__wcp_js_gate.defineCustomElement` using `Reflect.construct(HTMLElement, [], new.target)` without `eval()` or `new Function()`, and coalesce same-turn disconnect/reconnect pairs in a microtask before sending `ce_ev`.
4. Forward structured-cloned JS `File` objects on `change`/`drop` events without reading file bytes into the MicroPython heap, and execute `download` messages by constructing a `Blob` from the transferred `ArrayBuffer`, clicking an `<a download>` element, and revoking the object URL after 60 seconds.

#### Scenario: Non-eval custom element factory and File/Download bridging keep WebComPy gate CSP-clean and MicroPython memory flat
- **WHEN** `_mpy_renderer` registers `<my-card>` through `window.__wcp_js_gate.defineCustomElement` without `eval()`/`new Function()` in WebComPy's gate script, forwards a 50 MB `File` from `<input type="file">`, and triggers a transferred `ArrayBuffer` download
- **THEN** `<my-card>` SHALL upgrade without `eval()`/`new Function()`, the `File` handle SHALL reach the App Worker without allocating file bytes in MicroPython, and the browser download SHALL trigger cleanly via `Blob` URL with delayed revocation

### Requirement: MicroPython snapshot initialization and subtree cleanup shall stay O(1) across large SSR DOMs

When `window.__wcp_js_gate.snapshotDom` is available, `build_plan_beta_snapshot()` SHALL consume native JS-backed maps (`node_map`, `parent_of`, `children_ids`, `inert_ids`) lazily via O(1) on-demand lookup rather than eagerly running `json.loads()` or O(N) Python FFI loops over every DOM node on startup. When `PatchApplier` removes a subtree on SPA navigation, it SHALL discard removed node IDs without crossing the FFI boundary to read unused values and SHALL clear the backing JS property so detached SSR DOM nodes can be garbage-collected.

#### Scenario: Large SSR page boots without full-DOM JSON parsing and releases detached nodes on navigation
- **WHEN** `build_plan_beta_snapshot()` initializes on a 20,000+ node SSR page backed by `window.__wcp_js_gate.snapshotDom` and `PatchApplier` subsequently removes a subtree
- **THEN** initialization SHALL execute zero `json.loads()` calls on snapshot maps and complete without a multi-second main-thread Long Task
- **AND** subtree cleanup SHALL clear removed entries in the JS backing map without reading discarded values across FFI

### Requirement: Pre-hydration worker startup failure shall surface an accessible reload UI immediately

If connecting to the App Worker fails or `worker_error` arrives before initial hydration completes, `boot_hybrid_main()` SHALL immediately invoke `LoadingController.show_error(...)` instead of hanging indefinitely or waiting for `timeout_seconds`. `LoadingController.show_error()` SHALL cancel trickle/watchdog tasks, reveal `[data-wc-timeout]`, keep `[data-wc-reload]` clickable across `dispose()`, and remove `aria-hidden` from `[data-wc-substatus]` whenever an error message is displayed so assistive technologies announce the failure.

#### Scenario: App Worker HTTP 500 surfaces visible reload button and accessible error text
- **WHEN** the App Worker script fails to load (e.g. HTTP 500) before hydration completes
- **THEN** `#webcompy-loading [data-wc-timeout]` and `[data-wc-reload]` SHALL become visible immediately
- **AND** `[data-wc-substatus]` SHALL NOT retain `aria-hidden="true"` when error text is rendered


