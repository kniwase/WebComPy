# Tasks

## 1. Baseline Cold-Start Benchmark & Runtime Contract Verification

- [x] 1.1 Measure baseline `len(sys.modules)` after `import webcompy` and `BrowserRenderContext` setup plus Playwright Chromium cold and warm startup timings (`pyscript_ready`, `imports_done`, `init_done`, `run_done`, network request count/bytes) on `docs_app` and a minimal application, record baseline figures in `design.md`, and verify PyScript `2026.7.3` `files` `.zip` extraction (`"./*"` and `"./_wc_fw/*"` + `"./_wc_app/*"`) and `<link rel="preload" as="fetch" crossorigin="anonymous">` single-fetch reuse (zero preload-unused warnings or duplicate asset downloads) in Chromium.

## 2. PEP 562 Lazy `webcompy/__init__.py` & Submodule Import Hygiene

- [x] 2.1 Convert `packages/webcompy/src/webcompy/__init__.py` to PEP 562 `__getattr__` and `__dir__` backed by an `if TYPE_CHECKING:` block, audit and defer non-essential eager imports along the initial `app.run()` startup path, and verify `uv run pyright`, `python3 scripts/check-docstrings.py`, and `python3 scripts/generate_api_reference.py --check` pass.
- [x] 2.2 Add unit tests in `tests/` verifying lazy `import webcompy` `sys.modules` reduction, resolution of all symbols and submodules listed in `webcompy.__all__`, `dir(webcompy)` completeness, and isolated-subprocess import of every `webcompy.*` submodule without circular-import errors; verify `uv run python -m pytest tests/ --tb=short` passes.

## 3. Lazy Browser Proxy, Lazy `RenderContext` Ports & Browser Probe

- [ ] 3.1 Refactor `_PyScriptBrowserModule` in `packages/webcompy/src/webcompy/ports/_browser/_pyscript.py` to resolve attributes lazily via `__getattr__` and `__dir__` without iterating `dir(js)` at import time or caching mutable `window` globals, and add `tests/browser/probes/test_probe_lazy_browser_proxy.py` verifying pre-existing and late-attached `window` globals plus `dir(browser)` in real PyScript (`scripts/run-browser-tests.sh --probes`).
- [ ] 3.2 Update `BrowserRenderContext._register_ports()`, `_load_hydration_payload()`, and `_assemble_fetch_middleware()` in `packages/webcompy/src/webcompy/app/_render_context.py` (plus optional ports in `packages/webcompy-server/src/webcompy_server/_context.py`) to register optional ports via lazy `DIScope` callable factories and skip `FETCH_PORT_KEY` instantiation when hydration `fetches` is empty; add unit tests verifying lazy instantiation, single-instance caching on `inject()`, and plugin override precedence.

## 4. `<head>` Preload & Modulepreload Hint Injection

- [ ] 4.1 Add optional `runtime_asset_files: Sequence[str] | None = None` to `generate_html()` in `packages/webcompy-server/src/webcompy_server/_html.py`, forward it from `webcompy_cli/_server.py` and `webcompy_server/_asgi.py` (from `manifest.runtime_asset_files`), emit version-aware `<link rel="modulepreload">` and `<link rel="preload">` hints for local (including hashed `core-*.js` chunks) and CDN serving modes, regenerate API reference docs (`python3 scripts/generate_api_reference.py`), and add unit tests in `tests/test_html_generation.py`.

## 5. Deterministic `.zip` Archive Builder & Zero-`micropip` `files` Boot Path

- [ ] 5.1 Implement `get_zip_filename()`, `make_browser_webcompy_zip()`, and `make_webcompy_app_zip()` in `packages/webcompy-cli/src/webcompy_cli/_wheel_builder.py` omitting `.dist-info/` with single-pass canonical SHA-256 hashing and deterministic `ZipInfo` metadata, and add unit tests in `tests/test_wheel_builder.py` verifying determinism, version invariance, and exclusion rules.
- [ ] 5.2 Update `resolve_build_artifacts()` in `packages/webcompy-cli/src/webcompy_cli/_build.py` (including `extra_wheel_filenames` collection across `.zip` and `.whl` in `split` mode), `generate_html()` in `packages/webcompy-server/src/webcompy_server/_html.py` (emitting `py-config["files"]` and omitting `"packages"` when `wheel_filename.endswith(".zip")` and `pyodide_package_names` is empty, using `"./*"` in `bundled` mode and `"./_wc_fw/*"` + `"./_wc_app/*"` with `sys.path[:0]` prepended in `<script type="py">` in `split` mode), and archive validation messages in `packages/webcompy-server/src/webcompy_server/_prebuild.py`; update unit tests across `tests/test_build_wheels.py`, `tests/test_html_generation.py`, and prebuild tests.
- [ ] 5.3 Update `docs_app/static/_demos/standard.html` to resolve the `webcompy-` framework archive from `config.files` or `config.packages` and boot lightweight demos via `files: { [fwArchive]: "./*" }` without `packages` (and `files` + `packages: [...extra]` for heavy demos), and update `e2e/core/conftest.py`, `e2e/core/test_static_site.py`, and `e2e/core/test_bundled_deps.py` to cover `.zip` `files` boot, zero `micropip` fetches, and zero preload console warnings (`scripts/run-e2e-tests.sh`).

## 6. Post-Change Benchmarks, Documentation & Governance Sync

- [ ] 6.1 Update `docs_app/documents/server_serving_modes.md`, review/update `docs_app/llms_preamble.md` if public APIs or serving-mode descriptions require alignment, regenerate `python3 scripts/generate_api_reference.py` and `python3 scripts/generate_docs_search_index.py`, and verify `python3 scripts/generate_api_reference.py --check`, `python3 scripts/check_llms_docs.py`, and `python3 scripts/check-doc-spec-refs.py` pass.
- [ ] 6.2 Run the full local verification suite (`uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, `python3 scripts/check-browser-imports.py`, `python3 scripts/check-docstrings.py`, `uv run python -m pytest tests/ --tb=short`, `scripts/run-browser-tests.sh --probes`, and `scripts/run-e2e-tests.sh`), measure post-change Chromium cold and warm startup timings against Task 1.1, and record before/after results in `design.md`.
- [ ] 6.3 Sync all delta specs into `openspec/specs/` (normalizing any legacy `### MODIFIED:` / `### ADDED:` headings in modified specs where needed), update `openspec/SPEC_INDEX.md` and `.agents/skills/webcompy-review/SKILL.md` to keep File → Spec mappings, Current Specs descriptions, and Critical Framework Invariants in sync, and verify `npx --yes @fission-ai/openspec@latest validate --specs` and `python3 scripts/check-doc-spec-refs.py` pass.

## Workflow follow-up

- Run `webcompy-review` over the implemented branch until clean approval.
- Archive `perf-pyodide-cold-start` via OpenSpec once review passes and verify the archived specs match `openspec validate --specs`.
