# Tasks

## 1. Worker Bootstrap Generation & Build/Serve Pipeline

- [x] 1.1 Implement lazy `app._worker_registry` discovery, `<module>:<attr>` identifier & source-file validation (without importing worker modules on CPython), explicit-`script` skip logic, split-`.zip` `sys.path` codegen parity, and `{slug}-{hash8}.py` bootstrap generation in `webcompy_cli._build` (or helper `webcompy_cli._workers`) with unit tests verifying valid generation, split-mode `.zip` paths, missing `script`/`entrypoint` errors, invalid syntax errors, browser-only import avoidance, and zero-worker laziness (`uv run pytest` on the new worker build tests).
- [x] 1.2 Extend `BuildArtifacts` with `worker_script_files` and `worker_script_map`, serve `/_webcompy-worker/{filename}` (including non-root `base_url` prefix routes, `text/x-python; charset=utf-8`, dev `no-cache` / prod `immutable` headers) in `webcompy_cli._server`, and write `{out_dir}/_webcompy-worker/{filename}` (omitting empty directories) in `webcompy_cli._output.materialize_build_assets()`, verifying dev/prod routes, SSG output, non-root `base_url`, and PWA precache inclusion via unit tests.

## 2. HTML Worker Metadata & Browser Auto-Resolution

- [x] 2.1 Add optional `worker_scripts: Mapping[str, str] | None = None` to `webcompy_server._html.generate_html()` and `_generate_html_impl()` to emit `<meta name="webcompy-workers" content="...">` JSON mapping `worker.name` to `{base_url}_webcompy-worker/{filename}` only when generated scripts exist, forward `BuildArtifacts.worker_script_map` from `create_asgi_app()`, update any changed public docstrings, and verify emitted HTML with and without generated workers and non-root `base_url` in unit tests.
- [x] 2.2 Extend `BrowserWorkerPort.spawn()` in `packages/webcompy/src/webcompy/ports/_browser/_worker.py` to resolve omitted/empty `worker.script` URLs from `<meta name="webcompy-workers">` while preserving explicit `worker.script` precedence and raising `WebComPyException` when unresolved, verifying explicit override, `<meta>` resolution, non-root `base_url` resolution, and missing metadata error cases in `tests/test_worker_ports.py`.

## 3. Prebuild Manifest & Threadless Runtime Serving

- [x] 3.1 Extend `PrebuildManifest` (`schema_version = 1`) in `packages/webcompy-server/src/webcompy_server/_prebuild.py` with backward-compatible optional `worker_scripts: Mapping[str, str]` (omitted from `to_dict()` when empty, rejecting traversal/non-`.py` filenames in `from_dict()`), populate `public/_webcompy-worker/` and `--emit-python` output in `webcompy_cli._prebuild.prebuild_app()`, verify materialized worker script existence in O(1) inside `validate_prebuild_manifest()`, serve `/_webcompy-worker/{filename}` via `_file_response()` and forward `worker_scripts` to `generate_html()` in `webcompy_server._asgi._build_prebuilt_serving_components()`, keep public Google-style docstrings synced, and verify all prebuild paths (including Emscripten zero-thread assertions and legacy manifest backward compatibility) via `tests/test_prebuild*.py`.

## 4. End-to-End Browser Verification (`prod`, `static`, `prebuild`)

- [x] 4.1 Create isolated E2E app `e2e/core/worker_app/` (`app.py`, `workers.py` with `WebWorker("math", entrypoint="worker_app.workers:worker")` and no explicit `script`) plus `e2e/core/worker_config.py` and `e2e/core/test_web_workers.py` verifying unary `Procedure`, zero-copy `Transferable` `bytes`/`bytearray`, `StreamingProcedure`, `batch()`, and `notify()` in real Chromium PyScript across `prod`, `static` (`webcompy generate`), and `prebuild` (`prebuild_app` + `create_prebuilt_asgi_app`) serving modes with zero console errors; wire the `web-workers` group into `scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml` and confirm `scripts/run-e2e-tests.sh web-workers` passes.

## 5. System Verification, Docs & Spec Sync

- [x] 5.1 Regenerate and verify API reference docs, search index, and LLM docs (`python3 scripts/generate_api_reference.py --check`, `uv run python scripts/generate_docs_search_index.py --check`, review/update `docs_app/llms_preamble.md` and run `uv run python scripts/check_llms_docs.py`), and confirm all quality gates pass cleanly (`uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `uv run pydoclint`, `python3 scripts/check-browser-imports.py`, `python3 scripts/check-docstrings.py`, `uv run python -m pytest tests/ --tb=short -q`, and `bash scripts/run-browser-tests.sh --probes --tb=short` + `bash scripts/run-browser-tests.sh --tb=short`).
- [x] 5.2 Sync delta specs into `openspec/specs/{cli,prebuild,web-workers,ssg-via-ssr}/spec.md`, update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` file-to-spec mappings and invariants, and verify `python3 scripts/check-doc-spec-refs.py` and `openspec validate --all` pass.

## Workflow follow-up

- [x] Review local SSR (`webcompy inspect serve`) and SSG (`webcompy generate`) rendering and live worker execution in Chromium Playwright, complete `webcompy-review` iterations until zero findings remain, archive `feat-web-workers-cli` once all checks pass, and draft the English PR conforming to `.github/PULL_REQUEST_TEMPLATE.md`.

