# Remote DOM Protocol

## Purpose

The `remote-dom-protocol` specification defines the versioned UI IR / JSONL v1 mutation and event protocol, Plan Beta DOM snapshot loading, UTF-16 text-node splitting (`Text.splitText`), reflected form properties, listener bitflags, remote history navigation, `RemoteTransport` abstractions (`MessagePortRemoteTransport` and browserless `InMemoryRemoteTransport`), and structured `dom_err` reporting between worker-hosted `WorkerAppRenderContext` applications and main-thread DOM renderers.

## Requirements

### Requirement: UI IR and JSONL v1 protocol shall encode DOM mutations without innerHTML

`webcompy.ports._remote` SHALL define the UI IR / JSONL v1 protocol between an App Worker (`WorkerAppRenderContext`) and the main-thread renderer over a `RemoteTransport`. Outbound DOM and history mutations SHALL serialize as newline-delimited JSON arrays inside `{"type": "patch", "batch_id": <int>, "jsonl": <str>}` messages using the closed opcode set: `cr` (element creation), `ct` (text node creation), `cc` (comment node creation), `sp` (UTF-16 `Text.splitText`), `ins` (`appendChild` / `insertBefore`), `rm` (node removal), `clr` (child clearing), `at` (attribute set/remove), `pr` (reflected property write, with optional 5th `input_seq` integer for stale-echo suppression), `tx` (text/comment content assignment), `on` / `off` (event listener registration/removal with synchronous `preventDefault=1`, `stopPropagation=2`, `capture=4` bitflags, target property capture lists, and optional 7th `prevent_keys` conditional key-prevention specs), `call` (imperative `focus`/`blur`/`click`/`scrollIntoView`), `title` (`document.title`), and `nav` (`history.pushState` / `replaceState`). Reserved target identifiers `"__head__"`, `"__body__"`, `"__doc__"`, and `"__win__"` SHALL address `document.head`, `document.body`, `document`, and `window` respectively, worker-created node IDs (`"w<int>"`) SHALL remain disjoint from main-thread snapshot node IDs (`"s<int>"` or explicit `data-wc-id`), and no opcode SHALL transmit raw `innerHTML` markup.

#### Scenario: Synchronous mutations coalesce into a single JSONL patch batch
- **WHEN** multiple DOM node creations, attribute updates, text changes, and event listener registrations occur within a single synchronous render or event-dispatch turn on `RemoteDOMPort`
- **THEN** `RemoteDOMPort` SHALL coalesce those operations in order into one `patch` envelope carrying a monotonically increasing `batch_id` and newline-delimited JSON array lines
- **AND** static subtrees SHALL materialize as structured `cr`/`ct`/`at`/`ins` operations with zero `innerHTML` operations

### Requirement: Plan Beta DOM snapshot loading and UTF-16 splitText shall preserve zero-mismatch hydration

`RemoteDOMPort.load_snapshot()` SHALL reconstruct an in-worker shadow DOM tree (`_head` and `_body` containing the `#webcompy-app` mount tree and optional `#__webcompy_data__` transfer script) from the `boot_app` Plan Beta JSON snapshot (`t=1` elements with lowercase `tag`, `attrs`, and `children`; `t=3` text nodes; `t=8` comment nodes), marking snapshot nodes with `__webcompy_prerendered_node__ = True`. `RemoteDOMNode` SHALL satisfy the `DOMNode` Protocol structurally—supporting synchronous `childNodes`, `parentNode`, `nodeName`, `nodeType`, `textContent`, attribute accessors, reflected form properties (`value`, `checked`, `disabled`, `selected`, `indeterminate`, `selectedIndex`), CSS selector queries across `<head>` and `<body>`, local `dispatchEvent()`, and `splitText(offset)` using UTF-16 code-unit offsets (raising `TypeError` on non-text nodes and `IndexError` on out-of-range offsets while emitting `["sp", node_id, new_id, offset]`).

#### Scenario: Hydrating SSR markup with multi-part reactive text and scoped head styles produces zero mismatches
- **WHEN** `boot_app` supplies a Plan Beta snapshot of SSR HTML containing `<head>` scoped `<style>` elements, `#__webcompy_data__` state transfer JSON, and `<p>Count: 0!</p>` rendered from `html.P({}, "Count: ", count, "!")`
- **THEN** `WorkerAppRenderContext` SHALL adopt the existing shadow nodes, emit `sp` ops to split the single SSR text node at UTF-16 boundaries without hydration mismatches (`len(ctx.hydration_report) == 0`), load transferred signal/async values, and avoid duplicating existing `<head>` styles

### Requirement: Inbound DOM events, popstate notifications, and dom_err reports shall synchronize shadow state

`RemoteDOMPort.dispatch_event(hid, nid, ev_Payload)` SHALL update captured target form properties (`value`, `checked`, `selectedIndex`) on the target `RemoteDOMNode` prior to invoking the bound handler with a `RemoteDOMEvent`, and SHALL flush resulting mutations immediately after synchronous execution. `RemoteHistoryPort` SHALL emit `["nav", "push" | "replace", url, state]` applying router mode (`history` or `hash`), `base_url`, and JSON-serializable state validation, and `apply_popstate()` SHALL invoke the registered router navigation callback under `_is_pop_dispatch = True` (notifying any registered `ScrollManager.on_pop`). Inbound `dom_err` messages (`batch_id`, `op_index`, `op`, `name`, `message`) from the main-thread gatekeeper SHALL be recorded on `WorkerAppRenderContext.dom_errors` and logged via `webcompy.logging.error`.

#### Scenario: Form input event updates two-way bound Signal and programmatic reset emits reflected property op
- **WHEN** an `ev` message for an `input` listener arrives carrying captured `{"type": "input", "value": "alice"}` on an `<input>` bound via `:bind` to a `Signal[str]`
- **THEN** the target `RemoteDOMNode.value` and bound `Signal.value` SHALL update to `"alice"`
- **WHEN** application code subsequently resets `signal.value = ""`
- **THEN** `RemoteDOMNode` SHALL update its shadow `value` to `""` and emit `["pr", node_id, "value", ""]`

#### Scenario: RouterLink click and popstate round-trip over RemoteHistoryPort
- **WHEN** a `<RouterLink>` anchor registers its `click` listener on `RemoteDOMNode`
- **THEN** `RemoteDOMNode` SHALL register the `on` op with `EVENT_FLAG_PREVENT_DEFAULT` (`1`) set so the main thread prevents native navigation synchronously
- **AND** dispatching the click `ev` SHALL navigate `Router` and emit `["nav", "push", formatted_url, state]`, while a subsequent inbound `popstate` message SHALL restore the previous route and reactive view state

#### Scenario: Main-thread dom_err report is captured on WorkerAppRenderContext
- **WHEN** the transport delivers `{"type": "dom_err", "batch_id": 2, "op_index": 0, "op": "cr", "name": "SecurityError", "message": "Blocked tag: script"}`
- **THEN** `WorkerAppRenderContext` SHALL append a structured `RemoteDOMError` entry to `ctx.dom_errors`, log the failure, and invoke any configured `on_dom_error` hook without crashing the worker event loop

### Requirement: Extended UI IR and control protocol shall synchronize cookies, storage, media queries, scroll, transitions, custom elements, layout queries, clipboard, and binary transfers

`webcompy.ports._remote` SHALL extend the UI IR / JSONL v1 and control message protocol with:
1. **State & Storage Sync**: `["ck", cookie_str]` (cookie write), `["st_set", area, key, value]` and `["st_rm", area, key]` (Web Storage write/remove), `{"type": "storage_listen", "enabled": bool}`, inbound `{"type": "storage_ev", "key": str | None, "new_value": str | None}`, inbound `{"type": "cookie_sync", "cookie": str}`, and inbound `{"type": "media_ev", "prefers_dark": bool, "prefers_reduced_motion": bool}`.
2. **Scroll, Animation & Custom Elements**: `["scroll_mode", "manual"]`, `["scroll_to", x, y, max_attempts, nav_seq]`, `{"type": "raf2", "req_id": int}` -> `{"type": "raf2_done", "req_id": int}`, `["ce_def", name, observed_attrs]`, `["ce_bind", node_id, binding_id, observed_attrs]`, `["ce_unbind", node_id, binding_id]`, and inbound `{"type": "ce_ev", "bid": int, "kind": "mount" | "unmount" | "attr", "name": str | None, "value": str | None}`.
3. **Async DOM Queries & Host Capabilities**: `{"type": "q_style", "req_id": int, "nid": str}` -> `{"type": "q_style_res", "req_id": int, "style": dict}`, `{"type": "q_rect", "req_id": int, "nid": str}` -> `{"type": "q_rect_res", "req_id": int, "rect": BoundingClientRect}`, `{"type": "clipboard_write", "req_id": int, "text": str}` -> `{"type": "clipboard_ack", "req_id": int, "ok": bool, "error": str | None}`, structured-cloned JS `File` arrays (`files`) plus `has_files: bool` on `ev` payloads, and transferable `{"type": "download", "filename": str, "mime_type": str, "buffer": ArrayBuffer}`.
4. **Element Namespaces & Structured Fragment Lowering**: Optional namespace parameter on `["cr", nid, tag, namespace]` for `"svg"` and `"math"` elements (with `svg`/`math` namespaces inferred across snapshot descendants during hydration adoption), and worker-side `RemoteDOMNode.innerHTML` setter lowering of HTML/SVG/MathML fragments into structured `clr`/`cr`/`ct`/`cc`/`at`/`ins` opcodes (subject to main-thread security validation) without transmitting any raw `innerHTML` opcode over the patch stream.

#### Scenario: Pending DOM patches flush automatically before raf2, q_style, q_rect, and scroll_to messages
- **WHEN** `RemoteTransitionPort`, `RemoteDOMPort.query_bounding_client_rect()`, or `RemoteScrollManager` issues `raf2`, `q_style`, `q_rect`, or `scroll_to` immediately after mutating shadow DOM classes or children
- **THEN** `RemoteDOMPort` SHALL flush all queued JSONL `patch` operations prior to transmitting the control message so the main thread measures or animates the updated DOM state

#### Scenario: Structured-clone File handles and transferable download buffers avoid string/base64 encoding
- **WHEN** a `<input type="file">` `change` event arrives on `RemoteDOMPort` or `RemoteHostPort.trigger_download()` sends binary bytes
- **THEN** `RemoteDOMEvent.files` SHALL expose the structured-cloned `File` handles without reading file bytes on the main thread, and `download` SHALL transfer ownership of the `ArrayBuffer` without base64 serialization

#### Scenario: Raw HTML fragments lower to structured IR opcodes without raw innerHTML wire instructions
- **WHEN** a worker component sets `node.innerHTML` (including SVG/MathML content such as icons) or adopts an SSR raw-HTML subtree
- **THEN** `RemoteDOMNode` SHALL parse and lower the fragment into structured `clr`/`cr`/`ct`/`cc`/`at`/`ins` opcodes on the worker side with zero `innerHTML` opcode emitted over the patch transport


### Requirement: RemoteDOMNode shall automatically request synchronous host preventDefault on dragover and drop listeners

When `RemoteDOMNode.addEventListener(event_type, handler, options_or_capture)` registers a listener whose `event_type` is `"dragover"` or `"drop"`, it SHALL automatically set `EVENT_FLAG_PREVENT_DEFAULT` on the emitted `on` instruction so the MicroPython main-thread renderer calls `event.preventDefault()` synchronously during native DOM event dispatch, enabling HTML5 file drops without navigating the page away.

#### Scenario: Registering dragover and drop listeners sets EVENT_FLAG_PREVENT_DEFAULT
- **WHEN** `node.addEventListener("dragover", on_dragover)` and `node.addEventListener("drop", on_drop)` are called on a `RemoteDOMNode`
- **THEN** both emitted `on` patch instructions SHALL carry the `EVENT_FLAG_PREVENT_DEFAULT` bit in their `flags` integer
