# Design

## Context

See `proposal.md` (`Why`) for motivation. WebComPy's architecture keeps component rendering and DOM reactivity on the Pyodide main thread while delegating heavy computation and third-party WASM/pure-Python dependencies to dedicated Pyodide Web Workers (`type="pyodide"`) in subsequent changes without requiring `COOP`/`COEP` headers or `SharedArrayBuffer`. Supporting typed procedure calls in a browser Web Worker requires two clean foundational changes before introducing `WorkerPort`/`WorkerDefinition`/`WorkerClient`:

1. **Worker runtime detection & main-thread API isolation**: Over 60 sites across `packages/webcompy/src/webcompy/` gate browser DOM/window/hydration behavior on `ENVIRONMENT == "pyscript"`. Currently, `webcompy.utils._environment` marks every Emscripten runtime where `pyscript` is importable as `ENVIRONMENT = "pyscript"`, and `webcompy.logging` unconditionally reads `pyscript.context.window.console` when `ENVIRONMENT == "pyscript"`. Inside a Pyodide Web Worker, `window` and `document` do not exist (`context.window` touches main-thread proxy mechanics requiring COI/`SharedArrayBuffer` unless avoided), and `RenderContext` / DI scopes do not exist for `webcompy.aio._aio.aio_run`.
2. **Transport-neutral JSON-RPC codec & dispatcher extraction**: `webcompy_server.rpc._dispatcher` and `_streams.py` mix Starlette ASGI/HTTP/WebSocket mechanics with pure-Python JSON-RPC 2.0 envelope validation, parameter decoding, meta allowlist checks, procedure invocation, and streaming generator cleanup. Meanwhile `webcompy/rpc/_ws_client.py` and `_contracts.py` import `_encode_params` and `_resolve_single` privately from HTTP-specific `webcompy/rpc/_client.py`. Extracting the transport-neutral layers into `webcompy.rpc` lets both the server endpoints and future in-browser workers share identical semantics.

## Goals / Non-Goals

**Goals:**
- Distinguish all four runtime environments cleanly via `IS_EMSCRIPTEN`, `IS_WORKER`, and `ENVIRONMENT` without breaking any existing `if ENVIRONMENT == "pyscript":` or `if browser:` guard.
- Keep `webcompy` imports, `webcompy.logging`, and `webcompy.aio._aio.aio_run` error-free and warning-free inside a non-COI Pyodide Web Worker (`sync_main_only=True`).
- Codify non-COI `PyWorker` startup, `MessageChannel` `port2` ownership transfer, bidirectional messaging, `ArrayBuffer` `Transferable` transfer, `worker.terminate()`, and worker-side `IS_WORKER`/`webcompy.logging` behavior in a hard-gate browser probe on pinned PyScript (`2026.7.3`).
- Extract transport-neutral client codecs (`webcompy/rpc/_envelope.py`) and transport-neutral dispatch + shared stream execution (`webcompy/rpc/_dispatch.py`) with zero `webcompy-server` or Starlette imports, preserving all existing `webcompy_server.rpc` and `webcompy.rpc` exports and tests.

**Non-Goals:**
- Implementing `WorkerPort`, `WorkerDefinition`, `WorkerRegistry`, `WorkerClient`, `use_worker`, or `TestRenderer` `InProcessWorkerPort` (deferred to Change 2).
- Adding a shared RPC client base class across HTTP, WebSocket, and Worker transports.
- Updating `webcompy-cli` wheel/zip/lockfile/HTML pipelines for worker packages (deferred to Change 3).
- Supporting MicroPython (`type="mpy"`) workers or `Coincident` synchronous COI proxies.
- Promoting `_envelope` or `_dispatch` internals into `webcompy.rpc.__all__`.

## Decisions

### 1. Environment Matrix & `_is_worker()` Detection (`webcompy.utils._environment`)
- **Decision**: Add `IS_WORKER: Final[bool]` to `packages/webcompy/src/webcompy/utils/_environment.py` (with PEP 224 attribute docstring) and re-export it in `webcompy/utils/__init__.py`:
  ```text
  Runtime                         IS_EMSCRIPTEN   IS_WORKER   ENVIRONMENT
  -----------------------------------------------------------------------
  Browser Main (PyScript)         True            False       "pyscript"
  Browser Worker (PyScript)       True            True        "other"
  Server Emscripten (CF Worker)   True            False       "other"
  Standard CPython (Server/CLI)   False           False       "other"
  ```
  - `_is_worker()` returns `True` only when `_is_emscripten()` and `_has_pyscript()` are `True` and `bool(getattr(pyscript_mod, "RUNNING_IN_WORKER", getattr(getattr(pyscript_mod, "context", None), "RUNNING_IN_WORKER", False)))` evaluates to `True`.
  - `_get_environment()` returns `"pyscript"` iff `_is_emscripten() and _has_pyscript() and not _is_worker()`, and `"other"` otherwise.
- **Empirical Verification (`PyScript 2026.7.3` via `webcompy inspect pyexec`)**:
  - Confirmed on main thread: `getattr(pyscript, "RUNNING_IN_WORKER", None) is False`.
  - Confirmed inside non-COI (`sync_main_only=True`) `PyWorker`: importing `pyscript` does not access `window` or trigger `SharedArrayBuffer`, `pyscript.RUNNING_IN_WORKER is True`, `hasattr(js, "window") is False`, `hasattr(js, "document") is False`, and `hasattr(js, "console") is True`.
  - Because `IS_WORKER` triggers an immediate `import pyscript` only when `IS_EMSCRIPTEN and _has_pyscript()`, standard CPython servers and threadless Emscripten server runtimes without PyScript still never import `pyscript`, and `perf-pyodide-cold-start` lazy top-level `webcompy/__init__.py` semantics remain untouched (importing `webcompy` still does not load `webcompy.utils`).
- **Alternatives Considered**:
  - Introducing `ENVIRONMENT = "pyscript_worker"` as a third string literal. Rejected because 60+ guards already branch cleanly on `ENVIRONMENT == "pyscript"` (`True` for DOM/window/hydration main-thread, `"other"` elsewhere); adding a third `ENVIRONMENT` literal would weaken `Literal["pyscript", "other"]` typing for every consumer without benefit.

### 2. Worker-Safe `webcompy.logging` and `webcompy.aio._aio.aio_run`
- **Decision**:
  - **`webcompy/logging.py`**: When `ENVIRONMENT == "pyscript"`, retain `context.window.console`. Add `elif IS_WORKER:` importing `js` and assigning `_handler = js.console` directly (never touching `pyscript.context.window`), falling through to `_getLogger("uvicorn")` on non-PyScript runtimes.
  - **`webcompy/aio/_aio.py`**: Keep `_aio_run_browser` (`ENVIRONMENT == "pyscript"`) and `_aio_run_server` otherwise, and select `_aio_run_worker` when `IS_WORKER` is `True`:
    - `_aio_run_worker(coro)` schedules `asyncio.ensure_future(coro)` directly onto the running Pyodide worker WebLoop and retains the task reference in `_aio_run_worker_tasks` (removed on done callback) so garbage collection cannot cancel unreferenced background coroutines, without entering `_schedule_via_port_or_fallback()` (avoiding `"aio_run called outside render context"` warnings and avoiding `asyncio.run()` which throws in Emscripten).
    - `_resolve_async_callback` already accepts `if IS_EMSCRIPTEN or ENVIRONMENT == "pyscript":` and invokes `aio_run(...)`, so it automatically inherits worker support.
- **Alternatives Considered**: Introducing a `LoggingPort` or dummy worker `RenderContext`. Rejected as unnecessary overhead over direct `js.console` / `_aio_run_worker` branching.

### 3. Non-COI `PyWorker` + `MessageChannel` Browser Probe (`tests/browser/probes/test_probe_worker_messaging.py`)
- **Decision**: Add `tests/browser/probes/test_probe_worker_messaging.py` verifying on the headless Chromium harness (which serves without `COOP`/`COEP` headers) under pinned `PYSCRIPT_VERSION`:
  - `PyWorker(blob_url, type="pyodide", config={"sync_main_only": True, "experimental_create_proxy": "auto", ...})` starts cleanly from a `blob:` Python script URL without `SharedArrayBuffer`.
  - When parent `py-config` supplies relative URLs (such as `/_webcompy-assets/{version}/pyodide/pyodide.mjs` and `pyodide-lock.json`), prefixing `str(js.location.origin)` produces worker-resolvable URLs inside `blob:` workers.
  - Waiting on `await worker.ready` before transferring `[channel.port2]` via `worker.postMessage(init_tag_obj, to_js([channel.port2]))` establishes a dedicated `MessageChannel` whose worker handler binds `from polyscript import xworker; xworker.onmessage = ...` to intercept the `wc_init` tag so PolyScript's built-in `xworker.onmessage` dispatcher delivers `event.ports[0]` without throwing or posting an `Error` back to `worker.onerror`.
  - Exercise inside the probe: bidirectional structured message round-trips over `port1`/`port2`, bidirectional `ArrayBuffer` `Transferable` transfer verifying sender `byteLength == 0` after transfer and byte fidelity on receiver, worker-side `import webcompy; webcompy.utils.IS_WORKER is True`, `webcompy.utils.ENVIRONMENT == "other"`, `webcompy.logging.info(...)`, and `worker.terminate()` cleanup with zero console errors.
- **Conformance Note**: Per `browser-test-harness/spec.md` and `browser-probes/spec.md`, the test file MUST contain no top-level `import js` or `import pyscript` (checked by `scripts/check-browser-imports.py`), importing browser globals inside test bodies only.

### 4. Transport-Neutral RPC Envelope & Dispatch Extraction (`webcompy/rpc/`)
- **Decision**: Split client codecs and server-free JSON-RPC dispatch cleanly across `packages/webcompy/src/webcompy/rpc/` without introducing any dependency on `webcompy-server` or Starlette:
  - **`webcompy/rpc/_envelope.py`** (internal module): Move `_encode_params(registry, envelope, params)` and `_resolve_single(data, result_type, registry)` from `_client.py`. Re-export both names in `_client.py` and update `_client.py`, `_ws_client.py`, and `_contracts.py` to import from `_envelope.py` directly.
  - **`webcompy/rpc/_dispatch.py`** (internal module): Extract transport-neutral components from `webcompy_server/rpc/_dispatcher.py`:
    - `_DecodableProcedure`, `_ParamError`, `_error_body`, `_valid_id`, `_StreamCall`, `_classify_stream_call`, `_ensure_async_iter`, `_decode_params`, `_process_entry`, `dispatch_payload`.
    - Introduce `run_stream_call(call, registry, *, on_item, on_done, on_error, item_encoder=None)` consolidating the duplicated generator iteration, cancellation, `RpcError` forwarding, generic `INTERNAL_ERROR` sanitization + logging, `on_done` delivery, and `finally: await agen.aclose()` loop currently duplicated between HTTP SSE (`_dispatcher.py:_run_sse_stream`) and WebSocket (`_streams.py:StreamCallHub._run`).
    - Provide an optional `result_encoder: Callable[[Any, dict[Any, Any]], tuple[Any, dict[str, str] | None]] | None = None` hook on `_process_entry` / `dispatch_payload` and `item_encoder` on `run_stream_call`, defaulting to `encode_with_meta`. Request `meta` allowlist decoding (`is_known_meta_tag`, `strict=True`) remains mandatory and unmodified inside `_decode_params` so JSON-RPC security invariants never relax; future worker transports can supply a zero-copy encoder that strips `bytes` into `Transferable` buffers without polluting JSON-RPC `meta` tags.
  - **`packages/webcompy-server/src/webcompy_server/rpc/`**:
    - `_dispatcher.py` keeps ASGI HTTP request/response handling, `_run_sse_stream` (delegating generator lifecycle to `run_stream_call`), `_DispatcherASGIApp`, and `create_dispatcher_app`, and re-exports `dispatch_payload` and all moved helpers (`_StreamCall`, `_classify_stream_call`, `_ensure_async_iter`, `_decode_params`, `_process_entry`, `_error_body`, `_valid_id`, `_ParamError`, `_DecodableProcedure`).
    - `_streams.py` (`StreamCallHub._run`) delegates generator execution and error/completion/cleanup handling to `run_stream_call`.
    - `_subscriptions.py` and `_ws_endpoint.py` import shared symbols from `webcompy.rpc._dispatch` (or compatible `_dispatcher.py` re-exports).
- **Alternatives Considered**:
  - Exporting `dispatch_payload` in `webcompy.rpc.__all__`. Rejected to keep `webcompy.rpc`'s documented client public surface focused until worker APIs (Change 2) establish which dispatcher helpers, if any, users need directly; server callers retain `webcompy_server.rpc.dispatch_payload` unchanged.
  - Sharing a client base class for HTTP/WS/Worker transports. Rejected because HTTP middleware, WebSocket cursor rejoin/heartbeat, and MessageChannel/Transferable semantics are orthogonal above `RpcTransport`.

## Risks / Trade-offs

- **[Risk: PolyScript `PyWorker` listener collision or relative URL resolution failure in `blob:` workers]** -> Mitigated by pre-verifying `pyscript.PyWorker` (`sync_main_only=True`, `await worker.ready`, tagged `wc_init` listener, and origin-prefixed URLs) via `webcompy inspect pyexec` against PyScript `2026.7.3` and codifying the entire handshake + `Transferable` + `terminate()` sequence as a hard-gate browser probe in `tests/browser/probes/test_probe_worker_messaging.py`.
- **[Risk: API surface & LLM documentation drift from exporting `IS_WORKER` in `webcompy.utils`]** -> `scripts/check-docstrings.py`, `scripts/generate_api_reference.py --check`, and `scripts/check_llms_docs.py` enforce public symbol docstrings and doc sync in CI. Mitigation: attach a PEP 224 docstring to `IS_WORKER`, regenerate API reference & search index, review/update `docs_app/llms_preamble.md`, and run all `--check` gates before completion.
- **[Risk: Existing RPC tests or internal callers importing private helpers from `webcompy_server.rpc._dispatcher` or `webcompy.rpc._client`]** -> Mitigation: preserve backward-compatible re-exports on both modules and add dedicated `webcompy_server`-free unit tests in `tests/test_rpc_dispatch_core.py` alongside running the full `tests/test_rpc_*.py` suite.
- **[Risk: Adding `tests/test_rpc_dispatch_core.py` or test helpers shifting `.dualrun` classification expectations]** -> Mitigation: check/verify `tests/test_browser_probes_classifier.py` (using `# browser-dualrun: skip` or appropriate placement as warranted) and run the full `pytest tests/` suite.
