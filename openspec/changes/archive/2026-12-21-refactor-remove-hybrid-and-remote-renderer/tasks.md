# Tasks: Remove Hybrid Runtime Mode and MicroPython Remote DOM Renderer

## 1. Configuration and CLI Cleanup

- [x] 1.1 Remove `runtime_mode` (`"micropython-worker"`) and hybrid mode validation from `WebComPyBuildConfig` (`packages/webcompy-cli/src/webcompy_cli/config/_build_config.py`) and `webcompy_config.py` handling.
- [x] 1.2 Remove `--runtime-mode` CLI flags and hybrid server/SSG branching from `webcompy-cli` and `webcompy-server`.
- [x] 1.3 Verify `PREBUILD_SCHEMA_VERSION` remains `1` and that `webcompy_data.zip` and `_wc_executor.py` remain intact.

## 2. Remove MicroPython Renderer and Remote DOM Protocol

- [x] 2.1 Delete `_mpy_renderer/`, `ports/_remote/`, and `app/_worker_context.py` while keeping `elements/types/_teleport.py` and `webcompy_testing/_ports.py:1687` untouched.
- [x] 2.2 Remove hybrid/remote branches from render context ABCs, port provisioning, `router/_scroll.py` (keep `BrowserScrollManager`), `ports/_browser/_file.py` (keep native `DOMEvent`), `elements/types/_element.py`, `webcompy_cli/_workers.py`, and wheel builder.
- [x] 2.3 Remove hybrid prebuild asset generation while keeping standard Pyodide prebuild behavior green.

## 3. Test Harness and Test Suite Cleanup

- [x] 3.1 Update `packages/webcompy-cli/src/webcompy_cli/_browser_test_harness.py` and `packages/webcompy-testing/src/webcompy_testing/browser_runner/_runner.py` to remove `micropython-worker` / worker-UI execution paths.
- [x] 3.2 Delete obsolete MicroPython renderer, Remote DOM, and dual-run unit/E2E tests (including `tests/.dualrun/eligible.txt:51`).
- [x] 3.3 Update `tests/test_docs_demos.py`: remove lines 962-1116 (including `@pytest.mark.asyncio` on line 962) and 1178-1181, rename `test_docs_app_defaults_to_pyodide_with_hybrid_demo_routes` (L1172-1183), remove line 1175 (`assert config.runtime_mode == "pyodide"`), and preserve line 1182 (`webcompy_data.zip`), line 1183 (`_wc_executor.py`), and lines 1186-1287 (PR #371 SQLite showcase).

## 4. Docs, Agent Skills, and Governance Verification

- [x] 4.1 Remove references to `micropython-renderer`, `remote-dom-protocol`, `ports/_remote/`, and `micropython-worker` from `AGENTS.md` (lines 31, 33) and `.agents/skills/webcompy-browser-development/SKILL.md` (lines 42-43, 53).
- [x] 4.2 Update `.agents/skills/webcompy-review/SKILL.md`, `openspec/SPEC_INDEX.md`, and `docs_app/llms_preamble.md` to reflect the single-runtime architecture (and audit secondary canonical specs such as `config-separation`, `scroll-restoration`, `wheel-builder`, `cli`, `e2e-testing`, `docs-e2e`, `demo-iframe-isolation`, `port-abstraction`, `port-provisioning`, `browser-dualrun`, and `browser-probes` for stale hybrid/remote prose on archive).
- [x] 4.3 Run `python3 scripts/check-doc-spec-refs.py` and `python3 scripts/check_llms_docs.py` and confirm zero errors.
- [x] 4.4 Run the unit and browser test suites to verify zero regressions on main-thread Pyodide execution.
