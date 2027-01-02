# Design: Fail-Closed Worker Host Binding & Test Naming Cleanup

## Rationale & Trade-offs

- **Fail closed when `globalThis.__webcompy_worker_host__` is absent**: Instead of attempting a runtime import of `polyscript.xworker` and installing a dead `"wc_init"` listener, `run_worker()` checks `worker_host is None` and raises `WebComPyException`, matching the existing check for a missing `controlPort`.
- **Two-commit TDD**: Unit tests for `run_worker()` are migrated to mock `js.__webcompy_worker_host__.controlPort` and assert `WebComPyException` when missing *before* the implementation removes the fallback.
- **Keep intentional guards untouched**: `"pyscript"` stays in `BROWSER_ONLY_MODULES` inside `scripts/check-browser-imports.py` (only the stale docstring comment on line 5 is updated to `Pyodide`).
- **Modernize browser-tier teleport fixture**: `tests/browser/test_teleport_browser.py` uses an inert synthetic `<script type="application/json" data-wc-sentinel="1" id="__wc_test_sentinel__">` node rather than a `<script type="py">` node to verify Teleport anchor ordering relative to trailing `<body>` scripts without triggering a 404 network fetch.

## Migration Notes

- No supported deployment path uses `polyscript.xworker`; all WebComPy Web Workers boot via `runtime/src/workers/worker-entry.ts`, which installs `globalThis.__webcompy_worker_host__` before invoking user worker code.
- Regenerate `docs_app/documents/api_core_data.md` via `uv run python scripts/generate_api_reference.py` after updating `run_worker()`'s docstring.
