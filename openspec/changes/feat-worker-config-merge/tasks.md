# Tasks

## 1. `WebWorker.inherit_config` Declaration & Unit Tests

- [ ] 1.1 Add `inherit_config: bool = True` keyword-only argument and read-only `inherit_config` property to `WebWorker` in `packages/webcompy/src/webcompy/worker/_definition.py` (raising `TypeError` for non-boolean values, keeping `WorkerDescriptor` structurally backward-compatible, and updating Google-style docstrings without referencing OpenSpec files); add unit tests covering default `True`, `False`, and invalid type rejection in `tests/test_worker_definitions_and_hooks.py` and verify `uv run python -m pytest tests/test_worker_definitions_and_hooks.py -q` passes.

## 2. `BrowserWorkerPort` Layered Config Merging & Unit Tests

- [ ] 2.1 Refactor `BrowserWorkerPort` config assembly in `packages/webcompy/src/webcompy/ports/_browser/_worker.py` into decoupled base runtime config discovery (`script[type="py"][config]` only, defaulting cleanly to `{}` when missing), `<meta name="webcompy-worker-configs">` JSON parsing and validation, protocol-safe origin URL normalization (`/` excluding `//`), 3-layer merging (`base` → `<meta name="webcompy-worker-configs">` → `worker.config`: shallow-merged `files`, shallow-merged sub-mappings such as `js_modules`, ordered deduplicated `packages` union omitted when empty, scalar override with `None` clearing inherited keys, `sync_main_only=True` and `experimental_create_proxy="auto"` defaults), and full-replacement handling when `getattr(worker, "inherit_config", True)` is `False`. Add comprehensive unit tests in `tests/test_worker_ports.py` covering page+worker merging, 3-layer `<meta name="webcompy-worker-configs">` + `WebWorker.config` layering (including explicit `worker.script`), empty `packages` omission, `None` unsetting, malformed metadata error messages naming `worker.name`, absent `script[type="py"][config]`, and `inherit_config=False` with custom descriptors, and verify `uv run python -m pytest tests/test_worker_ports.py -q` passes.

## 3. Split-Module Entrypoint Resolution in `InProcessWorkerPort`

- [ ] 3.1 Extend `InProcessWorkerPort` in `packages/webcompy-testing/src/webcompy_testing/_worker.py` with `resolve_entrypoints: bool = False` constructor option and `register_entrypoint(target, *, name=None) -> WebWorker` method (validating `"<module>:<attr>"` syntax and importing dynamically without CLI dependencies, honoring `register()` precedence and `noop=True`, lazily resolving unregistered unbound descriptors only when `resolve_entrypoints=True`, and raising `WebComPyException` on invalid/unresolvable targets; update Google-style docstrings). Add unit tests in `tests/test_worker_testing.py` using temporary split contract/implementation fixtures covering default mock isolation, explicit `register_entrypoint()`, lazy `resolve_entrypoints=True`, `register()` override precedence, `noop=True` skipping imports, and invalid entrypoint errors, and verify `uv run python -m pytest tests/test_worker_testing.py -q` passes.

## 4. Real PyScript Browser Verification (`tests/browser/test_worker_browser.py`)

- [ ] 4.1 Update existing stripped-config fixtures in `tests/browser/test_worker_browser.py` to pass `inherit_config=False` explicitly, and add real PyScript browser tests verifying (a) default `inherit_config=True` merges inherited files/runtime settings with extra worker `files` (for example, a Blob-hosted helper module imported inside `PyWorker`), (b) `<meta name="webcompy-worker-configs">` overlays and cleans up DOM metadata properly, and (c) merged workers without `packages` omit `"packages"` and keep `"micropip" not in sys.modules` inside `PyWorker`; verify `bash scripts/run-browser-tests.sh --probes --tb=short` and `bash scripts/run-browser-tests.sh --tb=short` pass.

## 5. System Quality Gates, API Docs & Spec Sync

- [ ] 5.1 Regenerate API reference / search index (`python3 scripts/generate_api_reference.py`, `uv run python scripts/generate_docs_search_index.py`), review and update `docs_app/llms_preamble.md` if needed, and verify `python3 scripts/generate_api_reference.py --check`, `uv run python scripts/generate_docs_search_index.py --check`, `uv run python scripts/check_llms_docs.py`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `uv run pydoclint`, `python3 scripts/check-browser-imports.py`, `python3 scripts/check-docstrings.py`, and `uv run python -m pytest tests/ --tb=short -q` all pass cleanly.
- [ ] 5.2 Sync delta specs into `openspec/specs/web-workers/spec.md` and `openspec/specs/testing-module/spec.md`, keep `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` mappings and invariants in sync, and verify `python3 scripts/check-doc-spec-refs.py` and `openspec validate --all` pass.

## Workflow follow-up

- Run `webcompy-review` iterations on the completed branch until zero findings remain.
- Archive `feat-worker-config-merge` (`openspec-archive-change`) once all CI gates and spec sync checks pass.
- Draft an English pull request conforming to `.github/PULL_REQUEST_TEMPLATE.md` targeting `main`.
