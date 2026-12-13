# Spec Delta

## ADDED Requirements

### Requirement: WebComPyBuildConfig in webcompy_config.py shall support opt-in hybrid runtime_mode selection

`webcompy_config.py` SHALL allow selecting the hybrid MicroPython main-thread + Pyodide App Worker runtime via a single `runtime_mode="micropython-worker"` argument on `WebComPyBuildConfig(app_module, ...)` without modifying `app.py` or `WebComPyAppConfig`. Passing `--runtime-mode {pyodide,micropython-worker}` on the CLI (`start`, `generate`, `prebuild`, `inspect serve`) SHALL override the `runtime_mode` value declared in `webcompy_config.py` for that invocation.

#### Scenario: Single-line hybrid opt-in in webcompy_config.py
- **WHEN** `webcompy_config.py` sets `config = WebComPyBuildConfig(app_module, runtime_mode="micropython-worker")`
- **THEN** `webcompy start`, `webcompy generate`, and `webcompy prebuild` SHALL build and serve the application in hybrid `micropython-worker` mode without requiring edits to `app.py`

#### Scenario: CLI --runtime-mode flag overrides webcompy_config.py
- **WHEN** `webcompy_config.py` declares `runtime_mode="micropython-worker"` and a developer runs `python -m webcompy generate --runtime-mode pyodide`
- **THEN** the invocation SHALL emit the standard main-thread `pyodide` static build
