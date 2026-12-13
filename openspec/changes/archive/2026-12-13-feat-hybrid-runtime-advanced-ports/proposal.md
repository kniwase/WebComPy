# Proposal: Advanced Browser Ports, UI Lifecycle Parity, and Local-First Transport Hooks for Hybrid Worker Mode

## Why

Changes 1 through 5 deliver the end-to-end `micropython-worker` runtime foundation: live-client environment predicates, worker DI and P2P `MessageChannel` brokering, the core UI IR / JSONL v1 DOM and History protocol (`RemoteDOMPort`, `RemoteHistoryPort`, `WorkerAppRenderContext`), the MicroPython main-thread renderer (`webcompy._mpy_renderer`), and CLI / ASGI / SSG / Playwright dual-run integration.

However, real-world WebComPy applications (including the repository's own `docs_app` and upcoming Track 2 Local-First applications) depend on stateful browser ports and DOM-coupled lifecycle features that currently assume synchronous main-thread `window` / `document` access:

1. **Web Storage (`use_local_storage`, `use_session_storage`, and `PrePaintStyle`) bypasses the Port layer**: `webcompy/storage/_composable.py` and `webcompy/app/styles.py` import `pyscript.context.window.localStorage` / `sessionStorage` directly, preventing storage-backed signals, cross-tab `sync_tabs=True` updates, and `PrePaintStyle(storage="local_storage" | "session_storage")` from working inside the Pyodide App Worker or in browserless `webcompy_testing` harnesses.
2. **Cookies, Media Queries, Theme, I18n, Host Timers, and Clipboard**: `WorkerAppRenderContext` needs 0 ms synchronous initial reads and live write-back/change synchronization for `CookiePort` (`ThemeManager`, `I18nManager`, cookie-backed `PrePaintStyle`), `MediaQueryPort` (`prefers-color-scheme: dark`, `prefers-reduced-motion: reduce`), `HostPort` (worker-local timers, `"__win__"` event listeners, and a main-thread `navigator.clipboard.writeText` bridge for `CodeBlock(copyable=True)`), and `BrowserResourcePort` (`load_text`, `load_bytes`, and `RouterLink` `preload()`).
3. **DOM-Coupled UI Features (`ScrollRestoration`, `Transition`, `Teleport`, Named Custom Elements, and `DomNodeRef` measurement)**:
   - `BrowserScrollManager` reads `window.scrollX`/`scrollY`, `documentElement.scrollHeight`, and `window.innerHeight` directly on the main thread.
   - `TransitionElement` resolves CSS durations and `display: contents`/`none` warnings via `getComputedStyle(el)` and listens for `transitionend`/`animationend`.
   - `Teleport(to="body")` and outside-app targets require body-level Plan Beta snapshots that expose SSR `<!--wc-teleport-block:...-->` markers without disturbing `<script type="mpy">` or `#wc-manifest`.
   - Named `@define_component("my-card")` custom elements require strict-CSP-safe Light DOM registration before hydration plus `on_mounted`, `on_unmounted`, and `observed_attributes` synchronization across the Worker boundary.
   - `DomNodeRef` callers need an async layout-measurement API (`await ref.get_bounding_client_rect()`) alongside fire-and-forget imperative calls (`focus`, `blur`, `click`, `scrollIntoView`).
4. **Track 2 Local-First File & Download Transport Hooks**: In `micropython-worker` mode, `<input type="file">` `change` events and drag-and-drop `drop` events fire on the MicroPython main thread, whereas binary parsing (`PyMuPDF`, `openpyxl`, `Pillow`, `polars`, DuckDB/SQLite ingestion) runs in the Pyodide App Worker or Compute Workers. Passing raw JS `File` handles via structured clone and `ArrayBuffer` downloads via transferable postMessage avoids materializing multi-megabyte byte buffers inside the MicroPython heap.

## What Changes

- **Introduce `StoragePort` (`STORAGE_PORT_KEY`) across all environments**:
  - Add `StoragePort` ABC (`webcompy/ports/_storage.py`) and `STORAGE_PORT_KEY` (`webcompy/ports/_keys.py`) covering `get_item`, `set_item`, `remove_item`, and `subscribe_storage` for `"local"` and `"session"` areas.
  - Implement `BrowserStoragePort`, `RemoteStoragePort` (seeded from `boot_app` snapshots with write-back and cross-tab `storage_ev` dispatch), `ServerStoragePort` (`noop=True`), and `FakeStoragePort` (`webcompy_testing`).
  - Refactor `use_local_storage`, `use_session_storage`, and `PrePaintStyle` (`app/styles.py`) to resolve `STORAGE_PORT_KEY` via DI.
- **Implement `RemoteCookiePort`, `RemoteMediaQueryPort`, `RemoteHostPort`, and worker-enabled `BrowserResourcePort`**:
  - Seed `RemoteCookiePort` from `boot_app["cookie"]` for 0 ms synchronous reads (`ThemeManager`, `I18nManager`, `PrePaintStyle`) with RFC 6265 serialization and `cookie_set` main-thread write-back.
  - Seed `RemoteMediaQueryPort` from `boot_app["media"]` with live `media_ev` updates from main-thread `MediaQueryList` `"change"` listeners.
  - Implement `RemoteHostPort` with worker-native asyncio timers, `"__win__"` window listeners, and a main-thread `clipboard_write` / `clipboard_ack` bridge backing `navigator.clipboard.writeText` (enabling `CodeBlock(copyable=True)`).
  - Enable `BrowserResourcePort` under `is_live_client()` and provision it in `WorkerAppRenderContext` using `<head>` snapshot `meta[name="webcompy-resource-version"]` and hydration `RESOURCE_DATA_KEY`.
- **Deliver Full UI Parity for Scroll Restoration, `Transition`, `Teleport`, Custom Elements, and `DomNodeRef`**:
  - Add `RemoteScrollManager` (`webcompy/router/_scroll.py`) pairing passive main-thread scroll tracking (`scroll_pos` on navigation/popstate) with async-swap-aware `["scroll_to", x, y, attempts, nav_seq]` bounded retries executed natively in `_mpy_renderer`.
  - Add `RemoteTransitionPort` (`raf2` double-`requestAnimationFrame` synchronization and async `q_style` computed-style inspection after flushing `-active`/`-to` classes) and extend `TransitionPort` / `TransitionElement` with non-breaking `resolve_computed_style()` support.
  - Extend `_mpy_renderer` Plan Beta snapshots to include body-level outside-app nodes and SSR `<!--wc-teleport-block:...-->` ranges while marking `<script>` and `<template>` host tags inert so `Teleport` hydrates and mounts cleanly without disturbing runtime scripts.
  - Add `RemoteCustomElementPort` (`ce_def`, `ce_bind`, `ce_unbind`, `ce_ev`, pre-boot registry conflict checks, and strict-CSP non-`eval` Light DOM class factory with microtask move coalescing).
  - Add `await ref.get_bounding_client_rect()` on `DomNodeRef` backed by `DOMPort.query_bounding_client_rect()` (`q_rect` / `q_rect_res` in hybrid mode).
- **Add Local-First Binary File & Download Transport Hooks**:
  - Forward structured-cloned JS `File` objects on `change`/`drop` `ev` payloads (`event.files`) and `event.has_files` on drag events without reading file bytes in MicroPython, and handle transferable `download` (`ArrayBuffer` -> `Blob` -> `<a download>` + 60s delayed `URL.revokeObjectURL`) on the main thread.

## Capabilities

### New Capabilities

_(None — extends existing framework capabilities plus `remote-dom-protocol` and `micropython-renderer` introduced in Changes 3 and 4.)_

### Modified Capabilities

- `port-abstraction`: Add `StoragePort` ABC and `DOMPort.query_bounding_client_rect()`.
- `port-provisioning`: Add `STORAGE_PORT_KEY` across all `RenderContext` implementations and provision all advanced remote ports in `WorkerAppRenderContext`.
- `composables`: Route `use_local_storage` (including `sync_tabs=True`) and `use_session_storage` through `StoragePort` so they work identically in `pyscript`, `micropython-worker`, and `webcompy_testing`.
- `app-styles`: Route `PrePaintStyle` client storage reads/writes through `StoragePort` and verify zero-mismatch post-hydration reconciliation in `micropython-worker` mode.
- `resource-port`: Support `BrowserResourcePort` in `WorkerAppRenderContext` (`is_live_client()`) for payload decoding, versioned fetches, and `preload()`.
- `scroll-restoration`: Support manual history scroll restoration and async-swap-aware bounded retry in `micropython-worker` mode via `RemoteScrollManager`.
- `transition`: Support Vue-compatible enter/leave CSS transitions, computed-style multi-layer duration/count resolution, `display: contents`/`none` warnings, and `prefers-reduced-motion` in `micropython-worker` mode.
- `teleport`: Snapshot body-level Teleport targets and SSR `wc-teleport-block` markers in hybrid mode while preserving inert host `<script>`/`<template>` nodes.
- `custom-element-components`: Register Light DOM custom elements prior to hydration and bridge `on_mounted`, `on_unmounted`, and `observed_attributes` in `micropython-worker` mode without `eval()`.
- `theme-system`: Guarantee zero-mismatch theme cookie initialization, `Theme.SYSTEM` `prefers_dark()` toggling, and static-export pre-paint `<style>` reconciliation in `micropython-worker` mode.
- `elements`: Extend `DomNodeRef` with `async get_bounding_client_rect()` while keeping imperative `focus`/`blur`/`click`/`scrollIntoView` operations working across both browser runtime modes.
- `remote-dom-protocol`: Extend UI IR / JSONL v1 and control envelopes with storage, cookie, media-query, scroll, transition/raf2, custom-element, rect/style query, clipboard, file-handle, and transferable download messages.
- `micropython-renderer`: Implement main-thread handlers for storage/cookie/media synchronization, native bounded scroll-to retry, `raf2` + `getComputedStyle`/`getBoundingClientRect` queries, non-`eval` custom-element lifecycle hooks, clipboard writes, structured-clone `File` forwarding, and `Blob` download triggers.

## Known Issues Addressed

- **Direct `window.localStorage` / `sessionStorage` coupling**: Eliminates direct `pyscript.context.window` imports in `webcompy/storage/_composable.py` and `webcompy/app/styles.py`, closing both the hybrid-worker gap and the browserless unit-testing gap for storage composables.
- **`CodeBlock(copyable=True)` silent no-op in Web Workers**: `WorkerNavigator` lacks `navigator.clipboard`; bridging `clipboard.writeText` over `RemoteHostPort` keeps copy buttons working across `docs_app` and user apps under `micropython-worker` mode while preserving transient user activation on the main thread.
- **Multi-RTT scroll clamping race**: Executing the 3-attempt `scrollHeight`/`innerHeight` clamping loop directly on the MicroPython main thread avoids asynchronous layout-measurement races between the Worker and main thread.
- **Strict-CSP incompatibility of dynamic ES6 `class extends HTMLElement` via `eval()`**: `window.__wcp_js_gate.defineCustomElement` constructs ES6 custom-element constructors inside the static pre-installed gate script (`Reflect.construct(HTMLElement, [], new.target)`), requiring zero `'unsafe-eval'`.
- **MicroPython heap exhaustion on large file uploads/downloads**: Forwarding JS `File` references via structured clone and download payloads via transferable `ArrayBuffer` keeps MicroPython memory flat (`O(1)`) even for 100 MB+ Local-First files.

## Non-goals

- Implementing the public high-level `FilePort`, `DownloadPort`, `use_file_drop()`, or OPFS/IndexedDB storage adapters (delivered in Track 2 Local-First Changes on top of the low-level `event.files` / `download` transport hooks introduced here).
- Arbitrary synchronous cross-thread DOM property reflection (`offsetWidth`, synchronous `getBoundingClientRect()`) without `SharedArrayBuffer` / `Atomics.wait` (which would require mandatory `COOP`/`COEP` headers; async `await ref.get_bounding_client_rect()` works on all hosting targets including GitHub Pages).
- Shadow DOM encapsulation for named components (WebComPy named components remain Light DOM custom elements).

## Impact

- **`packages/webcompy`**:
  - `ports/_storage.py` (new), `ports/_keys.py`, `ports/__init__.py`, `ports/_dom.py`, `ports/_transition.py`
  - `ports/_browser/_storage.py` (new), `ports/_browser/_dom.py`, `ports/_browser/_resource.py`
  - `ports/_remote/{_storage,_cookie,_media_query,_host,_transition,_custom_element}.py` (new) and updates to `ports/_remote/{_protocol,_dom,_context}.py`
  - `_mpy_renderer/{_boot,_patch,_events,_bridge,_js_gate}.py`
  - `storage/_composable.py`, `app/styles.py`, `app/_render_context.py`, `router/_scroll.py`, `elements/types/{_transition,_teleport,_refference}.py`
- **`packages/webcompy-server`**:
  - `ports/_storage.py` (`ServerStoragePort`, `noop=True`) and `ServerRenderContext._register_ports()`
- **`packages/webcompy-testing`**:
  - `FakeStoragePort` and updates to fake `DOMPort` / `RenderContext` provisioning
- **Dual-run E2E parity**: Unlocks full dual-run Playwright verification (`pyscript` vs `micropython-worker`) for `ThemeManager`, `I18nManager`, `PrePaintStyle`, `use_local_storage(sync_tabs=True)`, `Transition`, `Teleport`, `ScrollRestoration`, named custom elements, `CodeBlock(copyable=True)`, and `DomNodeRef.get_bounding_client_rect()`.
