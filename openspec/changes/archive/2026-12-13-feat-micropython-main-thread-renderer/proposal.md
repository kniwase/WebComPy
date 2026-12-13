# Proposal

## Why

Changes 1–3 established `ContextVar`-scoped live-client detection (`is_live_client()`), the unified `wc_peer_*` multi-channel P2P worker protocol, and the Pyodide App Worker runtime (`WorkerAppRenderContext`, `RemoteDOMPort`, `RemoteHistoryPort`, `RemoteCustomElementPort`, `BrokeredWorkerPort`) speaking the closed UI IR / JSONL v1 protocol. Change 4 delivers the main-thread counterpart: a lightweight, user-code-zero **MicroPython (`type="mpy"`, ~446 KB uncompressed WASM) main-thread renderer and worker broker**.

Keeping the main-thread renderer in Python (MicroPython) rather than pure JavaScript preserves WebComPy's core Python-end-to-end philosophy while cutting initial interactive Phase 1 startup by ~92% (`~210–300 ms` vs. `2.5–4.2 s` for main-thread Pyodide on Chromium 156 + PyScript `2026.7.3`) and isolating all user and third-party Python code inside Web Workers without ambient `window`/`document` access. Implementing this safely in MicroPython `v1.28.0` requires addressing five verified runtime and security constraints:

1. **MicroPython WASM JS-exception stack corruption**: Uncaught JavaScript DOM exceptions bypass MicroPython `try/except` blocks (and JS-to-Python trampolines corrupt NLR state with `Infinity`). Every JS/DOM interaction must pass through an explicit JS-boundary gate (Approach 1A, with a strict-CSP `window.__wcp_js_gate` hook) converting failures into Python `JsError(Exception)` values before returning to WASM.
2. **Defense-in-depth DOM Security Gatekeeper**: Because the main thread is the sole holder of live DOM authority, its JSONL patch boundary must reject dangerous tags (`<script>`, `<object>`, `<embed>`, `<applet>`, `<base>`), `<meta http-equiv>`, `srcdoc`, `on*` inline handler attributes/properties, `javascript:` / `vbscript:` / `data:text/html` URIs, and non-allowlisted property/method calls, reporting `SecurityError` back via `dom_err` without exposing `innerHTML`.
3. **Phase 1 instant interactivity, Event Replay & Python Loading Controller**: Before the Pyodide App Worker finishes booting (`Phase 2`), MicroPython (`< 300 ms`, ahead of the default `350 ms` loading grace period) must snapshot SSR DOM for Plan Beta hydration, execute declarative `wc-manifest` local UI toggles immediately, queue early user clicks/inputs for lossless Phase 2 Event Replay, and drive the `#webcompy-loading` progress stages, stall watchdog, and wake-up transition in Python without an inline 150-line JS controller.
4. **Unified `wc_peer_*` Compute Worker Broker**: Neither the Pyodide App Worker (`use_worker` via `BrokeredWorkerPort`) nor Compute Workers (`inject_worker_peer`) can invoke `pyscript.PyWorker` or read `<meta name="webcompy-workers">` / `<meta name="webcompy-worker-configs">` directly. MicroPython must broker `wc_peer_request` / `wc_peer_attach` / `wc_peer_ready` / `wc_peer_error` / `wc_peer_release` using `v0.0.17`'s 3-layer config merging and transfer `MessageChannel` endpoints so all post-handshake RPC and binary `ArrayBuffer` traffic flows P2P (`0` MicroPython relay frames, avoiding MicroPython's `46 ms / 64 KB` binary conversion bottleneck).
5. **MicroPython language & FFI divergence**: MicroPython `v1.28.0` lacks `from __future__ import annotations`, `typing`, `dataclasses`, `contextvars`, `contextlib`, `asyncio.Queue`, `asyncio.wait_for`, `asyncio.get_running_loop`, `len(JsProxy)`, `ffi.to_js(..., dict_converter=...)`, and insertion-ordered `dict` guarantees, and evaluates `bool(js.undefined)` as `True`. These rules must be mechanically enforced by both static AST tests and real Chromium MicroPython browser probes.

## What Changes

- **Isolated MicroPython Renderer Subpackage (`packages/webcompy/src/webcompy/_mpy_renderer/`, `micropython-renderer`)**:
  - Author a self-contained MicroPython-compatible internal subpackage (`_gate.py`, `_security.py`, `_loading.py`, `_phase1.py`, `_patch.py`, `_broker.py`, `boot.py`, plus CPython bundle/source helpers in `__init__.py`) strictly adhering to the MicroPython `v1.28.0` language/stdlib subset (enforced by an automated AST conformance test `tests/test_mpy_subset_ast.py`).
- **Approach 1A JS-Boundary Gate & DOM Security Gatekeeper (`_gate.py`, `_security.py`, `micropython-renderer`, `error-handling`)**:
  - Implement `JsError(name, message)`, `is_js_nullish(v)` (`v is None or v is js.undefined`), and `safe_call` / `safe_set` / `safe_get` / `safe_new` backed by `window.__wcp_js_gate` when pre-installed (strict CSP without `'unsafe-eval'`) or `js.Function` fallback, plus global `error` / `unhandledrejection` safety listeners.
  - Enforce the DOM Security Gatekeeper on every JSONL op before DOM execution: block `<script>`, `<object>`, `<embed>`, `<applet>`, `<base>`; block `http-equiv` on `<meta>` and `srcdoc` on frames; block `on*` attributes/properties; block `javascript:`, `vbscript:`, and `data:text/html` URIs (after stripping ASCII control/whitespace characters) on URI-bearing attributes; restrict `pr` to `{"value", "checked", "disabled", "selected", "indeterminate", "selectedIndex"}` and `call` to `{"focus", "blur", "click", "scrollIntoView"}`; never expose `innerHTML`; and report `JsError` / `SecurityError` per op via `dom_err` without aborting remaining ops or corrupting the MicroPython VM.
- **Phase 1 Plan Beta Snapshot, `wc-manifest` Local UI, Event Replay & Python Loading Controller (`_phase1.py`, `_loading.py`, `micropython-renderer`, `loading-screen`)**:
  - Walk `#webcompy-app` (or configured mount selector) and `<head>` in one pass to build the `nodes` registry (`"__head__"`, `"__body__"`, `"__doc__"`, `"__win__"`), extract `#__webcompy_data__`, and serialize the Plan Beta snapshot.
  - Parse `<script id="wc-manifest" type="application/json">` to execute Phase 1 local UI state bindings immediately (`< 1 ms`) and record pre-hydration `replay` interactions in an ordered list replayed losslessly onto hydrated Phase 2 listeners after `boot_app` -> `hydrated` handoff.
  - Port `#webcompy-loading` progress stages (`runtime_prepare` -> `app_start`), localized stage messages, `--wc-progress` smooth trickle, `prefers-reduced-motion` handling, MicroPython-safe `timeout_seconds` stall watchdog + `[data-wc-reload]`, and `fade_out_ms` / `wc-waking` completion teardown into `_loading.py`.
- **Phase 2 UI IR / JSONL v1 Patch Applier & `wc_peer_*` Worker Broker (`_patch.py`, `_broker.py`, `boot.py`, `micropython-renderer`)**:
  - Apply all 15 UI IR / JSONL v1 opcodes (`cr`, `ct`, `cc`, `sp` UTF-16 `splitText`, `ins`, `rm`, `clr`, `at`, `pr`, `tx`, `on`, `off`, `call`, `title`, `nav`), execute synchronous `preventDefault`/`stopPropagation`/`capture` flags on real DOM events, forward `ev` and `popstate` messages to the Pyodide App Worker, and release listener proxies on `off`/`rm`/`clr`.
  - Implement the main-thread `wc_peer_*` worker broker resolving `<meta name="webcompy-workers">` and `v0.0.17` 3-layer `<meta name="webcompy-worker-configs">`, pooling shared Single-Writer `PyWorker`s and tracking dedicated `lease_id` `PyWorker`s, and transferring `MessageChannel` ports directly between the App Worker and Compute Workers (or between two Compute Workers) with zero post-handshake MicroPython RPC relay.
- **CPython Unit Tests & Non-COI Chromium MicroPython Probe (`tests/test_mpy_*.py`, `tests/browser/probes/test_probe_micropython_renderer.py`, `browser-probes`)**:
  - Test `_security.py`, `_phase1.py`, `_patch.py`, `_loading.py`, and `_broker.py` on CPython using a mock `js`/`pyscript` bridge, and add `tests/browser/probes/test_probe_micropython_renderer.py` executing real `<script type="mpy">` MicroPython `v1.28.0` + Pyodide `PyWorker`s in headless Chromium (`crossOriginIsolated == False`).

## Capabilities

### New Capabilities

- `micropython-renderer`: Defines the MicroPython `v1.28.0` main-thread runtime subset, Approach 1A JS-boundary exception gate, DOM security gatekeeper, Phase 1 Plan Beta snapshot / `wc-manifest` local UI / Event Replay, Phase 2 UI IR / JSONL v1 patch applier, and `wc_peer_*` P2P worker broker.

### Modified Capabilities

- `browser-probes`: Add `test_probe_micropython_renderer.py` verifying MicroPython FFI traps (`js.undefined`, `len(JsProxy)`, 50 consecutive trapped `JsError`s), DOM security gatekeeper rejections, Phase 1 `< 350 ms` startup & Event Replay, 500-op JSONL patch latency, and `wc_peer_*` P2P zero-copy brokering in non-COI headless Chromium.
- `error-handling`: Specify containment of main-thread JS DOM exceptions and security policy rejections inside the Approach 1A / security gate and structured `dom_err` delivery to the App Worker without MicroPython VM NLR corruption.
- `loading-screen`: Specify the Python-driven `#webcompy-loading` controller inside the MicroPython main-thread runtime preserving full visual, accessibility, stage-progress, stall-watchdog, and wake-up parity with the JS controller.

## Known Issues Addressed

- **None directly from `openspec/config.yaml` Known Issues**: Signal granularity, Component MD5 IDs, VDOM diffing, main-thread `BrowserHistoryPort.__del__`, and general per-API probing remain unchanged. Note that inside `_mpy_renderer`, `popstate` and DOM listener cleanup are explicitly managed with defensive `if hasattr(proxy, "destroy"): proxy.destroy()` handling matching MicroPython/Pyodide proxy differences.

## Non-goals

- Adding `WebComPyBuildConfig.runtime_mode = "pyodide" | "micropython-worker"`, CLI MicroPython asset packaging, `webcompy_server/_html.py` `<script type="mpy">` / `<head>` preload emission, or dual-mode E2E test harness switching (deferred to Change 5: `feat-hybrid-runtime-mode-cli-and-server`).
- Automatic AST extraction of arbitrary Python event handlers into `wc-manifest` rules (Phase 1 `wc-manifest` consumes explicit declarative manifest entries emitted in Change 5).
- Extended bidirectional remote ports (`CookiePort` writes, `StoragePort`, `MediaQueryPort` change events, `ScrollRestoration`, `TransitionPort`, `ResourcePort`, `CustomElementPort` external JS attribute reactions, `FilePort`/`DownloadPort` bridges — deferred to Change 6).

## Impact

- **Core Package (`packages/webcompy/src/webcompy/_mpy_renderer/`)**: `__init__.py`, `_gate.py`, `_security.py`, `_loading.py`, `_phase1.py`, `_patch.py`, `_broker.py`, `boot.py` (private internal subpackage; zero impact on existing `pyodide` mode imports or public API surface).
- **Tests (`tests/`)**:
  - `tests/test_mpy_subset_ast.py` (static AST enforcement of MicroPython `v1.28.0` compatibility rules).
  - `tests/test_mpy_renderer_unit.py` (CPython mock-JS unit tests for Approach 1A gate, DOM security gatekeeper, Plan Beta snapshot, Phase 1 local UI + Event Replay, JSONL patch applier, Python loading controller, and `wc_peer_*` broker config merging & lease tracking).
  - `tests/browser/probes/test_probe_micropython_renderer.py` (real Chromium + PyScript `type="mpy"` + Pyodide `PyWorker` non-COI probe).
