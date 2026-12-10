# Design: Worker Dependency Isolation Guides & Live Matplotlib Worker Demo

## Context

Changes 1–3 (`feat-worker-config-merge`, `feat-worker-per-worker-dependencies`, `feat-worker-external-package`) delivered the complete worker isolation stack across `webcompy`, `webcompy-cli`, `webcompy-server`, and `webcompy-testing`. Existing `docs_app` guides still reflect the pre-isolation single-file worker model, and no live demo on the documentation site illustrates keeping the main thread in zero-`micropip` `.zip` mode while offloading NumPy and Matplotlib into a lazily spawned `PyWorker`.

Meanwhile, `docs_app/static/_demos/matplotlib_sample/` is explicitly governed by `demo-iframe-isolation` as the sole `APP_PACKAGES` non-empty heavy-iframe test (`APP_PACKAGES["matplotlib_sample"] = ["numpy", "matplotlib"]`), and `docs_app/static/_demos/web_workers/` runs inside the lightweight `docs-fetch` CI E2E group without CDN wheel downloads. Therefore, this change keeps both existing demos untouched and adds a dedicated `/documents/examples/worker-matplotlib` demo alongside comprehensive guide updates.

## Goals / Non-Goals

- **Goals**:
  1. Document every user-facing workflow introduced in Changes 1–3 across `web_workers.md` and the Server & Tooling / PWA guides without breaking existing H2 TOC anchors or CLI parser flag parity.
  2. Ship a live, interactive `/documents/examples/worker-matplotlib` demo proving zero-`micropip` main-thread startup + lazy Matplotlib `PyWorker` execution + zero-copy PNG `bytes` transfer inside the existing `standard.html` isolated iframe harness.
  3. Keep `docs_app` itself free of registered workers (`<meta name="webcompy-workers">` absent on all docs pages) and keep `docs-fetch` CI runtimes unaffected by grouping the new demo's Playwright tests under `docs-matplotlib`.
- **Non-Goals**:
  - Modifying runtime/CLI/server/testing library code under `packages/`.
  - Mutating `docs_app/static/_demos/matplotlib_sample/` or `docs_app/static/_demos/web_workers/`.
  - Documenting MicroPython workers or `SharedWorker`.

## Decisions

### 1. Guide Restructuring & Exact Cross-Page Coverage
Update eight existing Markdown guides while strictly preserving existing H2 anchor contracts (`e2e/docs/test_web_workers.py`) and CLI parser flag parity (`tests/test_docs_cli_reference.py`):

- **`docs_app/documents/web_workers.md`**: Preserve all 7 top-level H2 sections (`When to use`, `Setup`, `Recipes`, `Behavior notes`, `Testing`, `Pitfalls`, `Next steps`) and expand H3 subsections:
  - Under `Setup`: keep the simple 1-file quickstart and add `Split contracts and worker implementation` (`contracts.py` imported by UI/main vs `impl.py` with top-level heavy imports like `numpy`/`matplotlib` referenced only by `entrypoint="my_app.workers.impl:worker"`).
  - Under `Recipes`: add `Isolate per-worker dependencies (WorkerBuildConfig)` (`dependencies=[...]` and `dependencies_from="worker-chart"` preserving zero-`micropip` main `.zip` startup), `Use an external worker package (package_path & uv workspace)` (`shared_contracts` + `main_app` + `workers/chart_pkg` with its own `pyproject.toml`, `src/<pkg>` or flat layout), and `Customize or override worker PyScript config` (`config={...}`, `inherit_config=True` shallow-merge + `None` key clearing vs `inherit_config=False` full replacement).
  - Under `Behavior notes`: update PWA precaching note to state that `_webcompy-worker/*.py` scripts are precached under `precache="auto"`, whereas heavy `worker_{slug}_deps-*.zip` archives and worker-only local WASM wheels are deferred unless `precache_runtime=True`; note static AST validation for external packages and `start --dev` `reload_dirs` watching.
  - Under `Testing`: show browserless testing of split contract/impl modules with `InProcessWorkerPort.register(impl_worker)`, `register_entrypoint(...)`, and `InProcessWorkerPort(resolve_entrypoints=True)`.
  - Under `Pitfalls`: add top-level heavy imports in 1-file modules, top-level or `if IS_WORKER:` `run_worker()` calls in external `package_path` entrypoints (rejected by static AST check), and native binaries (`.so`/`.pyd`/`.dylib`) or `app_package_path` overlap rejections.
  - Under `Next steps`: link `/documents/examples/worker-matplotlib` and `/documents/server/project-configuration`.
- **`docs_app/documents/server_project_configuration.md`**:
  - Add `workers` (`dict[str, WorkerBuildConfig] | None`, default `None`) to the `WebComPyBuildConfig` field table.
  - Add a `WorkerBuildConfig` subsection documenting `dependencies`, `dependencies_from`, `package_path` (direct / `src/<pkg>` / flat `<pkg>`, relative to `app_package_path`, pure-Python & non-overlap validation), and mutual-exclusion rules.
  - Update `Lockfile lifecycle (webcompy-lock.json)` to document the optional `"workers"` map (omitted when empty), worker-only `CDN_PURE_PYTHON` warning vs `LOCAL_PURE_PYTHON` fatal error, and `webcompy lock --sync` inspecting worker `pyproject.toml` manifests.
- **`docs_app/documents/server_serving_modes.md`**:
  - Under `Package delivery` and `Web Worker bootstrap scripts`: explain how per-worker isolation keeps main startup in zero-`micropip` `.zip` mode while emitting `_webcompy-app-package/worker_{slug}_deps-0+sha.<hash8>.zip` (extracted into `./_wc_worker_deps/*`, excluded from main `<link rel="preload">` tags) and `<meta name="webcompy-worker-configs">`, recording `PrebuildManifest.worker_packages` and `worker_dep_archives`, and mirroring worker WASM + transitive `CDN_PURE_PYTHON` wheels locally under `standalone=True`.
- **`docs_app/documents/server_cli_reference.md`**:
  - Add concise prose notes (no synthetic `--flag` tokens) under `start` (external `package_path` `reload_dirs` in `--dev` and static AST entrypoint validation), `generate` / `prebuild` (`worker_{slug}_deps-*.zip` and `PrebuildManifest.worker_packages` / `worker_dep_archives`), and `lock` (per-worker and external worker `pyproject.toml` resolution and `--sync` checks).
- **`docs_app/documents/server_testing.md`**:
  - Extend `Recipe: testing Web Worker handlers and components` to show testing split contracts/impl modules via `rendered.worker_port.register(impl_worker)`, `register_entrypoint(...)`, and `InProcessWorkerPort(resolve_entrypoints=True)`.
- **`docs_app/documents/pwa.md`**:
  - Clarify under `Precache` that `precache="auto"` precaches lightweight `_webcompy-worker/*.py` scripts while excluding heavy `worker_*_deps-*.zip` archives and worker-only local WASM wheels (`/_webcompy-assets/packages/*`) unless `precache_runtime=True` is explicitly set.
- **`docs_app/documents/example_web_workers.md` & `docs_app/documents/example_matplotlib.md`**:
  - Add reciprocal links to `/documents/examples/worker-matplotlib`, note split contract/impl modules in `example_web_workers.md`, and explain in `example_matplotlib.md` when to move Matplotlib into a Web Worker instead of loading it on the page's main thread.

### 2. Isolated Live Demo Architecture (`/documents/examples/worker-matplotlib`)
```text
docs_app parent page (/documents/examples/worker-matplotlib)
  └── iframe: /_demos/standard.html?app=worker_matplotlib
        ├── Main thread (APP_PACKAGES["worker_matplotlib"] = [])
        │     PyScript config: files={webcompy-*.zip: "./*"}, local interpreter/lockFileURL, NO packages
        │     -> zero micropip ("micropip" in sys.modules == False)
        └── PyWorker (spawned lazily on click via BrowserWorkerPort)
              script="/_demos/worker_matplotlib/worker.py"
              config={"packages": ["numpy", "matplotlib"], "interpreter": None, "lockFileURL": None}
              -> inherits files={webcompy-*.zip: "./*"}, clears local interpreter/lockFileURL,
                 loads CDN numpy + matplotlib strictly inside worker, returns PNG bytes zero-copy
```

- **`docs_app/static/_demos/standard.html`**: Add `worker_matplotlib: []` to `APP_PACKAGES` without altering any existing entry (`matplotlib_sample: ["numpy", "matplotlib"]` and `web_workers: []` stay unchanged).
- **`docs_app/static/_demos/worker_matplotlib/app.py`**:
  - Declares `ChartParams(harmonics: int, damping: float)` and `ChartResult(png: bytes, byte_size: int, peak: float, mean: float, duration_ms: int)` and `render_chart = Procedure("chart.render", ChartParams, ChartResult)`.
  - Declares `chart_worker = WebWorker("chart", script="/_demos/worker_matplotlib/worker.py", config={"packages": ["numpy", "matplotlib"], "interpreter": None, "lockFileURL": None})`.
  - Displays live main-thread isolation diagnostics (`Main micropip at mount: False`, `Main micropip after worker RPC: False`, `numpy/matplotlib loaded on main: False`), interactive harmonics/damping controls, a `"Render chart in Worker"` button (the first click mounts a child `ChartPanel` component that calls `use_worker(chart_worker)`, so the worker spawns lazily and iframe boot stays instant), a responsive main-thread counter button, status/metrics output, and the rendered `<img src="data:image/png;base64,...">`.
  - Styled exclusively with WebComPy theme CSS custom properties (`--color-bg`, `--color-bg-elevated`, `--color-fg`, `--color-fg-muted`, `--color-border`, `--color-accent`, `--color-on-accent`) achieving WCAG 2.1 AA contrast (`>= 4.5:1`) in both light and dark modes.
- **`docs_app/static/_demos/worker_matplotlib/worker.py`**:
  - Adds `"."` to `sys.path`, sets `matplotlib.use("Agg")`, imports `numpy` and `matplotlib.pyplot`, binds `render_chart` to compute a damped Fourier/harmonic waveform, render a crisp PNG into `BytesIO`, close the figure cleanly (`plt.close(fig)`), and return `ChartResult(png=raw_bytes, ...)`.
  - Guards `run_worker(chart_worker)` under `if IS_WORKER:` so CPython `TestRenderer` + `InProcessWorkerPort` tests import and run it safely (skipped only when local `numpy`/`matplotlib` are absent via existing `@skip_matplotlib` guard in `tests/test_docs_demos.py`).
- **`docs_app/documents/example_worker_matplotlib.md` & `docs_app/pages/document/example_worker_matplotlib.py`**:
  - Uses `examples_page_template(doc, context.props.path, demo_app="worker_matplotlib")`.
  - Documents what the demo proves, includes the complete `worker.py` source (verified by unit test parity against `docs_app/static/_demos/worker_matplotlib/worker.py`), and includes a `"Production CLI wiring"` section showing both:
    1. In-app split modules (`contracts.py` + `chart_impl.py` + `WorkerBuildConfig(dependencies_from="worker-chart")`), and
    2. External `uv` workspace worker package (`shared_contracts` + `workers/chart_pkg` + `WorkerBuildConfig(package_path="../workers/chart_pkg")`).

### 3. Manifest Placement, LLM Docs, Search Index, & CI Grouping
- **Manifest order (`docs_app/docs_manifest.py`)**: Append `{"label": "Matplotlib in Worker", "path": "/documents/examples/worker-matplotlib", "source": "documents/example_worker_matplotlib.md"}` right after `Web Worker Showcase` in `Examples`.
  - Total manifest pages become `82` (`81 -> 82`), total demo-backed pages become `21` (`20 -> 21`).
  - `prev_next("/documents/migration/from-jinja2-fastapi")` predecessor shifts cleanly from `/documents/examples/web-workers` to `/documents/examples/worker-matplotlib` (update `tests/test_docs_manifest.py` and `tests/test_docs_llms.py` accordingly).
- **CI E2E grouping (`scripts/run-e2e-tests.sh` & `.github/workflows/ci.yml`)**:
  - Append `e2e/docs/test_examples_worker_matplotlib.py` to the `docs-matplotlib` group (alongside `e2e/docs/test_examples_matplotlib.py`) because both download CDN NumPy/Matplotlib wheels and run with extended timeouts, keeping `docs-fetch` fast and deterministic.
- **Search index, LLM preamble, & review governance**:
  - Regenerate and format `docs_app/docs_search_index.py` (`uv run python scripts/generate_docs_search_index.py && uv run ruff format docs_app/docs_search_index.py`).
  - Review `docs_app/llms_preamble.md` and run `uv run python scripts/check_llms_docs.py` (`82` pages validated within byte budgets).
  - Sync `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md`.

## Risks / Trade-offs

- **[Risk] Local Pyodide `interpreter`/`lockFileURL` inherited from `standard.html` would prevent bare CDN `"numpy"`/`"matplotlib"` lookup in the worker** -> Clearing `"interpreter": None, "lockFileURL": None` in `WebWorker(..., config=...)` exercises `BrowserWorkerPort` layered config merging directly so the worker inherits `files: { [fwArchive]: "./*" }` while resolving CDN packages cleanly.
- **[Risk] Matplotlib figure memory leak on repeated worker renders** -> Explicitly calling `plt.close(fig)` inside the worker handler prevents unbounded Matplotlib figure retention across repeated slider/button updates.
- **[Risk] Adding a Matplotlib-dependent E2E test to `docs-fetch` would slow CI** -> Placing `e2e/docs/test_examples_worker_matplotlib.py` in the existing `docs-matplotlib` matrix group isolates CDN Matplotlib download latency from lightweight docs E2E groups.

## Verification Plan

1. Unit tests: `uv run pytest tests/test_docs_manifest.py tests/test_docs_links.py tests/test_docs_llms.py tests/test_docs_demos.py tests/test_docs_cli_reference.py` and full `uv run pytest tests/`.
2. Repo checks: `scripts/check-doc-spec-refs.py`, `scripts/check-docstrings.py`, `scripts/check-browser-imports.py`, `scripts/generate_api_reference.py --check`, `scripts/generate_docs_search_index.py --check`, `scripts/check_llms_docs.py`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`.
3. Chromium E2E: `scripts/run-e2e-tests.sh docs-documents`, `scripts/run-e2e-tests.sh docs-matplotlib`, and `scripts/run-e2e-tests.sh docs-fetch`.
4. Live browser verification against local `docs_app` SSR (`webcompy start`) and SSG (`webcompy generate`) servers confirming updated guides and live zero-`micropip` main thread + Matplotlib Worker chart rendering in both light and dark themes.
