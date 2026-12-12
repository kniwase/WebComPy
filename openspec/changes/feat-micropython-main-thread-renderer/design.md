# Design

## Context

See `proposal.md` (`Why`) for background. Stage 1 and Stage 2 empirical probes on Chromium 156 + PyScript `2026.7.3` (MicroPython `v1.28.0`, non-COI) measured and verified every constraint governing the MicroPython main-thread runtime:

- **Startup & Patch Performance**: Cold Phase 1 ready in `299.2 ms`, warm Phase 1 ready in `209.4 ms` (and `247.0 ms` in full Stage 2 E2E), 101-op JSONL patch apply in `1.16–1.26 ms`, and 501-op JSONL patch apply in `5.50–5.90 ms` (`6.12 ms` with Approach 1A gate on every call—well inside a `16.6 ms` 60fps frame).
- **13 Verified Pyodide vs. MicroPython Divergences**:
  1. Uncaught JS exceptions bypass Python `try/except`; JS trampolines corrupt WASM NLR state with `pageerror: Infinity` → **Approach 1A explicit JS gate** returning `[ok, val, name, msg]` is mandatory.
  2. `js.undefined` is a distinct truthy singleton (`bool(js.undefined) is True`, `is None` is `False`, `ffi.is_none(js.undefined)` is `False`) → **`is_js_nullish(v)` (`v is None or v is js.undefined`)** is mandatory; truthiness checks on JS properties (`if el.prop:`) are forbidden.
  3. `dict` iteration order is **not** insertion-ordered in MicroPython → ordered instruction lists, listener lists, bindings, and replay queues must use `list` / `tuple`.
  4. `asyncio.wait_for` raises `TypeError` and `asyncio.Queue` / `asyncio.get_running_loop` are absent → use `list` + `asyncio.Event` queues, `asyncio.create_task`, and `asyncio.sleep` + generation counters for timeouts.
  5. `bytes` ↔ `Uint8Array` conversion takes `46.0 ms` per `64 KB` (`35x` slower than Pyodide) and lacks `.to_bytes()` → **never** convert binary payloads in MicroPython; transfer `MessageChannel` endpoints for P2P worker-to-worker `ArrayBuffer` delivery.
  6. `len(js_collection)` raises `TypeError: 'JsProxy' object has no len()` → always read `int(col.length)` and index via `col[i]`.
  7. `ffi.to_js(d)` does not accept keyword arguments (`dict_converter=...` raises `TypeError`) and converts flat dicts to plain JS objects by default; nested payloads use `js.JSON.parse(json.dumps(obj))`.
  8. `ffi.create_proxy(fn)` objects have no `.destroy()` method (GC-managed) → guard cleanup with `if hasattr(p, "destroy"): p.destroy()`.
  9. `from __future__ import annotations`, `match`/`case`, PEP 695, and stdlib `typing`, `dataclasses`, `contextvars`, `contextlib`, `enum`, `uuid`, `urllib`, `importlib` are absent, and `re` rejects lookaheads `(?=...)` / named groups `(?P<...>)`.

## Goals / Non-Goals

**Goals:**
- Confine all MicroPython compatibility rules to a small, private, zero-user-code subpackage `webcompy._mpy_renderer` (`< 20 KB` zipped) verified both by CPython AST/unit tests and a real Chromium `<script type="mpy">` probe.
- Guarantee 100% VM survival across arbitrary DOM exceptions and security policy violations via Approach 1A + DOM Security Gatekeeper.
- Preserve full `#webcompy-loading` UX/accessibility parity (`loading-screen/spec.md`), instant Phase 1 local UI + lossless Event Replay, `0`-mismatch Plan Beta hydration, and Change 2 `wc_peer_*` Single-Writer worker sharing.
- Keep `ruff`, `pyright`, `scripts/check-docstrings.py`, and `pydoclint` passing across `packages/webcompy/src/webcompy/_mpy_renderer/` using built-in Python types (`str`, `int`, `bool`, `list`, `dict`, `tuple`, `object`, `None`, `str | None`) without `__future__` or `typing` imports.

**Non-Goals:**
- CLI/server build pipeline changes (`WebComPyBuildConfig.runtime_mode` and `_html.py` template switching belong to Change 5).
- Running any user component, router regex, or RPC serde code on MicroPython (all user & framework reactive layers run in the Pyodide App Worker).

## Decisions

### 1. Subpackage Layout & Static AST Conformance Gate (`webcompy._mpy_renderer`)
- **Decision**: Place the MicroPython runtime under `packages/webcompy/src/webcompy/_mpy_renderer/`:
  - `_gate.py`: `JsError`, `is_js_nullish`, Approach 1A `safe_call` / `safe_set` / `safe_get` / `safe_new`, global error hooks.
  - `_security.py`: `SecurityPolicyError(JsError)` and pure-Python opcode validator (`validate_patch_op`) testable directly on CPython without JS mocks.
  - `_loading.py`: `LoadingController` driving `#webcompy-loading` stages, trickle animation, stall watchdog, reload button, and fade/wake teardown.
  - `_phase1.py`: `build_plan_beta_snapshot` (`#webcompy-app`, `<head>`, `#__webcompy_data__`) and `Phase1ManifestRuntime` (`wc-manifest` local state bindings + Event Replay queue).
  - `_patch.py`: `PatchApplier` executing all 15 UI IR / JSONL v1 opcodes from Change 3 (`cr`, `ct`, `cc`, `sp`, `ins`, `rm`, `clr`, `at`, `pr`, `tx`, `on`, `off`, `call`, `title`, `nav`).
  - `_broker.py`: `MainThreadWorkerBroker` implementing `v0.0.17` 3-layer worker config resolution and Change 2 `wc_peer_*` `MessageChannel` P2P handoff.
  - `boot.py`: `boot_hybrid_main()` orchestrating Phase 1 -> App Worker spawn -> `boot_app` -> Phase 2 patches/events/`popstate`/broker.
  - `__init__.py`: CPython packaging helpers (`MPY_RENDERER_MODULES`, `iter_mpy_renderer_sources()`) with zero top-level `js` / `pyscript` imports (and lazy local `import js` / `from pyscript import ...` inside runtime entry functions or injected JS bridge objects so every `_mpy_renderer/_*.py` module is directly importable and unit-testable on CPython!).
- **Static AST Gate (`tests/test_mpy_subset_ast.py`)**: Parses every module in `_mpy_renderer` (excluding CPython-only packaging helpers if any, or enforcing across all modules!) to reject:
  - Forbidden imports: `__future__`, `typing`, `collections`, `dataclasses`, `contextvars`, `contextlib`, `enum`, `uuid`, `urllib`, `importlib`, `inspect`, `dis`.
  - Forbidden AST nodes: `ast.Match`, `ast.TypeAlias`, `type_params` (PEP 695).
  - Forbidden asyncio calls: `asyncio.wait_for`, `asyncio.Queue`, `asyncio.get_running_loop`.

### 2. Two-Tier Approach 1A JS-Boundary Gate (`_gate.py`)
- **Decision**:
  - Primary strict-CSP path: check `gate = getattr(js.window, "__wcp_js_gate", None)`; if `not is_js_nullish(gate)`, use `gate.call`, `gate.set`, `gate.get`, `gate. construct`.
  - Default dynamic path (when `__wcp_js_gate` is absent and CSP allows `js.Function` / WASM host functions): construct the four 5-line JS `try { return [true, ...]; } catch (e) { return [false, null, String(e && e.name || 'Error'), String(e && e.message || e)]; }` wrappers once at startup via `js.Function`.
  - Every DOM, `History`, `MessagePort`, and `PyWorker` operation inside `_mpy_renderer` routes through `safe_call` / `safe_set` / `safe_get` / `safe_new`, converting `[false, _, name, msg]` into `raise JsError(str(name), str(msg))`.

### 3. DOM Security Gatekeeper Rules (`_security.py`)
- **Decision**: Validate every decoded JSONL operation in `validate_patch_op(op)` *before* invoking `_gate.py`:
  1. **`cr` (`["cr", id, tag]`)**: Normalize `tag_lower = str(tag).strip().lower()`. Reject empty/invalid tag names and denylisted tags `("script", "object", "embed", "applet", "base")` with `SecurityPolicyError("Blocked element tag: " + tag_lower)`. (`<style>` and `<link>` remain allowed for WebComPy scoped CSS and stylesheet links; `<meta>` is allowed for SEO metadata subject to the `at` rule below.)
  2. **`at` (`["at", id, name, val_or_null]`)**: Normalize `attr_lower = _strip_ctrl_ws(str(name)).lower()`.
     - Reject any attribute starting with `"on"` (`len(attr_lower) >= 2 and attr_lower.startswith("on")`), `"srcdoc"`, or `"http-equiv"` (preventing `<meta http-equiv="refresh">` / CSP meta injection).
     - When `val_or_null is not None` and `attr_lower` is in `("href", "src", "xlink:href", "action", "formaction", "poster", "data", "background")`, normalize the URI prefix by stripping all ASCII whitespace and control characters (`ord(ch) <= 0x20`) and reject schemes starting with `"javascript:"`, `"vbscript:"`, or `"data:text/html"` (case-insensitive).
  3. **`pr` (`["pr", id, prop, val]`)**: Enforce strict allowlist `prop in ("value", "checked", "disabled", "selected", "indeterminate", "selectedIndex")`; reject `innerHTML`, `outerHTML`, `on*`, and any unlisted property.
  4. **`call` (`["call", id, method, args]`)**: Enforce strict allowlist `method in ("focus", "blur", "click", "scrollIntoView")`.
  5. **`nav` (`["nav", mode, url, state]`)**: Require `mode in ("push", "replace")` and reject `"javascript:"` / `"vbscript:"` / `"data:text/html"` URLs.
  6. **Violation Handling**: Raise `SecurityPolicyError("SecurityError", message)` caught per instruction in `PatchApplier.apply_batch`, which records the error and posts `{"type": "dom_err", "batch_id": batch_id, "op_index": idx, "op": kind, "name": "SecurityError", "message": message}` to the App Worker while continuing to apply valid subsequent instructions in the batch.

### 4. Phase 1 Local UI, Lossless Event Replay & Python Loading Controller (`_phase1.py`, `_loading.py`)
- **Decision**:
  - **Python Loading Controller**:
    - Attaches to `#webcompy-loading` immediately at MicroPython startup (~210–300 ms, before CSS `--wc-delay: 350ms` reveals any chrome!).
    - Listens to App Worker boot milestones (spawn start → `runtime_download`, `PyWorker.ready` → `runtime_ready`, `wc_init` / `boot_app` sent → `app_start`, `hydrated` received → completion) plus `window` `py:progress` events if fired, updating `[data-wc-status]`, `[data-wc-substatus]`, and `[data-wc-bar]` (`--wc-progress` via an `asyncio.sleep(0.05)` loop computing `ceiling * (2 / pi) * atan(elapsed / 6)` when `prefers-reduced-motion: reduce` is `False`).
    - Runs an `asyncio.sleep(timeout_seconds)` watchdog task guarded by an incremented integer `activity_seq` counter (no `asyncio.wait_for`), unhiding `[data-wc-timeout]` only if `activity_seq` has not advanced and `completed` is `False`.
    - Upon `hydrated` + Event Replay completion, executes the exact `loading-screen` removal contract (`data-wc-complete=""`, `.wc-fading`, `body.wc-booting` → `wc-waking`, removing `aria-busy`/`inert` on mount root, awaiting `fade_out_ms / 1000` and wake remainder, removing `#webcompy-loading`).
  - **Phase 1 `wc-manifest` & Event Replay**:
    - Reads `<script id="wc-manifest" type="application/json">` (`{"v": 1, "app_worker": {...}, "loading": {...}, "states": [[key, init_val], ...], "bindings": [...], "listeners": [...]}` — accepting both list-of-pairs and dict `states` for ergonomics).
    - Local actions (`mode == "local"`, e.g., `["toggle", state_key]` or `["set", state_key, value]`) update `local_states` and reflect bound attributes/classes/text synchronously in Phase 1.
    - Replay listeners (`mode == "replay"`) record `[node_id, event_type, captured_event_dict]` while `phase2_active` is `False` (capping queue length at a generous safety bound such as `256` events).
    - When `boot_app` is sent to the App Worker, it includes the latest `local_states`. When the App Worker replies `{"type": "hydrated"}` (after flushing its initial `on` listener registrations!), MicroPython detaches all temporary Phase 1 listeners and replays each queued event directly through the newly registered Phase 2 handler IDs for `(node_id, event_type)` (preserving captured `value`/`checked`/mouse/key properties without synthesizing fake DOM clicks that could re-trigger unintended side effects, falling back to `safe_call(el, "click")` only if needed!).Wait—delivering queued replay events as `ev` envelopes matching registered `(node_id, event_type)` handlers on the hydrated App Worker works for **all** event types (`click`, `input`, `change`, `submit`, `keydown`), not just `click`! That's strictly more general and cleaner than Stage 2's `el.click()`!

### 5. Unified `wc_peer_*` Compute Worker Broker (`_broker.py`)
- **Decision**:
  - `MainThreadWorkerBroker` tracks:
    - `_shared_workers`: `worker_name -> {"worker": py_worker, "ctrl_port": port1, "ready": bool, "ready_waiters": [...], "refs": set_of_holder_ids}`
    - `_dedicated_leases`: `lease_id -> {"worker_name": name, "owner_id": caller_id, "worker": py_worker, "ctrl_port": port1}`
  - Implements `v0.0.17`'s exact 3-layer config normalization in pure MicroPython (`script[type="py"][config]` `{}` fallback -> `<meta name="webcompy-worker-configs">[name]` -> request `config` override when `inherit_config` is `True`; request `config` only when `inherit_config` is `False`; origin-prefixing leading-`/` URLs; omitting empty `packages`; defaulting `sync_main_only=True` and `experimental_create_proxy="auto"`; forwarding `version` or `interpreter` to `PyWorker`).
  - Handles `wc_peer_request` identically whether the sender is `"__app__"` (the Pyodide App Worker's `BrokeredWorkerPort`) or any spawned Compute Worker (`inject_worker_peer`):
    1. Rejects `req["target"] == sender_name` immediately with `wc_peer_error`.
    2. Spawns or awaits the shared (or dedicated) target `PyWorker` and its `wc_init` / `__webcompy_ready__` control handshake (attaching this broker's `wc_peer_request` / `wc_peer_release` handler to the target's control port as well, enabling multi-hop `App Worker -> Worker A -> Worker B` topologies!).
    3. Allocates `ch = safe_new(js.MessageChannel)`, posts `{"type": "wc_peer_attach"}` with `[ch.port2]` to the target worker's control port, and posts `{"type": "wc_peer_ready", "req_id": req_id, "lease_id": lease_id}` with `[ch.port1]` to the caller's control port.

## Risks / Trade-offs

- **[Risk] MicroPython regex limitations (`ValueError: regex too complex`)** → **Mitigation**: `_mpy_renderer` uses **zero `re` module imports**! URI scheme checks, attribute prefix checks, and URL origin resolution use simple string methods (`.strip()`, `.lower()`, `.startswith()`, `ord(c) <= 0x20` loops), eliminating MicroPython regex failures completely.
- **[Risk] Listener memory leaks when subtrees are removed via `rm` or `clr`** → **Mitigation**: `_patch.py` walks removed DOM subtrees (or indexes registered `(node_id, event_type, hid)` entries per `node_id` and parent-child map) so `rm` and `clr` detach and release any `_listeners` proxies owned by removed descendants.
