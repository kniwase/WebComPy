# Proposal: Remove Hybrid Runtime Mode and MicroPython Remote DOM Renderer

## Why

The experimental `runtime_mode="micropython-worker"` architecture (MicroPython main-thread renderer + Pyodide App Worker communicating over a Remote DOM protocol) did not meet latency goals due to MicroPython JSON parsing overhead, double FFI round-trips, and WASM startup waits. Benchmarks on `main` (`v0.0.19` / `4650a50`) showed that dropping PyScript for direct main-thread Pyodide delivers the largest wins without maintaining ~12,000 lines of hybrid rendering code. Removing hybrid mode first gives Changes 2 and 3 a clean single-runtime baseline.

## What Changes

- **Remove hybrid/remote UI core**: Delete `packages/webcompy/src/webcompy/_mpy_renderer/`, `packages/webcompy/src/webcompy/ports/_remote/`, and `packages/webcompy/src/webcompy/app/_worker_context.py`, plus hybrid-only branches in `router/_scroll.py` (preserving `BrowserScrollManager`), `ports/_browser/_file.py` (preserving native `DOMEvent`), `elements/types/_element.py`, `webcompy_cli/_workers.py` (preserving user `WebWorker` and `EXECUTOR_WORKER_NAME`), and `webcompy_server/`.
- **Simplify configuration and CLI**: Remove `runtime_mode` (`"micropython-worker"`) and hybrid options from `WebComPyBuildConfig` (`packages/webcompy-cli/src/webcompy_cli/config/_build_config.py`), `webcompy_config.py`, CLI flags (`--runtime-mode`), wheel/asset builders, and server/SSG emitters.
- **Clean up test harnesses and docs demos**: Remove `micropython-worker` / dual-run modes from `packages/webcompy-cli/src/webcompy_cli/_browser_test_harness.py`, retire hybrid E2E/unit test suites, and update `tests/test_docs_demos.py` (removing hybrid route checks and `config.runtime_mode == "pyodide"` while preserving `webcompy_data.zip`, `_wc_executor.py`, and the PR #371 SQLite showcase).
- **Synchronize governance and documentation**: Update `AGENTS.md`, `.agents/skills/webcompy-browser-development/SKILL.md`, `.agents/skills/webcompy-review/SKILL.md`, `openspec/SPEC_INDEX.md`, and `docs_app/llms_preamble.md` so no dangling references remain.

## Non-goals

- Do not introduce the TypeScript runtime (`runtime/`) or Vite build pipeline in this change (deferred to `feat-ts-runtime-and-pyodide-loader`).
- Do not remove PyScript, `_wc_executor.py`, or `webcompy_data.zip`, and do not bump `PREBUILD_SCHEMA_VERSION` or `LOCKFILE_VERSION` (deferred to `refactor-direct-pyodide-and-environment-api`).
- Do not modify or remove the PR #371 SQLite showcase in `tests/test_docs_demos.py` (lines 1186-1287).
- Do not remove unrelated helpers named "remote" (`elements/types/_teleport.py` and `webcompy_testing/_ports.py:1687` `simulate_remote_storage_event`).

## Known Issues Addressed

- Eliminates dual-mode drift between Pyodide main-thread rendering and MicroPython Remote DOM rendering.
- Prevents stale `micropython-renderer` and `remote-dom-protocol` canonical specs (plus hybrid requirements in `app-config`, `custom-element-components`, `loading-screen`, and `ssg-via-ssr`) from remaining active after archive by retiring them explicitly with `retire_capabilities: true`.

## Impact

- **Removed**: MicroPython main-thread renderer, Remote DOM protocol, hybrid worker-to-main DOM relay, `runtime_mode` configuration option (`"micropython-worker"`), dual-run browser probe mode.
- **Preserved**: Existing PyScript + Pyodide main-thread execution, `PREBUILD_SCHEMA_VERSION = 1`, `webcompy_data.zip`, `_wc_executor.py`, and all non-hybrid docs demos including SQLite showcase.
