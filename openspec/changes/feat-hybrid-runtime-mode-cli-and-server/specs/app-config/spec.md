# Spec Delta

## MODIFIED Requirements

### Requirement: CLI flags shall override build config values
CLI flags SHALL override values from `WebComPyBuildConfig`. The following flags SHALL be supported: `--dev`, `--port`, `--dist`, `--config`, `--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving`, `--runtime-serving`, `--standalone`, `--no-standalone`, `--wheel-mode`, `--runtime-mode`.

#### Scenario: Overriding with --no-serve-all-deps
- **WHEN** a developer runs `python -m webcompy start --dev --no-serve-all-deps`
- **THEN** `WebComPyBuildConfig.serve_all_deps` SHALL be `False` for the session

#### Scenario: Overriding with --wasm-serving local
- **WHEN** a developer runs `python -m webcompy start --dev --wasm-serving local`
- **THEN** `WebComPyBuildConfig.wasm_serving` SHALL be `"local"` for the session

#### Scenario: Overriding with --runtime-serving local
- **WHEN** a developer runs `python -m webcompy start --dev --runtime-serving local`
- **THEN** `WebComPyBuildConfig.runtime_serving` SHALL be `"local"` for the session

#### Scenario: Overriding with --standalone
- **WHEN** a developer runs `python -m webcompy generate --standalone`
- **THEN** `WebComPyBuildConfig.standalone` SHALL be `True` for the session

#### Scenario: Overriding with --runtime-mode micropython-worker
- **WHEN** a developer runs `python -m webcompy start --runtime-mode micropython-worker` or `python -m webcompy generate --runtime-mode micropython-worker`
- **THEN** `WebComPyBuildConfig.runtime_mode` SHALL be `"micropython-worker"` for the session

## ADDED Requirements

### Requirement: WebComPyBuildConfig shall include a runtime_mode field for selecting client runtime topology

`WebComPyBuildConfig` SHALL include a `runtime_mode: Literal["pyodide", "micropython-worker"] = "pyodide"` field controlling whether the browser client executes in main-thread Pyodide mode (`"pyodide"`) or MicroPython main-thread renderer + Pyodide App Worker hybrid mode (`"micropython-worker"`). `WebComPyBuildConfig.__post_init__` SHALL validate that `runtime_mode` is one of `"pyodide"` or `"micropython-worker"`, raising `WebComPyException` otherwise. `WebComPyAppConfig` SHALL NOT contain `runtime_mode`.

#### Scenario: Default runtime_mode preserves main-thread Pyodide execution
- **WHEN** a developer constructs `WebComPyBuildConfig(app_module)` without specifying `runtime_mode`
- **THEN** `config.runtime_mode` SHALL default to `"pyodide"`

#### Scenario: Opting into micropython-worker hybrid runtime mode
- **WHEN** a developer constructs `WebComPyBuildConfig(app_module, runtime_mode="micropython-worker")`
- **THEN** `config.runtime_mode` SHALL equal `"micropython-worker"`

#### Scenario: Invalid runtime_mode rejected at config construction
- **WHEN** a developer constructs `WebComPyBuildConfig(app_module, runtime_mode="invalid")`
- **THEN** `WebComPyException` SHALL be raised naming the invalid value and the valid options `'pyodide'` and `'micropython-worker'`
