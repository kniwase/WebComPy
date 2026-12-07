# Tasks

## 1. Port Abstraction, Provisioning & Async Scheduler

- [x] 1.1 Define `WorkerConnection` and `WorkerPort` ABCs in `packages/webcompy/src/webcompy/ports/_worker.py`, add `WORKER_PORT_KEY` in `packages/webcompy/src/webcompy/ports/_keys.py`, re-export lazily in `packages/webcompy/src/webcompy/ports/__init__.py`, and verify with unit tests asserting interface contracts and zero imports of component, signal, or worker runtime modules.
- [x] 1.2 Implement `BrowserWorkerPort` and `BrowserWorkerConnection` in `packages/webcompy/src/webcompy/ports/_browser/_worker.py` (PyScript `PyWorker` + `MessageChannel` handshake and explicit `create_proxy`/listener/port cleanup in `close()`), register `WORKER_PORT_KEY` lazily in `BrowserRenderContext._register_ports()`, and verify lazy factory registration and mocked proxy disposal via unit tests.
- [x] 1.3 Implement no-op `ServerWorkerPort` (`noop = True`) in `packages/webcompy-server/src/webcompy_server/ports/_worker.py`, register `WORKER_PORT_KEY` lazily in `ServerRenderContext._register_ports()`, and verify SSR no-op spawning and lazy provisioning via server unit tests.
- [x] 1.4 Add the `IS_WORKER` scheduling branch to `_aio_run_task` in `packages/webcompy/src/webcompy/aio/_aio.py` tracking tasks in `_aio_run_worker_tasks`, and verify worker task scheduling, cleanup on completion, and absence of missing-`RenderContext` warnings via unit tests.

## 2. Core `webcompy.worker` Declarations, Binary Codec & Dispatch Hooks

- [x] 2.1 Implement `WebWorker` (wrapping `ProcedureRegistry` via `.rpc` and `.bind()`) and `WorkerRegistry` in `packages/webcompy/src/webcompy/worker/_definition.py`, add the lazy `WebComPyApp.workers` property in `packages/webcompy/src/webcompy/app/_app.py`, wire PEP 562 exports in `webcompy.worker.__init__` and `webcompy.__init__`, and verify unique registration, contract binding, and zero eager import via unit tests.
- [x] 2.2 Implement zero-copy `Transferable` sidecar framing (`pack_frame` / `unpack_frame` with RFC 6901 JSON Pointer `bin` map and unique pre-encode placeholders) in `packages/webcompy/src/webcompy/worker/_codec.py`, and verify round-trips across `bytes`, `bytearray`, `memoryview`, tuples, sets, dataclasses, and unchanged `BUILTIN_META_TAGS` via unit tests.
- [x] 2.3 Add `_dispatch_notify` and `_dispatch_batch` transport hooks to `notify()` and `batch()` in `packages/webcompy/src/webcompy/rpc/_contracts.py`, and verify custom transport delegation, mixed-transport rejection, and streaming/subscription rejection via RPC unit tests.

## 3. WorkerClient, Worker Entrypoint Runtime & Pooled Lifecycle

- [x] 3.1 Implement `WorkerClient` (`RpcTransport`, unary `call`, `notify`, `stream`, `batch`, `subscribe` -> `RpcError`, `STREAM_CANCEL_METHOD`, and crash/teardown future rejection) in `packages/webcompy/src/webcompy/worker/_client.py` with Google-style docstrings, and verify unary, streaming, cancellation, batch, notify, subscribe, and close-error scenarios in unit tests.
- [x] 3.2 Implement `WorkerServer` and `run_worker` in `packages/webcompy/src/webcompy/worker/_runtime.py` (`polyscript.xworker.onmessage` `MessageChannel` attach, `__webcompy_ready__`, single/batch/notify `dispatch_payload`, `run_stream_call`, and `STREAM_CANCEL_METHOD` cancellation), and verify full inbound/outbound frame handling in unit tests.
- [x] 3.3 Implement `_WorkerClientPool`, `_WORKER_CLIENT_POOL_KEY`, and `use_worker(worker, *, shared=True)` in `packages/webcompy/src/webcompy/worker/_composable.py` plus materialized pool disposal in `RenderContext.dispose()` (`packages/webcompy/src/webcompy/app/_render_context.py`), and verify ref-counted sharing across sibling components, `shared=False` isolation, SSR `noop` degradation, and `RenderContext.dispose()` teardown via tests.

## 4. `webcompy-testing` InProcessWorkerPort Support

- [x] 4.1 Implement `InProcessWorkerPort` and `InProcessWorkerConnection` in `packages/webcompy-testing/src/webcompy_testing/`, wire `WORKER_PORT_KEY` and `TestRendererResult.worker_port` in `TestRenderer.render()`, and verify component and RPC tests exercise real framing, streaming, cancellation, and handler error paths in-process.

## 5. Browser E2E Integration & API/LLM Documentation Sync

- [x] 5.1 Add a browser E2E Playwright test verifying real PyScript `PyWorker` communication end-to-end (unary call, streaming + early cancel, `batch`, `notify`, zero-copy binary `Transferable` buffers, worker error propagation, and shared connection lifecycle cleanup) and verify tests pass against a real local server.
- [x] 5.2 Add `ApiClusterRule("Web Workers", ("webcompy.worker",))` under `api_core_data.md` in `scripts/generate_api_reference.py`, run `uv run python scripts/generate_api_reference.py` and `uv run python scripts/generate_docs_search_index.py`, review/update `docs_app/llms_preamble.md`, and verify `uv run python scripts/generate_api_reference.py --check` and `python3 scripts/check_llms_docs.py` pass.

## 6. Spec/Skill Sync & Final Verification Gates

- [x] 6.1 Update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` to synchronize file-to-spec mappings, Current Specs list (`web-workers`), and framework invariants for Web Workers, and verify OpenSpec references validate cleanly.
- [x] 6.2 Run full workspace lint, typecheck (`pyright`), unit/component `pytest` suite across all packages, browser E2E suite, and `openspec validate --all` (confirming zero errors).

## Workflow follow-up

- [x] Run project code/spec review checks and address any findings before finalizing.
- [x] Sync delta specs and archive `feat-web-workers-core` once implementation and review are complete.
