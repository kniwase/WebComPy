# Design: Advanced Browser Ports, UI Lifecycle Parity, and Local-First Transport Hooks

## Context

After Change 5 (`feat-hybrid-runtime-mode-cli-and-server`), applications configured with `AppRuntimeConfig(mode="micropython-worker")` boot a MicroPython `v1.28+` renderer on the browser main thread and execute user application Python inside a Dedicated Pyodide Web Worker (`WorkerAppRenderContext`). Core DOM tree rendering, SSR hydration, event delegation, `HistoryPort` routing, `FetchPort` / `WebSocketPort` / `EventSourcePort` networking, and P2P `MessageChannel` worker brokering are operational.

To reach complete behavioral parity with `"pyscript"` main-thread mode—so existing WebComPy applications and `docs_app` can switch to `mode="micropython-worker"` via configuration alone without component rewrites—we must bridge the remaining stateful browser APIs and layout/animation-coupled UI lifecycles across the main-thread ↔ App Worker boundary while keeping synchronous component setup latency at `0 ms` and maintaining strict-CSP and COOP/COEP-free compatibility.

## Goals / Non-Goals

**Goals:**
- Introduce `StoragePort` (`STORAGE_PORT_KEY`) as a first-class port abstraction so `use_local_storage` (including `sync_tabs=True`), `use_session_storage`, and `PrePaintStyle` operate identically across `BrowserRenderContext`, `WorkerAppRenderContext`, `ServerRenderContext`, and browserless `webcompy_testing`.
- Provide 0 ms synchronous reads in `WorkerAppRenderContext` for cookies (`RemoteCookiePort`), Web Storage (`RemoteStoragePort`), and media queries (`RemoteMediaQueryPort`) via initial `boot_app` state snapshots plus asynchronous write-back and live event push (`storage_ev`, `media_ev`).
- Guarantee zero hydration mismatches on SSR and statically exported SSG pages for `ThemeManager`, `I18nManager`, and `PrePaintStyle` under `micropython-worker` mode.
- Deliver full fidelity for `ScrollRestoration` (`RemoteScrollManager`), `Transition` (`RemoteTransitionPort` with computed-style multi-layer resolution and `display: contents`/`none` diagnostics), `Teleport` (body-level Plan Beta snapshots with inert host script preservation), named custom elements (`RemoteCustomElementPort` without `eval()`), `CodeBlock` clipboard copy (`RemoteHostPort` clipboard bridge), `BrowserResourcePort` in-worker loading/preloading, and `await DomNodeRef.get_bounding_client_rect()`.
- Wire zero-MicroPython-copy JS `File` handle forwarding on `change`/`drop` events and transferable `ArrayBuffer` main-thread `Blob` downloads so Track 2 Local-First `FilePort` and `DownloadPort` build cleanly without touching `_mpy_renderer` internals.

**Non-Goals:**
- Requiring `Cross-Origin-Opener-Policy` / `Cross-Origin-Embedder-Policy` (`SharedArrayBuffer` + `Atomics.wait`) for synchronous cross-thread layout queries.
- Exposing user-facing `FilePort` or `DownloadPort` classes in this Change (deferred to Track 2).

## Decisions

### Decision 1: Seeded Mirror Architecture for `RemoteCookiePort`, `RemoteStoragePort`, and `RemoteMediaQueryPort`

**Choice**: Component setup functions, `ThemeManager`, `I18nManager`, `use_local_storage`, `use_session_storage`, and `PrePaintStyle` read cookies, Web Storage, and media preferences synchronously during initial render and hydration. Rather than blocking the Worker or converting synchronous APIs to `async`, `_mpy_renderer` captures an atomic Phase 1 snapshot in `boot_app`:

```json
{
  "type": "boot_app",
  "cookie": "webcompy-theme=dark; locale=ja",
  "local_storage": {"theme": "\"dark\"", "ui-density": "\"compact\""},
  "session_storage": {"draft": "\"hello\""},
  "media": {"prefers_dark": true, "prefers_reduced_motion": false},
  "defined_custom_elements": {"my-card": ["theme-color"]},
  "scroll": [0, 0]
}
```

- **`StoragePort` (`webcompy/ports/_storage.py`)**:
  ```python
  StorageArea = Literal["local", "session"]

  class StoragePort(ABC):
      noop: bool = False

      @abstractmethod
      def get_item(self, area: StorageArea, key: str) -> str | None: ...

      @abstractmethod
      def set_item(self, area: StorageArea, key: str, value: str) -> None: ...

      @abstractmethod
      def remove_item(self, area: StorageArea, key: str) -> None: ...

      @abstractmethod
      def subscribe_storage(
          self,
          key: str,
          callback: Callable[[str | None], None],
      ) -> Callable[[], None]: ...
  ```
  - If `localStorage` or `sessionStorage` access throws `SecurityError` on the main thread (strict privacy mode / sandboxed iframe), `_mpy_renderer` catches `JsError` via the Approach 1A gate, sends `{}` for that area with `"storage_unavailable": true`, and logs a non-fatal warning on write attempts—matching the graceful degradation contract of `composables/spec.md`.
  - On `set_item` / `remove_item`, `RemoteStoragePort` mutates its in-worker dictionary immediately (so subsequent synchronous reads in the same tick see the new value) and emits `["st_set", area, key, value]` or `["st_rm", area, key]` in the active JSONL batch (or immediate control message if outside a batch).
  - When the first `subscribe_storage(key, cb)` subscription is registered on `RemoteStoragePort`, it emits `{"type": "storage_listen", "enabled": true}` so `_mpy_renderer` attaches a single shared `window.addEventListener("storage", ...)` proxy on the main thread. Cross-tab mutations arrive as `{"type": "storage_ev", "key": str | None, "new_value": str | None}`, updating the worker mirror and firing subscribers (`key is None` indicates `localStorage.clear()`, resetting all subscribed keys to their defaults without writing back).
- **`RemoteCookiePort`**:
  - Parses `boot_app["cookie"]` into an in-worker `dict[str, str]`.
  - `set()` validates attributes identically to `BrowserCookiePort` / `ServerCookiePort`, updates the local mirror (removing `name` when `max_age is not None and max_age <= 0` or `expires` is in the past; keeping `httponly=True` cookies out of `document.cookie` mirror reads or rejecting client `httponly=True` identically to `BrowserCookiePort`), and emits `["ck", formatted_cookie_string]` executed via `document.cookie = ...` in `_mpy_renderer`.
- **`RemoteMediaQueryPort`**:
  - Returns cached `prefers_dark()` and `prefers_reduced_motion()` booleans in `O(1)` and updates them whenever `_mpy_renderer` forwards `{"type": "media_ev", "prefers_dark": ..., "prefers_reduced_motion": ...}` from `matchMedia("(prefers-color-scheme: dark)")` and `matchMedia("(prefers-reduced-motion: reduce)")` `"change"` listeners.

**Rationale**: Zero breaking API changes, `0 ms` setup latency during hydration, and full browserless unit testability via `FakeStoragePort`.

### Decision 2: Main-Thread-Executed Bounded Scroll Restoration (`RemoteScrollManager`)

**Choice**: Keep `RouterView` swap coordination in the App Worker (`RemoteScrollManager` implements the `ScrollManager` interface in `webcompy/router/_scroll.py`) while delegating the 3-attempt height-clamped `window.scrollTo` execution to `_mpy_renderer`:

1. When `config.scroll_restoration` is `True`, `WorkerAppRenderContext` emits `["scroll_mode", "manual"]` during startup so `_mpy_renderer` sets `window.history.scrollRestoration = "manual"`.
2. `_mpy_renderer` tracks `(window.scrollX, window.scrollY)` via a passive `scroll` listener and includes `"scroll": [scrollX, scrollY]` on every inbound `ev` (for `click` / `submit` events that may trigger push navigation) and `popstate` message. `RemoteScrollManager.save(outgoing_path)` snapshots that exact pre-navigation `(scrollX, scrollY)` synchronously before `Router` mutates the route signal!
3. Once pending async `RouterView` swaps settle (matching `BrowserScrollManager._schedule_when_views_ready`), `RemoteScrollManager` flushes pending DOM patches and emits `["scroll_to", x, y, 3, nav_seq]`.
4. `_mpy_renderer` compares `nav_seq` against its latest received sequence (cancelling any stale timer from an earlier navigation) and runs up to 3 macro-task attempts (`setTimeout(..., 0)`), clamping `min(y, max(0, scrollHeight - innerHeight))` on the final attempt once `scrollHeight - innerHeight >= y` or attempts are exhausted.

**Rationale**: Eliminates multi-RTT Worker ↔ Main layout polling and prevents premature clamping before DOM patch batches have actually been painted on the main thread.

### Decision 3: `RemoteTransitionPort` with Double-`rAF` Synchronization and Single-Turn `q_style` Inspection

**Choice**:
- Extend `TransitionPort` (`webcompy/ports/_transition.py`) with:
  ```python
  class TransitionPort(ABC):
      requires_async_computed_style: bool = False

      async def resolve_computed_style(self, node: DOMNode) -> ComputedTransitionStyle:
          return self.get_computed_style(node)
  ```
- Existing synchronous ports (`BrowserTransitionPort`, `ServerTransitionPort`, `FakeTransitionPort`) keep `requires_async_computed_style = False`, so `TransitionElement` runs its existing synchronous path with zero behavioral or timing change in CPython unit tests and `"pyscript"` mode.
- On `RemoteTransitionPort` (`requires_async_computed_style = True`):
  1. `schedule_next_frame(callback)` flushes `RemoteDOMPort` patches (ensuring `{name}-enter-from` or `{name}-leave-from` is committed to the live DOM) and sends `{"type": "raf2", "req_id": id}`. `_mpy_renderer` runs nested `requestAnimationFrame(() => requestAnimationFrame(...))` (forcing a browser style/paint frame between `-from` and `-active`/`-to`) and replies `{"type": "raf2_done", "req_id": id}`, invoking `callback()`.
  2. Inside `_enter_swap` / `_leave_swap`, when `self._duration is None`, `TransitionElement` schedules an async continuation (`ASYNC_SCHEDULER_PORT_KEY`) that flushes `{name}-enter-active` `{name}-enter-to` (removing `-enter-from`), awaits `await port.resolve_computed_style(node)` (`{"type": "q_style", "req_id": id, "nid": node_id}` -> `q_style_res` containing `transition_duration`, `transition_delay`, `animation_duration`, `animation_delay`, `animation_iteration_count`, `display`), aborts cleanly if `self._token != token` (interrupted mid-query), logs the existing `display: contents` / `none` warning if applicable, attaches `transitionend` and `animationend` listeners (`at_target_only=True` flag so `_mpy_renderer` ignores bubbled child transition events!), and arms the fallback timeout on the Worker loop.

**Rationale**: Preserves 100% of `Transition`'s Vue-compatible class sequencing, multi-layer end-event counting, `infinite` animation handling, and `display: contents` diagnostics with `< 1 ms` `MessageChannel` latency and zero `COOP`/`COEP` dependency.

### Decision 4: Body-Level Plan Beta Snapshot for `Teleport` with Inert Host Script Preservation

**Choice**: Expand `_mpy_renderer._boot.build_plan_beta_snapshot()` so `boot_app["body"]` snapshots `document.body`'s direct and nested structure rather than only `#webcompy-app`:
- `#webcompy-app` and `#__webcompy_data__` are snapshotted in full as before.
- Sibling containers outside `#webcompy-app` (e.g., `<div id="modal-root"></div>`) and SSR Teleport block ranges (`<!--wc-teleport-block:0:body-->...<!--wc-teleport-block-end:0-->`) under `<body>` or outside targets are snapshotted in full with `"s<int>"` IDs so `TeleportElement` resolves `dom_port.query_selector("body")` / `dom_port.query_selector("#modal-root")`, claims its SSR `wc-teleport-block` ordinal once, removes the SSR markers/nodes via normal `rm` ops, and mounts live reactive children at the exact slot.
- Host `<script>` elements (including `<script type="mpy">`, PyScript loader `<script>`, and `<script id="wc-manifest" type="application/json">`) are represented in the snapshot as inert placeholder nodes (`{"t": 1, "id": "s9", "tag": "script", "attrs": {"id": "wc-manifest"}, "children": [], "inert": true}`) whose text payloads are omitted from the snapshot JSON (avoiding duplicate serialization of large manifests/scripts) and whose `rm` / `clr` / `at` mutations are rejected by both `RemoteDOMNode` (`inert=True`) and `_mpy_renderer`'s security gatekeeper.

**Rationale**: Satisfies every `teleport/spec.md` and `elements/spec.md` SSR block-consumption and non-Teleport sibling-preservation requirement without bloating `boot_app` payloads or risking accidental removal of the running MicroPython script tag.

### Decision 5: Strict-CSP Non-`eval` `RemoteCustomElementPort` with Microtask Move Coalescing

**Choice**:
- Pre-install `defineCustomElement(name, observedAttrs, dispatchHook)` inside `window.__wcp_js_gate`:
  ```javascript
  defineCustomElement(name, observedAttrs, hook) {
    const existing = customElements.get(name);
    if (existing) {
      const meta = existing.__wcp_observed__;
      if (!Array.isArray(meta) || meta.join(",") !== observedAttrs.join(",")) {
        throw new Error(`Incompatible custom element already defined: ${name}`);
      }
      return false;
    }
    function WcpElement() {
      return Reflect.construct(HTMLElement, [], new.target);
    }
    Object.setPrototypeOf(WcpElement.prototype, HTMLElement.prototype);
    Object.setPrototypeOf(WcpElement, HTMLElement);
    Object.defineProperty(WcpElement, "observedAttributes", { get: () => observedAttrs });
    WcpElement.__wcp_observed__ = observedAttrs.slice();
    WcpElement.prototype.connectedCallback = function () { hook(this, 1, null, null); };
    WcpElement.prototype.disconnectedCallback = function () { hook(this, 2, null, null); };
    WcpElement.prototype.attributeChangedCallback = function (attr, oldVal, newVal) {
      if (oldVal !== newVal) hook(this, 3, attr, newVal);
    };
    customElements.define(name, WcpElement);
    return true;
  }
  ```
- **Pre-hydration registration & conflict detection**: `boot_app["defined_custom_elements"]` reports any pre-existing custom elements on `window.customElements` (for known app tag names or previous mounts). `RemoteCustomElementPort.define(name, observed_attributes)` validates conflicts synchronously in Python (raising `WebComPyComponentException` immediately on mismatch, matching `custom-element-components/spec.md`) and queues `["ce_def", name, list(observed_attributes)]` at the head of the batch before any `cr` or hydration adoption ops.
- **Same-document move coalescing**: In `_mpy_renderer`, `hook(el, kind, attr, val)` defers `connectedCallback` (`kind=1`) / `disconnectedCallback` (`kind=2`) delivery via `queueMicrotask`: if an element disconnects and reconnects within the same synchronous patch batch (e.g., keyed `repeat` reorder), its net `el.isConnected` state is unchanged (`true -> true`) and zero spurious `unmount`/`mount` `ce_ev` messages are sent! When a hydrated wrapper is already `isConnected === true` upon `["ce_bind", node_id, binding_id, observed_attrs]`, `RemoteCustomElementPort` schedules its initial `on_mounted` callback once and reads initial observed attributes from the shadow `RemoteDOMNode`, updating `context.props` one-way whenever `ce_ev` (`kind="attr"`) arrives.

### Decision 6: `RemoteHostPort` Clipboard Bridge, `DomNodeRef.get_bounding_client_rect()`, and Local-First Binary Transport Hooks

**Choice**:
1. **Clipboard Bridge (`RemoteHostPort`)**: `RemoteHostPort.create_js_global_getter("navigator")()` returns a lightweight `_RemoteNavigatorProxy` exposing `.clipboard.writeText(text: str) -> Awaitable[None]`, which sends `{"type": "clipboard_write", "req_id": id, "text": text}` to `_mpy_renderer`. `_mpy_renderer` invokes `navigator.clipboard.writeText(text)` through `window.__wcp_js_gate` and replies `{"type": "clipboard_ack", "req_id": id, "ok": bool, "error": str | None}`. Existing `CodeBlock(copyable=True)` (`ui/code_block/_component.py`) awaits the returned awaitable without a single line of change in `CodeBlock`!
2. **`await DomNodeRef.get_bounding_client_rect()`**:
   - Add `BoundingClientRect` `TypedDict` (`x`, `y`, `width`, `height`, `top`, `right`, `bottom`, `left` as `float`) exported from `webcompy.elements`.
   - Add `async DOMPort.query_bounding_client_rect(node: DOMNode) -> BoundingClientRect` (`BrowserDOMPort` reads `node._raw.getBoundingClientRect()`; `RemoteDOMPort` flushes pending patches and sends `{"type": "q_rect", "req_id": id, "nid": node._node_id}` -> `q_rect_res`; `ServerDOMPort` returns all `0.0` floats; calling `await ref.get_bounding_client_rect()` when `ref._node is None` raises `WebComPyException`).
3. **Local-First `File` & `Download` Hooks**:
   - On `change` (when `target.files` has length `> 0`) and `drop` (when `dataTransfer.files` has length `> 0`), `_mpy_renderer._events` copies the JS `File` objects into a JS Array (`files`) on the `ev` message envelope (`postMessage` structured-clones `File` metadata handles in `O(1)` without copying file bytes!) and sets `has_files: bool` on `dragenter`/`dragover`/`drop`. `RemoteDOMEvent` exposes `.files: tuple[Any, ...]` and `.has_files: bool`.
   - `RemoteHostPort.trigger_download(data: bytes | memoryview, filename: str, mime_type: str) -> None` transfers an `ArrayBuffer` via `{"type": "download", "filename": filename, "mime_type": mime_type, "buffer": ab}` (`transfer=[ab]`) to `_mpy_renderer`, which creates a `Blob`, triggers `<a download>`, and schedules `setTimeout(() => URL.revokeObjectURL(url), 60000)` via `window.__wcp_js_gate`.

## Risks / Trade-offs

- **[Risk] Cross-tab or DevTools direct mutation of `document.cookie` after `boot_app`** → **Mitigation**: All application-initiated cookie reads/writes go through `RemoteCookiePort` (staying 100% consistent); additionally, `_mpy_renderer` refreshes `"cookie": document.cookie` on `visibilitychange` (`visible`) and `focus` `cookie_sync` events so cookies updated in another tab propagate automatically.
- **[Risk] `Transition` without explicit `duration` adds one `< 1 ms` async turn before attaching `transitionend` listeners** → **Mitigation**: CSS transitions cannot finish in `< 1 ms` unless their duration+delay is `0s`—and for `0s` layers, `_parse_style_resolution` already resolves `duration_ms = 0` (`counted_layers = 0`) and finalizes immediately with the documented warning, avoiding any missed-event hang!
- **[Risk] Strict privacy mode blocking `localStorage` / `sessionStorage`** → **Mitigation**: Approach 1A `try`/`catch` wraps both Phase 1 snapshot capture and `st_set`/`st_rm` writes in `_mpy_renderer`, logging a warning and degrading gracefully to in-memory signal state.
