# Spec Delta

## ADDED Requirements

### Requirement: E2E suite shall support dual runtime_mode execution across prod and static serving modes

The `e2e/core/` test configuration and `scripts/run-e2e-tests.sh` SHALL accept `--runtime-mode` (`"pyodide"` or `"micropython-worker"`, defaulting to `os.environ.get("WEBCOMPY_E2E_RUNTIME_MODE", "pyodide")`) and forward `--runtime-mode <mode>` to `webcompy start` (production server fixture) and `webcompy generate` (bundled and split static-site fixtures). A dedicated E2E verification module (`e2e/core/test_hybrid_runtime.py`) SHALL exercise SSR initial render (Phase 0), Phase 1 declarative local UI and Event Replay, Phase 2 hydration (`#webcompy-loading` dismissal with zero hydration mismatches), reactive `Signal`/`RepeatElement` updates, `RouterLink` navigation, browser `popstate` Back/Forward history restoration, `use_worker` P2P RPC, and zero console/Python traceback errors across both `prod` and `static` serving modes under `runtime_mode="micropython-worker"`.

#### Scenario: Running E2E tests in micropython-worker mode across prod and static servers
- **WHEN** `scripts/run-e2e-tests.sh --file e2e/core/test_hybrid_runtime.py --runtime-mode=micropython-worker` runs
- **THEN** `prod_server` and `static_site` SHALL launch and generate with `--runtime-mode micropython-worker`
- **AND** every E2E scenario (SSR, Phase 1 local UI + Event Replay, Phase 2 hydration, reactive updates, routing, `popstate`, and `use_worker` RPC) SHALL pass in both `prod` and `static` modes with zero console or Python errors

#### Scenario: Default E2E invocation preserves pyodide runtime mode
- **WHEN** `scripts/run-e2e-tests.sh` runs without `--runtime-mode` and `WEBCOMPY_E2E_RUNTIME_MODE` is unset
- **THEN** `e2e/core/` SHALL execute against `runtime_mode="pyodide"` unchanged
