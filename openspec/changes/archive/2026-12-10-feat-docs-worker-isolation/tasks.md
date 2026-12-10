# Tasks

## 1. Conceptual, Server/Tooling, PWA, & Existing Example Guide Updates

- [x] 1.1 Update `docs_app/documents/web_workers.md` (preserving all 7 existing H2 headings: `When to use`, `Setup`, `Recipes`, `Behavior notes`, `Testing`, `Pitfalls`, `Next steps`) to document split contracts/implementation modules (`contracts.py` + `impl.py`), layered `WebWorker(config=..., inherit_config=True|False)` merging and `None` clearing, per-worker `WorkerBuildConfig(dependencies=..., dependencies_from=...)` zero-`micropip` isolation, external worker packages via `WorkerBuildConfig(package_path=...)` (`direct`, `src/<pkg>`, flat `<pkg>`, `uv` workspace sibling layout, static AST checks, `start --dev` `reload_dirs`), split-module `InProcessWorkerPort` testing (`register()`, `register_entrypoint()`, `resolve_entrypoints=True`), PWA worker archive precache deferral, and new pitfalls/links.
- [x] 1.2 Update `docs_app/documents/server_project_configuration.md` (`workers` row in `WebComPyBuildConfig` table, `WorkerBuildConfig` field reference, and `webcompy-lock.json` `"workers"` + worker `--sync`/validation semantics) and `docs_app/documents/server_serving_modes.md` (`worker_{slug}_deps-*.zip`, `<meta name="webcompy-worker-configs">`, `PrebuildManifest.worker_packages` / `worker_dep_archives`, main zero-`micropip` preservation, and `standalone=True` local worker wheel mirroring).
- [x] 1.3 Update `docs_app/documents/server_cli_reference.md` (external worker `reload_dirs`/AST validation under `start`, worker `pyproject.toml` locking/`--sync` under `lock`, `worker_{slug}_deps-*.zip`/`PrebuildManifest.worker_dep_archives` under `generate`/`prebuild` while preserving strict CLI flag parity), `docs_app/documents/server_testing.md` (split-module `InProcessWorkerPort` testing recipe), `docs_app/documents/pwa.md` (deferring `worker_*_deps-*.zip` and worker-only local WASM wheels under `precache="auto"` unless `precache_runtime=True`), and reciprocal cross-links in `docs_app/documents/example_web_workers.md` and `docs_app/documents/example_matplotlib.md`.

## 2. Isolated Live Demo (`/documents/examples/worker-matplotlib`) & Manifest Wiring

- [x] 2.1 Whitelist `"worker_matplotlib": []` in `docs_app/static/_demos/standard.html` (keeping `"matplotlib_sample": ["numpy", "matplotlib"]` and `"web_workers": []` untouched) and create `docs_app/static/_demos/worker_matplotlib/app.py` and `docs_app/static/_demos/worker_matplotlib/worker.py` demonstrating zero-`micropip` main-thread `.zip` startup, layered `WebWorker(config={"packages": ["numpy", "matplotlib"], "interpreter": None, "lockFileURL": None})`, lazy Matplotlib chart PNG generation returned zero-copy via `bytes`, `plt.close(fig)` cleanup, `if IS_WORKER:` guard, and WCAG 2.1 AA light/dark theme tokens.
- [x] 2.2 Create `docs_app/documents/example_worker_matplotlib.md` (explaining main-thread isolation, embedding complete `worker.py` source, and documenting side-by-side Production CLI configurations for in-app split modules and external `uv` workspace `package_path` packages) and `docs_app/pages/document/example_worker_matplotlib.py`, and register `/documents/examples/worker-matplotlib` in `docs_app/docs_manifest.py` immediately after `/documents/examples/web-workers` in `Examples`.

## 3. Unit Tests, Search Index, & LLM Docs Synchronization

- [x] 3.1 Update `tests/test_docs_manifest.py`, `tests/test_docs_links.py`, `tests/test_docs_llms.py` (`82` manifest pages, `21` demo-backed pages), and `tests/test_docs_demos.py` (CPython `TestRenderer` + `InProcessWorkerPort` tests for `worker_matplotlib`, `standard.html` whitelist preservation, and `worker.py` source parity in `example_worker_matplotlib.md`), verifying `uv run pytest tests/test_docs_*.py` passes.
- [x] 3.2 Regenerate and format `docs_app/docs_search_index.py` (`uv run python scripts/generate_docs_search_index.py && uv run ruff format docs_app/docs_search_index.py`), review/update `docs_app/llms_preamble.md` if needed, and verify `uv run python scripts/generate_docs_search_index.py --check`, `uv run python scripts/check_llms_docs.py`, `uv run ruff check .`, `uv run ruff format --check .`, and `uv run pyright` pass.

## 4. Docs E2E Tests, CI Wiring, & Governance Sync

- [x] 4.1 Add `e2e/docs/test_examples_worker_matplotlib.py` verifying `/documents/examples/worker-matplotlib` (zero-`micropip` main thread before and after worker RPC, lazy Matplotlib PNG render, interactive harmonic re-render, light/dark WCAG AA contrast, zero `<meta name="webcompy-workers">` on docs shell, zero console errors), wire it into the `docs-matplotlib` group in `scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml`, extend `e2e/docs/test_web_workers.py` for updated guide content, and verify `scripts/run-e2e-tests.sh docs-documents`, `scripts/run-e2e-tests.sh docs-matplotlib`, and `scripts/run-e2e-tests.sh docs-fetch` pass.
- [x] 4.2 Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` for any updated spec/file mappings and verify `python3 scripts/check-doc-spec-refs.py`, `python3 scripts/check-docstrings.py`, `python3 scripts/check-browser-imports.py`, and full `uv run pytest tests/` pass.

## Workflow follow-up

- Verify live `docs_app` SSR (`webcompy start`) and SSG (`webcompy generate`) in Chromium, confirming guide rendering and interactive Matplotlib Worker execution in both light and dark modes.
- Run iterative `webcompy-review` cycles until zero actionable items remain.
- Sync completed delta specs into `openspec/specs/` and archive `feat-docs-worker-isolation` once all verifications pass.
