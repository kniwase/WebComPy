# Proposal

## Why

`BrowserWorkerPort` currently discards the page's PyScript configuration whenever `WebWorker.config` is supplied, dropping application `.zip` `files`, `interpreter`, and `lockFileURL` settings instead of merging worker-specific additions onto inherited runtime configuration. At the same time, keeping heavy packages (such as `numpy` or `matplotlib`) off the main thread requires both layered browser config delivery (via page-level worker config metadata alongside `WebWorker.config`) and an ergonomic way for `InProcessWorkerPort` to resolve split contract/implementation worker modules on demand during tests.

## What Changes

- **BREAKING** Change `BrowserWorkerPort` configuration resolution so that specifying `WebWorker.config` merges onto inherited page and CLI worker metadata configuration by default rather than replacing them outright; callers wanting full replacement can opt out explicitly via `inherit_config=False`.
- Add `inherit_config: bool = True` to `WebWorker` (`packages/webcompy/src/webcompy/worker/_definition.py`) with boolean validation, read defensively via `getattr(worker, "inherit_config", True)` in `BrowserWorkerPort` so custom `WorkerDescriptor` implementations remain structurally compatible.
- Refactor `BrowserWorkerPort` configuration normalization into layered resolution:
  1. Decoupled base runtime config reader (reading `script[type="py"][config]` and gracefully degrading to `{}` when absent, never inspecting non-Pyodide script types such as `type="mpy"`).
  2. Optional `<meta name="webcompy-worker-configs">` JSON payload keyed by `worker.name` (layered above base config while preserving `<meta name="webcompy-workers">` as a strict `{name: script_url}` mapping).
  3. Optional `WebWorker.config` overrides (plus origin-based URL normalization before merging, `files` shallow merge, `packages` deduplicated union omitted when empty to preserve zero-`micropip` worker startup, nested mapping merge for `js_modules`, and explicit `None` unsetting inherited scalar keys).
- Extend `InProcessWorkerPort` (`packages/webcompy-testing/src/webcompy_testing/_worker.py`) with opt-in `resolve_entrypoints: bool = False` and explicit `register_entrypoint(target, *, name=None)` so two-module contract/implementation splits stay side-effect-free in unit tests while remaining easy to wire in integration tests.
- Update existing `tests/browser/test_worker_browser.py` fixtures to pass `inherit_config=False` where stripped configs are intentional, and add unit and live PyScript browser tests covering merged configs, `<meta name="webcompy-worker-configs">`, full override (`inherit_config=False`), and split entrypoint resolution.

## Capabilities

### New Capabilities

- None

### Modified Capabilities

- `web-workers`: Add `WebWorker.inherit_config`, layered browser config merging across base config, `<meta name="webcompy-worker-configs">`, and `WebWorker.config`, full-replacement opt-out, zero-`micropip` empty `packages` omission, and decoupled base config discovery.
- `testing-module`: Add `InProcessWorkerPort(resolve_entrypoints=False)` and `InProcessWorkerPort.register_entrypoint()` for split contract/implementation worker module resolution in tests.

## Known Issues Addressed

- **Per-API web probing / runtime axes**: Base config discovery isolates `script[type="py"][config]` lookups cleanly inside `BrowserWorkerPort` without widening Pyodide assumptions across unrelated script types or breaking when the element is absent.
- **Unrelated known issues**: Element-level signal granularity, component MD5 IDs, virtual DOM diffing, `_app_di_scope`/`_app_instance` module fallbacks, and `BrowserHistoryPort.__del__` proxy cleanup are unrelated and remain unchanged.

## Non-goals

- `webcompy-cli` and `webcompy-server` per-worker dependency resolution, `WorkerBuildConfig`, `webcompy-lock.json` extensions, per-worker dependency `.zip` archives, `<meta name="webcompy-worker-configs">` HTML emission, `PrebuildManifest`, and PWA precache exclusions (deferred to Change 2: `worker-per-worker-dependencies`).
- Independent workspace/external worker packages via `WorkerBuildConfig.package_path` (deferred to Change 3: `worker-external-package`).
- Documentation guides and interactive Matplotlib/NumPy worker showcase demos under `docs_app/` (deferred to Change 4: `docs-worker-dependency-isolation`).
- MicroPython (`type="mpy"`) main-thread or worker runtime support.
- Changing `<meta name="webcompy-workers">` away from `{name: script_url}` or breaking custom `WorkerDescriptor` structural compatibility.

## Impact

- `packages/webcompy/src/webcompy/worker/_definition.py` — `WebWorker.__init__` and `inherit_config` property.
- `packages/webcompy/src/webcompy/ports/_browser/_worker.py` — base config helper, `<meta name="webcompy-worker-configs">` parser, URL normalization, and 3-layer config merging.
- `packages/webcompy-testing/src/webcompy_testing/_worker.py` — `InProcessWorkerPort(resolve_entrypoints=False)` and `register_entrypoint()`.
- `tests/test_worker_definitions_and_hooks.py`, `tests/test_worker_ports.py`, `tests/test_worker_testing.py`, `tests/browser/test_worker_browser.py` — unit and real-PyScript browser coverage.
- Generated API reference (`docs_app/documents/api_core_data.md`, `api_testing.md`) and `docs_app/llms_preamble.md` review tracked in tasks.
