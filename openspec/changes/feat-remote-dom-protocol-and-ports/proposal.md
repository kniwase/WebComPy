# Proposal

## Why

With live-client runtime detection decoupled from `ENVIRONMENT == "pyscript"` (`refactor-live-client-environment-detection`, Change 1) and multi-channel worker DI plus the `wc_peer_*` P2P `MessageChannel` protocol in place (`feat-worker-di-and-peer-channel`, Change 2), the next foundational step for the hybrid MicroPython Main-Thread + Pyodide App Worker architecture is allowing a full `WebComPyApp`—components, Signals, hydration, `<head>` scoped CSS, forms (`:bind`), `Teleport`, `Router` (`RouterLink` / `RouterView` / `popstate`), `ErrorBoundary`, and `use_worker`—to execute inside a dedicated Web Worker (`DedicatedWorkerGlobalScope`) with zero direct `window` or `document` access.

Running `WebComPyApp` inside an App Worker requires:

1. **A compact, closed, `innerHTML`-free UI IR / JSONL protocol (`remote-dom-protocol`)**: Elements, hydration text-run normalization (`Text.splitText` with UTF-16 offsets), attributes, reflected form properties (`value`, `checked`), event listeners (including synchronous main-thread `preventDefault` / `stopPropagation` flags and document/window listeners), imperative node calls (`focus`, `blur`, `click`, `scrollIntoView`), title updates, and history mutations must batch into one microtask-coalesced JSONL frame per turn, while receiving initial Plan Beta DOM snapshots (`#webcompy-app` + `<head>` + `#__webcompy_data__`), DOM events, `popstate`, and structured `dom_err` reports from the main thread.
2. **A shadow-tree `RemoteDOMPort` and companion remote/worker ports**: WebComPy's existing `ElementBase`, `RepeatElement`, `SwitchElement`, `TeleportElement`, `HeadElement`, and hydration `_adopt_node` / `_normalize_hydration_text_runs` paths perform synchronous structural reads (`childNodes`, `parentNode`, `nodeName`, `nodeType`, `getAttribute`, `query_selector`). Maintaining a lightweight in-worker shadow DOM tree lets every read complete synchronously in `0 ms` while buffering mutations into JSONL ops—leaving user components and the core rendering engine unmodified.
3. **Worker-global support for native Web API ports and `wc_peer_*` worker brokering**: `FetchPort`, `WebSocketPort`, and `EventSourcePort` are natively available on `DedicatedWorkerGlobalScope` (`globalThis.fetch`, `WebSocket`, `EventSource`), whereas `BrowserFetchPort`, `BrowserWebSocketPort`, and `BrowserEventSourcePort` currently reject `ENVIRONMENT != "pyscript"` and read `_raw_browser.window`. Meanwhile, `use_worker()` inside the App Worker needs a `BrokeredWorkerPort` speaking Change 2's unified `wc_peer_request` / `wc_peer_ready` / `wc_peer_error` / `wc_peer_release` protocol so App Worker UI components and Compute Workers share Single-Writer workers (`SqliteWorkerConnection`, etc.) and exchange `Transferable` `ArrayBuffer` payloads directly P2P without touching the MicroPython main thread.

## What Changes

- **UI IR / JSONL Protocol v1 & Transport Abstraction (`webcompy.ports._remote._protocol`, `remote-dom-protocol`)**:
  - Define the closed JSONL patch opcode set (`cr`, `ct`, `cc`, `sp`, `ins`, `rm`, `clr`, `at`, `pr`, `tx`, `on`, `off`, `call`, `title`, `nav` — intentionally omitting any `innerHTML` opcode for defense-in-depth XSS containment), reserved target identifiers (`"__head__"`, `"__body__"`, `"__doc__"`, `"__win__"`), Plan Beta snapshot schema (`t` = `1 | 3 | 8`, `id`, `tag`, `attrs`, `text`, `children`), and bidirectional control envelopes (`boot_app`, `patch`, `hydrated`, `ev`, `popstate`, `dom_err`, plus `wc_peer_*`).
  - Provide `RemoteTransport` (Protocol) paired with both a Pyodide worker `MessagePortRemoteTransport` and a pure-Python `InMemoryRemoteTransport` for deterministic browserless CPython unit testing.
- **Shadow-Tree `RemoteDOMPort`, `RemoteHistoryPort`, `RemoteCustomElementPort`, and Worker Core Ports (`webcompy.ports._remote`, `remote-dom-protocol`, `port-abstraction`, `custom-element-components`)**:
  - Implement `RemoteDOMPort`, `RemoteDOMNode`, and `RemoteDOMEvent`:
    - Reconstructs `<head>` and `<body>` (`#webcompy-app` + optional `#__webcompy_data__`) from the `boot_app` Plan Beta snapshot with `__webcompy_prerendered_node__ = True`.
    - Supports full hydration text-node splitting via `RemoteDOMNode.splitText(offset)` using UTF-16 code-unit offsets and emitting `["sp", node_id, new_id, offset]`.
    - Supports CSS selector queries (`#id`, `.class`, `tag`, `[attr]`, `[attr="val"]`, compound selectors, descendant ` ` and child `>` combinators, comma lists) across `<head>` and `<body>` so `ThemeManager`, `HeadElement`, `AppDocumentRoot`, `_load_hydration_payload`, and `Teleport` work unmodified.
    - Tracks reflected form properties (`value`, `checked`, `disabled`, `selected`, `indeterminate`, `selectedIndex`) emitting `["pr", ...]`, imperative methods (`focus`, `blur`, `click`, `scrollIntoView`) emitting `["call", ...]`, element/document/window `on`/`off` listeners with synchronous `preventDefault`/`stopPropagation`/`capture` bitflags and input property capture, and microtask-coalesced `flush()`.
  - Implement `RemoteHistoryPort` (`mode="history" | "hash"`, `base_url` normalization, JSON-serializable state validation, `["nav", "push" | "replace", url, state]` emission, and `apply_popstate` driving `_is_pop_dispatch = True` + `_navigation_callback` + `ScrollManager.on_pop`).
  - Implement `RemoteCustomElementPort` (conflict validation raising `WebComPyComponentException` on incompatible redefinition, shadow-tree `is_document_connected`, and `on_mounted` / `on_unmounted` lifecycle notifications when wrappers connect/disconnect in the shadow tree).
  - Implement `WorkerAsyncSchedulerPort` (honoring `only_render=True` vs `only_render=False` task draining per `async-scheduler`), `WorkerFFIPort` (pure-Python pass-through inside the worker), `WorkerHostPort` (`schedule_macro_task`, window event bridging via `"__win__"`, inert JS global getters), and baseline snapshot-backed/no-op stubs for `CookiePort`, `MediaQueryPort`, `TransitionPort`, and `ResourcePort` (extended with bidirectional sync in Change 6).
- **`BrokeredWorkerPort` Unified on `wc_peer_*` & Worker-Global `FetchPort` / `WebSocketPort` / `EventSourcePort` (`webcompy.ports._remote._worker`, `webcompy.ports._browser`, `web-workers`, `port-abstraction`)**:
  - Implement `BrokeredWorkerPort` and `BrokeredWorkerConnection` (`WORKER_PORT_KEY` in `WorkerAppRenderContext`) using Change 2's `wc_peer_request` / `wc_peer_ready` / `wc_peer_error` / `wc_peer_release` envelopes over `RemoteTransport` so `use_worker()` and `inject_worker_peer()` inside an App Worker attach directly via transferred `MessagePort`s (or `InProcessWorkerPort` in CPython tests) to shared Single-Writer or dedicated Compute Workers.
  - Update `BrowserFetchPort`, `BrowserWebSocketPort`, and `BrowserEventSourcePort` so they resolve Web API globals (`fetch`, `Headers`, `AbortController`, `TextDecoder`, `WebSocket`, `EventSource`) and FFI helpers from either `_raw_browser` (`ENVIRONMENT == "pyscript"`) or worker `js` + `pyodide.ffi` (`IS_EMSCRIPTEN and IS_WORKER`), enabling native network/streaming I/O directly inside the App Worker without main-thread proxying.
- **`WorkerAppRenderContext` & App Worker Entrypoint Helper (`webcompy.app._worker_context`, `render-context-abc`, `port-provisioning`)**:
  - Add `WorkerAppRenderContext(RenderContext)` (`_is_live_client = True`) wiring the remote and worker-native ports, loading SSR hydration transfer state (`HYDRATION_DATA_KEY`, `HYDRATION_SIGNAL_DATA_KEY`, `RESOURCE_DATA_KEY`, hydrated fetch cache), routing inbound `ev`, `popstate`, and `dom_err` messages, and cleaning up listeners, transport bindings, and `_WorkerClientPool` on `dispose()`.
  - Provide `boot_worker_app(app, transport)` / `run_app_worker(app)` helper orchestrating the `wc_init` -> `boot_app` -> hydrate -> `hydrated` lifecycle inside a Pyodide App Worker or CPython `InMemoryRemoteTransport` harness.

## Capabilities

### New Capabilities

- `remote-dom-protocol`: Defines the UI IR / JSONL v1 patch and event protocol, Plan Beta DOM snapshot contract, `RemoteTransport` / `InMemoryRemoteTransport`, shadow-tree `RemoteDOMPort` (`splitText`, reflected properties, selector engine, microtask batching), `RemoteHistoryPort`, and `dom_err` reporting.

### Modified Capabilities

- `port-abstraction`: Add remote UI port implementations under `webcompy.ports._remote` and enable `BrowserFetchPort`, `BrowserWebSocketPort`, and `BrowserEventSourcePort` to execute natively in Pyodide Web Workers (`IS_EMSCRIPTEN and IS_WORKER`) as well as main-thread PyScript.
- `port-provisioning`: Specify `WorkerAppRenderContext._register_ports()` provisioning remote UI ports, `BrokeredWorkerPort`, and lazy worker-native network/markdown/middleware ports in core without importing `webcompy-server`.
- `render-context-abc`: Add `WorkerAppRenderContext(RenderContext)` (`is_live_client == True`) alongside `BrowserRenderContext` and `ServerRenderContext`.
- `custom-element-components`: Specify `RemoteCustomElementPort` conflict detection and shadow-tree connection lifecycle (`on_mounted` / `on_unmounted`) in worker-hosted live-client contexts.
- `web-workers`: Specify `BrokeredWorkerPort` spawning and sharing Compute Workers from inside an App Worker via the unified `wc_peer_*` P2P `MessageChannel` protocol.

## Known Issues Addressed

- **None directly from `openspec/config.yaml` Known Issues**: Unlike `BrowserHistoryPort.__del__` on the main thread, `RemoteHistoryPort` and `WorkerAppRenderContext` register deterministic Python transport callbacks explicitly cleared on `RenderContext.dispose()` without leaking browser `popstate` FFI proxies inside the App Worker. Main-thread `BrowserHistoryPort` cleanup remains unchanged in this change.

## Non-goals

- Implementing the MicroPython (`type="mpy"`) main-thread JSONL patch applier, Approach 1A JS exception gate, DOM security gatekeeper, Phase 1 `wc-manifest` local interactions / Event Replay, or MicroPython worker broker (deferred to Change 4: `feat-micropython-main-thread-renderer`).
- Adding `WebComPyBuildConfig.runtime_mode`, CLI asset bundling, `<script type="mpy">` HTML emission, or dual-mode Playwright E2E harness execution (deferred to Change 5: `feat-hybrid-runtime-mode-cli-and-server`).
- Full bidirectional remote synchronization for `CookiePort` writes, `localStorage`/`sessionStorage` (`StoragePort`), `MediaQueryPort` live change events, `ScrollRestoration`, `TransitionPort` CSS end events, `ResourcePort` prefetch `<link>` injection, `CustomElementPort` external JS `observed_attributes` mutations, or `FilePort`/`DownloadPort` bridges (deferred to Change 6: `feat-hybrid-runtime-advanced-ports`).

## Impact

- **Core Package (`packages/webcompy/src/webcompy/`)**:
  - `ports/_remote/__init__.py`, `_protocol.py`, `_transport.py`, `_selector.py`, `_dom.py`, `_history.py`, `_custom_element.py`, `_host.py`, `_ffi.py`, `_async_scheduler.py`, `_stubs.py`, `_worker.py` (new subpackage)
  - `ports/_browser/_fetch.py`, `ports/_browser/_websocket.py`, `ports/_browser/_event_source.py` (worker global scope compatibility)
  - `app/_worker_context.py` (new `WorkerAppRenderContext`, `boot_worker_app`, `run_app_worker`), `app/__init__.py`
- **Docs App (`docs_app/`)**: Regenerated API reference and search index if public symbols in `webcompy.app` / `webcompy.ports` are exported, plus `llms_preamble.md` verification.
- **Tests (`tests/`)**: Comprehensive browserless CPython unit & integration suites (`tests/test_remote_dom_protocol.py`, `tests/test_remote_ports.py`, `tests/test_worker_app_render_context.py`) exercising SSR -> Plan Beta snapshot hydration (`0` mismatches, multi-text `splitText`, `<head>` scoped CSS & theme parity, `#__webcompy_data__` signal/async transfer), `Signal`/`Computed`, `:bind` form inputs, `RepeatElement` keyed add/remove/reorder, `Teleport`, `Modal` Escape/outside-click document listeners, `RouterLink` + `popstate`, `dom_err` routing, and `use_worker` via `BrokeredWorkerPort` + `InProcessWorkerPort`.
