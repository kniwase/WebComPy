# Proposal: Wave 14: Remediate Server, RPC, Realtime, Hydration, TS Runtime, and Testing Specs (P0 + P1)

- **Change ID**: `docs-wave14-server-rpc-ts-fixes`
- **Wave / PR**: `wave-14` (PR 14-4)
- **Affected Behavior Boundaries**: `end-user`, `api`, `contract`

## Why

Holistic verification of the Server, Hydration, RPC, Realtime, Workers, TypeScript Runtime, and Testing Module specifications against `v0.0.20` code found:
1. **Direct factual contradictions (P0)**:
   - `REQ-TRESP-004` falsely claims importing `webcompy_server` does not require Starlette (`webcompy_server/__init__.py` eagerly imports `_asgi` which imports Starlette).
   - `REQ-JRPC-013` falsely claims `dispatch_payload` / `run_stream_call` are importable from `webcompy.rpc` (`rpc/__init__.py` does not export them).
   - `REQ-JRPC-009/011`, `REQ-RPCCON-004/008`, `REQ-RPCSTR-005` misstate WCPB stream selection (schema/request-driven pre-iteration), omit WCPB binary HTTP streams from `RpcMiddleware` prose, claim single `notify(c)` sends an object instead of `[envelope]`, ignore transport rejection on custom `RpcTransport`, and retain obsolete `rpc.stream(...)`.
   - `REQ-SFETCH-002/005/009` & `REQ-ASGI-003` misstate `embedded` positional vs. keyword-only signature, `embedded=True` `/` path resolution (which leaves `/` unprefixed, matching `REQ-ASGI-003`), and pre-creation `configure_server_context` overwrite by `create_asgi_app()`.
   - `REQ-SSG-003/007` misstate hash-mode dynamic rendering when `Cookie`/`Authorization` headers exist and dev-mode `uvicorn.run(..., factory=True)` delegation in `run_server()`.
   - `REQ-TSRT-001/006/009` misstate `.js`-suffixed `manifest.json` keys, treat `wc_worker_alive` as an error signal rather than the startup alive handshake, omit `SHALL` in all 10 Scenario `THEN` blocks, and embed a one-time Cold TTI 15% benchmark gate.
   - `REQ-WORKER-001/008/009` omit keyword-only `*` on `WebWorker.__init__`, misstate the two-stage `BrowserWorkerPort` + `WorkerHost` config merge, falsely claim missing manifest falls back to origin defaults when `inherit_config=True`, and omit `as_completed` / `WorkerFuture` / `WorkerPoolExecutor.map`/`warm_up`.
   - `REQ-HYDRATE-006/007`, `REQ-SIGXFER-001`, `REQ-WS-009`, `REQ-SSEPARSE-001/002`, and `REQ-TRESP-001` have `None`-value drop, `_accept_cache`, SSR `force_close()` warning, SSE parser/formatter edge rules (`event_id`, NUL `id:`, leading space), and `memoryview` omissions.
2. **Stale `## Purpose` headers (3 specs)** (`payload-compression` `PyScript`/`gzip`, `transfer-codec` `PyScript`, `signal-value-transfer` pre-feature draft & private symbols) and **Behavior metadata leak** (`REQ-TESTMOD-023` `- **Scope**:`).
3. **Unintended detail loss vs. `main` (P1)** and **cross-spec duplication**:
   - `testing-module` lost concrete `v0.0.20` class, method, parameter, attribute, and default names across nearly all requirements plus 2 scenarios (`run_sync` Python 3.14 shutdown and `TestRenderer` sync `on_after_rendering`), and omitted 13 `webcompy_testing.__all__` exports.
   - `ts-runtime` lost `./_wc_worker_deps`, bundle filenames, `inlineDynamicImports: true`, `loadAsset` / `unpackArchive` / `FS.writeFile`, `this.__webcompyBinding.notify`, and Strict CSP zero-PyScript assertions.

## What Changes

- Refresh `## Purpose` directly in `payload-compression`, `transfer-codec`, and `signal-value-transfer`, and update `payload-compression` in `openspec/SPEC_INDEX.md`.
- Author delta specs for `testing-module`, `ts-runtime`, `typed-response`, `server-fetch-asgi`, `ssg-via-ssr`, `hydration-data-transfer`, `signal-value-transfer`, `json-rpc`, `rpc-contracts`, `rpc-streaming`, `websocket-composable`, `sse-parser`, `web-workers` (plus `REQ-WORKER-019`, `REQ-TESTMOD-024`, and paired `-testing` deltas; `asgi-embed` already matched `v0.0.20`).

## Known Issues Addressed

- Documents verified `v0.0.20` behavior of `_payload.py:118-139` (`Signal(None)` / `AsyncResult(None)` dropped with warning; logged in `.tmp/discovered-bugs.md`, no code edits).

## Non-goals

- No production or `docs_app/` code changes (`git diff --stat -- packages/ runtime/src/ docs_app/` stays empty).
- Bulk refresh of bare `Boundary-Classes` in existing `-testing` specs is handled in PR 14-7 and PR 14-8 (newly added `TEST-TESTMOD-024` and `TEST-WORKER-019` carry concrete `Boundary-Classes` here).
- No OpenSpec `schema fork`.

## Verification Strategy

- `npx --no-install openspec validate docs-wave14-server-rpc-ts-fixes --type change --strict` passes.
- Virtual-merge preview audit passes `python3 scripts/audit_specs.py --specs-root /tmp/opencode/spec-preview/docs-wave14-server-rpc-ts-fixes/specs --strict --only <touched-caps> --check-legacy --checks 1 2 3 4 5 6 7 8 9 10 12 13` with 0 issues.
- `python3 scripts/check_protected_tests.py`, `python3 scripts/check_protected_tests.py --trace`, `python3 scripts/check-doc-spec-refs.py`, `python3 scripts/check_llms_docs.py`, `uv run ruff check .`, and `uv run pyright` pass.
