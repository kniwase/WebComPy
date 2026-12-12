# Design

## Context

See `proposal.md` (`Why`) for background. Stage 2 prototyping on real Chromium (`PyScript 2026.7.3`, non-COI) proved that running unmodified `WebComPyApp` user code inside a Pyodide Web Worker backed by an in-memory shadow DOM tree (`RemoteDOMPort`) and JSONL patch batching achieves `0` hydration mismatches and `< 6 ms` patch application for 500 DOM instructions. Turning that prototype into a production core subsystem requires closing six real-codebase gaps identified by auditing `packages/webcompy/src/webcompy/`:

1. **Hydration text-run splitting (`elements/types/_base.py:115`)**: Adjacent text/signal children (`html.P({}, "Count: ", count, "!")`) coalesce into a single SSR `Text` node in HTML and call `node.splitText(utf16_offset)` during hydration. `RemoteDOMNode` and the JSONL protocol must support UTF-16 `splitText` (`sp` opcode) natively.
2. **Rich CSS selector queries (`app/_render_context.py:199,742,823`, `app/_root_component.py:175,183,223`, `elements/_head.py`, `elements/types/_teleport.py`)**: Core lifecycle paths query `'style[data-webcompy-dynamic="0"]'`, `'style[data-webcompy-cid="..."]'`, `'meta[name="webcompy-resource-version"]'`, `'#__webcompy_data__'`, `'#webcompy-app > #webcompy-loading'`, `'head'`, and `'body'`. `RemoteDOMPort` needs a self-contained CSS selector matcher in `webcompy` core (without importing `webcompy-server`).
3. **Reflected form properties & `:bind` write-back (`elements/_bind.py`, `elements/types/_element.py:214-234`)**: Two-way `:bind` reads `ev.target.value` / `ev.target.checked` on `input`/`change` events and writes `node.value = ...` / `node.checked = ...` directly as Python attributes when Signals update programmatically.
4. **Document & window event listeners (`events/`, `ui/headless/_overlay_utils.py`)**: Overlays (`Modal`, `Drawer`, `Dropdown`) and event composables attach listeners to `document` (including `capture=True`) and `window`.
5. **Worker-native Web API ports (`ports/_browser/_fetch.py`, `_websocket.py`, `_event_source.py`)**: `_raw_browser` is `None` when `IS_WORKER == True`, so those three ports need a small global-resolver helper reading `js` + `pyodide.ffi` when `IS_EMSCRIPTEN and IS_WORKER` while preserving `_raw_browser` on `ENVIRONMENT == "pyscript"`.
6. **Unified `wc_peer_*` worker brokering (`BrokeredWorkerPort`)**: Calling `use_worker()` or `inject_worker_peer()` inside `WorkerAppRenderContext` must use Change 2's exact `wc_peer_request` / `wc_peer_ready` / `wc_peer_error` / `wc_peer_release` messages so App Worker UI and Compute Workers share Single-Writer `WorkerServer`s.

## Goals / Non-Goals

**Goals:**
- Define a versioned, `innerHTML`-free UI IR / JSONL v1 protocol in `webcompy.ports._remote._protocol` shared cleanly with Change 4's MicroPython renderer.
- Keep `webcompy` core zero-dependency and strictly separated from `webcompy-server` (`port-provisioning` invariant).
- Achieve 100% browserless CPython unit-testability of `WorkerAppRenderContext` via `InMemoryRemoteTransport` (including simulated SSR snapshot generation, event dispatch, `popstate`, `dom_err`, and `InProcessWorkerPort` peer delegation).
- Ensure `WorkerAsyncSchedulerPort` respects `only_render=True` scoping so non-render background tasks (SSE/WS pumps) never deadlock hydration.

**Non-Goals:**
- MicroPython (`type="mpy"`) main-thread code (Change 4).
- CLI/server build configuration or HTML script tag emission (Change 5).
- Bidirectional persistence/events for cookies, `localStorage`/`sessionStorage`, media-query changes, CSS transitions, scroll restoration, or file pickers/downloads (Change 6).

## Decisions

### 1. UI IR / JSONL Protocol v1 & Reserved Target IDs (`webcompy.ports._remote._protocol`)
- **Decision**:
  - **Reserved Target Node IDs**: `"__head__"` (`document.head`), `"__body__"` (`document.body`), `"__doc__"` (`document`), and `"__win__"` (`window`). Worker-allocated node IDs use `"w<int>"` (`w1`, `w2`, ...); main-thread SSR snapshot IDs use explicit `data-wc-id` values or `"s<int>"` (`s1`, `s2`, ...), guaranteeing disjoint ID namespaces.
  - **Event Listener Flags Bitmask**: ` EVENT_FLAG_PREVENT_DEFAULT = 1`, `EVENT_FLAG_STOP_PROPAGATION = 2`, `EVENT_FLAG_CAPTURE = 4`.
  - **Worker → Main JSONL Opcodes** (newline-delimited JSON arrays inside `{"type": "patch", "batch_id": int, "jsonl": str}`):
    | Opcode | Format | Semantics |
    | :--- | :--- | :--- |
    | `cr` | `["cr", id, tag]` | `nodes[id] = document.createElement(tag)` |
    | `ct` | `["ct", id, text]` | `nodes[id] = document.createTextNode(text)` |
    | `cc` | `["cc", id, data]` | `nodes[id] = document.createComment(data)` |
    | `sp` | `["sp", id, new_id, utf16_offset]` | `nodes[new_id] = nodes[id].splitText(utf16_offset)` |
    | `ins` | `["ins", parent_id, id, before_id_or_null]` | `appendChild` (`None`) or `insertBefore` (`before_id`) |
    | `rm` | `["rm", id]` | `nodes[id].remove()` and release node/subtree entries |
    | `clr` | `["clr", id]` | `nodes[id].textContent = ""` |
    | `at` | `["at", id, name, val_or_null]` | `setAttribute(name, val)` or `removeAttribute(name)` (`None`) |
    | `pr` | `["pr", id, prop, val]` | Reflected property write (`value`, `checked`, `disabled`, `selected`, `indeterminate`, `selectedIndex`) |
    | `tx` | `["tx", id, text]` | `textContent` / `data` assignment (no HTML parsing) |
    | `on` | `["on", target_id, ev_type, flags, hid, capture_props]` | `addEventListener` on element, `"__doc__"`, or `"__win__"` |
    | `off` | `["off", target_id, ev_type, hid]` | `removeEventListener` |
    | `call` | `["call", id, method, args]` | Imperative method (`focus`, `blur`, `click`, `scrollIntoView`) |
    | `title` | `["title", text]` | `document.title = text` |
    | `nav` | `["nav", "push" \| "replace", url, state_or_null]` | `history.pushState` / `history.replaceState` |
  - **No `innerHTML` Opcode**: Static subtrees in `WorkerAppRenderContext` materialize through normal element/text ops (`RemoteDOMPort._create_static_element` returns `None`), ensuring the protocol never carries raw HTML strings for DOM injection.
  - **Control Envelopes**:
    - **Main → Worker**:
      - `boot_app`: `{"type": "boot_app", "v": 1, "snapshot": <dict>, "head_snapshot": <list[dict]>, "hydration_data": <str|None>, "cookie_header": <str>, "location": {"pathname": str, "search": str, "hash": str, "state": dict|None}, "local_states": dict[str, Any]}`
      - `ev`: `{"type": "ev", "hid": str, "nid": str, "target_id": str|None, "ev": dict[str, Any]}`
      - `popstate`: `{"type": "popstate", "pathname": str, "search": str, "hash": str, "state": dict|None}`
      - `dom_err`: `{"type": "dom_err", "batch_id": int, "op_index": int, "op": str, "name": str, "message": str}`
      - `wc_peer_ready` (with transferred `MessagePort` or in-process `WorkerConnection`) / `wc_peer_error`
    - **Worker → Main**:
      - `patch`: `{"type": "patch", "batch_id": int, "jsonl": str}`
      - `hydrated`: `{"type": "hydrated", "mismatches": int}`
      - `worker_error`: `{"type": "worker_error", "error": str}`
      - `wc_peer_request` / `wc_peer_release`

### 2. Shadow DOM Tree, UTF-16 `splitText`, Reflected Properties & Selector Engine (`webcompy.ports._remote._dom`, `_selector`)
- **Decision**:
  - `RemoteDOMPort` owns a virtual document tree rooted at `_doc` with two permanent children: `_head` (`id="__head__"`, `tag="head"`) and `_body` (`id="__body__"`, `tag="body"`).
  - `load_snapshot(snapshot, *, head_snapshot=(), hydration_data=None)` populates `_head` children from `head_snapshot`, mounts the `#webcompy-app` root snapshot under `_body`, and—if `hydration_data` is supplied as a separate string rather than an inline `<script id="__webcompy_data__">` node—attaches a synthetic `<script id="__webcompy_data__">` under `_body` so `RenderContext._load_hydration_payload()` works unchanged (and suppresses emitting `["rm", ...]` over the wire if the node is synthetic, or emits `["rm", id]` if it came from the real DOM snapshot!).
  - `RemoteDOMNode.__setattr__` intercepts reflected DOM properties (`_REFLECTED_PROPS = frozenset({"value", "checked", "disabled", "selected", "indeterminate", "selectedIndex"})`), storing them in `self._props[name]` (with defaults `""` for `value`, `False` for booleans, `0` for `selectedIndex`, falling back to initial `self._attrs` when unread) and emitting `["pr", self._id, name, value]`.
  - `RemoteDOMNode.splitText(offset: int) -> RemoteDOMNode` encodes `self._text` as `utf-16-le`, validates `0 <= offset <= utf16_code_units` (raising `TypeError` on non-text nodes and `IndexError` on out-of-range offsets), decodes both halves with `errors="surrogatepass"`, updates `self._text`, inserts a new `RemoteDOMNode` (`node_type=3`) right after `self` in `self.parentNode._children`, and emits `["sp", self._id, new_node._id, offset]`.
  - `webcompy.ports._remote._selector` implements a compact, pure-Python CSS selector evaluator supporting tag names, `#id`, `.class`, `[attr]`, `[attr="val"]` / `[attr='val']`, compound selectors, ` ` (descendant) and `>` (direct child) combinators, and `,` selector groups—covering 100% of framework and user `query_selector` / `query_selector_all` patterns without importing `webcompy_server`.
  - Microtask patch coalescing: `RemoteDOMPort.emit(op)` schedules `self.flush` once via `loop.call_soon(self.flush)` when an event loop is running (and flushes explicitly at the end of `dispatch_event`, `apply_popstate`, and initial hydration render).

### 3. `RemoteTransport` Protocol & `InMemoryRemoteTransport` (`webcompy.ports._remote._transport`)
- **Decision**:
  - Define `RemoteTransport` with `send_control(message: dict[str, Any]) -> None`, `on_control(callback: Callable[[dict[str, Any], Any], None]) -> Callable[[], None]` (where the second callback arg carries an optional transferred `MessagePort` or in-process `WorkerConnection`), and `close() -> None`.
  - Provide `MessagePortRemoteTransport` (wrapping a Pyodide `MessagePort` + `create_proxy` cleanup in `IS_EMSCRIPTEN and IS_WORKER`) and `InMemoryRemoteTransport` (pure Python, recording `sent_messages`, decoding `patch` JSONL batches into an inspectable `applied_ops` log or optional mirror shadow DOM, and optionally wiring `wc_peer_request` / `wc_peer_release` to an `InProcessWorkerPort`).
- **Rationale**: `WorkerAppRenderContext` depends solely on `RemoteTransport`, never directly on `js` or `polyscript.xworker`, making full lifecycle testing fast and deterministic in CPython pytest.

### 4. `BrokeredWorkerPort` Unified on Change 2 `wc_peer_*` (`webcompy.ports._remote._worker`)
- **Decision**:
  - `BrokeredWorkerPort(transport: RemoteTransport)` implements `WorkerPort` (`noop = False`).
  - `await spawn(worker)` (plus internal `_spawn_dedicated(worker)` hook matching `InProcessWorkerPort` so `_WorkerClientPool.acquire_shared` passes `shared=True` and `acquire_dedicated` passes `shared=False`):
    1. Allocates `req_id = next(self._req_counter)`, registers a pending `asyncio.Future[tuple[Any, str | None]]` on `self._pending[req_id]`, and sends `{"type": "wc_peer_request", "req_id": req_id, "target": worker.name, "shared": shared, "script": worker.script, "entrypoint": worker.entrypoint, "config": dict(worker.config) if worker.config is not None else None, "inherit_config": getattr(worker, "inherit_config", True)}` via `transport.send_control(...)`.
    2. When `transport` delivers `("wc_peer_ready", peer_endpoint)`:
       - If `peer_endpoint` is already a `WorkerConnection` (from `InMemoryRemoteTransport` + `InProcessWorkerPort` in CPython tests), wraps it with `lease_id` release wiring and returns it directly!
       - If `peer_endpoint` is a browser `MessagePort` (in Pyodide App Worker), wraps it in `BrokeredWorkerConnection(peer_port, lease_id=..., on_release=...)`, awaits `{"type": "__webcompy_ready__"}` on `peer_port`, and exchanges `wc_rpc` frames + zero-copy `ArrayBuffer` transferables directly over `peer_port` using `_worker_bytes_to_arraybuffer` / `_worker_arraybuffers_to_bytes`.
    3. When `transport` delivers `wc_peer_error`, fails the pending future with `WebComPyException(error)`.
    4. When a dedicated `BrokeredWorkerConnection` (`lease_id is not None`) closes, sends `{"type": "wc_peer_release", "lease_id": lease_id}` over `transport`.

### 5. Worker-Global Compatibility for `BrowserFetchPort`, `BrowserWebSocketPort`, and `BrowserEventSourcePort` (`webcompy.ports._browser`)
- **Decision**:
  - Add a tiny internal helper `_resolve_web_globals()` in `webcompy.ports._browser` (e.g., `_globals.py`):
    - When `ENVIRONMENT == "pyscript"`: uses `_raw_browser` (`_raw_browser.fetch`, `_raw_browser.Headers`, `_raw_browser.AbortController`, `_raw_browser.TextDecoder`, `_raw_browser.window.WebSocket`, `_raw_browser.window.EventSource`, `_raw_browser.pyscript.ffi`).
    - When `IS_EMSCRIPTEN and IS_WORKER`: imports `js` and `pyodide.ffi` (`js.fetch`, `js.Headers`, `js.AbortController`, `js.TextDecoder`, `js.WebSocket`, `js.EventSource`, and a 4-method `ffi` adapter exposing `create_proxy`, `to_js`, `is_none`), raising `WebComPyException` in all other environments (`CPython` or server-side Emscripten where `IS_WORKER == False` and `ENVIRONMENT == "other"`).
- **Rationale**: Zero code duplication! `HttpClient`, `RpcHttpClient`, `RpcWsClient`, `use_websocket`, `use_event_source`, and future WCPB binary RPC streaming all work natively inside both the Pyodide App Worker and Compute Workers with zero main-thread hop!

### 6. `WorkerAppRenderContext` & `dom_err` Handling (`webcompy.app._worker_context`)
- **Decision**:
  - `WorkerAppRenderContext(RenderContext)` sets `_is_live_client: ClassVar[bool] = True`, accepts `transport: RemoteTransport`, `boot_payload: Mapping[str, Any]`, and standard `RenderContext` arguments, provisions `WorkerAsyncSchedulerPort`, `RemoteDOMPort`, `WorkerFFIPort`, `RemoteHistoryPort`, `WorkerHostPort`, `RemoteCustomElementPort`, `BrokeredWorkerPort` (lazy), `DefaultMarkdownParser` (lazy), `BrowserFetchPort` / `BrowserWebSocketPort` / `BrowserEventSourcePort` (lazy), `FetchMiddlewareRegistry` / `RpcMiddlewareRegistry` (lazy), and baseline `RemoteCookiePort` (initialized from `boot_payload.get("cookie_header", "")`) / `RemoteMediaQueryPort` / `RemoteTransitionPort` / `RemoteResourcePort` stubs.
  - Inbound `dom_err` frames are recorded on `ctx.dom_errors: list[RemoteDOMError]`, logged via `webcompy.logging.error(...)`, and forwarded to an optional `on_dom_error` callback so both automated probes/tests and `ErrorBoundary` diagnostics can inspect main-thread JS/security gate failures.
  - `WorkerAppRenderContext.render_html()` raises `WebComPyException` (matching `BrowserRenderContext.render_html()`).

## Risks / Trade-offs

- **[Risk] Loading screen fade `asyncio.sleep` delays during CPython unit tests of `WorkerAppRenderContext`** → **Mitigation**: When `#webcompy-loading` is absent in unit-test snapshots, `AppDocumentRoot` skips the fade `sleep` completely; when present in real pages, Change 4's MicroPython loading controller owns `#webcompy-loading` fade/removal or `data-wc-fade-ms="0"` can be set in fast tests.
- **[Risk] Event handler synchronous vs. async mutations flushing in multiple batches** → **Mitigation**: `RemoteDOMPort.dispatch_event` calls `self.flush()` immediately after synchronous handler return (zero extra microtask latency for sync click/input handlers!), while async handlers (`async def on_click`) trigger `emit()` -> `loop.call_soon(self.flush)` automatically after each `await` resume.
