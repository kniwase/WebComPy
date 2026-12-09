# Design

## Context

See `proposal.md` for motivation and scope boundaries. Currently:
- `BrowserWorkerPort._normalize_worker_config()` (`packages/webcompy/src/webcompy/ports/_browser/_worker.py`) branches on `raw_config is not None`: if non-None, it skips querying `script[type="py"][config]`, causing page `files` (`.zip` app/framework bundles), `interpreter`, and `lockFileURL` to be dropped whenever `WebWorker.config` supplies anything (such as `"packages"` or worker-local options).
- `WebWorker` (`packages/webcompy/src/webcompy/worker/_definition.py`) has no `inherit_config` toggle, and `WorkerDescriptor` (`packages/webcompy/src/webcompy/ports/_worker.py`) defines `name`, `script`, `entrypoint`, and `config`.
- `BrowserWorkerPort` has no metadata channel for per-worker configuration resolved by build tooling (`<meta name="webcompy-worker-configs">`), while `<meta name="webcompy-workers">` must stay strictly `{worker_name: script_url}` to preserve existing contracts.
- `InProcessWorkerPort` (`packages/webcompy-testing/src/webcompy_testing/_worker.py`) resolves `self._workers.get(worker.name)` or falls back directly to `worker` if `isinstance(worker, WebWorker)`. Under a two-module contract/implementation split where `contract.py` defines an unbound `WebWorker("math", entrypoint="app.workers.math_impl:worker")` and `math_impl.py` binds handlers onto its own `WebWorker`, unit tests need mock isolation by default while integration tests benefit from opt-in/explicit entrypoint resolution without requiring `webcompy-cli`.

## Goals / Non-Goals

**Goals:**
- Make `WebWorker.config` merge cleanly onto inherited base runtime configuration and `<meta name="webcompy-worker-configs">` by default (`inherit_config=True`), while allowing explicit full replacement (`inherit_config=False`).
- Preserve zero-`micropip` worker startup whenever merged `packages` are empty (omit `"packages"` rather than passing `[]`).
- Keep `WorkerDescriptor` structurally backward-compatible with existing third-party/test duck-typed descriptors that only define `name`, `script`, `entrypoint`, `config`.
- Decouple base runtime config discovery inside `BrowserWorkerPort` into a focused helper that only reads `script[type="py"][config]` and gracefully degrades to `{}` when missing.
- Give `InProcessWorkerPort` explicit `register_entrypoint()` and opt-in `resolve_entrypoints=False` to cleanly support two-module contract/implementation worker layouts.

**Non-Goals:**
- Changing `<meta name="webcompy-workers">` format or emitting `<meta name="webcompy-worker-configs">` HTML from `webcompy-server` / `webcompy-cli` (handled in Change 2).
- Bundling or classifying per-worker packages in `webcompy-cli` (handled in Change 2 & 3).
- Adding CLI dependencies into `webcompy-testing` or supporting non-Pyodide (`type="mpy"`) workers.

## Decisions

### 1. `WebWorker.inherit_config` Default `True` with Structural `WorkerDescriptor` Compatibility
- `WebWorker.__init__` adds `inherit_config: bool = True` (validated via `isinstance(inherit_config, bool)` so booleans are enforced strictly without accepting strings or non-boolean truthy values) and exposes a read-only `inherit_config` property.
- **Compatibility choice**: Rather than adding `inherit_config` as a required `@property` on the `WorkerDescriptor` `Protocol` (which would break structural type-checking for existing descriptors like `_FakeDescriptor` / `_MockDescriptor` or external callers), `BrowserWorkerPort` reads `inherit = getattr(worker, "inherit_config", True)` and validates/treats it as `True` when absent, while `WorkerDescriptor`'s docstring documents the optional attribute.
- **Migration impact check**: Searching all `WebWorker(...)` instantiations across the repository shows only `tests/browser/test_worker_browser.py` (`test_browser_worker_rpc_...` and `test_browser_use_worker_...`) constructs `WebWorker(..., config=worker_cfg)` intentionally stripped from `py-config`. Updating those two test fixtures to `inherit_config=False` preserves their exact isolation behavior while allowing new tests to exercise merge semantics cleanly.
- **Alternative rejected**: Introducing an additional `extra_config` parameter while leaving `config` as replace-only. Having two config dicts invites the footgun where setting `config={"packages": ["numpy"]}` breaks app imports in `.zip` builds.

### 2. Three-Layer Config Resolution & Normalization Pipeline in `BrowserWorkerPort`
Decompose `_normalize_worker_config` in `packages/webcompy/src/webcompy/ports/_browser/_worker.py` into small single-purpose helpers:
1. `_abs_url(url: str, origin: str) -> str`: Convert leading `"/"` paths to `f"{origin}{url}"` ONLY when `url.startswith("/") and not url.startswith("//")` (fixing protocol-relative CDN URLs from accidentally getting `origin` prepended).
2. `_normalize_config_layer(raw: Mapping[str, Any], origin: str) -> dict[str, Any]`: Validates `raw` is a `Mapping`, applies `_abs_url` to:
   - `"interpreter"`, `"lockFileURL"` (when `str`)
   - `"packages"` elements (when `Sequence` and not `str`/`bytes`)
   - `"files"` mapping keys (when `Mapping`)
   - `"js_modules"` nested mapping keys (e.g., `js_modules: {"main": {"/static/helper.js": "helper"}, "worker": ...}` — normalize sub-mapping keys if `Mapping[str, Mapping[str, Any]]`)
3. `_read_base_worker_config(js_browser: Any) -> dict[str, Any]`:
   - Queries `document.querySelector('script[type="py"][config]')` ONLY (never reading `script[type="mpy"][config]`).
   - Returns `{}` when absent or empty, raising `WebComPyException` if non-empty JSON is invalid or non-mapping.
   - Isolated so future changes (for instance, reading a dedicated base runtime config source if main-thread interpreter config changes) only touch this helper.
4. `_read_worker_config_meta(js_browser: Any, worker_name: str) -> Mapping[str, Any] | None`:
   - Queries `document.querySelector('meta[name="webcompy-worker-configs"]')`.
   - Returns `None` if absent or whitespace-empty.
   - Parses JSON (`WebComPyException` naming `worker_name` on malformed JSON or non-object top-level payload), returns `None` if `worker_name` is absent from the mapping, and raises `WebComPyException` naming `worker_name` if the entry value is not a `Mapping` (including JSON `null`).
5. `_merge_config_layers(layers: Sequence[Mapping[str, Any]], origin: str) -> dict[str, Any]`:
   - Applies each normalized layer in ascending order (`base` → `meta_cfg` → `worker.config`):
     - `"files"`: `merged_files = dict(merged.get("files", {})); merged_files.update(norm_files); merged["files"] = merged_files` (if layer sets `files: None`, clears `"files"` cleanly).
     - Nested dicts (`"js_modules"`): shallow-merge top-level module category dicts (`main`/`worker`/etc.) so adding a JS module to a worker doesn't discard inherited JS modules.
     - `"packages"`: append normalized strings from `layer["packages"]` keeping insertion order and deduplicating via `dict.fromkeys(...)`; if `layer.get("packages")` is explicitly `None` or cleared, clear accumulated packages; after all layers, delete `"packages"` key if the resulting list is empty so PyWorker avoids initializing `micropip` unnecessarily.
     - All other keys (`"interpreter"`, `"lockFileURL"`, `"sync_main_only"`, `"experimental_create_proxy"`, custom scalars): if value is `None` in an overlay layer, pop the inherited key; otherwise overwrite.
   - Finally `setdefault("sync_main_only", True)` and `setdefault("experimental_create_proxy", "auto")`.
6. When `inherit_config=False`, skip steps 3 & 4 and pass `[worker.config]` (or `[]` if `None`) through URL normalization + empty-`packages` stripping + `setdefault`s. Keeping `_normalize_worker_config` as an internal entrypoint accepting optional `meta_config` and `inherit_config` parameters (or delegating cleanly from `_resolve_worker_config`) preserves clean unit test hooks without changing any public API.

**Alternative rejected**: Merging raw config dictionaries before URL normalization. Normalizing per layer ensures deduplication of `packages` recognizes `"/pkg.whl"` and `"https://origin/pkg.whl"` as identical entries.

### 3. Split-Module `entrypoint` Resolution in `InProcessWorkerPort`
- Add `resolve_entrypoints: bool = False` keyword-only argument to `InProcessWorkerPort.__init__`:
  - `self._resolve_entrypoints = resolve_entrypoints`
- Add `_parse_and_load_entrypoint(entrypoint: str) -> WebWorker` inside `packages/webcompy-testing/src/webcompy_testing/_worker.py` (without importing `webcompy_cli`, respecting package boundaries):
  - Validates `<module>:<attr>` format (`raw.count(":") == 1`, non-empty segments, every dotted segment satisfies `part.isidentifier() and not keyword.iskeyword(part)`).
  - Calls `importlib.import_module(module)`, traverses `attr.split(".")` via `getattr`, and asserts `isinstance(target, WebWorker)`, raising `WebComPyException` with clear diagnostic context on any failure.
- Add `register_entrypoint(self, target: str | WorkerDescriptor, *, name: str | None = None) -> WebWorker`:
  - Extracts `entrypoint` (`target` when `str`, `target.entrypoint` when `WorkerDescriptor`).
  - Resolves the `WebWorker` via `_parse_and_load_entrypoint`.
  - Registers under `name` if non-empty, else `target.name` if descriptor, else `resolved.name` (supporting both pattern A, where contract and implementation share the same worker name, and alias overrides).
  - Rejects empty explicit `name` with `ValueError` (matching `WorkerRegistry`).
- Update `InProcessWorkerPort.spawn(self, worker: WorkerDescriptor)` with explicit resolution precedence:
  1. Explicitly registered worker in `self._workers.get(worker.name)` (mocks always take precedence).
  2. If `self.noop`: return noop connection without ever importing `entrypoint`.
  3. Determine whether `worker` is a bound `WebWorker` (`isinstance(worker, WebWorker)` with non-empty `worker.rpc._procedures` or `worker.rpc._subscriptions`), avoiding modifications to `webcompy.rpc.ProcedureRegistry`.
  4. If `worker` has bound handlers (e.g., single-file `WebWorker` passed directly in tests), use `worker` directly to preserve existing behavior.
  5. Otherwise, if `self._resolve_entrypoints` is `True` and `getattr(worker, "entrypoint", "") != ""`: lazily resolve via `self.register_entrypoint(worker)` (so whitespace-only or non-`str` entrypoints still fail with `WebComPyException`), caching the result in `self._workers[worker.name]` for subsequent spawns and storing `worker.name` on `InProcessWorkerConnection` so `fail_worker(worker.name)` matches aliased registrations cleanly.
  6. Otherwise: if `isinstance(worker, WebWorker)` (such as an unbound worker intentionally tested for `-32601` unknown-method handling with `entrypoint == ""`), fall back to `worker`; otherwise raise `WebComPyException(f"No WebWorker registered for worker {worker.name!r}")`.

### 4. Browser End-to-End Verification (`tests/browser/test_worker_browser.py`)
- Update the two existing stripped-config browser tests in `tests/browser/test_worker_browser.py` (`test_browser_worker_rpc_...` and `test_browser_use_worker_...`) to pass `inherit_config=False` so they explicitly document and verify the replacement mode.
- Add real PyScript browser tests in `tests/browser/test_worker_browser.py`:
  1. Default merge (`inherit_config=True`) where the worker is spawned with an app `.zip`/files-friendly `files` entry (or inherited framework bundle without explicitly specifying `interpreter`/`lockFileURL`/`files` in `worker.config`), plus an added `"packages"` or custom `"files"` Blob Python module imported inside the spawned `PyWorker`.
  2. `<meta name="webcompy-worker-configs">` injection + `worker.config` overlay verified end-to-end inside a real `PyWorker` (including verifying `<meta name="webcompy-worker-configs">` is cleanable in `finally`).
  3. Confirming a zero-package merged worker does NOT pass `"packages"` to `PyWorker` (verifying `"micropip" not in sys.modules` inside the worker or via config inspection!).

## Risks / Trade-offs

- **Default switch from replace to merge when `WebWorker.config` is non-None** → Mitigation: Repository-wide scan confirmed only `tests/browser/test_worker_browser.py` passed `WebWorker(..., config=...)`, which is updated to `inherit_config=False` in this change and clearly marked as a breaking behavior fix in `proposal.md` and `web-workers` spec.
- **Protocol-relative URLs (`//cdn.example.com/...`) matched by `.startswith("/")`** → Mitigation: `_abs_url` explicitly checks `url.startswith("/") and not url.startswith("//")`.
- **Two-module test import leaks when `resolve_entrypoints=True` imports an implementation module that mutates a shared contract `WebWorker`** → Mitigation: `resolve_entrypoints` defaults to `False` (keeping unit tests mock-first), and WebComPy recommends instantiating an independent `WebWorker` inside the implementation module so importing it leaves the shared contract descriptor untouched.
