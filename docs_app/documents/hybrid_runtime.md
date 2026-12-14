---
title: Hybrid Runtime Mode
description: Opt into MicroPython main-thread rendering paired with a Dedicated Pyodide App Worker for sub-300 ms interactive startup, strict-CSP compliance, and COOP/COEP-free deployment.
---

# Hybrid Runtime Mode (Experimental)

> **Experimental**: `runtime_mode="micropython-worker"` is an experimental opt-in client topology. While it shrinks the initial main-thread runtime payload (`~0.5 MB` MicroPython WASM), every interactive SPA route transition and reactive DOM mutation must cross the Worker-to-main-thread `MessageChannel` / UI IR bridge, which can feel less snappy than single-thread Pyodide during frequent SPA navigation. Most applications—including the WebComPy documentation site itself—should use the default `runtime_mode="pyodide"`.

WebComPy supports two client runtime modes from the same Python codebase:

- **`runtime_mode="pyodide"` (framework default, recommended)**: Single-thread Pyodide running directly on the browser main thread. Provides synchronous main-thread DOM updates, direct JS/DOM interop (`js.document`, `js.window`), and snappy SPA route transitions once hydrated.
- **`runtime_mode="micropython-worker"` (experimental opt-in)**: A lightweight MicroPython `v1.28+` renderer (`<script type="mpy">`, `< 20 KB` `webcompy_mpy-*.zip`, `~0.5 MB` WASM) owns the browser main thread while your full WebComPy application runs off the main thread inside a Dedicated Pyodide Web Worker (`WorkerAppRenderContext`).

Use this guide to understand the trade-offs of `micropython-worker`, how Two-Phase Boot and Event Replay work, and which hybrid-compatible coding and testing idioms apply.

## Choosing between `"pyodide"` and `"micropython-worker"`

| Dimension | `"pyodide"` (default, recommended) | `"micropython-worker"` (experimental opt-in) |
|---|---|---|
| Main-thread engine | Pyodide (`~10 MB` WASM) | MicroPython `v1.28+` (`~0.5 MB` WASM + `< 20 KB` `webcompy_mpy-*.zip`) |
| App Python execution | Browser main thread | Dedicated Pyodide Web Worker (`WorkerAppRenderContext`) |
| Main-thread UI & SPA responsiveness | Direct synchronous DOM updates and snappy SPA navigation after boot | Off-main-thread execution, but Worker ⇄ main-thread IPC adds latency on interactive SPA transitions |
| Phase 1 instant interactivity | After Pyodide boots | Immediate via `wc-manifest` declarative `data-wc-*` attributes + lossless Event Replay |
| Direct `js.document` / `js.window` access | Available on main thread | Not available in worker; use WebComPy ports (`StoragePort`, `DomNodeRef`, `use_worker`, etc.) |
| CSP & static hosting | Standard PyScript | Strict-CSP (`window.__wcp_js_gate`, zero `'unsafe-eval'`) and `COOP`/`COEP`-free static hosting |

Keep the default `"pyodide"` mode for production apps unless you specifically need to experiment with `wc-manifest` Phase 1 interactivity or off-main-thread app execution and accept the IPC overhead on SPA updates.

## Opt-in configuration and CLI overrides

Enable Hybrid Runtime Mode in `webcompy_config.py` via `WebComPyBuildConfig.runtime_mode`:

```python
import my_app.app as app_module
from webcompy_cli.config import WebComPyBuildConfig

config = WebComPyBuildConfig(
    app_module,
    standalone=True,
    wheel_mode="split",
    runtime_mode="micropython-worker",
)
```

You can override the configured mode per invocation with `--runtime-mode` across `start`, `generate`, `prebuild`, and `inspect serve` (see [CLI Reference](/documents/server/cli-reference) and [Project Configuration](/documents/server/project-configuration)):

```bash
uv run python -m webcompy start --dev --runtime-mode micropython-worker
uv run python -m webcompy generate --runtime-mode micropython-worker --dist ./dist
uv run python -m webcompy prebuild --runtime-mode micropython-worker --out .webcompy-build
uv run python -m webcompy inspect serve --source app --runtime-mode micropython-worker --port 0
```

Switching back to single-thread Pyodide is always a one-line change in `webcompy_config.py` or `--runtime-mode pyodide`.

## Two-Phase Boot and lossless Event Replay

Hybrid pages execute in two seamless phases coordinated by `<script type="application/json" id="wc-manifest">` and `<script type="mpy">` (`webcompy._mpy_renderer.boot.boot_hybrid_main()`):

1. **Phase 1 — MicroPython main thread (`< 300 ms`)**:
   - The server pre-renders SSR/SSG HTML into `#webcompy-app` and embeds `wc-manifest` alongside the lightweight `webcompy_mpy-*.zip` archive.
   - MicroPython takes over `#webcompy-loading` (see [Loading Screen](/documents/advanced/loading-screen)) and activates declarative `wc-manifest` controls immediately before Pyodide finishes loading:
     - `data-wc-state`: Declares initial local boolean/string UI states on an element.
     - `data-wc-bind-*`: Binds attributes (`data-wc-bind-attr`), classes (`data-wc-bind-class`), or visibility (`data-wc-bind-show`) to Phase 1 state.
     - `data-wc-local`: Mutates Phase 1 local state directly on click/change (for example, opening a mobile navigation drawer or toggling an inspector panel while the worker warms up).
     - `data-wc-replay`: Buffers early user clicks/inputs in FIFO order so interactions performed before hydration are never lost.
   - Concurrently, MicroPython spawns the Dedicated Pyodide App Worker (`/_webcompy-worker/_wc_app_worker-*.py`) and opens a dedicated `MessageChannel` pair for UI IR streaming.
2. **Phase 2 — Pyodide App Worker hydration**:
   - The App Worker boots `WorkerAppRenderContext` (via `run_app_worker(app)`), adopts the SSR/SSG snapshot (`head_snapshot`, `body`, and transferred `use_state` / `use_async_result` payloads — see [Hydration & Data Transfer](/documents/advanced/hydration-and-transfer)), and flushes the initial UI IR patch batch.
   - Upon receiving `"hydrated"`, the MicroPython renderer detaches Phase 1 handlers, replays every buffered `data-wc-replay` event in order against the hydrated live handlers, and completes `#webcompy-loading`.

## Security Gatekeeper, strict-CSP, and static hosting

All DOM mutations from the App Worker travel over `MessageChannel` as compact **UI IR / JSONL v1** opcodes applied by `webcompy._mpy_renderer`:

- **DOM Security Gatekeeper**: `PatchApplier` enforces an explicit tag/attribute/URL/namespace allow-list, blocking `<script>`, `<object>`, `<embed>`, `<applet>`, `<base>`, inline `on*` event attributes, `srcdoc`/`http-equiv` attributes, `javascript:`/`vbscript:`/`data:text/html` URLs, and writes to inert host runtime nodes (`<script>`, `<template>`, `#wc-manifest`).
- **Strict-CSP without `'unsafe-eval'`**: `generate_html()` installs a small non-`eval` helper (`window.__wcp_js_gate`) using `Reflect.construct` for custom-element registration and safe JS property/method invocation. No `eval()`, `new Function()`, or `'unsafe-eval'` CSP relaxation is required.
- **No `COOP`/`COEP` headers required**: Because all communication uses asynchronous `MessageChannel` and structured-clone/Transferable messaging (never `SharedArrayBuffer` or `Atomics.wait`), hybrid sites deploy directly to GitHub Pages, Cloudflare Pages, Netlify, and S3/CloudFront. See [Serving Modes](/documents/server/serving-modes) for cache headers and preload hints.

## Hybrid-compatible coding patterns

Most WebComPy components, signals, routers, transitions, teleports, and UI primitives work identically in both `"pyodide"` and `"micropython-worker"` modes. Follow these four patterns to keep application code 100% portable:

1. **Use `is_live_client()` instead of `ENVIRONMENT == "pyscript"`**:
   Inside the Pyodide App Worker, `ENVIRONMENT == "other"` and `IS_WORKER == True`, while `webcompy.utils.is_live_client()` returns `True` in both main-thread Pyodide and the Hybrid App Worker (and `False` during CPython/Emscripten SSR). See [Compatibility Notes](/documents/migration/compatibility-notes).

```python
from webcompy.utils import is_live_client

if is_live_client():
    # Runs in both main-thread pyodide and micropython-worker App Worker,
    # and never runs during SSR/SSG pre-rendering.
    ...
```

2. **Use `StoragePort` / `use_local_storage` / `use_session_storage` instead of `js.localStorage`**:
   `use_local_storage()` and `use_session_storage()` resolve `STORAGE_PORT_KEY` (`StoragePort`), which transparently bridges to host storage and cross-tab `storage` events in hybrid mode. See [Storage](/documents/basic/storage) and [Dependency Injection Deep Dive](/documents/advanced/dependency-injection-deep-dive).

3. **Measure layout asynchronously with `await ref.get_bounding_client_rect()`**:
   Direct synchronous DOM geometry reads do not cross worker boundaries. Use `DomNodeRef.get_bounding_client_rect()` to receive a `BoundingClientRect` `TypedDict` in both runtime modes (see [Elements & Events](/documents/basic/elements-and-events)):

```python
from webcompy.elements import DomNodeRef

card_ref = DomNodeRef()
rect = await card_ref.get_bounding_client_rect()
width_px = rect["width"]
```

4. **Use P2P `MessageChannel` workers via `use_worker()` and `inject_worker_peer()`**:
   When the App Worker spawns a compute `WebWorker`, the MicroPython main thread brokers a direct `MessageChannel` between the two Pyodide workers so heavy binary payloads flow peer-to-peer without crossing the main thread. Compute workers can also request peer workers directly via `inject_worker_peer("target", shared=True)`. See [Web Workers](/documents/advanced/web-workers).

## Testing hybrid applications

- **Tier 1 (Browserless unit & loopback tests)**: Use `TestRenderer` with `FakeStoragePort` (`STORAGE_PORT_KEY`) and `InProcessWorkerPort(parent_scope=..., shared=True)` for fast component and worker tests, or pair `WorkerAppRenderContext` with `InMemoryRemoteTransport` to assert exact UI IR patches and event dispatch in pure CPython (see [Testing](/documents/server/testing)).
- **Tier 3 (Playwright E2E)**: Run Playwright suites against `webcompy start --runtime-mode micropython-worker` or `webcompy generate --runtime-mode micropython-worker`, or pass `--runtime-mode micropython-worker` to `scripts/run-e2e-tests.sh`.

## Next steps

- Try the live interactive [Hybrid Runtime Showcase](/documents/examples/hybrid-runtime) running MicroPython on the main thread with a Pyodide App Worker and P2P Compute Worker.
- Explore background RPC, worker DI scopes, and `inject_worker_peer()` in [Web Workers](/documents/advanced/web-workers).
- Customize Phase 1 loading handoff in [Loading Screen](/documents/advanced/loading-screen).
- Review SSR snapshot adoption and `use_state` transfer in [Hydration & Data Transfer](/documents/advanced/hydration-and-transfer).
- Configure `runtime_mode` and inspect build artifacts in [Project Configuration](/documents/server/project-configuration) and [Serving Modes](/documents/server/serving-modes).
- Test with `FakeStoragePort`, `InProcessWorkerPort`, and `InMemoryRemoteTransport` in [Testing](/documents/server/testing).
- Full API: [App & Components API](/documents/api/app-and-components) and [Server, CLI, RPC & Ports API](/documents/api/server-and-cli).
