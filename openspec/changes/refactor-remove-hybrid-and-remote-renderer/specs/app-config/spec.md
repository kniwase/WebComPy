# Delta Specification: app-config

## REMOVED Requirements

### Requirement: WebComPyBuildConfig shall include a runtime_mode field for selecting client runtime topology
**Reason**: The `runtime_mode: Literal["pyodide", "micropython-worker"]` option is retired along with `_mpy_renderer/`, `ports/_remote/`, and `app/_worker_context.py`.
**Migration**: Remove `runtime_mode` from `WebComPyBuildConfig(...)` in `webcompy_config.py`; default single main-thread Pyodide execution is the only supported topology.

### Requirement: CLI flags shall override build config values
**Reason**: Superseded to remove the retired `--runtime-mode` flag and its `micropython-worker` override scenario.
**Migration**: Stop passing `--runtime-mode`; all remaining build config override flags continue to apply.

## ADDED Requirements

### Requirement: CLI flags shall override supported build config values
CLI flags SHALL override values from `WebComPyBuildConfig`. The following flags SHALL be supported: `--dev`, `--port`, `--dist`, `--config`, `--serve-all-deps`, `--no-serve-all-deps`, `--wasm-serving`, `--runtime-serving`, `--standalone`, `--no-standalone`, and `--wheel-mode`.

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
