# Proposal

## Why

Changes 1–3 (`feat-worker-config-merge`, `feat-worker-per-worker-dependencies`, and `feat-worker-external-package`) implemented layered worker PyScript configuration merging (`WebWorker.config`, `inherit_config`), per-worker dependency isolation (`WorkerBuildConfig.dependencies`, `WorkerBuildConfig.dependencies_from`, `worker_{slug}_deps-0+sha.<hash8>.zip`, `<meta name="webcompy-worker-configs">`, PWA precache deferral), and external pure-Python worker package support (`WorkerBuildConfig.package_path`, worker `pyproject.toml` dependency resolution and `lock --sync`, static AST validation, and dev-server `reload_dirs`), preserving zero-`micropip` `.zip` main-thread startup even when workers depend on heavy scientific packages.

However, the user-facing documentation site (`docs_app`) still documents only the original single-file `my_app/workers.py` pattern and omits `WorkerBuildConfig` from `Project Configuration`, per-worker archives/manifests from `Serving Modes`, external worker dev watching/syncing from `CLI Reference`, split-module `InProcessWorkerPort` testing from `Testing`, worker archive precache deferral from `Progressive Web App`, and a live interactive example proving that the main thread stays zero-`micropip` while a lazy Web Worker loads NumPy and Matplotlib and returns binary PNG charts.

## What Changes

- **Conceptual & Server/Tooling Guide Updates**:
  - Update `docs_app/documents/web_workers.md` (preserving all 7 existing H2 headings: `When to use`, `Setup`, `Recipes`, `Behavior notes`, `Testing`, `Pitfalls`, `Next steps`) to document:
    - Recommended module separation (`contracts.py` + `impl.py`) so heavy top-level imports (`numpy`, `matplotlib`, etc.) never execute on the main thread.
    - Layered `WebWorker(config=..., inherit_config=True|False)` merging (`<script type="py" config>` -> `<meta name="webcompy-worker-configs">` -> `worker.config`, with explicit `None` clearing inherited keys).
    - Per-worker dependency isolation via `WorkerBuildConfig(dependencies=..., dependencies_from=...)` keeping the main thread in zero-`micropip` `.zip` mode while lazily shipping `worker_{slug}_deps-*.zip` and worker packages.
    - External worker packages via `WorkerBuildConfig(package_path=...)` (`direct`, `src/<pkg>`, flat `<pkg>`, and `uv` workspace multi-package architecture with a shared contracts sibling), static AST entrypoint checks, and `webcompy start --dev` hot-reload watching.
    - Split-module browserless testing via `InProcessWorkerPort` (`register()`, `register_entrypoint()`, `resolve_entrypoints=True`), PWA precache deferral of heavy worker archives unless `precache_runtime=True`, and pitfalls (top-level heavy imports in 1-file worker modules, unguarded or `if IS_WORKER:` `run_worker()` calls in external entrypoints, native binary or overlap rejections).
  - Update `docs_app/documents/server_project_configuration.md`: add `workers` (`dict[str, WorkerBuildConfig] | None`) to the `WebComPyBuildConfig` field table, add a `WorkerBuildConfig` reference section (`dependencies`, `dependencies_from`, `package_path`), and update `webcompy-lock.json` schema/lifecycle docs for optional `"workers"`, omitting empty entries, worker-only `CDN_PURE_PYTHON` warning vs `LOCAL_PURE_PYTHON` error, and `webcompy lock --sync` comparing external worker `pyproject.toml` files.
  - Update `docs_app/documents/server_serving_modes.md`: document per-worker `worker_{slug}_deps-0+sha.<hash8>.zip` (`./_wc_worker_deps/*`), `<meta name="webcompy-worker-configs">`, main zero-`micropip` `.zip` preservation, `PrebuildManifest.worker_packages` / `worker_dep_archives`, and `standalone=True` local mirroring of worker WASM & transitive `CDN_PURE_PYTHON` wheels.
  - Update `docs_app/documents/server_cli_reference.md`: document external worker `reload_dirs` and static AST validation under `start`, per-worker/external `pyproject.toml` resolution & `--sync` under `lock`, and `worker_{slug}_deps-*.zip` / `PrebuildManifest.worker_dep_archives` under `generate` and `prebuild` (maintaining strict CLI parser flag parity).
  - Update `docs_app/documents/server_testing.md`: expand the Web Worker testing recipe to cover split contracts/implementation modules using `InProcessWorkerPort.register()`, `register_entrypoint()`, and `resolve_entrypoints=True`.
  - Update `docs_app/documents/pwa.md`: clarify under `Precache` that `precache="auto"` precaches lightweight `_webcompy-worker/*.py` scripts while deferring heavy `worker_*_deps-*.zip` archives and worker-only local WASM wheels unless `precache_runtime=True` is set.
  - Update `docs_app/documents/example_web_workers.md` and `docs_app/documents/example_matplotlib.md`: add reciprocal cross-links to `/documents/examples/worker-matplotlib`, note split contract/implementation modules in `example_web_workers.md`, and contrast direct-iframe Matplotlib loading vs offloading Matplotlib into a Web Worker in `example_matplotlib.md`.
- **New Interactive Live Demo (`/documents/examples/worker-matplotlib`)**:
  - Keep existing `docs_app/static/_demos/matplotlib_sample/` (`APP_PACKAGES["matplotlib_sample"] = ["numpy", "matplotlib"]`) and `docs_app/static/_demos/web_workers/` completely intact so existing `demo-iframe-isolation` direct-iframe WASM coverage and fast `docs-fetch` E2E runtimes remain unaffected.
  - Whitelist `"worker_matplotlib": []` in `docs_app/static/_demos/standard.html` so the iframe main thread boots in zero-`micropip` `.zip` mode (`files: { [fwArchive]: "./*" }`, local `interpreter`/`lockFileURL`).
  - Add `docs_app/static/_demos/worker_matplotlib/app.py`, `docs_app/static/_demos/worker_matplotlib/worker.py`, `docs_app/documents/example_worker_matplotlib.md`, and `docs_app/pages/document/example_worker_matplotlib.py`, registered in `docs_app/docs_manifest.py` under `Examples` immediately after `web-workers` (bringing manifest pages from `81` to `82` and demos from `20` to `21`).
  - `app.py` displays live main-thread isolation diagnostics (`"micropip" in sys.modules == False` at mount and after worker chart rendering; `numpy`/`matplotlib` absent on main thread), interactive harmonic controls, and spawns `WebWorker("chart", script="/_demos/worker_matplotlib/worker.py", config={"packages": ["numpy", "matplotlib"], "interpreter": None, "lockFileURL": None})` lazily on user click, rendering returned zero-copy `bytes` PNG charts using WCAG 2.1 AA light/dark design tokens.
  - `worker.py` inserts `"."` onto `sys.path`, selects `matplotlib.use("Agg")`, binds `render_chart` returning PNG `bytes` plus numeric metadata, and guards `run_worker(chart_worker)` under `if IS_WORKER:` so CPython `TestRenderer` + `InProcessWorkerPort` unit tests execute deterministically.
  - `example_worker_matplotlib.md` explains the demo, embeds the complete `worker.py` source, and provides side-by-side Production CLI configurations for both in-app split modules (`WorkerBuildConfig(dependencies_from="worker-chart")`) and external `uv` workspace worker packages (`WorkerBuildConfig(package_path="../workers/chart_pkg")`).
- **Tests, E2E, Search Index, LLM Docs, & Governance**:
  - Update `tests/test_docs_manifest.py`, `tests/test_docs_llms.py` (`82` pages, `21` demos), `tests/test_docs_links.py`, and `tests/test_docs_demos.py`.
  - Add `e2e/docs/test_examples_worker_matplotlib.py` to the `docs-matplotlib` E2E group in `scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml` (keeping `docs-fetch` fast), and extend `e2e/docs/test_web_workers.py` to verify the updated guide content.
  - Regenerate and format `docs_app/docs_search_index.py`, review/sync `docs_app/llms_preamble.md` and verify `scripts/check_llms_docs.py`, and sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`.

## Capabilities

### New Capabilities

(None)

### Modified Capabilities

- `docs-site-documents`: Document worker dependency isolation, split contracts/implementation modules, layered worker config merging, external worker packages (`package_path` / `uv` workspaces), and PWA worker precache deferral across `web_workers.md` and Server & Tooling guides; register `/documents/examples/worker-matplotlib` in `Examples` immediately after `/documents/examples/web-workers` (`82` manifest pages, `21` demos) with reciprocal cross-links.
- `demo-iframe-isolation`: Whitelist `"worker_matplotlib": []` in `docs_app/static/_demos/standard.html` for zero-`micropip` main-thread iframe startup while spawning `/_demos/worker_matplotlib/worker.py` with layered `config={"packages": ["numpy", "matplotlib"], "interpreter": None, "lockFileURL": None}`, WCAG 2.1 AA light/dark contrast, and CPython `TestRenderer` compatibility while preserving `matplotlib_sample` and `web_workers` unchanged.
- `docs-e2e`: Add `e2e/docs/test_examples_worker_matplotlib.py` to the `docs-matplotlib` E2E group in `scripts/run-e2e-tests.sh` and `.github/workflows/ci.yml` to verify zero-`micropip` main thread, lazy Matplotlib Worker chart PNG rendering, interactive updates, light/dark contrast, and zero console errors.

## Known Issues Addressed

- **Clarifies runtime isolation and module-boundary pitfalls in guides**: Explains how splitting contracts from implementation modules and using `WorkerBuildConfig` keeps heavy worker dependencies off the main thread and out of SSR/client startup paths without altering framework runtime behavior.
- **Unaddressed known issues**: All remaining open items in `openspec/config.yaml` Known Issues (reactive collection element-level granularity, MD5 component IDs, virtual DOM diffing / `SwitchElement`, `BrowserHistoryPort.__del__`, per-API Web capability probing, and module-level `_app_di_scope`/`_app_instance` fallbacks) remain unchanged.

## Non-goals

- Modifying framework Python packages (`packages/webcompy`, `packages/webcompy-server`, `packages/webcompy-cli`, `packages/webcompy-testing`).
- Replacing or modifying `docs_app/static/_demos/matplotlib_sample/` or `docs_app/static/_demos/web_workers/`.
- Documenting unsupported MicroPython (`type="mpy"`) workers or `SharedWorker` coordination.
- Editing gitignored `docs/` generated output files directly.

## Impact

- **Documentation Content & App**: `docs_app/docs_manifest.py`, `docs_app/docs_search_index.py`, `docs_app/llms_preamble.md` (review/sync), updates to `docs_app/documents/{web_workers,server_project_configuration,server_serving_modes,server_cli_reference,server_testing,pwa,example_web_workers,example_matplotlib}.md`, new `docs_app/documents/example_worker_matplotlib.md` and `docs_app/pages/document/example_worker_matplotlib.py`.
- **Isolated Demo Showcase**: `docs_app/static/_demos/standard.html` and new `docs_app/static/_demos/worker_matplotlib/{app.py,worker.py}`.
- **Unit & Docs E2E Tests / CI**: `tests/test_docs_{manifest,links,llms,demos}.py`, `e2e/docs/test_web_workers.py`, new `e2e/docs/test_examples_worker_matplotlib.py`, `scripts/run-e2e-tests.sh`, `.github/workflows/ci.yml`.
- **OpenSpec Specs & Review Governance**: `openspec/specs/{docs-site-documents,demo-iframe-isolation,docs-e2e}/spec.md`, `openspec/SPEC_INDEX.md`, `.agents/skills/webcompy-review/SKILL.md`.
